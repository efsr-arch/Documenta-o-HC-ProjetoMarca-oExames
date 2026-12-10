"""Rotas de fila/importação (F07.3)."""

from datetime import date, datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.permissions import exigir_capacidade, exigir_setor_do_recurso
from ..helpers.audit_helper import registrar_auditoria
from ..helpers.concorrencia import ConflitoDeRevisao, atualizar_por_revisao
from ..models.fila import ItemSolicitacao, LoteImportacao, MovimentacaoFila, PendenciaSolicitacao, Solicitacao
from ..models.acesso import Vinculo
from ..resources.database import get_app_db_session
from ..schemas.fila import (
    AtribuirRequest, ConfirmarImportacaoRequest, PendenciaResponse,
    ResolverPendenciaRequest, SituacaoRequest, SolicitacaoResponse,
)

router = APIRouter(prefix="/api/filas", tags=["Filas"])


def _agora():
    return datetime.now(timezone.utc)


def _ip(request: Request):
    return request.client.host if request.client else None


def _data_iso(valor: str | None):
    if not valor:
        return None
    try:
        return date.fromisoformat(valor[:10])
    except Exception:
        return None


@router.get("/solicitacoes", response_model=list[SolicitacaoResponse])
async def listar_solicitacoes(
    sessao: dict = Depends(exigir_capacidade("solicitacao.ler", "fila.operar")),
    db: AsyncSession = Depends(get_app_db_session),
):
    stmt = select(Solicitacao).where(Solicitacao.setor_id == sessao["setor_id"]).options(
        selectinload(Solicitacao.itens), selectinload(Solicitacao.pendencias)
    ).order_by(Solicitacao.data_solicitacao.desc(), Solicitacao.id.desc())
    res = await db.execute(stmt)
    return list(res.scalars().unique().all())


@router.get("/solicitacoes/{solicitacao_id}", response_model=SolicitacaoResponse)
async def obter_solicitacao(
    solicitacao_id: int,
    sessao: dict = Depends(exigir_capacidade("solicitacao.ler", "fila.operar")),
    db: AsyncSession = Depends(get_app_db_session),
):
    stmt = select(Solicitacao).where(Solicitacao.id == solicitacao_id).options(
        selectinload(Solicitacao.itens), selectinload(Solicitacao.pendencias)
    )
    s = (await db.execute(stmt)).scalar_one_or_none()
    if not s:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")
    exigir_setor_do_recurso(sessao, s.setor_id)
    return s


