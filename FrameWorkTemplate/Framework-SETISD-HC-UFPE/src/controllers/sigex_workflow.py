"""Scheduling workflow and eligibility checks for the local SIGEx-HC agenda."""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.sigex import Item
from ..models.sigex_workflow import (
    ActionReceipt, BOOKING_ACTIVE, BOOKING_OCCUPIES, Booking, Exam, Preparation, Rule, Slot, utc_now,
)
from ..providers.implementations.sigex_local import audit, require_item, write_transaction
from .sigex_management import apply_dates, date_bounds
from ..schemas.sigex_workflow import (
    ExamInput, PreparationActivation, PreparationInput, RuleInput, SlotInput, WorkflowAction,
)


TRANSITIONS = {
    "conferencia": {"concluir_conferencia": "marcacao", "cancelar": "cancelada"},
    "marcacao": {"contato": "marcacao", "confirmar": "confirmada", "mover_espera": "espera", "cancelar": "cancelada"},
    "espera": {"contato": "espera", "confirmar": "confirmada", "voltar_marcacao": "marcacao", "cancelar": "cancelada"},
    "confirmada": {"registrar_aghu": "agendada", "reagendar": "marcacao", "cancelar": "cancelada"},
    "agendada": {
        "enviar_preparo": "agendada", "reagendar": "marcacao", "cancelar": "cancelada",
        "compareceu": "realizada", "faltou": "ausencia",
    },
}


def action_status(state: str, action: str) -> str:
    """Return the next workflow state or reject an invalid transition."""
    try:
        return TRANSITIONS[state][action]
    except KeyError as exc:
        raise ValueError("A ação não se aplica à situação atual do item.") from exc


def to_utc(value: datetime) -> datetime:
    """Convert incoming offset-aware capacity timestamps to naive UTC."""
    if value.utcoffset() is None:
        raise ValueError("Informe o fuso horário da vaga.")
    return value.astimezone(timezone.utc).replace(tzinfo=None)


@dataclass
class SlotCheck:
    """Availability validation with separate blocking and informational outcomes."""

    blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def add(self, message: str, blocking: bool = True) -> None:
        """Deduplicate identical issues across previously scheduled exams."""
        messages = self.blockers if blocking else self.warnings
        if message not in messages:
            messages.append(message)


def agenda_conflicts(proposed: Slot, scheduled: list[Slot], rules: list[Rule]) -> SlotCheck:
    """Apply exclusive-end overlap and configured symmetric minimum gaps."""
    result = SlotCheck()
    for current in scheduled:
        gap = max(proposed.starts_at - current.ends_at, current.starts_at - proposed.ends_at)
        if gap < timedelta():
            result.add("O paciente já possui um exame que coincide com este horário.")
        pair = sorted((proposed.exam_code, current.exam_code))
        for rule in rules:
            if rule.active and pair == sorted((rule.exam_a, rule.exam_b)):
                if gap < timedelta(minutes=rule.min_gap_minutes):
                    result.add(rule.reason, blocking=rule.mandatory)
    return result


def public_record(record: Any) -> dict[str, Any]:
    """Expose model values with explicit UTC offsets for browser conversions."""
    result = {}
    for column in record.__table__.columns:
        value = getattr(record, column.name)
        result[column.name] = value.replace(tzinfo=timezone.utc).isoformat() if isinstance(value, datetime) else value
    return result


async def need_record(db: AsyncSession, model: type, key: int | str, detail: str) -> Any:
    """Load an operational record or return a safe message for its absence."""
    record = await db.get(model, key)
    if record is None:
        raise HTTPException(404, detail)
    return record


