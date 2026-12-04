"""Histórico persistente de lotes e decisões de importação."""

from sqlalchemy import Column, DateTime, ForeignKey, Integer, JSON, String, UniqueConstraint

from ..resources.database import Base
from .sigex import utc_now


class IntakeBatch(Base):
    """Lote confirmado com referência idempotente ao conteúdo avaliado."""

    __tablename__ = "sigex_intake_batches"

    id = Column(Integer, primary_key=True)
    digest = Column(String(64), nullable=False, unique=True)
    content_hash = Column(String(64))
    source = Column(String(30), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now, index=True)
    created_by = Column(String(150), nullable=False)
    totals = Column(JSON, nullable=False)


class IntakeLine(Base):
    """Resultado da conferência de uma linha sem armazenar o arquivo original."""

    __tablename__ = "sigex_intake_lines"
    __table_args__ = (UniqueConstraint("batch_id", "line", name="uq_sigex_intake_line"),)

    id = Column(Integer, primary_key=True)
    batch_id = Column(ForeignKey("sigex_intake_batches.id"), nullable=False)
    line = Column(Integer, nullable=False)
    result = Column(String(20), nullable=False)
    item_id = Column(ForeignKey("sigex_items.id"), index=True)
    issues = Column(JSON, nullable=False)
    declared = Column(JSON, nullable=False)
    candidates = Column(JSON, nullable=False)
