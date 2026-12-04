"""Persistência operacional local do SIGEx-HC."""

from datetime import UTC, datetime

from sqlalchemy import Boolean, Column, DateTime, Float, Index, Integer, JSON, String

from ..resources.database import Base


def utc_now() -> datetime:
    """Retorna UTC no formato armazenado no SQLite."""
    return datetime.now(UTC).replace(tzinfo=None)


class Item(Base):
    __tablename__ = "sigex_items"
    __table_args__ = (Index("ix_sigex_queue", "status", "requested_at", "id"),)

    id = Column(Integer, primary_key=True)
    request_code = Column(String(100), nullable=False, index=True)
    patient_name = Column(String(250))
    prontuario = Column(String(100), index=True)
    exam_code = Column(String(100), nullable=False, index=True)
    exam_name = Column(String(250), nullable=False)
    unit = Column(String(250))
    professional_id = Column(String(100))
    professional_name = Column(String(250))
    requested_at = Column(DateTime, nullable=False)
    imported_at = Column(DateTime, nullable=False, default=utc_now)
    source = Column(String(30), nullable=False)
    source_identity = Column(String(120), unique=True)
    status = Column(String(30), nullable=False, default="conferencia")
    version = Column(Integer, nullable=False, default=1)
    issues = Column(JSON, nullable=False, default=list)
    phone = Column(String(30))
    sid = Column(String(80))
    location_category = Column(String(80))
    specialty_category = Column(String(80))
    age_years = Column(Integer)
    contact_outcome = Column(String(30))
    contact_slot_id = Column(Integer)
    priority_score = Column(Float)
    priority_result = Column(JSON)


class PriorityVersion(Base):
    __tablename__ = "sigex_priority_versions"

    id = Column(Integer, primary_key=True)
    settings = Column(JSON, nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    created_by = Column(String(150), nullable=False)
    published_at = Column(DateTime)
    published_by = Column(String(150))


class Membership(Base):
    __tablename__ = "sigex_memberships"

    username = Column(String(150), primary_key=True)
    role = Column(String(30), nullable=False)
    active = Column(Boolean, nullable=False, default=True)
