"""Synthetic checks for workflows and scheduling constraints."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from src.controllers.sigex_workflow import (
    action_status,
    agenda_conflicts,
    SlotCheck,
    to_utc,
)
from src.models.sigex_workflow import Rule, Slot


START = datetime(2030, 3, 2, 12)


def slot(exam, start=START, end=START + timedelta(minutes=30)):
    """Create a synthetic slot at a known time."""
    return Slot(
        exam_code=exam, starts_at=start, ends_at=end, blocked=False, capacity=1,
        unit="Unidade sintética", source="Teste", resource="Sala de teste",
    )


def test_utc_requires_offset_and_performs_conversion():
    """Operational slot time accepts only timezone-aware input."""
    assert to_utc(datetime(2030, 3, 2, 9, tzinfo=timezone(timedelta(hours=-3)))) == START
    with pytest.raises(ValueError):
        to_utc(START)


def test_state_changes_require_distinct_manual_events():
    """Acceptance, official registration and delivery are separate actions."""
    assert action_status("marcacao", "contato") == "marcacao"
    assert action_status("marcacao", "confirmar") == "confirmada"
    assert action_status("confirmada", "registrar_aghu") == "agendada"
    assert action_status("agendada", "enviar_preparo") == "agendada"
    assert action_status("agendada", "faltou") == "ausencia"
    assert action_status("agendada", "reagendar") == "marcacao"
    assert action_status("marcacao", "mover_espera") == "espera"
    assert action_status("espera", "voltar_marcacao") == "marcacao"
    for state, action in [("marcacao", "registrar_aghu"), ("confirmada", "enviar_preparo"), ("cancelada", "compareceu")]:
        with pytest.raises(ValueError):
            action_status(state, action)


def test_time_overlap_uses_exclusive_end():
    """Touching intervals are valid unless a configured rule requires a gap."""
    proposed = slot("A")
    overlapping = slot("B", START + timedelta(minutes=5), START + timedelta(minutes=35))
    touching = slot("B", START + timedelta(minutes=30), START + timedelta(minutes=60))
    assert agenda_conflicts(proposed, [overlapping], []).blockers
    assert agenda_conflicts(proposed, [touching], []) == SlotCheck()


def test_configured_rules_are_symmetric_and_distinguish_warnings():
    """Both ordering directions respect the same approved rule."""
    proposed = slot("A")
    touching = slot("B", START + timedelta(minutes=30), START + timedelta(minutes=60))
    rule = Rule(
        exam_a="B", exam_b="A", min_gap_minutes=20,
        reason="Separação sintética", source="Teste", mandatory=False, active=True,
    )
    notice = agenda_conflicts(proposed, [touching], [rule])
    assert notice.warnings == ["Separação sintética"]
    assert not notice.blockers
    rule.mandatory = True
    assert agenda_conflicts(touching, [proposed], [rule]).blockers == notice.warnings
    rule.active = False
    assert agenda_conflicts(proposed, [touching], [rule]) == SlotCheck()


@pytest.fixture
def synthetic_catalog():
    """Use identifiers and texts unrelated to hospital records."""
    from src.schemas.sigex_workflow import ExamInput, PreparationInput, SlotInput

    return (
        ExamInput(code="SINT-A", name="Exame sintético", unit="Unidade fictícia", duration_minutes=30, source="Teste"),
        PreparationInput(
            exam_code="SINT-A", instructions="Texto sintético sem instruções médicas.",
            source="Roteiro de teste", validation_reference="Referência fictícia",
        ),
        SlotInput(
            exam_code="SINT-A", unit="Unidade fictícia", resource="Sala fictícia",
            starts_at=datetime(2030, 3, 2, 12, tzinfo=timezone.utc),
            ends_at=datetime(2030, 3, 2, 12, 30, tzinfo=timezone.utc), capacity=1,
            source="Roteiro de teste",
        ),
    )


@pytest.mark.asyncio
async def test_transactional_journey_and_copy_reads(tmp_path, synthetic_catalog, monkeypatch):
    """Operator actions are versioned, copy reads inert, and rebooking keeps history."""
    from sqlalchemy import func, select

    from src.controllers import sigex_workflow as workflow
    from src.models.audit_log import AuditLog
    from src.models.sigex import Item
    from src.models.sigex_workflow import Booking
    from src.resources.database import Base, DatabaseManager
    from src.schemas.sigex_workflow import WorkflowAction

    manager = DatabaseManager(f"sqlite+aiosqlite:///{tmp_path / 'workflow.db'}")
    now = START - timedelta(hours=2)
    monkeypatch.setattr(workflow, "utc_now", lambda: now)
    operator = {"sub": "marcadora.sintetica"}
    manager_user = {"sub": "coordenadora.sintetica"}
    exam_input, prep_input, slot_input = synthetic_catalog
    try:
        async with manager.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with manager.async_session_maker() as db:
            await workflow.save_exam(db, exam_input, manager_user, None)
            first_preparation = await workflow.create_preparation(db, prep_input, manager_user, None)
            vacancy = await workflow.create_slot(db, slot_input, manager_user, None)
            item = Item(
                request_code="S-001", patient_name="Paciente sintético", prontuario="001",
                exam_code="SINT-A", exam_name="Exame sintético", requested_at=now, source="sintetico",
                status="marcacao",
            )
            db.add(item)
            await db.commit()
            before_version = item.version
            item_id = item.id
            slot_id = vacancy["id"]

            async def operate(action, version, **kwargs):
                return await workflow.apply_action(
                    db, item_id, WorkflowAction(action=action, version=version, **kwargs), operator, None,
                )

            with pytest.raises(HTTPException, match="Registre o aceite"):
                await operate("confirmar", item.version, slot_id=slot_id)
            contact = await operate("contato", before_version, outcome="aceitou", slot_id=slot_id)
            with pytest.raises(HTTPException, match="Recarregue"):
                await operate("confirmar", before_version, slot_id=slot_id)
            confirmed = await operate("confirmar", contact["version"], slot_id=slot_id, request_key="operation-1")
            replayed = await operate("confirmar", contact["version"], slot_id=slot_id, request_key="operation-1")
            assert confirmed["booking"]["id"] == replayed["booking"]["id"]
            assert confirmed["status"] == "confirmada"
            assert confirmed["booking"]["aghu_at"] is None
            assert confirmed["booking"]["prep_sent_at"] is None

            updated_preparation = await workflow.create_preparation(db, prep_input.model_copy(update={
                "instructions": "Uma nova versão sintética e distinta.",
            }), manager_user, None)
            final = await workflow.finalization(db, item_id)
            assert final["preparation"]["id"] == updated_preparation["id"]
            assert final["booking"]["preparation_id"] == first_preparation["id"]
            assert final["preparation_changed"]
            assert final["booking"]["aghu_at"] is None
            assert final["booking"]["prep_sent_at"] is None
            audit_count = await db.scalar(select(func.count(AuditLog.id)))
            assert await workflow.finalization(db, item_id) == final
            assert await db.scalar(select(func.count(AuditLog.id))) == audit_count

            with pytest.raises(HTTPException, match="conferência e a marcação"):
                await operate("registrar_aghu", confirmed["version"])
            booked = await operate("registrar_aghu", confirmed["version"], aghu_checked=True, aghu_reference="REF-SINT")
            with pytest.raises(HTTPException, match="versão vigente"):
                await operate("enviar_preparo", booked["version"], preparation_id=first_preparation["id"])
            delivered = await operate("enviar_preparo", booked["version"], preparation_id=updated_preparation["id"])
            assert booked["booking"]["prep_sent_at"] is None
            assert delivered["booking"]["prep_sent_at"] is not None
            with pytest.raises(HTTPException, match="após o horário"):
                await operate("faltou", delivered["version"])

            rescheduled = await operate("reagendar", delivered["version"], aghu_checked=True, reason="Teste")
            assert rescheduled["status"] == "marcacao"
            assert rescheduled["booking"]["status"] == "reagendada"
            contact = await operate("contato", rescheduled["version"], outcome="aceitou", slot_id=slot_id)
            second = await operate("confirmar", contact["version"], slot_id=slot_id)
            assert second["booking"]["reused"]
            booked = await operate("registrar_aghu", second["version"], aghu_checked=True)
            now = START + timedelta(hours=1)
            completed = await operate("compareceu", booked["version"])
            assert completed["status"] == "realizada"
            assert await db.scalar(select(func.count(Booking.id))) == 2
            assert [row["status"] for row in await workflow.booking_history(db, item_id)] == ["realizada", "reagendada"]
    finally:
        await manager.close_connection()


@pytest.mark.asyncio
async def test_only_one_operator_claims_the_last_seat(tmp_path, synthetic_catalog, monkeypatch):
    """Concurrent transactions share one local capacity and rejected attempts are audited."""
    import asyncio

    from sqlalchemy import func, select

    from src.controllers import sigex_workflow as workflow
    from src.models.audit_log import AuditLog
    from src.models.sigex import Item
    from src.models.sigex_workflow import Booking
    from src.resources.database import Base, DatabaseManager
    from src.schemas.sigex_workflow import WorkflowAction

    manager = DatabaseManager(f"sqlite+aiosqlite:///{tmp_path / 'concurrency.db'}")
    operator = {"sub": "marcadora.sintetica"}
    manager_user = {"sub": "coordenadora.sintetica"}
    exam_input, _, slot_input = synthetic_catalog
    monkeypatch.setattr(workflow, "utc_now", lambda: START - timedelta(hours=1))
    try:
        async with manager.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with manager.async_session_maker() as db:
            await workflow.save_exam(db, exam_input, manager_user, None)
            vacancy = await workflow.create_slot(db, slot_input, manager_user, None)
            with pytest.raises(HTTPException, match="já representa capacidade"):
                await workflow.create_slot(db, slot_input, manager_user, None)
            slot_id = vacancy["id"]
            items = [
                Item(
                    request_code=f"TESTE-{index}", patient_name=f"Pessoa sintética {index}",
                    prontuario=f"00{index}", exam_code="SINT-A", exam_name="Exame sintético",
                    requested_at=START - timedelta(days=1), source="sintetico",
                    status="marcacao", contact_outcome="aceitou", contact_slot_id=slot_id,
                )
                for index in (1, 2)
            ]
            db.add_all(items)
            await db.commit()
            identities = [(item.id, item.version) for item in items]

        async def reserve(item_id, version, username):
            async with manager.async_session_maker() as db:
                return await workflow.apply_action(
                    db, item_id, WorkflowAction(action="confirmar", version=version, slot_id=slot_id),
                    {"sub": username}, None,
                )

        claims = await asyncio.gather(
            *(reserve(item_id, version, f"{operator['sub']}{item_id}") for item_id, version in identities),
            return_exceptions=True,
        )
        assert sum(isinstance(result, dict) for result in claims) == 1
        denied = next(result for result in claims if isinstance(result, Exception))
        assert isinstance(denied, HTTPException) and denied.status_code == 409
        assert "sem capacidade" in denied.detail
        async with manager.async_session_maker() as db:
            assert await db.scalar(select(func.count(Booking.id))) == 1
            assert await db.scalar(select(func.count(AuditLog.id)).where(AuditLog.acao == "BLOQUEIO_VAGA")) == 1
    finally:
        await manager.close_connection()


@pytest.mark.asyncio
async def test_slot_endpoints_roles_reuse_and_hospital_dates(tmp_path, synthetic_catalog, monkeypatch):
    """HTTP policy separates coordinator mutations and operator agenda read access."""
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient

    from src.auth.auth import auth_handler
    from src.controllers import sigex_workflow as workflow
    from src.models.sigex import Item, Membership
    from src.resources.database import Base, DatabaseManager
    from src.routers.sigex_workflow import router

    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("SIGEX_DEMO", "1")
    monkeypatch.setattr(workflow, "utc_now", lambda: START - timedelta(days=1))
    exam, _, local_slot = synthetic_catalog
    manager = DatabaseManager(f"sqlite+aiosqlite:///{tmp_path / 'http.db'}")
    app = FastAPI()
    app.include_router(router)
    app.state.app_db = manager

    def token(role):
        """Mint a demo session through the existing token implementation."""
        value = auth_handler.create_access_token({"sub": role, "sigex_provider": "demo"})
        return {"Authorization": f"Bearer {value}"}

    coordinator = token("coordenadora")
    operator = token("marcadora")
    admin = token("administrador")
    try:
        async with manager.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with manager.async_session_maker() as db:
            db.add_all([
                Membership(username="coordenadora", role="coordenadora", active=True),
                Membership(username="marcadora", role="marcadora", active=True),
                Membership(username="administrador", role="administrador", active=True),
            ])
            await db.commit()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/api/sigex/slots")).status_code == 401
            assert (await client.get("/api/sigex/slots", headers=admin)).status_code == 403
            assert (await client.post("/api/sigex/exams", headers=operator, json=exam.model_dump())).status_code == 403
            assert (await client.post("/api/sigex/exams", headers=coordinator, json=exam.model_dump())).status_code == 200

            local_previous_day_slot = local_slot.model_copy(update={
                "starts_at": datetime(2030, 3, 2, 2, 30, tzinfo=timezone.utc),
                "ends_at": datetime(2030, 3, 2, 3, tzinfo=timezone.utc),
            })
            previous = await client.post("/api/sigex/slots", headers=coordinator,
                                         json=local_previous_day_slot.model_dump(mode="json"))
            assert previous.status_code == 201
            current = await client.post("/api/sigex/slots", headers=coordinator, json=local_slot.model_dump(mode="json"))
            assert current.status_code == 201
            slot_id = current.json()["id"]
            march_1 = await client.get("/api/sigex/slots?date_to=2030-03-01", headers=operator)
            assert [record["id"] for record in march_1.json()] == [previous.json()["id"]]
            march_2 = await client.get("/api/sigex/slots?date_from=2030-03-02&available=true", headers=operator)
            assert [record["id"] for record in march_2.json()] == [slot_id]

            async with manager.async_session_maker() as db:
                waitlist = [
                    Item(
                        request_code=f"TESTE-{rank}", patient_name="Pessoa sintética",
                        prontuario=f"000{rank}", exam_code=exam.code, exam_name=exam.name,
                        requested_at=START, source="sintetico", status="espera",
                        priority_score=score, priority_result={"contributions": {"location": proximity}},
                    )
                    for rank, score, proximity in [(1, 95, 20), (2, 85, 60)]
                ]
                db.add_all(waitlist)
                await db.commit()
                first, second = [item.id for item in waitlist]
                first_version = waitlist[0].version
            url = f"/api/sigex/slots/{slot_id}/candidates?limit=1"
            ordinary = await client.get(url, headers=operator)
            short_notice = await client.get(url + "&prioritize_location=true", headers=operator)
            assert ordinary.json()[0]["id"] == first
            assert short_notice.json()[0]["id"] == second

            path = f"/api/sigex/items/{first}/actions"
            response = await client.post(path, headers=operator, json={
                "action": "contato", "version": first_version, "outcome": "aceitou", "slot_id": slot_id,
            })
            assert response.status_code == 200
            confirmed = await client.post(path, headers=operator, json={
                "action": "confirmar", "version": response.json()["version"], "slot_id": slot_id,
            })
            assert confirmed.status_code == 200
            canceled = await client.post(path, headers=operator, json={
                "action": "cancelar", "version": confirmed.json()["version"], "reason": "Motivo sintético",
            })
            assert canceled.status_code == 200
            released = (await client.get("/api/sigex/slots?date_from=2030-03-02&available=true",
                                         headers=operator)).json()
            assert released[0]["id"] == slot_id
            assert released[0]["reusable"] and released[0]["available"] == 1
            assert (await client.get(url, headers=operator)).json()[0]["id"] == second
    finally:
        await manager.close_connection()


@pytest.mark.asyncio
async def test_write_rechecks_demo_membership_after_authorization(tmp_path, monkeypatch):
    """A profile revoked after request authorization cannot mutate the agenda."""
    from fastapi import HTTPException
    from sqlalchemy import update
    from src.models.sigex import Membership
    from src.providers.implementations.sigex_local import current_role, write_transaction
    from src.resources.database import Base, DatabaseManager

    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("SIGEX_DEMO", "1")
    manager = DatabaseManager(f"sqlite+aiosqlite:///{tmp_path / 'revoked-demo-role.db'}")
    try:
        async with manager.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with manager.async_session_maker() as db:
            db.add(Membership(username="marcadora", role="marcadora", active=True))
            await db.commit()
        async with manager.async_session_maker() as request_db:
            identity = await current_role(
                user={"sub": "marcadora", "sigex_provider": "demo"}, db=request_db,
            )
            assert identity["role"] == "marcadora"
            await request_db.rollback()
            async with manager.async_session_maker() as revocation_db:
                await revocation_db.execute(update(Membership).where(
                    Membership.username == "marcadora",
                ).values(active=False))
                await revocation_db.commit()
            with pytest.raises(HTTPException, match="Seu perfil mudou"):
                async with write_transaction(request_db):
                    pytest.fail("A escrita deve parar após revogação concorrente do perfil.")
    finally:
        await manager.close_connection()
