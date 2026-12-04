"""Transações e acesso autorizado ao armazenamento operacional local."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from ...auth.auth import MockAuthProvider, auth_handler
from ...helpers.audit_helper import registrar_auditoria
from ...models.sigex import Item, Membership
from ...resources.database import get_app_db_session

DEMO_ROLES = {username: role for username, (_password, role)
              in MockAuthProvider.DEMO_ACCOUNTS.items()}
ROLES = frozenset(DEMO_ROLES.values())


def demo_enabled() -> bool:
    """Habilita os papéis de demonstração mediante configuração explícita."""
    return (os.getenv("ENV", "development").lower() == "development"
            and os.getenv("SIGEX_DEMO") == "1")


@asynccontextmanager
async def write_transaction(db: AsyncSession) -> AsyncIterator[None]:
    """Serializa a leitura e a mutação da capacidade no banco SQLite."""
    if db.in_transaction():
        # A autorização consulta o perfil antes de entrar na transação de escrita.
        await db.rollback()
    try:
        await db.execute(text("BEGIN IMMEDIATE"))
        if identity := db.info.get("sigex_identity"):
            membership = await db.get(Membership, identity["username"], populate_existing=True)
            if not membership or not membership.active or membership.role != identity["role"]:
                raise HTTPException(403, "Seu perfil mudou. Atualize a sessão.")
        yield
        await db.commit()
    except OperationalError as error:
        await db.rollback()
        if "locked" in str(error.orig).lower():
            raise HTTPException(503, "Operação concorrente em andamento. Tente novamente.") from error
        raise
    except BaseException:
        await db.rollback()
        raise


async def require_item(db: AsyncSession, item_id: int) -> Item:
    """Obtém um item pelo identificador interno."""
    item = await db.get(Item, item_id)
    if item is None:
        raise HTTPException(404, "Item de exame não encontrado.")
    return item


async def current_role(
    user: dict = Depends(auth_handler.decode_token),
    db: AsyncSession = Depends(get_app_db_session),
) -> dict:
    """Resolve a autorização local a cada requisição."""
    username = user.get("sub", "").lower()
    provider = user.get("sigex_provider")
    if provider in {"ok_ad", "demo"} and (provider != "demo" or demo_enabled()):
        membership = await db.get(Membership, username)
        role = membership.role if membership and membership.active else None
        if role:
            db.info["sigex_identity"] = {"username": username, "role": role}
    else:
        role = None
    if role not in ROLES:
        raise HTTPException(403, "Conta sem perfil ativo no SIGEx-HC.")
    return {**user, "role": role}


def require_role(*roles: str):
    """Restringe uma operação aos perfis indicados."""
    async def check(user: dict = Depends(current_role)) -> dict:
        """Verifica o papel autorizado para esta operação."""
        if user["role"] not in roles:
            raise HTTPException(403, "Seu perfil não permite esta operação.")
        return user

    return check


async def audit(
    db: AsyncSession, user: dict, action: str, resource: str,
    before: dict | None = None, after: dict | None = None,
    *, ip: str | None = None, category: str = "NEGOCIO_CLINICO",
) -> None:
    """Anexa a auditoria à mesma transação da operação."""
    await registrar_auditoria(
        db, user["sub"], category, action, resource, before, after,
        ip_origem=ip, commit=False,
    )
