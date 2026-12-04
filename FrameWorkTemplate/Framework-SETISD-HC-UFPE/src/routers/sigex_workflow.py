"""Protected operational agenda and exam-appointment API."""
from dataclasses import asdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.auth import auth_handler
from ..controllers import sigex_workflow as workflow
from ..models.sigex_workflow import Exam, Preparation, Rule, Slot
from ..providers.implementations.sigex_local import require_item, require_role
from ..resources.database import get_app_db_session
from ..schemas.sigex_workflow import (
    ExamInput, ExamineSlot, PreparationActivation, PreparationInput, RuleActivation, RuleInput,
    SlotBlock, SlotInput, WorkflowAction,
)


router = APIRouter(
    prefix="/api/sigex", tags=["SIGEx-HC | Operação e agendas"],
    dependencies=[Depends(auth_handler.decode_token)],
)
Session = Annotated[AsyncSession, Depends(get_app_db_session)]
Reader = Annotated[dict, Depends(require_role("marcadora", "coordenadora"))]
Operator = Annotated[dict, Depends(require_role("marcadora"))]
Coordinator = Annotated[dict, Depends(require_role("coordenadora"))]


def origin_ip(request: Request) -> str | None:
    """Report the client address exposed by the trusted ASGI layer."""
    return request.client.host if request.client else None


@router.get("/slots")
async def slots(
    db: Session, user: Reader, exam_code: Annotated[str | None, Query(max_length=100)] = None,
    date_from: date | None = None, date_to: date | None = None, available: bool = False,
    offset: Annotated[int, Query(ge=0)] = 0, limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[dict]:
    """List localized date ranges and effective capacity of known local vacancies."""
    return await workflow.list_slots(db, exam_code=exam_code, date_from=date_from, date_to=date_to,
                                     available=available, offset=offset, limit=limit)


@router.post("/slots", status_code=201)
async def create_slot(data: SlotInput, request: Request, db: Session, user: Coordinator) -> dict:
    """Create capacity with a validated exam duration and source."""
    try:
        return await workflow.create_slot(db, data, user, origin_ip(request))
    except (OverflowError, ValueError) as exc:
        raise HTTPException(400, "Informe data e horário válidos com o fuso da vaga.") from exc


@router.patch("/slots/{slot_id}")
async def block_slot(slot_id: int, data: SlotBlock, request: Request, db: Session, user: Coordinator) -> dict:
    """Block or reopen a local administrative slot."""
    return await workflow.toggle_slot(db, slot_id, data.blocked, data.reason, user, origin_ip(request))


@router.get("/slots/{slot_id}/candidates")
async def candidates(
    slot_id: int, db: Session, user: Reader,
    limit: Annotated[int, Query(ge=1, le=50)] = 20, prioritize_location: bool = False,
) -> list[dict]:
    """Present eligible waiting items for manual review; this does not assign a slot."""
    slot = await workflow.need_record(db, Slot, slot_id, "Vaga não encontrada.")
    return await workflow.slot_candidates(db, slot, limit=limit, prioritize_location=prioritize_location)


@router.post("/items/{item_id}/check-slot")
async def check_slot(item_id: int, data: ExamineSlot, db: Session, user: Reader) -> dict:
    """Simulate local eligibility without altering the item or capacity."""
    item = await require_item(db, item_id)
    slot = await workflow.need_record(db, Slot, data.slot_id, "Vaga não encontrada.")
    return asdict(await workflow.check_slot(db, item, slot))


@router.post("/items/{item_id}/actions")
async def action(item_id: int, data: WorkflowAction, request: Request, db: Session, user: Operator) -> dict:
    """Apply an explicit, versioned operation with optional retry key."""
    return await workflow.apply_action(db, item_id, data, user, origin_ip(request))


@router.get("/items/{item_id}/bookings")
async def bookings(item_id: int, db: Session, user: Reader) -> list[dict]:
    """Read an item's scheduling history."""
    return await workflow.booking_history(db, item_id)


@router.get("/items/{item_id}/finalization")
async def finalization(item_id: int, db: Session, user: Reader) -> dict:
    """Read manual AGHU and preparation support without altering any state."""
    return await workflow.finalization(db, item_id)


@router.get("/exams")
async def exams(db: Session, user: Reader, limit: Annotated[int, Query(ge=1, le=200)] = 100,
                offset: Annotated[int, Query(ge=0)] = 0) -> list[dict]:
    """Read operational exam catalog entries including their provenance."""
    rows = await db.scalars(select(Exam).order_by(Exam.name, Exam.code).offset(offset).limit(limit))
    return [workflow.public_record(row) for row in rows]


@router.post("/exams")
async def save_exam(data: ExamInput, request: Request, db: Session, user: Coordinator) -> dict:
    """Create or update sourced exam information."""
    return await workflow.save_exam(db, data, user, origin_ip(request))


@router.get("/preparations")
async def preparations(
    db: Session, user: Coordinator, exam_code: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100, offset: Annotated[int, Query(ge=0)] = 0,
) -> list[dict]:
    """Read preparation history and published versions for coordination."""
    query = select(Preparation)
    if exam_code:
        query = query.where(Preparation.exam_code == exam_code)
    rows = await db.scalars(query.order_by(Preparation.id.desc()).offset(offset).limit(limit))
    return [workflow.public_record(row) for row in rows]


@router.post("/preparations", status_code=201)
async def create_preparation(data: PreparationInput, request: Request, db: Session, user: Coordinator) -> dict:
    """Create a new instruction version and optionally validate its publication."""
    return await workflow.create_preparation(db, data, user, origin_ip(request))


@router.patch("/preparations/{preparation_id}")
async def update_preparation(
    preparation_id: int, data: PreparationActivation, request: Request, db: Session, user: Coordinator,
) -> dict:
    """Publish a validated instruction draft or archive a version."""
    return await workflow.update_preparation(db, preparation_id, data, user, origin_ip(request))


@router.get("/rules")
async def rules(db: Session, user: Coordinator, limit: Annotated[int, Query(ge=1, le=200)] = 100,
                offset: Annotated[int, Query(ge=0)] = 0) -> list[dict]:
    """Read sourced incompatibility rules and their current activation."""
    rows = await db.scalars(select(Rule).order_by(Rule.id.desc()).offset(offset).limit(limit))
    return [workflow.public_record(row) for row in rows]


@router.post("/rules", status_code=201)
async def create_rule(data: RuleInput, request: Request, db: Session, user: Coordinator) -> dict:
    """Create a sourced warning or mandatory gap restriction."""
    return await workflow.create_rule(db, data, user, origin_ip(request))


@router.patch("/rules/{rule_id}")
async def toggle_rule(rule_id: int, data: RuleActivation, request: Request, db: Session, user: Coordinator) -> dict:
    """Enable or disable a rule with an automatic trace."""
    return await workflow.toggle_rule(db, rule_id, data.active, user, origin_ip(request))
