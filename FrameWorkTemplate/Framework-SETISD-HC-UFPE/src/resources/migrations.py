
"""Execução programática das migrations Alembic (F07.1)."""

import asyncio
from pathlib import Path

from alembic import command
from alembic.config import Config

RAIZ = Path(__file__).resolve().parents[2]


def configuracao_alembic(dsn: str) -> Config:
    """Monta a configuração do Alembic apontando para o DSN informado."""
    cfg = Config(str(RAIZ / "alembic.ini"))
    cfg.set_main_option("script_location", str(RAIZ / "alembic"))
    cfg.attributes["dsn"] = dsn
    return cfg


def atualizar_banco(dsn: str, revisao: str = "head") -> None:
    """Aplica as migrations até a revisão indicada (síncrono; o env.py cria o próprio loop)."""
    command.upgrade(configuracao_alembic(dsn), revisao)


async def atualizar_banco_async(dsn: str, revisao: str = "head") -> None:
    """Versão para uso no lifespan do FastAPI, sem bloquear nem aninhar o event loop."""
    await asyncio.to_thread(atualizar_banco, dsn, revisao)