async def list_slots(
    db: AsyncSession, *, exam_code: str | None, date_from: date | None, date_to: date | None,
    available: bool, offset: int, limit: int,
) -> list[dict]:
    """Filter hospital-local calendar ranges and compute effective capacity in SQL."""
    bounds = date_bounds(date_from, date_to)
    occupied = (
        select(func.count(Booking.id))
        .where(Booking.slot_id == Slot.id, Booking.status.in_(BOOKING_OCCUPIES))
        .correlate(Slot)
        .scalar_subquery()
    )
    released = (
        select(func.count(Booking.id))
        .where(Booking.slot_id == Slot.id, Booking.status.in_(("cancelada", "reagendada")))
        .correlate(Slot)
        .scalar_subquery()
    )
    reused = (
        select(func.count(Booking.id))
        .where(Booking.slot_id == Slot.id, Booking.reused.is_(True))
        .correlate(Slot)
        .scalar_subquery()
    )
    query = apply_dates(select(Slot, Exam, occupied, (released > reused).label("released")), Slot.starts_at, bounds)
    query = query.join(Exam)
    if exam_code:
        query = query.where(Slot.exam_code == exam_code)
    now = utc_now()
    if available:
        elapsed_seconds = func.round((func.julianday(Slot.ends_at) - func.julianday(Slot.starts_at)) * 86400, 3)
        query = query.where(
            Slot.blocked.is_(False), Slot.starts_at > now, occupied < Slot.capacity,
            Exam.active.is_(True), elapsed_seconds == Exam.duration_minutes * 60,
        )
    rows = await db.execute(query.order_by(Slot.starts_at, Slot.id).offset(offset).limit(limit))
    results = []
    for slot, exam, count, released_capacity in rows:
        registered_duration = timedelta(minutes=exam.duration_minutes or 0)
        can_book = (
            exam.active and slot.starts_at > now and not slot.blocked
            and slot.ends_at - slot.starts_at == registered_duration
        )
        capacity = max(0, slot.capacity - count) if can_book else 0
        results.append({**public_record(slot), "available": capacity, "reusable": bool(capacity and released_capacity)})
    return results


async def check_slot(db: AsyncSession, item: Item, slot: Slot) -> SlotCheck:
    """Verify local capacity, patient collisions and applicable configured rules."""
    result = SlotCheck()
    if item.status not in ("marcacao", "espera"):
        result.add("O item não está em uma fila apta para marcação.")
    if not item.prontuario:
        result.add("Confira o prontuário para verificar conflitos de agenda.")
    if slot.exam_code != item.exam_code:
        result.add("A vaga pertence a outro exame.")
    if slot.blocked:
        result.add("A vaga está bloqueada.")
    if not slot.resource:
        result.add("O recurso de execução não foi discriminado. Confira o uso simultâneo na agenda oficial.", blocking=False)
    if slot.starts_at <= utc_now():
        result.add("O horário da vaga já passou.")
    exam = await db.get(Exam, slot.exam_code)
    if exam is None or not exam.active or exam.duration_minutes is None:
        result.add("Confira a duração operacional e o cadastro ativo do exame.")
    elif slot.ends_at - slot.starts_at != timedelta(minutes=exam.duration_minutes):
        result.add("A duração da vaga diverge do catálogo atual. Confira a disponibilidade.")
    occupied = await db.scalar(select(func.count(Booking.id)).where(
        Booking.slot_id == slot.id, Booking.status.in_(BOOKING_OCCUPIES),
    ))
    if (occupied or 0) >= slot.capacity:
        result.add("A vaga está sem capacidade disponível.")

    if item.prontuario:
        rules = list(await db.scalars(select(Rule).where(
            Rule.active.is_(True),
            or_(Rule.exam_a == item.exam_code, Rule.exam_b == item.exam_code),
        )))
        gap = timedelta(minutes=max((rule.min_gap_minutes for rule in rules), default=0))
        scheduled = list(await db.scalars(
            select(Slot).join(Booking, Booking.slot_id == Slot.id).join(Item, Booking.item_id == Item.id)
            .where(
                Item.prontuario == item.prontuario,
                Booking.status.in_(BOOKING_OCCUPIES),
                Slot.starts_at < min(slot.ends_at, datetime.max - gap) + gap,
                Slot.ends_at > max(slot.starts_at, datetime.min + gap) - gap,
            )
        ))
        conflicts = agenda_conflicts(slot, scheduled, rules)
        result.blockers.extend(conflicts.blockers)
        result.warnings.extend(conflicts.warnings)
    return result


