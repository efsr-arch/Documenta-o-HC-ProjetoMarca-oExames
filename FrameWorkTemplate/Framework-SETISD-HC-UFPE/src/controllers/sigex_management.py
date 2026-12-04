"""Prioridade, consultas operacionais e semântica temporal do SIGEx-HC."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, or_, select

from ..models.sigex import Item, PriorityVersion, utc_now

RECIFE = ZoneInfo("America/Recife")
CRITERIA = ("sid", "location", "specialty")
PENDING = ("conferencia", "marcacao", "espera")


class PriorityInput(BaseModel):
    """Configuração publicada ou rascunho da função operacional."""

    model_config = ConfigDict(extra="forbid")
    weights: dict[str, int]
    categories: dict[str, dict[str, int]]

    @model_validator(mode="after")
    def validate_criteria(self):
        """Valida pesos e categorias sem aceitar expressões executáveis."""
        if set(self.weights) != set(CRITERIA) or set(self.categories) != set(CRITERIA):
            raise ValueError("Informe os três critérios de prioridade.")
        if sum(self.weights.values()) != 100 or any(not 0 <= w <= 100 for w in self.weights.values()):
            raise ValueError("Os pesos devem estar entre 0 e 100 e somar 100.")
        for key, values in self.categories.items():
            if self.weights[key] and not values:
                raise ValueError("Critérios ativos precisam de categorias.")
            if len(values) > 100 or any(not name.strip() or len(name) > 80 or not 0 <= value <= 100 for name, value in values.items()):
                raise ValueError("Categorias devem ter nome e valor entre 0 e 100.")
        return self


class PrioritySimulation(BaseModel):
    """Entrada de simulação sem dados identificáveis."""

    settings: PriorityInput
    values: dict[str, str | None] = Field(default_factory=dict)


def calculate_priority(config: PriorityInput, values: dict) -> dict:
    """Calcula as contribuições e mantém categorias desconhecidas explícitas."""
    contributions = {}
    for key in CRITERIA:
        weight = config.weights[key]
        value = config.categories[key].get(values.get(key))
        contributions[key] = 0 if not weight else None if value is None else value * weight / 100
    score = None if None in contributions.values() else round(sum(contributions.values()), 2)
    return {"score": score, "contributions": contributions}


def date_bounds(start: date | None, end: date | None) -> tuple[datetime | None, datetime | None]:
    """Converte dias inclusivos em limites UTC com fim exclusivo."""
    if start and end and start > end:
        raise HTTPException(400, "A data inicial deve anteceder a data final.")

    def midnight(day: date) -> datetime:
        """Converte meia-noite local no formato do banco."""
        return datetime.combine(day, time.min, RECIFE).astimezone(UTC).replace(tzinfo=None)

    if end == date.max or start == date.max:
        raise HTTPException(400, "Data fora do intervalo suportado.")
    return (midnight(start) if start else None, midnight(end + timedelta(days=1)) if end else None)


def apply_dates(stmt, column, bounds):
    """Aplica cada limite temporal presente."""
    start, end = bounds
    if start is not None:
        stmt = stmt.where(column >= start)
    if end is not None:
        stmt = stmt.where(column < end)
    return stmt


async def active_priority(db):
    """Carrega a última configuração publicada."""
    return await db.scalar(
        select(PriorityVersion).where(PriorityVersion.published_at.is_not(None))
        .order_by(PriorityVersion.published_at.desc(), PriorityVersion.id.desc()).limit(1)
    )


def utc_iso(value: datetime | None) -> str | None:
    """Explicita UTC na serialização de uma data do banco."""
    return value.replace(tzinfo=UTC).isoformat() if value else None


def item_data(item: Item) -> dict:
    """Serializa um item com seus indicadores operacionais."""
    fields = (
        "id", "request_code", "patient_name", "prontuario", "exam_code", "exam_name",
        "unit", "professional_name", "professional_id", "source", "status", "version",
        "issues", "sid", "phone", "age_years", "location_category", "specialty_category",
        "contact_outcome", "contact_slot_id",
    )
    local_date = item.requested_at.replace(tzinfo=UTC).astimezone(RECIFE).date()
    return {
        **{key: getattr(item, key) for key in fields},
        "requested_at": utc_iso(item.requested_at),
        "imported_at": utc_iso(item.imported_at),
        "days_elapsed": max(0, (datetime.now(RECIFE).date() - local_date).days),
        "priority": item.priority_result or {"score": None, "version": None, "contributions": {}},
    }


def filtered_items(query: str | None, unit: str | None, exam: str | None, sid: str | None):
    """Compõe filtros de identidade e exame para listas e agregações."""
    stmt = select(Item)
    if query:
        stmt = stmt.where(or_(*(
            field.icontains(query.strip(), autoescape=True) for field in
            (Item.patient_name, Item.prontuario, Item.request_code, Item.exam_name, Item.exam_code)
        )))
    for column, value in ((Item.unit, unit), (Item.exam_code, exam), (Item.sid, sid)):
        if value:
            stmt = stmt.where(column.icontains(value.strip(), autoescape=True))
    return stmt


async def count_rows(db, stmt) -> int:
    """Conta linhas sem materializar a lista."""
    return await db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
