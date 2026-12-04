"""API autenticada para filas, prioridades, histórico e gestão de acesso."""

import json
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from ..auth.auth import auth_handler
from ..controllers.sigex_management import (
    PENDING, PriorityInput, PrioritySimulation, active_priority, apply_dates,
    calculate_priority, count_rows, date_bounds, filtered_items, item_data, utc_iso,
)
from ..controllers.sigex_reports import csv_report, pdf_report, report
from ..models.audit_log import AuditLog
from ..models.sigex import Item, Membership, PriorityVersion, utc_now
from ..models.sigex_workflow import Booking, Slot
from ..providers.implementations.sigex_local import (
    audit, current_role, demo_enabled, require_item, require_role, write_transaction,
)
from ..resources.database import get_app_db_session

router = APIRouter(
    prefix="/api/sigex", tags=["SIGEx"], dependencies=[Depends(auth_handler.decode_token)]
)
Db = Annotated[AsyncSession, Depends(get_app_db_session)]
Operator = Annotated[dict, Depends(require_role("marcadora", "coordenadora"))]
Coordinator = Annotated[dict, Depends(require_role("coordenadora"))]
Admin = Annotated[dict, Depends(require_role("administrador"))]


def ip(request: Request) -> str | None:
    """Retorna o endereço observado pelo servidor."""
    return request.client.host if request.client else None


@router.get("/session")
async def session(user: Annotated[dict, Depends(current_role)]) -> dict:
    """Retorna somente os atributos necessários à navegação."""
    return {"username": user["sub"], "role": user["role"], "demo": user.get("sigex_provider") == "demo"}


class ItemFilters(BaseModel):
    """Filtros de busca de itens."""
    query: str | None = Field(None, max_length=150)
    unit: str | None = Field(None, max_length=250)
    exam: str | None = Field(None, max_length=100)
    sid: str | None = Field(None, max_length=80)
    source: str | None = Field(None, max_length=30)
    professional: str | None = Field(None, max_length=250)
    status: str | None = Field(None, max_length=30)
    min_age: int | None = Field(None, ge=0, le=130)
    max_age: int | None = Field(None, ge=0, le=130)
    min_priority: float | None = Field(None, ge=0, le=100)
    max_priority: float | None = Field(None, ge=0, le=100)
    start: date | None = None
    end: date | None = None
    sort: Literal["priority", "oldest", "newest"] = "priority"


@router.post("/items/search")
async def search_items(
    user: Operator, db: Db,
    filters: ItemFilters,
    page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
):
    """Busca dados operacionais com paginação sem registrar nomes na URL."""
    stmt = filtered_items(filters.query, filters.unit, filters.exam, filters.sid)
    for column, condition in ((Item.status, filters.status), (Item.source, filters.source)):
        if condition:
            stmt = stmt.where(column == condition)
    if filters.professional:
        stmt = stmt.where(Item.professional_name.icontains(filters.professional, autoescape=True))
    for predicate in (
        Item.age_years >= filters.min_age if filters.min_age is not None else None,
        Item.age_years <= filters.max_age if filters.max_age is not None else None,
        Item.priority_score >= filters.min_priority if filters.min_priority is not None else None,
        Item.priority_score <= filters.max_priority if filters.max_priority is not None else None,
    ):
        if predicate is not None:
            stmt = stmt.where(predicate)
    stmt = apply_dates(stmt, Item.requested_at, date_bounds(filters.start, filters.end))
    total = await count_rows(db, stmt)
    orders = {
        "priority": (Item.priority_score.desc().nulls_last(), Item.requested_at, Item.id),
        "oldest": (Item.requested_at, Item.id),
        "newest": (Item.requested_at.desc(), Item.id.desc()),
    }
    rows = await db.scalars(stmt.order_by(*orders[filters.sort]).offset((page - 1) * page_size).limit(page_size))
    return {"items": [item_data(row) for row in rows], "total": total, "page": page, "page_size": page_size}


