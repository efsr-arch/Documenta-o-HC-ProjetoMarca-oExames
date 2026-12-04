"""Operational scheduling, catalog and preparation records."""
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..resources.database import Base


def utc_now() -> datetime:
    """Return UTC without an offset for internal SQLite DateTime columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Exam(Base):
    """Coordinator-verified exam parameters."""

    __tablename__ = "sigex_exams"
    __table_args__ = (
        CheckConstraint("duration_minutes IS NULL OR duration_minutes BETWEEN 1 AND 1440"),
    )

    code: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    unit: Mapped[str] = mapped_column(String(255))
    area: Mapped[str | None] = mapped_column(String(255))
    duration_minutes: Mapped[int | None]
    source: Mapped[str] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_by: Mapped[str] = mapped_column(String(128))


class Slot(Base):
    """Local capacity for a single exam time band and execution resource."""

    __tablename__ = "sigex_slots"
    __table_args__ = (
        CheckConstraint("starts_at < ends_at"),
        CheckConstraint("capacity BETWEEN 1 AND 1000"),
        Index("ix_sigex_slot_exam_start", "exam_code", "starts_at"),
        Index("ix_sigex_slot_unit_resource_start", "unit", "resource", "starts_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_code: Mapped[str] = mapped_column(ForeignKey("sigex_exams.code"))
    unit: Mapped[str] = mapped_column(String(255))
    resource: Mapped[str | None] = mapped_column(String(255))
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    ends_at: Mapped[datetime] = mapped_column(DateTime)
    capacity: Mapped[int]
    blocked: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(255))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_by: Mapped[str] = mapped_column(String(128))


class Preparation(Base):
    """An immutable instruction text with controlled publication lifecycle."""

    __tablename__ = "sigex_preparations"
    __table_args__ = (
        UniqueConstraint("exam_code", "version"),
        CheckConstraint("version >= 1"),
        CheckConstraint("status IN ('rascunho','vigente','arquivada')"),
        CheckConstraint("status != 'vigente' OR (validated_at IS NOT NULL AND validation_reference IS NOT NULL)"),
        Index(
            "ix_sigex_preparation_vigente", "exam_code", unique=True,
            sqlite_where=text("status = 'vigente'"), postgresql_where=text("status = 'vigente'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_code: Mapped[str] = mapped_column(ForeignKey("sigex_exams.code"))
    version: Mapped[int]
    instructions: Mapped[str] = mapped_column(Text)
    recommendations: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(16))
    created_by: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    validation_reference: Mapped[str | None] = mapped_column(String(255))
    validated_at: Mapped[datetime | None] = mapped_column(DateTime)
    validated_by: Mapped[str | None] = mapped_column(String(128))


class Rule(Base):
    """A symmetric and sourced minimum gap between any matching exams."""

    __tablename__ = "sigex_rules"
    __table_args__ = (
        CheckConstraint("min_gap_minutes BETWEEN 1 AND 525600"),
        Index("ix_sigex_rules_exam_pair", "exam_a", "exam_b"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_a: Mapped[str] = mapped_column(ForeignKey("sigex_exams.code"))
    exam_b: Mapped[str] = mapped_column(ForeignKey("sigex_exams.code"))
    min_gap_minutes: Mapped[int]
    mandatory: Mapped[bool]
    reason: Mapped[str] = mapped_column(String(500))
    source: Mapped[str] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    created_by: Mapped[str] = mapped_column(String(128))


BOOKING_ACTIVE = ("confirmada", "agendada")
BOOKING_OCCUPIES = (*BOOKING_ACTIVE, "realizada", "ausencia")


class Booking(Base):
    """Historical appointment or patient-confirmed commitment to a slot."""

    __tablename__ = "sigex_bookings"
    __table_args__ = (
        CheckConstraint("status IN ('confirmada','agendada','realizada','ausencia','cancelada','reagendada')"),
        Index("ix_sigex_booking_slot_status", "slot_id", "status"),
        Index(
            "ix_sigex_booking_active_item", "item_id", unique=True,
            sqlite_where=text("status IN ('confirmada', 'agendada')"),
            postgresql_where=text("status IN ('confirmada', 'agendada')"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("sigex_items.id"), index=True)
    slot_id: Mapped[int] = mapped_column(ForeignKey("sigex_slots.id"))
    status: Mapped[str] = mapped_column(String(16))
    confirmed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    confirmed_by: Mapped[str] = mapped_column(String(128))
    preparation_id: Mapped[int | None] = mapped_column(ForeignKey("sigex_preparations.id"))
    aghu_reference: Mapped[str | None] = mapped_column(String(128))
    aghu_at: Mapped[datetime | None] = mapped_column(DateTime)
    aghu_by: Mapped[str | None] = mapped_column(String(128))
    prep_sent_version_id: Mapped[int | None] = mapped_column(ForeignKey("sigex_preparations.id"))
    prep_sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    prep_sent_by: Mapped[str | None] = mapped_column(String(128))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    closed_by: Mapped[str | None] = mapped_column(String(128))
    reused: Mapped[bool] = mapped_column(Boolean, default=False)


class ActionReceipt(Base):
    """Successful operation receipt to make client retries idempotent."""

    __tablename__ = "sigex_action_receipts"
    __table_args__ = (UniqueConstraint("actor", "request_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(128))
    request_key: Mapped[str] = mapped_column(String(96))
    signature: Mapped[str] = mapped_column(String(64))