async def slot_candidates(
    db: AsyncSession, slot: Slot, *, limit: int = 30, prioritize_location: bool = False,
) -> list[dict]:
    """Return eligible waiting items using the configured priority and verified location."""
    if slot.blocked or slot.starts_at <= utc_now():
        return []
    order = [Item.priority_score.desc().nulls_last(), Item.requested_at, Item.id]
    location = Item.priority_result["contributions"]["location"].as_float()
    if prioritize_location:
        order.insert(0, location.desc().nulls_last())
    candidates = await db.stream_scalars(
        select(Item).where(
            Item.status == "espera", Item.exam_code == slot.exam_code, Item.prontuario.is_not(None),
        ).order_by(*order).execution_options(yield_per=50)
    )
    results: list[dict] = []
    try:
        async for item in candidates:
            check = await check_slot(db, item, slot)
            if not check.blockers:
                priority = item.priority_result or {}
                results.append({
                    "id": item.id, "request_code": item.request_code, "patient_name": item.patient_name,
                    "priority_score": item.priority_score, "warnings": check.warnings,
                    "location_contribution": (priority.get("contributions") or {}).get("location"),
                })
            if len(results) >= limit:
                break
    finally:
        await candidates.close()
    return results


def booking_record(booking: Booking, slot: Slot) -> dict:
    """Include the immutable execution interval and location in booking output."""
    location = public_record(slot)
    return {
        **public_record(booking),
        **{key: location[key] for key in ("starts_at", "ends_at", "unit", "resource")},
    }


async def booking_history(db: AsyncSession, item_id: int) -> list[dict]:
    """Provide the full list of historical appointments for an item."""
    await require_item(db, item_id)
    rows = await db.execute(
        select(Booking, Slot).join(Slot).where(Booking.item_id == item_id).order_by(Booking.id.desc())
    )
    return [booking_record(booking, slot) for booking, slot in rows]


async def finalization(db: AsyncSession, item_id: int) -> dict:
    """Retrieve the newest booking and its assigned preparation, without mutations."""
    await require_item(db, item_id)
    row = (await db.execute(
        select(Booking, Slot).join(Slot).where(Booking.item_id == item_id)
        .order_by(Booking.id.desc()).limit(1)
    )).first()
    if row is None:
        raise HTTPException(404, "O item ainda não tem uma confirmação.")
    booking, slot = row
    if booking.prep_sent_version_id is not None:
        preparation = await db.get(Preparation, booking.prep_sent_version_id)
    else:
        item = await require_item(db, item_id)
        preparation = await approved_preparation(db, item.exam_code)
    return {
        "booking": booking_record(booking, slot),
        "preparation": public_record(preparation) if preparation else None,
        "preparation_changed": (
            preparation.id if preparation else None
        ) != booking.preparation_id,
        "preparation_copyable": preparation is not None and preparation.status == "vigente",
    }


async def approved_preparation(db: AsyncSession, exam_code: str) -> Preparation | None:
    """Retrieve the only published and effective version for a catalog exam."""
    return await db.scalar(select(Preparation).where(
        Preparation.exam_code == exam_code, Preparation.status == "vigente",
    ))


async def current_booking(db: AsyncSession, item: Item) -> Booking | None:
    """Read the only active booking, if any."""
    return await db.scalar(
        select(Booking).where(Booking.item_id == item.id, Booking.status.in_(BOOKING_ACTIVE))
    )


async def confirmed_booking(db: AsyncSession, item: Item, slot: Slot, user: dict) -> Booking:
    """Prepare a patient-confirmed booking pinned to the current approved preparation."""
    preparation = await approved_preparation(db, item.exam_code)
    released, reused = (await db.execute(select(
        func.count(Booking.id).filter(Booking.status.in_(("cancelada", "reagendada"))),
        func.count(Booking.id).filter(Booking.reused.is_(True)),
    ).where(Booking.slot_id == slot.id))).one()
    booking = Booking(
        item_id=item.id,
        slot_id=slot.id,
        status="confirmada",
        preparation_id=preparation.id if preparation else None,
        confirmed_by=user["sub"],
        reused=released > reused,
    )
    db.add(booking)
    await db.flush()
    return booking


def action_snapshot(item: Item, booking: Booking | None) -> dict:
    """Summarize workflow state without including patient demographics."""
    result = {
        "status": item.status, "version": item.version, "contact_outcome": item.contact_outcome,
        "slot_id": item.contact_slot_id,
        "priority_version": (item.priority_result or {}).get("version"),
    }
    if booking:
        result |= {
            "booking_id": booking.id, "slot_id": booking.slot_id, "booking_status": booking.status,
            "aghu_registered": bool(booking.aghu_at), "preparation_id": booking.preparation_id,
            "preparation_sent": bool(booking.prep_sent_at),
            "prep_sent_version_id": booking.prep_sent_version_id,
        }
    return result