@router.post("/importacoes/confirmar")
async def confirmar_importacao(
    payload: ConfirmarImportacaoRequest,
    request: Request,
    sessao: dict = Depends(exigir_capacidade("solicitacao.importar")),
    db: AsyncSession = Depends(get_app_db_session),
):
    setor_id = sessao["setor_id"]
    hash_conteudo = payload.hash_conteudo.strip().lower()
    existente = (await db.execute(
        select(LoteImportacao).where(LoteImportacao.setor_id == setor_id, LoteImportacao.hash_conteudo == hash_conteudo)
    )).scalar_one_or_none()
    if existente:
        return {"idempotente": True, "lote_id": existente.id, "inseridas": 0, "pendencias": 0}

    lote = LoteImportacao(
        setor_id=setor_id, origem="AGHU", arquivo_nome=payload.arquivo[:255],
        hash_conteudo=hash_conteudo, total_linhas=payload.total_linhas,
        total_solicitacoes=len(payload.grupos), criado_por=sessao.get("identidade_id"), criado_em=_agora(),
    )
    db.add(lote)
    await db.flush()

    inseridas = 0
    pendencias = 0
    for grupo in payload.grupos:
        primeira = grupo.linhas[0] if grupo.linhas else None
        if not primeira:
            continue
        codigo = (grupo.codigo or "").strip()
        data = _data_iso(primeira.data_iso or primeira.data_original[:10])
        motivos = list(grupo.motivos)
        for l in grupo.linhas:
            motivos.extend(l.motivos)

        # Sem protocolo/data válida: não inventa chave externa nem cria registro fictício.
        if not codigo or not data:
            pendencias += 1
            continue

        duplicada = (await db.execute(
            select(Solicitacao).where(Solicitacao.setor_id == setor_id, Solicitacao.protocolo == codigo)
        )).scalar_one_or_none()
        dup_ext = (await db.execute(
            select(Solicitacao).where(Solicitacao.setor_id == setor_id, Solicitacao.codigo_externo == codigo)
        )).scalar_one_or_none()
        if duplicada or dup_ext:
            alvo = duplicada or dup_ext
            db.add(PendenciaSolicitacao(
                solicitacao_id=alvo.id, tipo="duplicidade",
                descricao=f"Importação repetida para protocolo {codigo}; conferir antes de alterar.",
                resolvida=False,
            ))
            db.add(MovimentacaoFila(
                solicitacao_id=alvo.id, setor_id=setor_id, tipo="importacao", ator_id=sessao.get("identidade_id"),
                dados={"lote_id": lote.id, "duplicidade": True, "protocolo": codigo}, horario=_agora(),
            ))
            pendencias += 1
            continue

        info_pend = []
        if not primeira.prontuario: info_pend.append("Prontuário ausente no CSV.")
        if not primeira.paciente: info_pend.append("Nome do paciente ausente no CSV.")
        if not primeira.unidade: info_pend.append("Unidade solicitante ausente no CSV.")
        if not (primeira.solicitante_codigo and primeira.solicitante_nome): info_pend.append("Dados do profissional solicitante incompletos.")
        if any((not l.exame.nome) for l in grupo.linhas): info_pend.append("Há exames sem descrição no CSV.")
        for m in motivos:
            if m and m not in info_pend:
                info_pend.append(m[:255])

        exame_nome = grupo.linhas[0].exame.nome or grupo.linhas[0].exame.codigo or "Exame"
        s = Solicitacao(
            setor_id=setor_id, protocolo=codigo, codigo_externo=codigo, origem="AGHU",
            paciente=primeira.paciente or "Não informado", prontuario=primeira.prontuario,
            exame=exame_nome, clinica="", unidade_solicitante=primeira.unidade,
            solicitante_codigo=primeira.solicitante_codigo, solicitante_nome=primeira.solicitante_nome,
            data_solicitacao=data, data_original=primeira.data_original, situacao="Pendente",
            lote_id=lote.id, informacoes_pendentes=info_pend or None, revisao=1, atribuicao_revisao=1,
            criado_em=_agora(), atualizado_em=_agora(),
        )
        db.add(s)
        await db.flush()
        for l in grupo.linhas:
            db.add(ItemSolicitacao(
                solicitacao_id=s.id, linha=l.linha, codigo=l.exame.codigo or "", nome=l.exame.nome,
                contexto_preparo=l.exame.contexto_preparo,
            ))
        for desc in info_pend:
            db.add(PendenciaSolicitacao(solicitacao_id=s.id, tipo="dados", descricao=desc[:255], resolvida=False))
            pendencias += 1
        db.add(MovimentacaoFila(
            solicitacao_id=s.id, setor_id=setor_id, tipo="importacao", situacao_nova="Pendente",
            ator_id=sessao.get("identidade_id"), dados={"lote_id": lote.id, "protocolo": codigo}, horario=_agora(),
        ))
        inseridas += 1

    await registrar_auditoria(
        db, sessao["username"], "NEGOCIO_CLINICO", "IMPORTAR_LOTE_AGHU", f"lote:{lote.id}",
        dados_novos={"arquivo": payload.arquivo, "hash": hash_conteudo, "inseridas": inseridas}, ip_origem=_ip(request),
    )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        existente = (await db.execute(
            select(LoteImportacao).where(LoteImportacao.setor_id == setor_id, LoteImportacao.hash_conteudo == hash_conteudo)
        )).scalar_one_or_none()
        if existente:
            return {"idempotente": True, "lote_id": existente.id, "inseridas": 0, "pendencias": 0}
        raise
    return {"idempotente": False, "lote_id": lote.id, "inseridas": inseridas, "pendencias": pendencias}