def event_data(row: AuditLog) -> dict:
    """Expõe os metadados operacionais do evento."""
    return {
        "id": row.id, "action": row.acao, "actor": row.usuario,
        "created_at": utc_iso(row.created_at), "resource": row.recurso,
        "category": row.categoria,
        "before": json.loads(row.dados_anteriores) if row.dados_anteriores else None,
        "after": json.loads(row.dados_novos) if row.dados_novos else None,
    }


@router.get("/items/{item_id}")
async def item_detail(item_id: int, user: Operator, db: Db):
    """Consulta um item e os demais exames da mesma solicitação conferida."""
    item = await require_item(db, item_id)
    siblings = []
    if item.prontuario:
        siblings = await db.scalars(select(Item).where(
            Item.request_code == item.request_code, Item.prontuario == item.prontuario,
        ).order_by(Item.id))
    events = await db.scalars(select(AuditLog).where(AuditLog.recurso == f"item:{item_id}")
                             .order_by(AuditLog.id.desc()).limit(100))
    return {
        **item_data(item),
        "siblings": [
            {"id": row.id, "exam_code": row.exam_code, "exam_name": row.exam_name, "status": row.status}
            for row in siblings
        ],
        "events": [event_data(row) for row in events],
    }


@router.get("/events")
async def events(
    user: Annotated[dict, Depends(require_role("marcadora", "coordenadora", "administrador"))], db: Db,
    start: date | None = None, end: date | None = None,
    action: str | None = Query(None, max_length=80),
    page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
):
    """Lista eventos autorizados por categoria e período da operação."""
    stmt = select(AuditLog)
    if user["role"] == "marcadora":
        stmt = stmt.where(AuditLog.categoria == "NEGOCIO_CLINICO")
    if user["role"] == "administrador":
        stmt = stmt.where(AuditLog.categoria == "SEGURANCA")
    if user["role"] == "coordenadora":
        stmt = stmt.where(AuditLog.categoria.in_(("NEGOCIO_CLINICO", "CONFIGURACAO")))
    if action:
        stmt = stmt.where(AuditLog.acao.icontains(action, autoescape=True))
    stmt = apply_dates(stmt, AuditLog.created_at, date_bounds(start, end))
    total = await count_rows(db, stmt)
    rows = await db.scalars(stmt.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size))
    return {"items": [event_data(row) for row in rows], "total": total, "page": page, "page_size": page_size}


def priority_data(row: PriorityVersion) -> dict:
    """Representa uma versão e sua autoria."""
    return {
        "id": row.id, "settings": row.settings, "created_at": utc_iso(row.created_at),
        "created_by": row.created_by, "published_at": utc_iso(row.published_at),
        "published_by": row.published_by,
    }


@router.get("/priority")
async def priority_versions(user: Coordinator, db: Db):
    """Lista versões de configuração da prioridade."""
    rows = await db.scalars(select(PriorityVersion).order_by(PriorityVersion.id.desc()))
    current = await active_priority(db)
    return {"active": current.id if current else None, "versions": [priority_data(row) for row in rows]}


@router.post("/priority/simulate")
async def simulate(payload: PrioritySimulation, user: Coordinator, db: Db):
    """Compara a pontuação sintética e o impacto agregado na fila rolante."""
    active = await active_priority(db)
    current = PriorityInput.model_validate(active.settings) if active else None
    criteria = select(Item.sid, Item.location_category, Item.specialty_category, func.count()).where(
        Item.status.in_(PENDING)
    ).group_by(Item.sid, Item.location_category, Item.specialty_category)
    counts = {"higher": 0, "lower": 0, "same": 0, "unknown": 0, "newly_scored": 0}
    for sid, location, specialty, amount in await db.execute(criteria):
        values = {"sid": sid, "location": location, "specialty": specialty}
        before = calculate_priority(current, values)["score"] if current else None
        after = calculate_priority(payload.settings, values)["score"]
        if after is None:
            counts["unknown"] += amount
        elif before is None:
            counts["newly_scored"] += amount
        else:
            counts["higher" if after > before else "lower" if after < before else "same"] += amount
    return {
        "proposed": calculate_priority(payload.settings, payload.values),
        "current": calculate_priority(current, payload.values) if current else None,
        "impact": counts,
    }


