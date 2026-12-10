from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.acesso import Identidade, Vinculo
from ..resources.database import get_app_db_session
from ..dependencies import get_usuario_autenticado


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


async def resolver_sessao(usuario: dict, db: AsyncSession) -> dict:
    username = str(usuario.get("sub") or usuario.get("username") or "").strip().lower()
    if not username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão inválida.")
    if usuario.get("escopo_demo"):
        # demo: apenas acompanhamento (já isolado); não concede acesso administrativo institucional
        return {"username": username, "modo": "demonstracao", "ativo": True, "perfil": None, "setor_id": None, "identidade_id": username}

    identidade = (await db.execute(select(Identidade).where(Identidade.usuario == username))).scalar_one_or_none()
    if not identidade or not identidade.ativo:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso não autorizado.")
    vinculo = (await db.execute(select(Vinculo).where(Vinculo.identidade_id == identidade.id))).scalar_one_or_none()
    if not vinculo or not vinculo.ativo:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso não autorizado.")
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


def exigir_capacidade(*capacidades: str, setorial: bool = False):
    async def dependencia(
        usuario: dict = Depends(get_usuario_autenticado),
        db: AsyncSession = Depends(get_app_db_session),
    ) -> dict:
        sessao = await resolver_sessao(usuario, db)
        if sessao["modo"] != "institucional":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso não autorizado.")
        perfil = sessao.get("perfil")
        permitidas = CAP_POR_PERFIL.get(perfil or "", set())
        if not any(c in permitidas for c in capacidades):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso não autorizado.")
        return sessao
    return dependencia


def exigir_setor_do_recurso(sessao: dict, setor_id: str | None):
    if sessao.get("perfil") == "administrador":
        return
    if not sessao.get("setor_id") or sessao["setor_id"] != setor_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso não autorizado.")
