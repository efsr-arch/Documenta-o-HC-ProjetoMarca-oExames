"""Adaptador opcional para uma sessão institucional PostgreSQL autorizada."""

import csv
import io
from datetime import datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


COLUMNS = (
    "prontuario", "nome", "telefone", "cidade", "estado", "codigo_solicitacao",
    "data_solicitao", "unidade_solicitante", "codigo_exame", "nome_exame",
    "id_funcionario", "nome_funcionario",
)
QUERY = Path(__file__).resolve().parents[1] / "sql" / "sigex" / "solicitacoes_aghu.sql"
ROW_LIMIT = 2500


async def extract_csv(
    db: AsyncSession, start_at: datetime, end_at: datetime, *, unit_prefix: str, unit_alias: str
) -> str:
    """Em uma sessão exclusiva, extrai um intervalo no contrato do adaptador CSV."""
    if (
        db.bind is None or db.bind.dialect.name != "postgresql" or db.in_transaction()
        or start_at >= end_at or not unit_prefix.strip() or not unit_alias.strip()
    ):
        raise ValueError("A extração requer uma sessão PostgreSQL exclusiva e um recorte válido.")
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=COLUMNS)
    writer.writeheader()
    async with db.begin():
        await db.execute(text("SET TRANSACTION READ ONLY"))
        await db.execute(text("SET LOCAL statement_timeout = '15s'"))
        result = await db.execute(text(QUERY.read_text(encoding="utf-8")), {
            "unit_prefix": unit_prefix, "unit_alias": unit_alias, "start_at": start_at,
            "end_at": end_at, "row_limit": ROW_LIMIT + 1,
        })
        for index, row in enumerate(result.mappings(), 1):
            if index > ROW_LIMIT:
                raise ValueError("O recorte excede o limite de extração. Reduza o intervalo.")
            writer.writerow(dict(row))
    return output.getvalue()