@router.post("/priority", status_code=201)
async def save_priority(payload: PriorityInput, user: Coordinator, db: Db, request: Request):
    """Salva uma configuração de prioridade como rascunho imutável."""
    async with write_transaction(db):
        row = PriorityVersion(settings=payload.model_dump(), created_by=user["sub"])
        db.add(row)
        await db.flush()
        await audit(db, user, "PRIORIDADE_RASCUNHO", f"prioridade:{row.id}",
                    after={"version": row.id, "settings": row.settings}, ip=ip(request), category="CONFIGURACAO")
    return priority_data(row)


@router.post("/priority/{version_id}/publish")
async def publish_priority(version_id: int, user: Coordinator, db: Db, request: Request):
    """Publica um rascunho sem modificar os resultados históricos."""
    async with write_transaction(db):
        row = await db.get(PriorityVersion, version_id)
        if not row:
            raise HTTPException(404, "Configuração não encontrada.")
        if not row.published_at:
            current = await active_priority(db)
            row.published_at = utc_now()
            row.published_by = user["sub"]
            await audit(db, user, "PRIORIDADE_PUBLICADA", f"prioridade:{row.id}",
                        before={"version": current.id if current else None},
                        after={"version": row.id}, ip=ip(request), category="CONFIGURACAO")
    return priority_data(row)


def assign_priority(item: Item, row: PriorityVersion) -> None:
    """Aplica a configuração ao estado de prioridade atual do item."""
    values = {"sid": item.sid, "location": item.location_category, "specialty": item.specialty_category}
    result = calculate_priority(PriorityInput.model_validate(row.settings), values)
    item.priority_score = result["score"]
    item.priority_result = {**result, "version": row.id}


@router.post("/priority/recalculate")
async def recalculate_priority(user: Coordinator, db: Db, request: Request):
    """Recalcula pendências com rastreabilidade de resultados anteriores."""
    changed = 0
    async with write_transaction(db):
        row = await active_priority(db)
        if not row:
            raise HTTPException(409, "Publique uma configuração de prioridade.")
        items = (await db.scalars(select(Item).where(Item.status.in_(PENDING)))).all()
        for item in items:
            before = item.priority_result
            assign_priority(item, row)
            if before != item.priority_result:
                changed += 1
                await audit(db, user, "PRIORIDADE_RECALCULADA", f"item:{item.id}",
                            before=before, after=item.priority_result, ip=ip(request))
    return {"changed": changed, "version": row.id}


class VerifiedCriteria(BaseModel):
    """Categorias conferidas a partir de evidência autorizada."""
    version: int = Field(ge=1)
    sid: str | None = Field(None, max_length=80)
    location: str | None = Field(None, max_length=80)
    specialty: str | None = Field(None, max_length=80)
    verification: str = Field(min_length=4, max_length=250)


@router.put("/items/{item_id}/criteria")
async def update_criteria(item_id: int, payload: VerifiedCriteria, user: Operator, db: Db, request: Request):
    """Registra categorias conferidas e calcula a prioridade do item."""
    async with write_transaction(db):
        row = await active_priority(db)
        item = await require_item(db, item_id)
        if item.status not in PENDING or item.version != payload.version:
            raise HTTPException(409, "O item mudou. Atualize a página para conferir os dados.")
        fields = {"sid": "sid", "location": "location_category", "specialty": "specialty_category"}
        before = {**{key: getattr(item, field) for key, field in fields.items()}, "priority": item.priority_result}
        values = {key: getattr(payload, key) for key in fields}
        for key, field in fields.items():
            if row and values[key] and values[key] not in row.settings["categories"][key]:
                raise HTTPException(400, "Informe categorias presentes na configuração de prioridade.")
            setattr(item, field, values[key])
        if row:
            assign_priority(item, row)
        item.version += 1
        await audit(db, user, "CRITERIOS_CONFERIDOS", f"item:{item.id}", before,
                    {**values, "priority": item.priority_result, "verification": payload.verification}, ip=ip(request))
    return item_data(item)


@router.get("/priority/categories")
async def priority_categories(user: Operator, db: Db):
    """Retorna as categorias disponíveis na configuração vigente."""
    row = await active_priority(db)
    return row.settings["categories"] if row else {}


