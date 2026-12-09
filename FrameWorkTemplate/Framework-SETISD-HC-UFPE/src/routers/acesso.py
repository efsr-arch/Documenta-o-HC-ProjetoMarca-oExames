"""Rotas de identidade e acesso (F07.2)."""

from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.permissions import exigir_capacidade, exigir_setor_do_recurso, resolver_sessao
from ..config import settings
from ..dependencies import get_usuario_autenticado
from ..helpers.audit_helper import registrar_auditoria
from ..helpers.concorrencia import ConflitoDeRevisao, atualizar_por_revisao
from ..models.acesso import EventoAcesso, EventoEquipe, Identidade, PedidoAcesso, Setor, Vinculo
from ..resources.database import get_app_db_session
from ..schemas.acesso import (
    AlterarVinculoRequest, DecidirPedidoRequest, IdentidadeResponse, PedidoAcessoResponse,
    ProvisionarCoordenadoraRequest, SessaoResponse, SetorResponse, SolicitarAcessoRequest, VinculoResponse,
)

router = APIRouter(prefix="/api/acesso", tags=["Acesso"])
publico_router = APIRouter(prefix="/api/publico", tags=["Acesso público"])


def _agora():
    return datetime.now(timezone.utc)


def _ip(request: Request):
    return request.client.host if request.client else None


def _norm(s: str) -> str:
    return " ".join(s.strip().split())


@publico_router.post("/solicitacoes-acesso")
async def solicitar_acesso(
    payload: SolicitarAcessoRequest,
    request: Request,
    db: AsyncSession = Depends(get_app_db_session),
):
    """Recebe pedido público. Resposta genérica para não revelar existência de contas."""
    if settings.ENV == "production":
        # Em produção este fluxo deve seguir canal institucional homologado.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recurso não encontrado.")

    nome = _norm(payload.nome)
    identificacao = payload.identificacao_funcional.strip().lower()
    email = str(payload.email).strip().lower()

    # limitação simples de abuso (janela 15 min) - resposta genérica
    from datetime import timedelta
    recente = _agora() - timedelta(minutes=15)
    qtd = (await db.execute(select(func.count()).select_from(PedidoAcesso).where(
        or_(PedidoAcesso.email == email, PedidoAcesso.identificacao_funcional == identificacao),
        PedidoAcesso.criado_em >= recente,
    ))).scalar_one()
    if (qtd or 0) >= 3:
        return {"status": "recebido"}

    setor = await db.get(Setor, payload.setor_id)
    if not setor or not setor.ativo:
        return {"status": "recebido"}

    # se já existe vínculo/pedido para identidade ou email, responder genericamente
    conflito = await db.execute(
        select(Identidade.id)
        .where(or_(Identidade.usuario == identificacao, Identidade.email == email))
    )
    if conflito.scalar_one_or_none():
        return {"status": "recebido"}
    conflito_pedido = await db.execute(
        select(PedidoAcesso.id).where(
            or_(PedidoAcesso.email == email, PedidoAcesso.identificacao_funcional == identificacao)
        )
    )
    if conflito_pedido.scalar_one_or_none():
        return {"status": "recebido"}

    pedido = PedidoAcesso(
        id=str(uuid4()), nome=nome, email=email, identificacao_funcional=identificacao,
        setor_id=payload.setor_id, situacao="pendente", revisao=1, solicitado_em=_agora(),
    )
    db.add(pedido)
    db.add(EventoAcesso(
        id=str(uuid4()), pedido_id=pedido.id, setor_id=pedido.setor_id, ator_id=None,
        origem="publica", acao="solicitado", motivo=None,
        anterior=None,
        novo={"situacao": "pendente", "nome": nome, "email": email, "identificacao_funcional": identificacao, "setor_id": pedido.setor_id},
        vinculo_novo=None, horario=_agora(),
    ))
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        # colisão/race: resposta genérica
    return {"status": "recebido"}


@publico_router.get("/setores", response_model=list[SetorResponse])
async def listar_setores_publicos(db: AsyncSession = Depends(get_app_db_session)):
    if settings.ENV == "production":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recurso não encontrado.")
    res = await db.execute(select(Setor).where(Setor.ativo.is_(True)).order_by(Setor.nome))
    return list(res.scalars().all())


@router.get("/sessao", response_model=SessaoResponse)
async def minha_sessao(
    usuario: dict = Depends(get_usuario_autenticado),
    db: AsyncSession = Depends(get_app_db_session),
):
    return SessaoResponse(**await resolver_sessao(usuario, db))


@router.get("/pedidos", response_model=list[PedidoAcessoResponse])
async def listar_pedidos(
    situacao: str | None = None,
    sessao: dict = Depends(exigir_capacidade("acesso.decidir")),
    db: AsyncSession = Depends(get_app_db_session),
):
    stmt = select(PedidoAcesso).where(PedidoAcesso.setor_id == sessao["setor_id"])
    if situacao:
        stmt = stmt.where(PedidoAcesso.situacao == situacao)
    stmt = stmt.order_by(PedidoAcesso.solicitado_em.desc())
    res = await db.execute(stmt)
    return list(res.scalars().all())


