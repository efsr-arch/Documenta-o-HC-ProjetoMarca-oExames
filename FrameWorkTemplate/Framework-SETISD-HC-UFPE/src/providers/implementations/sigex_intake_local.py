"""Consultas locais para o histórico e a conferência de importações."""

from collections.abc import Sequence
from datetime import datetime
from itertools import batched

from sqlalchemy import func, select
from sqlalchemy.engine import Row
from sqlalchemy.ext.asyncio import AsyncSession

from ...models.sigex import Item
from ...models.sigex_intake import IntakeBatch, IntakeLine


async def find_items(db: AsyncSession, request_codes: set[str]) -> list[Row]:
    """Busca só identificadores e prontuário para detectar candidatos à reconciliação."""
    items = []
    for request_batch in batched(sorted(request_codes), 250):
        selected = await db.execute(
            select(Item.id, Item.request_code, Item.exam_code, Item.prontuario, Item.source_identity)
            .where(Item.request_code.in_(request_batch))
            .order_by(Item.id)
        )
        items.extend(selected.all())
    return items


async def find_batch(db: AsyncSession, digest: str) -> IntakeBatch | None:
    """Identifica submissões repetidas do mesmo conteúdo."""
    return await db.scalar(select(IntakeBatch).where(IntakeBatch.digest == digest))


async def page_batches(
    db: AsyncSession,
    starts_at: datetime | None,
    ends_before: datetime | None,
    page: int,
    page_size: int,
) -> tuple[Sequence[IntakeBatch], int]:
    """Pagina lotes dentro dos limites UTC calculados para o dia civil."""
    filters = []
    if starts_at is not None:
        filters.append(IntakeBatch.created_at >= starts_at)
    if ends_before is not None:
        filters.append(IntakeBatch.created_at < ends_before)
    count = await db.scalar(select(func.count(IntakeBatch.id)).where(*filters))
    result = await db.scalars(
        select(IntakeBatch).where(*filters)
        .order_by(IntakeBatch.created_at.desc(), IntakeBatch.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return result.all(), count or 0


async def batch_lines(db: AsyncSession, batch_id: int) -> Sequence[Row]:
    """Carrega a conferência histórica e os códigos atuais do item vinculado."""
    result = await db.execute(
        select(IntakeLine, Item.request_code, Item.exam_code)
        .outerjoin(Item, Item.id == IntakeLine.item_id)
        .where(IntakeLine.batch_id == batch_id)
        .order_by(IntakeLine.line)
    )
    return result.all()


async def item_origins(db: AsyncSession, item_id: int) -> Sequence[Row]:
    """Consulta as declarações de origem imediatamente ligadas ao item."""
    result = await db.execute(
        select(IntakeLine, IntakeBatch)
        .join(IntakeBatch, IntakeBatch.id == IntakeLine.batch_id)
        .where(IntakeLine.item_id == item_id)
        .order_by(IntakeBatch.created_at, IntakeLine.line)
        .limit(100)
    )
    return result.all()
