import os
import re
from secrets import compare_digest
from typing import Callable
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from .auth.auth import auth_handler
from .config import settings
from .providers.interfaces.paciente_provider_interface import PacienteProviderInterface
from .providers.implementations.paciente_postgres_provider import PacientePostgresProvider
from .providers.implementations.paciente_csv_provider import PacienteCsvProvider
from .providers.implementations.acompanhamento_sqlite_provider import AcompanhamentoSqliteProvider
from .resources.database import get_aghu_db_session, get_app_db_session


_token_acompanhamento = OAuth2PasswordBearer(tokenUrl="/api/login", auto_error=False)


def get_usuario_acompanhamento(
    request: Request, token: str | None = Depends(_token_acompanhamento),
) -> dict:
    """Identifica o usuário institucional ou o escopo sintético do dev.sh."""
    segredo = settings.SIGEX_DEMO_PROXY_TOKEN
    if not segredo and token:
        return auth_handler.decode_token(token)

    proxy = request.headers.get("X-Sigex-Demo-Proxy", "")
    escopo = request.headers.get("X-Sigex-Demo-Escopo", "")
    identidade = request.headers.get("X-Sigex-Demo-Identidade", "")
    if (
        segredo and compare_digest(segredo.encode(), proxy.encode())
        and re.fullmatch(r"[0-9a-f]{32}", escopo)
        and re.fullmatch(r"demo-[a-z0-9-]{1,80}", identidade)
    ):
        return {"username": identidade, "escopo_demo": escopo}

    raise HTTPException(status_code=401, detail="Sessão de acompanhamento ausente.")


def get_acompanhamento_provider(
    session: AsyncSession = Depends(get_app_db_session),
    usuario: dict = Depends(get_usuario_acompanhamento),
) -> AcompanhamentoSqliteProvider:
    """Injeta o provedor SQLite de acompanhamento de exames."""
    return AcompanhamentoSqliteProvider(session=session, escopo_demo=usuario.get("escopo_demo"))

# 1. Funções "getter" simples e independentes (privadas por convenção)
def _get_paciente_postgres_provider(
    session: AsyncSession = Depends(get_aghu_db_session)
) -> PacienteProviderInterface:
    return PacientePostgresProvider(session=session)

def _get_paciente_csv_provider() -> PacienteProviderInterface:
    csv_path = os.getenv("PACIENTE_CSV_PATH", "data/pacientes.csv")
    return PacienteCsvProvider(csv_path=csv_path)

# 2. A FÁBRICA: A única função que o roteador vai conhecer.
def get_paciente_provider(strategy: str) -> Callable[..., PacienteProviderInterface]:
    """
    Esta é uma fábrica. Baseado na string 'strategy', ela não retorna o provedor,
    mas sim a FUNÇÃO DE DEPENDÊNCIA correta que o FastAPI deve usar.
    """
    if strategy.upper() == "POSTGRES":
        return _get_paciente_postgres_provider
    elif strategy.upper() == "CSV":
        return _get_paciente_csv_provider
    else:
        raise ValueError(f"Estratégia de provedor desconhecida: {strategy}")