@router.post("/pedidos/{pedido_id}/decidir", response_model=PedidoAcessoResponse)
async def decidir_pedido(
    pedido_id: str,
    payload: DecidirPedidoRequest,
    request: Request,
    sessao: dict = Depends(exigir_capacidade("acesso.decidir")),
    db: AsyncSession = Depends(get_app_db_session),
):
    pedido = await db.get(PedidoAcesso, pedido_id)
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido não encontrado.")
    exigir_setor_do_recurso(sessao, pedido.setor_id)
    if pedido.situacao != "pendente":
        raise HTTPException(status_code=409, detail="Pedido já decidido.")
    if payload.decisao == "recusado" and not (payload.motivo and payload.motivo.strip()):
        raise HTTPException(status_code=400, detail="Informe o motivo da recusa.")

    anterior = {"situacao": pedido.situacao, "revisao": pedido.revisao}
    agora = _agora()
    motivo = payload.motivo.strip() if payload.motivo else None
    vinculo_novo = None

    if payload.decisao == "aprovado":
        identidade = (await db.execute(select(Identidade).where(
            or_(Identidade.usuario == pedido.identificacao_funcional, Identidade.email == pedido.email)
        ))).scalar_one_or_none()
        if not identidade:
            raise HTTPException(status_code=400, detail="Identidade não encontrada para aprovação.")
        vinculo_existente = (await db.execute(select(Vinculo).where(Vinculo.identidade_id == identidade.id))).scalar_one_or_none()
        if vinculo_existente:
            raise HTTPException(status_code=409, detail="Identidade já possui vínculo.")
        vinculo = Vinculo(
            id=f"vinculo-{identidade.id}", identidade_id=identidade.id, perfil="marcadora",
            setor_id=pedido.setor_id, ativo=True, revisao=1, ingresso_em=agora, criado_em=agora, atualizado_em=agora,
        )
        db.add(vinculo)
        vinculo_novo = {"identidade_id": identidade.id, "perfil": "marcadora", "setor_id": pedido.setor_id, "ativo": True}

    try:
        nova_revisao = await atualizar_por_revisao(
            db, PedidoAcesso, {"id": pedido.id}, payload.revisao,
            {
                "situacao": payload.decisao,
                "decidido_por": sessao["identidade_id"],
                "decidido_em": agora,
                "motivo": motivo,
            },
        )
    except ConflitoDeRevisao:
        raise HTTPException(status_code=409, detail="A revisão mudou. Confira a solicitação novamente.")

    pedido.situacao = payload.decisao
    pedido.revisao = nova_revisao
    pedido.decidido_por = sessao["identidade_id"]
    pedido.decidido_em = agora
    pedido.motivo = motivo

    db.add(EventoAcesso(
        id=str(uuid4()), pedido_id=pedido.id, setor_id=pedido.setor_id, ator_id=sessao["identidade_id"],
        origem="coordenacao", acao=payload.decisao, motivo=motivo,
        anterior=anterior,
        novo={"situacao": payload.decisao, "revisao": nova_revisao, "decidido_por": sessao["identidade_id"]},
        vinculo_novo=vinculo_novo, horario=agora,
    ))
    await registrar_auditoria(
        db, sessao["username"], "NEGOCIO_CLINICO", f"DECISAO_ACESSO_{payload.decisao.upper()}",
        f"pedido_acesso:{pedido.id}", dados_anteriores=anterior,
        dados_novos={"situacao": payload.decisao, "setor_id": pedido.setor_id}, ip_origem=_ip(request),
    )
    await db.commit()
    await db.refresh(pedido)
    return pedido


@router.get("/equipe", response_model=list[VinculoResponse])
async def listar_equipe(
    sessao: dict = Depends(exigir_capacidade("equipe.gerenciar")),
    db: AsyncSession = Depends(get_app_db_session),
):
    stmt = (
        select(Vinculo, Identidade, Setor)
        .join(Identidade, Identidade.id == Vinculo.identidade_id)
        .outerjoin(Setor, Setor.id == Vinculo.setor_id)
        .where(Vinculo.setor_id == sessao["setor_id"], Vinculo.perfil == "marcadora")
        .order_by(Identidade.nome)
    )
    res = await db.execute(stmt)
    itens = []
    for vinculo, identidade, setor in res.all():
        itens.append(VinculoResponse(
            id=vinculo.id, identidade_id=vinculo.identidade_id, perfil=vinculo.perfil,
            setor_id=vinculo.setor_id, ativo=vinculo.ativo, revisao=vinculo.revisao,
            nome=identidade.nome, usuario=identidade.usuario, email=identidade.email,
            setor_nome=setor.nome if setor else None,
        ))
    return itens