async def apply_action(
    db: AsyncSession, item_id: int, command: WorkflowAction, user: dict, ip: str | None,
) -> dict:
    """Check the revision and atomically commit each audited operator action."""
    async with write_transaction(db):
        item = await require_item(db, item_id)
        signature = sha256(f"{item_id}:{command.model_dump_json(exclude={'request_key'})}".encode()).hexdigest()
        receipt = None
        if command.request_key:
            receipt = await db.scalar(select(ActionReceipt).where(
                ActionReceipt.actor == user["sub"], ActionReceipt.request_key == command.request_key,
            ))
        if receipt:
            if receipt.signature != signature:
                raise HTTPException(409, "O identificador de repetição pertence a outra operação.")
            return await action_response(db, item, await current_booking(db, item), [])

        if item.version != command.version:
            raise HTTPException(409, "O item foi atualizado. Recarregue os dados antes de continuar.")
        try:
            next_status = action_status(item.status, command.action)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        booking = await current_booking(db, item)
        before = action_snapshot(item, booking)
        check = SlotCheck()
        corrected_fields = []
        if command.action == "confirmar":
            slot = await require_accepted_slot(db, item, command)
            check = await check_slot(db, item, slot)
            if check.blockers:
                await audit(db, user, "BLOQUEIO_VAGA", f"item:{item.id}", before, {
                    "status": item.status, "slot_id": slot.id, "reasons": check.blockers,
                }, ip=ip)
            else:
                booking = await confirmed_booking(db, item, slot, user)
        elif command.action == "contato":
            await register_contact(db, item, command)
        elif command.action == "concluir_conferencia":
            corrected_fields = complete_review(item, command)
        else:
            changed = await change_booking(db, item, booking, command, user)
            if not changed:
                return await action_response(db, item, booking, [])

        if not check.blockers:
            item.status = next_status
            item.version += 1
            if command.action in ("reagendar", "cancelar", "mover_espera", "voltar_marcacao"):
                item.contact_outcome = None
                item.contact_slot_id = None
            after = action_snapshot(item, booking) | {"reason": command.reason, "warnings": check.warnings}
            if corrected_fields:
                after["corrected_fields"] = corrected_fields
            await audit(db, user, command.action, f"item:{item.id}", before, after, ip=ip)
            if command.request_key:
                db.add(ActionReceipt(actor=user["sub"], request_key=command.request_key, signature=signature))
            return await action_response(db, item, booking, check.warnings)
    # Preserve the attempt event even though the requested state change is rejected.
    raise HTTPException(409, " ".join(check.blockers))


async def action_response(db: AsyncSession, item: Item, booking: Booking | None, warnings: list[str]) -> dict:
    """Return an authoritative item revision and, when relevant, its appointment."""
    slot = await db.get(Slot, booking.slot_id) if booking else None
    return {
        "id": item.id, "status": item.status, "version": item.version,
        "contact_outcome": item.contact_outcome, "contact_slot_id": item.contact_slot_id,
        "booking": booking_record(booking, slot) if booking and slot else None, "warnings": warnings,
    }


async def require_accepted_slot(db: AsyncSession, item: Item, command: WorkflowAction) -> Slot:
    """Require an explicit accepted proposal for exactly the selected vacancy."""
    if not command.slot_id or item.contact_outcome != "aceitou" or item.contact_slot_id != command.slot_id:
        raise HTTPException(409, "Registre o aceite do paciente para a data e o horário da vaga selecionada.")
    return await need_record(db, Slot, command.slot_id, "Vaga não encontrada.")


async def register_contact(db: AsyncSession, item: Item, command: WorkflowAction) -> None:
    """Record a contact outcome without blocking or finalizing a slot."""
    if not command.outcome:
        raise HTTPException(400, "Informe o resultado do contato.")
    if command.outcome == "aceitou" and not command.slot_id:
        raise HTTPException(400, "Selecione a vaga aceita pelo paciente.")
    if command.slot_id:
        slot = await need_record(db, Slot, command.slot_id, "Vaga não encontrada.")
        if slot.exam_code != item.exam_code:
            raise HTTPException(409, "A vaga pertence a outro exame.")
    item.contact_outcome = command.outcome
    item.contact_slot_id = command.slot_id


