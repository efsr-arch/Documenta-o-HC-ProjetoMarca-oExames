from .config import app_db_dsn, settings
from .models.acesso import Identidade, Vinculo
from sqlalchemy import select

CAP_POR_PERFIL = {
    "marcadora": {
        "visao.operacional", "fila.operar", "solicitacao.ler", "solicitacao.importar",
        "historico.operacional", "preparo.copiar",
    },
    "coordenadora": {
        "visao.operacional", "fila.operar", "solicitacao.ler", "solicitacao.importar",
        "historico.operacional", "preparo.copiar",
        "coordenacao.acessar", "acesso.decidir", "equipe.gerenciar",
        "preparo.configurar", "prioridade.configurar", "relatorio.gerencial",
    },
    "administrador": {"tecnica.acessar", "indicador.agregado", "coordenadora.provisionar", "configuracao.institucional"},
}


def _capaz(sessao: dict, capacidade: str) -> bool:
    if not sessao or not sessao.get("ativo") or sessao.get("modo") != "institucional":
        return False
    return capacidade in CAP_POR_PERFIL.get(sessao.get("perfil") or "", set())


async def _resolver_sessao_institucional(usuario: dict, db: AsyncSession) -> dict:
    username = str(usuario.get("sub") or usuario.get("username") or "").strip().lower()
    identidade = (await db.execute(select(Identidade).where(Identidade.usuario == username))).scalar_one_or_none()
    if not identidade or not identidade.ativo:
        raise HTTPException(status_code=403, detail="Acesso não autorizado.")
    vinculo = (await db.execute(select(Vinculo).where(Vinculo.identidade_id == identidade.id))).scalar_one_or_none()
    if not vinculo or not vinculo.ativo:
        raise HTTPException(status_code=403, detail="Acesso não autorizado.")
    return {
        "username": identidade.usuario,
        "identidade_id": identidade.id,
        "nome": identidade.nome,
        "perfil": vinculo.perfil,
        "setor_id": vinculo.setor_id,
        "vinculo_id": vinculo.id,
        "vinculo_revisao": vinculo.revisao,
        "ativo": True,
        "modo": "institucional",
    }


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/login", auto_error=False)


def get_usuario_autenticado(
    request: Request, token: str | None = Depends(oauth2_scheme),
) -> dict:
    """Identifica usuário institucional por JWT, ou escopo sintético de demo no acompanhamento."""
    if token:
        return auth_handler.decode_token(token)

    # proxy demo apenas quando explicitamente habilitado e para rotas de acompanhamento
    segredo = settings.SIGEX_DEMO_PROXY_TOKEN
    proxy = request.headers.get("X-Sigex-Demo-Proxy", "")
    escopo = request.headers.get("X-Sigex-Demo-Escopo", "")
    identidade = request.headers.get("X-Sigex-Demo-Identidade", "")
    if (
        segredo and request.url.path.startswith("/api/acompanhamento")
        and compare_digest(segredo.encode(), proxy.encode())
        and re.fullmatch(r"[0-9a-f]{32}", escopo)
        and re.fullmatch(r"demo-[a-z0-9-]{1,80}", identidade)
    ):
        return {"username": identidade, "escopo_demo": escopo}

    raise HTTPException(status_code=401, detail="Sessão ausente.")


async def get_usuario_acompanhamento(
    usuario: dict = Depends(get_usuario_autenticado),
    db: AsyncSession = Depends(get_app_db_session),
) -> dict:
    if usuario.get("escopo_demo"):
        if not settings.SIGEX_DEMO_PROXY_TOKEN:
            raise HTTPException(status_code=403, detail="Acesso não autorizado.")
        return usuario
    sessao = await _resolver_sessao_institucional(usuario, db)
    if not _capaz(sessao, "fila.operar"):
        raise HTTPException(status_code=403, detail="Acesso não autorizado.")
    return {**usuario, **sessao}


def get_acompanhamento_provider(
    session: AsyncSession = Depends(get_app_db_session),
    usuario: dict = Depends(get_usuario_acompanhamento),
) -> AcompanhamentoSqliteProvider:
    """Injeta o provedor SQLite de acompanhamento de exames."""
    return AcompanhamentoSqliteProvider(session=session, escopo_demo=usuario.get("escopo_demo"))
