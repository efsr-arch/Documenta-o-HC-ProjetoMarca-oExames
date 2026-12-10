"""Utilitários compartilhados pelos modelos relacionais da F07."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, func


def utcnow() -> datetime:
    """Retorna o instante atual em UTC."""
    return datetime.now(timezone.utc)


def coluna_criado_em() -> Column:
    """Coluna padrão de criação, com valor também no nível do banco."""
    return Column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