def complete_review(item: Item, command: WorkflowAction) -> list[str]:
    """Apply explicitly verified identity corrections and record only field names in audit."""
    require_reason(command)
    corrected_fields = []
    for name in ("prontuario", "patient_name"):
        value = getattr(command, name)
        if value and value != getattr(item, name):
            setattr(item, name, value)
            corrected_fields.append(name)
    if not item.prontuario or not item.patient_name:
        raise HTTPException(409, "Confira o prontuário e a identificação do paciente.")
    item.issues = []
    return corrected_fields


async def change_booking(
    db: AsyncSession, item: Item, booking: Booking | None, command: WorkflowAction, user: dict,
) -> bool:
    """Handle appointment updates without overwriting their historical occurrences."""
    action = command.action
    if action in ("mover_espera", "voltar_marcacao", "reagendar", "cancelar"):
        require_reason(command)
    if action in ("mover_espera", "voltar_marcacao") or (action == "cancelar" and booking is None):
        return True
    if booking is None:
        raise HTTPException(409, "Nenhum agendamento ativo para registrar esta operação.")

    now = utc_now()
    actor = user["sub"]
    if action == "registrar_aghu":
        if not command.aghu_checked:
            raise HTTPException(400, "Confirme a conferência e a marcação manual no AGHU.")
        booking.status = "agendada"
        booking.aghu_reference = command.aghu_reference
        booking.aghu_at = now
        booking.aghu_by = actor
    elif action == "enviar_preparo":
        if booking.prep_sent_at:
            return False
        preparation = await approved_preparation(db, item.exam_code)
        if preparation is None:
            raise HTTPException(409, "Não há preparo oficial vigente para este exame.")
        if preparation.id != command.preparation_id:
            raise HTTPException(409, "Atualize a tela e confira a versão vigente do preparo antes de registrar o envio.")
        booking.prep_sent_version_id = preparation.id
        booking.prep_sent_at = now
        booking.prep_sent_by = actor
    else:
        if action in ("cancelar", "reagendar") and item.status == "agendada" and not command.aghu_checked:
            raise HTTPException(400, "Confirme a atualização manual no AGHU antes de liberar a vaga local.")
        if action in ("compareceu", "faltou"):
            slot = await db.get(Slot, booking.slot_id)
            if not slot or slot.ends_at > now:
                raise HTTPException(409, "Registre o comparecimento após o horário do exame.")
        booking.status = {
            "cancelar": "cancelada", "reagendar": "reagendada",
            "compareceu": "realizada", "faltou": "ausencia",
        }[action]
        booking.closed_at = now
        booking.closed_by = actor
    return True


async def save_exam(db: AsyncSession, data: ExamInput, user: dict, ip: str | None) -> dict:
    """Upsert sourced operational catalog values with an audit trail."""
    async with write_transaction(db):
        exam = await db.get(Exam, data.code)
        before = public_record(exam) if exam else None
        changes = data.model_dump()
        if exam:
            for key, value in changes.items():
                setattr(exam, key, value)
            exam.updated_at = utc_now()
            exam.updated_by = user["sub"]
        else:
            exam = Exam(**changes, updated_by=user["sub"])
            db.add(exam)
        await db.flush()
        after = public_record(exam)
        await audit(db, user, "SALVAR_EXAME", f"exam:{data.code}", before, after, ip=ip, category="CONFIGURACAO")
        return after


def location_key(value: str | None) -> str:
    """Compare resource names independent of casing and repeated spaces."""
    return " ".join(value.casefold().split()) if value else ""