@router.post("/solicitacoes/{solicitacao_id}/atribuir", response_model=SolicitacaoResponse)
async def atribuir_solicitacao(
    solicitacao_id: int,
    payload: AtribuirRequest,
    request: Request,
    sessao: dict = Depends(exigir_capacidade("fila.operar")),
    db: AsyncSession = Depends(get_app_db_session),
):
    stmt = select(Solicitacao).where(Solicitacao.id == solicitacao_id).options(selectinload(Solicitacao.itens), selectinload(Solicitacao.pendencias))
    s = (await db.execute(stmt)).scalar_one_or_none()
    if not s:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")
    exigir_setor_do_recurso(sessao, s.setor_id)
    destino = payload.vinculo_destino_id
    if destino:
        v = await db.get(Vinculo, destino)
        if not v or v.setor_id != s.setor_id or not v.ativo:
            raise HTTPException(status_code=400, detail="Vínculo de destino inválido.")
    tipo = "redistribuicao" if s.atribuicao_vinculo_id else "atribuicao"
    anterior = {"atribuicao_vinculo_id": s.atribuicao_vinculo_id, "revisao": s.revisao}
    try:
        await atualizar_por_revisao(db, Solicitacao, {"id": s.id}, payload.revisao, {
            "atribuicao_vinculo_id": destino, "responsavel_legado": None, "atualizado_em": _agora(),
        })
    except ConflitoDeRevisao:
        raise HTTPException(status_code=409, detail="A revisão mudou. Confira novamente.")
    db.add(MovimentacaoFila(
        solicitacao_id=s.id, setor_id=s.setor_id, tipo=tipo,
        vinculo_origem_id=anterior["atribuicao_vinculo_id"], vinculo_destino_id=destino,
        motivo=payload.motivo, ator_id=sessao.get("identidade_id"), dados={"revisao": payload.revisao + 1}, horario=_agora(),
    ))
    await registrar_auditoria(db, sessao["username"], "NEGOCIO_CLINICO", "ATRIBUIR_SOLICITACAO", f"solicitacao:{s.id}",
                              dados_anteriores=anterior, dados_novos={"destino": destino}, ip_origem=_ip(request))
    await db.commit()
    return await obter_solicitacao(solicitacao_id, sessao, db)


@router.post("/solicitacoes/{solicitacao_id}/situacao", response_model=SolicitacaoResponse)
async def alterar_situacao(
    solicitacao_id: int,
    payload: SituacaoRequest,
    request: Request,
    sessao: dict = Depends(exigir_capacidade("fila.operar")),
    db: AsyncSession = Depends(get_app_db_session),
):
    stmt = select(Solicitacao).where(Solicitacao.id == solicitacao_id).options(selectinload(Solicitacao.itens), selectinload(Solicitacao.pendencias))
    s = (await db.execute(stmt)).scalar_one_or_none()
    if not s:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")
    exigir_setor_do_recurso(sessao, s.setor_id)
    anterior = s.situacao
    try:
        await atualizar_por_revisao(db, Solicitacao, {"id": s.id}, payload.revisao, {"situacao": payload.situacao, "atualizado_em": _agora()})
    except ConflitoDeRevisao:
        raise HTTPException(status_code=409, detail="A revisão mudou. Confira novamente.")
    db.add(MovimentacaoFila(
        solicitacao_id=s.id, setor_id=s.setor_id, tipo="situacao",
        situacao_anterior=anterior, situacao_nova=payload.situacao,
        motivo=payload.motivo, ator_id=sessao.get("identidade_id"), horario=_agora(),
    ))
    await registrar_auditoria(db, sessao["username"], "NEGOCIO_CLINICO", "ALTERAR_SITUACAO_SOLICITACAO", f"solicitacao:{s.id}",
                              dados_anteriores={"situacao": anterior}, dados_novos={"situacao": payload.situacao}, ip_origem=_ip(request))
    await db.commit()
    return await obter_solicitacao(solicitacao_id, sessao, db)


@router.post("/pendencias/{pendencia_id}/resolver", response_model=PendenciaResponse)
async def resolver_pendencia(
    pendencia_id: int,
    payload: ResolverPendenciaRequest,
    request: Request,
    sessao: dict = Depends(exigir_capacidade("fila.operar")),
    db: AsyncSession = Depends(get_app_db_session),
):
    p = await db.get(PendenciaSolicitacao, pendencia_id)
    if not p:
        raise HTTPException(status_code=404, detail="Pendência não encontrada.")
    s = await db.get(Solicitacao, p.solicitacao_id)
    if not s:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")
    exigir_setor_do_recurso(sessao, s.setor_id)
    if p.resolvida:
        raise HTTPException(status_code=409, detail="Pendência já resolvida.")
    p.resolvida = True
    p.decisao = payload.decisao.strip()
    p.resolvido_por = sessao.get("identidade_id")
    p.resolvido_em = _agora()
    db.add(MovimentacaoFila(
        solicitacao_id=s.id, setor_id=s.setor_id, tipo="pendencia",
        ator_id=sessao.get("identidade_id"), motivo=p.decisao,
        dados={"pendencia_id": p.id, "tipo": p.tipo}, horario=_agora(),
    ))
    await registrar_auditoria(db, sessao["username"], "NEGOCIO_CLINICO", "RESOLVER_PENDENCIA", f"pendencia:{p.id}",
                              dados_novos={"decisao": p.decisao, "tipo": p.tipo}, ip_origem=_ip(request))
    await db.commit()
    await db.refresh(p)
    return p