@router.post("/equipe/{vinculo_id}/alterar", response_model=VinculoResponse)
async def alterar_vinculo(
    vinculo_id: str,
    payload: AlterarVinculoRequest,
    request: Request,
    sessao: dict = Depends(exigir_capacidade("equipe.gerenciar")),
    db: AsyncSession = Depends(get_app_db_session),
):
    vinculo = await db.get(Vinculo, vinculo_id)
    if not vinculo:
        raise HTTPException(status_code=404, detail="Vínculo não encontrado.")
    exigir_setor_do_recurso(sessao, vinculo.setor_id)
    if vinculo.perfil != "marcadora":
        raise HTTPException(status_code=403, detail="Acesso não autorizado.")
    alvo_ativo = payload.acao == "reativar"
    if vinculo.ativo == alvo_ativo:
        raise HTTPException(status_code=409, detail="Situação já aplicada.")
    anterior = {"ativo": vinculo.ativo, "revisao": vinculo.revisao}
    try:
        nova_revisao = await atualizar_por_revisao(db, Vinculo, {"id": vinculo.id}, payload.revisao, {"ativo": alvo_ativo, "atualizado_em": _agora()})
    except ConflitoDeRevisao:
        raise HTTPException(status_code=409, detail="A revisão mudou. Confira novamente.")
    db.add(EventoEquipe(
        id=str(uuid4()), vinculo_id=vinculo.id, setor_id=vinculo.setor_id, ator_id=sessao["identidade_id"],
        acao=payload.acao, motivo=payload.motivo.strip(), anterior=anterior,
        novo={"ativo": alvo_ativo, "revisao": nova_revisao}, horario=_agora(),
    ))
    await registrar_auditoria(
        db, sessao["username"], "SEGURANCA", f"VINCULO_{payload.acao.upper()}",
        f"vinculo:{vinculo.id}", dados_anteriores=anterior, dados_novos={"ativo": alvo_ativo},
        ip_origem=_ip(request),
    )
    await db.commit()
    await db.refresh(vinculo)
    identidade = await db.get(Identidade, vinculo.identidade_id)
    setor = await db.get(Setor, vinculo.setor_id) if vinculo.setor_id else None
    return VinculoResponse(
        id=vinculo.id, identidade_id=vinculo.identidade_id, perfil=vinculo.perfil,
        setor_id=vinculo.setor_id, ativo=vinculo.ativo, revisao=vinculo.revisao,
        nome=identidade.nome if identidade else None, usuario=identidade.usuario if identidade else None,
        email=identidade.email if identidade else None, setor_nome=setor.nome if setor else None,
    )


@router.get("/identidades-disponiveis", response_model=list[IdentidadeResponse])
async def identidades_disponiveis(
    sessao: dict = Depends(exigir_capacidade("coordenadora.provisionar")),
    db: AsyncSession = Depends(get_app_db_session),
):
    sub = select(Vinculo.identidade_id)
    res = await db.execute(select(Identidade).where(Identidade.ativo.is_(True), Identidade.id.not_in(sub)).order_by(Identidade.nome))
    return list(res.scalars().all())


@router.get("/setores", response_model=list[SetorResponse])
async def listar_setores(
    sessao: dict = Depends(exigir_capacidade("coordenadora.provisionar")),
    db: AsyncSession = Depends(get_app_db_session),
):
    res = await db.execute(select(Setor).where(Setor.ativo.is_(True)).order_by(Setor.nome))
    return list(res.scalars().all())


@router.post("/provisionar-coordenadora", response_model=VinculoResponse, status_code=status.HTTP_201_CREATED)
async def provisionar_coordenadora(
    payload: ProvisionarCoordenadoraRequest,
    request: Request,
    sessao: dict = Depends(exigir_capacidade("coordenadora.provisionar")),
    db: AsyncSession = Depends(get_app_db_session),
):
    identidade = await db.get(Identidade, payload.identidade_id)
    setor = await db.get(Setor, payload.setor_id)
    if not identidade or not setor or not setor.ativo:
        raise HTTPException(status_code=400, detail="Dados inválidos.")
    existente = (await db.execute(select(Vinculo).where(Vinculo.identidade_id == identidade.id))).scalar_one_or_none()
    if existente:
        raise HTTPException(status_code=409, detail="Identidade já possui vínculo.")
    agora = _agora()
    vinculo = Vinculo(
        id=f"vinculo-{identidade.id}", identidade_id=identidade.id, perfil="coordenadora",
        setor_id=setor.id, ativo=True, revisao=1, ingresso_em=agora, criado_em=agora, atualizado_em=agora,
    )
    db.add(vinculo)
    await registrar_auditoria(
        db, sessao["username"], "SEGURANCA", "PROVISIONAR_COORDENADORA",
        f"identidade:{identidade.id}", dados_anteriores=None,
        dados_novos={"perfil": "coordenadora", "setor_id": setor.id}, ip_origem=_ip(request),
    )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Não foi possível conceder o vínculo.")
    await db.refresh(vinculo)
    return VinculoResponse(
        id=vinculo.id, identidade_id=vinculo.identidade_id, perfil=vinculo.perfil,
        setor_id=vinculo.setor_id, ativo=vinculo.ativo, revisao=vinculo.revisao,
        nome=identidade.nome, usuario=identidade.usuario, email=identidade.email, setor_nome=setor.nome,
    )