async def create_slot(db: AsyncSession, data: SlotInput, user: dict, ip: str | None) -> dict:
    """Register local availability and prevent resource periods from being double-counted."""
    starts_at = to_utc(data.starts_at)
    ends_at = to_utc(data.ends_at)
    if starts_at <= utc_now() or starts_at >= ends_at:
        raise HTTPException(400, "Informe uma vaga futura com horário final após o inicial.")
    async with write_transaction(db):
        exam = await need_record(db, Exam, data.exam_code, "Cadastre o exame antes de disponibilizar vagas.")
        if not exam.active or exam.duration_minutes is None:
            raise HTTPException(409, "Cadastre a duração operacional de um exame ativo.")
        if ends_at - starts_at != timedelta(minutes=exam.duration_minutes):
            raise HTTPException(400, "O período da vaga deve corresponder à duração cadastrada do exame.")
        overlapping = await db.scalars(select(Slot).where(
            Slot.starts_at < ends_at, Slot.ends_at > starts_at, Slot.blocked.is_(False),
        ))
        slot = Slot(**data.model_dump(exclude={"starts_at", "ends_at"}),
                    starts_at=starts_at, ends_at=ends_at, updated_by=user["sub"])
        if any(overlapping_resource(slot, existing) for existing in overlapping):
            raise HTTPException(409, "Há uma vaga que já representa capacidade deste recurso no período.")
        db.add(slot)
        await db.flush()
        after = public_record(slot) | {"available": slot.capacity}
        await audit(db, user, "DISPONIBILIZAR_VAGA", f"slot:{slot.id}", after=after, ip=ip, category="CONFIGURACAO")
        return after


def overlapping_resource(proposed: Slot, existing: Slot) -> bool:
    """Treat an unspecified same-exam resource as overlapping known local capacity."""
    if location_key(proposed.unit) != location_key(existing.unit):
        return False
    if proposed.resource and existing.resource:
        return location_key(proposed.resource) == location_key(existing.resource)
    return proposed.exam_code == existing.exam_code


async def toggle_slot(db: AsyncSession, slot_id: int, blocked: bool, reason: str, user: dict, ip: str | None) -> dict:
    """Block unused capacity or reopen it if the resource is still free."""
    async with write_transaction(db):
        slot = await need_record(db, Slot, slot_id, "Vaga não encontrada.")
        occupied = await db.scalar(select(func.count(Booking.id)).where(
            Booking.slot_id == slot.id, Booking.status.in_(BOOKING_OCCUPIES),
        ))
        before = public_record(slot)
        if blocked != slot.blocked:
            if blocked and occupied:
                raise HTTPException(409, "A vaga possui exames confirmados ou registrados.")
            if slot.starts_at <= utc_now():
                raise HTTPException(409, "Somente vagas futuras permitem alterações.")
            if not blocked:
                overlapping = await db.scalars(select(Slot).where(
                    Slot.id != slot.id, Slot.blocked.is_(False),
                    Slot.starts_at < slot.ends_at, Slot.ends_at > slot.starts_at,
                ))
                if any(overlapping_resource(slot, existing) for existing in overlapping):
                    raise HTTPException(409, "O recurso agora possui outra vaga no mesmo período.")
            slot.blocked = blocked
            slot.updated_by = user["sub"]
            slot.updated_at = utc_now()
            await audit(db, user, "BLOQUEAR_VAGA" if blocked else "REABRIR_VAGA", f"slot:{slot.id}", before,
                        public_record(slot) | {"reason": reason}, ip=ip, category="CONFIGURACAO")
        return public_record(slot) | {"available": 0 if slot.blocked else slot.capacity - (occupied or 0)}


async def create_preparation(
    db: AsyncSession, data: PreparationInput, user: dict, ip: str | None,
) -> dict:
    """Create a draft or explicitly validated version for an existing exam."""
    async with write_transaction(db):
        await need_record(db, Exam, data.exam_code, "Cadastre o exame antes de cadastrar o preparo.")
        last_version = await db.scalar(
            select(func.max(Preparation.version)).where(Preparation.exam_code == data.exam_code)
        )
        preparation = Preparation(
            **data.model_dump(exclude={"validation_reference"}), version=(last_version or 0) + 1,
            status="rascunho", created_by=user["sub"],
        )
        db.add(preparation)
        await db.flush()
        await audit(db, user, "CADASTRAR_PREPARO", f"preparation:{preparation.id}",
                    after=preparation_state(preparation), ip=ip, category="CONFIGURACAO")
        if data.validation_reference:
            await publish_preparation(db, preparation, data.validation_reference, user, ip)
        return public_record(preparation)


def preparation_state(preparation: Preparation) -> dict:
    """Audit publication metadata without embedding the approved instruction content."""
    return {
        "exam_code": preparation.exam_code, "version": preparation.version, "status": preparation.status,
        "source": preparation.source, "validation_reference": preparation.validation_reference,
    }