class MembershipUpdate(BaseModel):
    """Papel local concedido a uma identidade institucional."""
    role: Literal["administrador", "coordenadora", "marcadora"]
    active: bool


@router.get("/memberships")
async def memberships(user: Admin, db: Db):
    """Lista identidades inscritas no SIGEx-HC sem dados hospitalares."""
    rows = await db.scalars(select(Membership).order_by(Membership.username).limit(1000))
    return {"items": [{"username": x.username, "role": x.role, "active": x.active} for x in rows]}


@router.put("/memberships/{username}")
async def update_membership(username: str, payload: MembershipUpdate, user: Admin, db: Db, request: Request):
    """Valida a identidade e registra o papel local no mesmo ato auditado."""
    if demo_enabled():
        raise HTTPException(409, "As contas sintéticas são definidas pela configuração local.")
    username = username.strip().lower()
    if username == user["sub"].lower():
        raise HTTPException(409, "Outro administrador deve revisar seu próprio perfil.")
    if payload.active:
        identity = await run_in_threadpool(auth_handler.search_ad_user, username)
        if not identity.get("exists"):
            raise HTTPException(404, "Identidade indisponível no diretório institucional.")
    async with write_transaction(db):
        row = await db.get(Membership, username)
        before = {"role": row.role, "active": row.active} if row else None
        if row is None:
            db.add(Membership(username=username, **payload.model_dump()))
        else:
            row.role, row.active = payload.role, payload.active
        await audit(db, user, "PERFIL_SIGEX", f"usuario:{username}", before, payload.model_dump(),
                    ip=ip(request), category="SEGURANCA")
    return {"username": username, **payload.model_dump()}


@router.get("/bookings")
async def list_bookings(
    user: Operator, db: Db, start: date | None = None, end: date | None = None,
    status: str | None = Query(None, max_length=30), exam: str | None = Query(None, max_length=100),
    offset: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100),
):
    """Lista agendamentos pela data prevista e mantém desfechos acessíveis."""
    stmt = select(Booking, Slot, Item.request_code).join(Slot, Booking.slot_id == Slot.id).join(
        Item, Booking.item_id == Item.id
    )
    if status:
        stmt = stmt.where(Booking.status == status)
    if exam:
        stmt = stmt.where(Slot.exam_code == exam)
    stmt = apply_dates(stmt, Slot.starts_at, date_bounds(start, end))
    rows = await db.execute(stmt.order_by(Slot.starts_at.desc(), Booking.id.desc()).offset(offset).limit(limit))
    return [{
        "id": booking.id, "item_id": booking.item_id, "exam_code": slot.exam_code,
        "request_code": request_code, "status": booking.status, "unit": slot.unit,
        "starts_at": utc_iso(slot.starts_at), "aghu_at": utc_iso(booking.aghu_at),
        "prep_sent_at": utc_iso(booking.prep_sent_at), "reused": booking.reused,
    } for booking, slot, request_code in rows]


@router.get("/overview")
async def overview(
    user: Annotated[dict, Depends(require_role("marcadora", "coordenadora", "administrador"))],
    db: Db, start: date | None = None, end: date | None = None,
):
    """Resume a operação atual e os fatos do intervalo selecionado."""
    data = await report(db, start, end, None, None)
    return {key: data[key] for key in ("current", "metrics", "series", "closing_stock")}


@router.get("/reports")
async def reports(
    user: Coordinator, db: Db, start: date | None = None, end: date | None = None,
    compare_start: date | None = None, compare_end: date | None = None,
    unit: str | None = Query(None, max_length=250), exam: str | None = Query(None, max_length=100),
    export: Literal["csv", "pdf"] | None = None,
):
    """Consulta dados e exporta o mesmo recorte agregado."""
    date_bounds(compare_start, compare_end)
    data = await report(db, start, end, unit, exam, compare_start, compare_end)
    if export == "csv":
        return Response(csv_report(data), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="sigex-relatorio.csv"'})
    if export == "pdf":
        return Response(pdf_report(data), media_type="application/pdf",
                        headers={"Content-Disposition": 'attachment; filename="sigex-relatorio.pdf"'})
    return data