async def publish_preparation(
    db: AsyncSession, preparation: Preparation, validation_reference: str, user: dict, ip: str | None,
) -> None:
    """Retire the former publication and record the authoritative draft validation."""
    former = await db.scalar(select(Preparation).where(
        Preparation.exam_code == preparation.exam_code, Preparation.status == "vigente",
    ))
    if former:
        if former.version > preparation.version:
            raise HTTPException(409, "Já existe uma versão vigente mais recente. Crie outro rascunho.")
        await archive_preparation(db, former, user, ip)
        await db.flush()
    before = preparation_state(preparation)
    preparation.status = "vigente"
    preparation.validation_reference = validation_reference
    preparation.validated_at = utc_now()
    preparation.validated_by = user["sub"]
    await audit(db, user, "PUBLICAR_PREPARO", f"preparation:{preparation.id}", before,
                preparation_state(preparation), ip=ip, category="CONFIGURACAO")


async def archive_preparation(db: AsyncSession, preparation: Preparation, user: dict, ip: str | None) -> None:
    """Archive a draft or former publication without altering its instruction text."""
    before = preparation_state(preparation)
    preparation.status = "arquivada"
    await audit(db, user, "ARQUIVAR_PREPARO", f"preparation:{preparation.id}", before,
                preparation_state(preparation), ip=ip, category="CONFIGURACAO")


async def update_preparation(
    db: AsyncSession, preparation_id: int, data: PreparationActivation, user: dict, ip: str | None,
) -> dict:
    """Publish a validated draft or archive a version."""
    async with write_transaction(db):
        preparation = await need_record(db, Preparation, preparation_id, "Preparo não encontrado.")
        if data.active and preparation.status != "vigente":
            if preparation.status != "rascunho":
                raise HTTPException(409, "Crie um novo rascunho para revisar uma versão arquivada.")
            if not data.validation_reference:
                raise HTTPException(400, "Informe a referência da validação institucional do preparo.")
            await publish_preparation(db, preparation, data.validation_reference, user, ip)
        elif not data.active and preparation.status != "arquivada":
            await archive_preparation(db, preparation, user, ip)
        return public_record(preparation)


async def create_rule(db: AsyncSession, data: RuleInput, user: dict, ip: str | None) -> dict:
    """Store a symmetric, sourced restriction; text is supplied by the coordinator."""
    async with write_transaction(db):
        for code in {data.exam_a, data.exam_b}:
            await need_record(db, Exam, code, "Cadastre os exames antes de criar a regra.")
        exam_a, exam_b = sorted((data.exam_a, data.exam_b))
        existing = await db.scalar(select(Rule.id).where(
            Rule.exam_a == exam_a, Rule.exam_b == exam_b, Rule.active.is_(True),
            Rule.min_gap_minutes == data.min_gap_minutes, Rule.mandatory.is_(data.mandatory),
        ).limit(1))
        if existing is not None:
            raise HTTPException(409, "Já existe regra ativa equivalente para esses exames.")
        rule = Rule(
            **data.model_dump(exclude={"exam_a", "exam_b"}), exam_a=exam_a, exam_b=exam_b,
            created_by=user["sub"],
        )
        db.add(rule)
        await db.flush()
        after = public_record(rule)
        await audit(db, user, "CADASTRAR_REGRA", f"rule:{rule.id}", after=after, ip=ip, category="CONFIGURACAO")
        return after


async def toggle_rule(db: AsyncSession, rule_id: int, active: bool, user: dict, ip: str | None) -> dict:
    """Enable or disable a restriction without erasing its history."""
    async with write_transaction(db):
        rule = await need_record(db, Rule, rule_id, "Regra não encontrada.")
        if rule.active != active:
            before = public_record(rule)
            rule.active = active
            await audit(db, user, "ALTERAR_REGRA", f"rule:{rule.id}", before,
                        public_record(rule), ip=ip, category="CONFIGURACAO")
        return public_record(rule)


def require_reason(command: WorkflowAction) -> None:
    """Require an operator justification for consequential transitions."""
    if not command.reason:
        raise HTTPException(400, "Informe o motivo da operação.")
