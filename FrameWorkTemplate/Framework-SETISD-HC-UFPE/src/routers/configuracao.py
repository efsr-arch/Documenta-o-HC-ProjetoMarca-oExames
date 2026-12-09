"""Rotas F07.4: catálogo de preparos versionado por setor e prioridade."""

from datetime import datetime, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.permissions import exigir_capacidade, exigir_setor_do_recurso
from ..helpers.audit_helper import registrar_auditoria
from ..models.acesso import Identidade
from ..models.configuracao import EventoConfiguracao, PreparoCatalogo, PreparoVersao, PrioridadeVersao
from ..resources.database import get_app_db_session, atualizar_por_revisao
from ..schemas.configuracao import (
    CadastrarExameRequest, ComandoPreparoRequest, PublicarPrioridadeRequest, SalvarRascunhoRequest,
)

router = APIRouter(prefix="/api/configuracao", tags=["Configuração"])

TRANSICOES = {
    "solicitar_validacao": ("rascunho", "aguardando"),
    "autorizar_sinteticamente": ("aguardando", "autorizada"),
    "publicar": ("autorizada", "vigente"),
    "desativar": ("vigente", "desativada"),
}


def _chave(sistema: str, codigo: str, contexto: Optional[str]) -> str:
    import json
    return json.dumps([sistema, codigo] if not contexto else [sistema, codigo, contexto])


def _parse_chave(chave: str):
    import json
    try:
        v = json.loads(chave)
        if isinstance(v, list) and len(v) in (2, 3):
            return v[0], v[1], (v[2] if len(v) == 3 else None)
    except Exception:
        pass
    raise HTTPException(status_code=400, detail="Chave de preparo inválida.")


def _dump_preparo(v: PreparoVersao | None):
    if not v:
        return None
    return {
        "id": v.id, "numero": v.numero, "tipo": v.tipo, "estado": v.estado,
        "instrucoes": v.instrucoes, "recomendacoes": v.recomendacoes,
        "fonte": v.fonte, "validacao": v.validacao, "autoraId": v.autora_id,
        "motivo": v.motivo, "revisao": v.revisao,
        "criadaEm": v.criada_em.isoformat() if v.criada_em else None,
        "alteradoEm": v.alterado_em.isoformat() if v.alterado_em else None,
        "alteradoPor": v.alterado_por, "autorizadaEm": v.autorizada_em.isoformat() if v.autorizada_em else None,
        "autorizadaPor": v.autorizada_por, "publicadaEm": v.publicada_em.isoformat() if v.publicada_em else None,
        "catalogoId": v.catalogo_id, "setorId": v.setor_id,
    }


async def _obter_catalogo(db: AsyncSession, chave: str) -> PreparoCatalogo:
    cat = (await db.execute(select(PreparoCatalogo).where(PreparoCatalogo.chave == chave))).scalar_one_or_none()
    if not cat:
        sistema, codigo, contexto = _parse_chave(chave)
        # catálogo pode não existir ainda; erro de negócio
        raise HTTPException(status_code=404, detail="Exame não encontrado.")
    return cat


async def _versoes(db: AsyncSession, catalogo_id: int, setor_id: str):
    res = await db.execute(
        select(PreparoVersao).where(PreparoVersao.catalogo_id == catalogo_id, PreparoVersao.setor_id == setor_id).order_by(PreparoVersao.numero)
    )
    return list(res.scalars().all())


async def _evento(db: AsyncSession, *, tipo: str, setor_id: str, chave: Optional[str], acao: str, ator_id: str, motivo: str, anterior, novo):
    db.add(EventoConfiguracao(id=str(uuid.uuid4()), tipo=tipo, setor_id=setor_id, chave=chave, acao=acao,
                             ator_id=ator_id, motivo=motivo, anterior=anterior, novo=novo, horario=datetime.now(timezone.utc)))


@router.get("/preparos")
async def listar_preparos(
    setor_id: str = Query(...),
    busca: str = Query(""),
    situacao: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_app_db_session),
    sessao: dict = Depends(exigir_capacidade("preparo.configurar")),
):
    exigir_setor_do_recurso(sessao, setor_id)
    termo = (busca or "").strip().lower()
    cats = (await db.execute(select(PreparoCatalogo).order_by(PreparoCatalogo.nome_exame))).scalars().all()
    itens = []
    for c in cats:
        alvo = f"{c.codigo} {c.nome_exame}".lower()
        if termo and termo not in alvo:
            continue
        versoes = await _versoes(db, c.id, setor_id)
        vigente = next((v for v in versoes if v.estado == "vigente"), None)
        ultima = versoes[-1] if versoes else None
        sit = ultima.estado if ultima else "sem_preparo"
        if situacao:
            if situacao == "sem_preparo" and vigente:
                continue
            if situacao == "vigente" and not vigente:
                continue
            if situacao not in ("sem_preparo", "vigente") and situacao != sit:
                continue
        itens.append({
            "chave": c.chave, "sistema": c.sistema, "codigo": c.codigo, "nomeExame": c.nome_exame,
            "contexto": c.contexto, "cadastro": "semente",
            "situacao": sit,
            "vigente": _dump_preparo(vigente),
            "ultima": _dump_preparo(ultima),
        })
    return {"setorId": setor_id, "itens": itens}


@router.get("/preparos/vigente")
async def obter_preparo_vigente(
    setor_id: str = Query(...),
    chave: str = Query(...),
    db: AsyncSession = Depends(get_app_db_session),
    sessao: dict = Depends(exigir_capacidade("preparo.copiar", "preparo.configurar")),
):
    exigir_setor_do_recurso(sessao, setor_id)
    c = (await db.execute(select(PreparoCatalogo).where(PreparoCatalogo.chave == chave))).scalar_one_or_none()
    if not c:
        return {"vigente": None}
    vigente = (await db.execute(select(PreparoVersao).where(PreparoVersao.catalogo_id==c.id, PreparoVersao.setor_id==setor_id, PreparoVersao.estado=='vigente').order_by(PreparoVersao.numero.desc()))).scalars().first()
    return {"vigente": _dump_preparo(vigente), "exame": {"chave":c.chave,"sistema":c.sistema,"codigo":c.codigo,"nomeExame":c.nome_exame,"contexto":c.contexto}}

@router.get("/preparos/detalhe")
async def detalhar_preparo(
    setor_id: str = Query(...),
    chave: str = Query(...),
    db: AsyncSession = Depends(get_app_db_session),
    sessao: dict = Depends(exigir_capacidade("preparo.configurar")),
):
    exigir_setor_do_recurso(sessao, setor_id)
    c = await _obter_catalogo(db, chave)
    versoes = await _versoes(db, c.id, setor_id)
    revisao = versoes[-1].revisao if versoes else 1
    # revisao do registro = max revisao observado; usamos max(revisao) como controle otimista agregado
    revisao_registro = max((v.revisao for v in versoes), default=1)
    eventos = (await db.execute(
        select(EventoConfiguracao).where(EventoConfiguracao.tipo == "preparo", EventoConfiguracao.setor_id == setor_id, EventoConfiguracao.chave == chave).order_by(EventoConfiguracao.horario.desc()).limit(50)
    )).scalars().all()
    return {
        "exame": {"chave": c.chave, "sistema": c.sistema, "codigo": c.codigo, "nomeExame": c.nome_exame, "contexto": c.contexto},
        "setorId": setor_id,
        "revisao": revisao_registro,
        "versoes": [_dump_preparo(v) for v in versoes],
        "eventos": [{
            "id": e.id, "chave": e.chave, "setorId": e.setor_id, "acao": e.acao, "atorId": e.ator_id,
            "horario": e.horario.isoformat() if e.horario else None, "motivo": e.motivo,
            "anterior": e.anterior or [], "novo": e.novo or [],
        } for e in eventos],
    }


@router.post("/preparos/exames", status_code=201)
async def cadastrar_exame(
    payload: CadastrarExameRequest,
    db: AsyncSession = Depends(get_app_db_session),
    sessao: dict = Depends(exigir_capacidade("preparo.configurar")),
):
    setor_id = sessao.get("setor_id")
    if not setor_id:
        raise HTTPException(status_code=403, detail="Acesso não autorizado.")
    chave = _chave(payload.sistema, payload.codigo.strip(), payload.contexto.strip() if payload.contexto else None)
    existente = (await db.execute(select(PreparoCatalogo).where(PreparoCatalogo.chave == chave))).scalar_one_or_none()
    if existente:
        if existente.nome_exame != payload.nome_exame.strip():
            raise HTTPException(status_code=409, detail="Este código, origem e contexto já estão associados a outro nome.")
        return {"chave": chave}


@router.post("/preparos/rascunho")
async def salvar_rascunho(
    payload: SalvarRascunhoRequest,
    db: AsyncSession = Depends(get_app_db_session),
    sessao: dict = Depends(exigir_capacidade("preparo.configurar")),
):
    exigir_setor_do_recurso(sessao, payload.setor_id)
    c = await _obter_catalogo(db, payload.chave)
    versoes = await _versoes(db, c.id, payload.setor_id)
    revisao_registro = max((v.revisao for v in versoes), default=1)
    if revisao_registro != payload.revisao:
        raise HTTPException(status_code=409, detail="A revisão mudou. Confira o preparo novamente.")
    ultima = versoes[-1] if versoes else None
    if ultima and ultima.estado in ("rascunho","aguardando","autorizada","vigente") \
       and ultima.instrucoes == payload.texto and ultima.tipo == payload.tipo \
       and ultima.fonte.strip() == payload.fonte.strip() and (ultima.recomendacoes or None) == (payload.recomendacoes or None):
        raise HTTPException(status_code=409, detail="Já existe uma versão idêntica para este exame.")
    agora = datetime.now(timezone.utc)
    ator = sessao["identidade_id"]
    # se última é rascunho, substitui (com revisão otimista por id)
    if ultima and ultima.estado == "rascunho":
        if await atualizar_por_revisao(db, PreparoVersao, int(ultima.id), int(ultima.revisao), {
            "tipo": payload.tipo, "instrucoes": payload.texto,
            "recomendacoes": payload.recomendacoes or None, "fonte": payload.fonte.strip(),
            "motivo": payload.motivo.strip(), "alterado_em": agora, "alterado_por": ator,
        }) is None:
            raise HTTPException(status_code=409, detail="A revisão mudou. Confira o preparo novamente.")
        acao = "salvar_rascunho"
        anterior = [_dump_preparo(ultima)]
        # re-read
        nova = (await db.execute(select(PreparoVersao).where(PreparoVersao.id == ultima.id))).scalar_one()
        novo = [_dump_preparo(nova)]
    else:
        # touch ultima para controle otimista quando cria nova versão
        if ultima:
            if await atualizar_por_revisao(db, PreparoVersao, int(ultima.id), int(ultima.revisao), {"alterado_em": agora, "alterado_por": ator}) is None:
                raise HTTPException(status_code=409, detail="A revisão mudou. Confira o preparo novamente.")
            ultima = (await db.execute(select(PreparoVersao).where(PreparoVersao.id == ultima.id))).scalar_one()
        numero = (ultima.numero if ultima else 0) + 1
        v = PreparoVersao(catalogo_id=c.id, setor_id=payload.setor_id, numero=numero, tipo=payload.tipo,
                          estado="rascunho", instrucoes=payload.texto, recomendacoes=payload.recomendacoes or None,
                          fonte=payload.fonte.strip(), validacao="demonstrativo", autora_id=ator,
                          motivo=payload.motivo.strip(), revisao=1, criada_em=agora, alterado_em=agora, alterado_por=ator)
        db.add(v)
        await db.flush()
        acao = "salvar_rascunho"
        anterior = [_dump_preparo(ultima)] if ultima else []
        novo = [_dump_preparo(v)]
    await _evento(db, tipo="preparo", setor_id=payload.setor_id, chave=payload.chave, acao=acao,
                  ator_id=ator, motivo=payload.motivo.strip(), anterior=anterior, novo=novo)
    await registrar_auditoria(db, usuario=sessao["username"], categoria="NEGOCIO", acao="PREPARO_RASCUNHO_SALVAR",
        recurso=f"preparo:{payload.chave}", dados_novos={"setor_id": payload.setor_id, "chave": payload.chave, "acao": acao})
    return {"ok": True}


@router.post("/preparos/comando")
async def comando_preparo(
    payload: ComandoPreparoRequest,
    db: AsyncSession = Depends(get_app_db_session),
    sessao: dict = Depends(exigir_capacidade("preparo.configurar")),
):
    exigir_setor_do_recurso(sessao, payload.setor_id)
    trans = TRANSICOES.get(payload.acao)
    if not trans:
        raise HTTPException(status_code=400, detail="Ação inválida.")
    c = await _obter_catalogo(db, payload.chave)
    versoes = await _versoes(db, c.id, payload.setor_id)
    revisao_registro = max((v.revisao for v in versoes), default=1)
    if revisao_registro != payload.revisao:
        raise HTTPException(status_code=409, detail="A revisão mudou. Confira o preparo novamente.")
    alvo = next((v for v in versoes if int(v.id) == int(payload.versao_id)), None)
    if not alvo or alvo.estado != trans[0]:
        raise HTTPException(status_code=409, detail="O estado do preparo mudou. Confira novamente.")
    agora = datetime.now(timezone.utc)
    ator = sessao["identidade_id"]
    anteriores = []
    novos = []
    # publicar: desativar vigente atual
    if payload.acao == "publicar":
        vigente = next((v for v in versoes if v.estado == "vigente" and v.id != alvo.id), None)
        if vigente:
            anteriores.append(_dump_preparo(vigente))
            if await atualizar_por_revisao(db, PreparoVersao, int(vigente.id), int(vigente.revisao), {
                "estado": "desativada", "alterado_em": agora, "alterado_por": ator,
            }) is None:
                raise HTTPException(status_code=409, detail="A revisão mudou. Confira o preparo novamente.")
            vig_novo = (await db.execute(select(PreparoVersao).where(PreparoVersao.id == vigente.id))).scalar_one()
            novos.append(_dump_preparo(vig_novo))
    anteriores.append(_dump_preparo(alvo))
    campos = {"estado": trans[1], "alterado_em": agora, "alterado_por": ator, "motivo": payload.motivo.strip()}
    if payload.acao == "autorizar_sinteticamente":
        campos.update({"autorizada_em": agora, "autorizada_por": ator, "validacao": "demonstrativo"})
    if payload.acao == "publicar":
        campos.update({"publicada_em": agora})
    if await atualizar_por_revisao(db, PreparoVersao, int(alvo.id), int(alvo.revisao), campos) is None:
        raise HTTPException(status_code=409, detail="A revisão mudou. Confira o preparo novamente.")
    alvo_novo = (await db.execute(select(PreparoVersao).where(PreparoVersao.id == alvo.id))).scalar_one()
    novos.append(_dump_preparo(alvo_novo))
    await _evento(db, tipo="preparo", setor_id=payload.setor_id, chave=payload.chave, acao=payload.acao,
                  ator_id=ator, motivo=payload.motivo.strip(), anterior=anteriores, novo=novos)
    await registrar_auditoria(db, usuario=sessao["username"], categoria="NEGOCIO", acao="PREPARO_COMANDO",
        recurso=f"preparo:{payload.chave}", dados_novos={"acao": payload.acao, "versao_id": payload.versao_id, "setor_id": payload.setor_id})
    return {"ok": True}
    db.add(PreparoCatalogo(chave=chave, sistema=payload.sistema, codigo=payload.codigo.strip(),
                           contexto=(payload.contexto.strip() if payload.contexto else None), nome_exame=payload.nome_exame.strip()))
    await db.flush()
    await registrar_auditoria(db, usuario=sessao["username"], categoria="NEGOCIO", acao="PREPARO_CATALOGO_CRIAR",
        recurso=f"preparo_catalogo:{chave}", dados_novos={"chave": chave, "nome_exame": payload.nome_exame, "setor_id": setor_id})
    return {"chave": chave}


@router.post("/preparos/rascunho")
async def salvar_rascunho(
    payload: SalvarRascunhoRequest,
    db: AsyncSession = Depends(get_app_db_session),
    sessao: dict = Depends(exigir_capacidade("preparo.configurar")),
):
    exigir_setor_do_recurso(sessao, payload.setor_id)
    c = await _obter_catalogo(db, payload.chave)
    versoes = await _versoes(db, c.id, payload.setor_id)
    revisao_registro = max((v.revisao for v in versoes), default=1)
    if revisao_registro != payload.revisao:
        raise HTTPException(status_code=409, detail="A revisão mudou. Confira o preparo novamente.")
    ultima = versoes[-1] if versoes else None
    if ultima and ultima.estado in ("rascunho","aguardando","autorizada","vigente") \
       and ultima.instrucoes == payload.texto and ultima.tipo == payload.tipo \
       and ultima.fonte.strip() == payload.fonte.strip() and (ultima.recomendacoes or None) == (payload.recomendacoes or None):
        raise HTTPException(status_code=409, detail="Já existe uma versão idêntica para este exame.")
    agora = datetime.now(timezone.utc)
    ator = sessao["identidade_id"]
    # se última é rascunho, substitui (com revisão otimista por id)
    if ultima and ultima.estado == "rascunho":
        if await atualizar_por_revisao(db, PreparoVersao, int(ultima.id), int(ultima.revisao), {
            "tipo": payload.tipo, "instrucoes": payload.texto,
            "recomendacoes": payload.recomendacoes or None, "fonte": payload.fonte.strip(),
            "motivo": payload.motivo.strip(), "alterado_em": agora, "alterado_por": ator,
        }) is None:
            raise HTTPException(status_code=409, detail="A revisão mudou. Confira o preparo novamente.")
        acao = "salvar_rascunho"
        anterior = [_dump_preparo(ultima)]
        # re-read
        nova = (await db.execute(select(PreparoVersao).where(PreparoVersao.id == ultima.id))).scalar_one()
        novo = [_dump_preparo(nova)]
    else:
        # touch ultima para controle otimista quando cria nova versão
        if ultima:
            if await atualizar_por_revisao(db, PreparoVersao, int(ultima.id), int(ultima.revisao), {"alterado_em": agora, "alterado_por": ator}) is None:
                raise HTTPException(status_code=409, detail="A revisão mudou. Confira o preparo novamente.")
            ultima = (await db.execute(select(PreparoVersao).where(PreparoVersao.id == ultima.id))).scalar_one()
        numero = (ultima.numero if ultima else 0) + 1
        v = PreparoVersao(catalogo_id=c.id, setor_id=payload.setor_id, numero=numero, tipo=payload.tipo,
                          estado="rascunho", instrucoes=payload.texto, recomendacoes=payload.recomendacoes or None,
                          fonte=payload.fonte.strip(), validacao="demonstrativo", autora_id=ator,
                          motivo=payload.motivo.strip(), revisao=1, criada_em=agora, alterado_em=agora, alterado_por=ator)
        db.add(v)
        await db.flush()
        acao = "salvar_rascunho"
        anterior = [_dump_preparo(ultima)] if ultima else []
        novo = [_dump_preparo(v)]
    await _evento(db, tipo="preparo", setor_id=payload.setor_id, chave=payload.chave, acao=acao,
                  ator_id=ator, motivo=payload.motivo.strip(), anterior=anterior, novo=novo)
    await registrar_auditoria(db, usuario=sessao["username"], categoria="NEGOCIO", acao="PREPARO_RASCUNHO_SALVAR",
        recurso=f"preparo:{payload.chave}", dados_novos={"setor_id": payload.setor_id, "chave": payload.chave, "acao": acao})
    return {"ok": True}


@router.post("/preparos/comando")
async def comando_preparo(
    payload: ComandoPreparoRequest,
    db: AsyncSession = Depends(get_app_db_session),
    sessao: dict = Depends(exigir_capacidade("preparo.configurar")),
):
    exigir_setor_do_recurso(sessao, payload.setor_id)
    trans = TRANSICOES.get(payload.acao)
    if not trans:
        raise HTTPException(status_code=400, detail="Ação inválida.")
    c = await _obter_catalogo(db, payload.chave)
    versoes = await _versoes(db, c.id, payload.setor_id)
    revisao_registro = max((v.revisao for v in versoes), default=1)
    if revisao_registro != payload.revisao:
        raise HTTPException(status_code=409, detail="A revisão mudou. Confira o preparo novamente.")
    alvo = next((v for v in versoes if int(v.id) == int(payload.versao_id)), None)
    if not alvo or alvo.estado != trans[0]:
        raise HTTPException(status_code=409, detail="O estado do preparo mudou. Confira novamente.")
    agora = datetime.now(timezone.utc)
    ator = sessao["identidade_id"]
    anteriores = []
    novos = []
    # publicar: desativar vigente atual
    if payload.acao == "publicar":
        vigente = next((v for v in versoes if v.estado == "vigente" and v.id != alvo.id), None)
        if vigente:
            anteriores.append(_dump_preparo(vigente))
            if await atualizar_por_revisao(db, PreparoVersao, int(vigente.id), int(vigente.revisao), {
                "estado": "desativada", "alterado_em": agora, "alterado_por": ator,
            }) is None:
                raise HTTPException(status_code=409, detail="A revisão mudou. Confira o preparo novamente.")
            vig_novo = (await db.execute(select(PreparoVersao).where(PreparoVersao.id == vigente.id))).scalar_one()
            novos.append(_dump_preparo(vig_novo))
    anteriores.append(_dump_preparo(alvo))
    campos = {"estado": trans[1], "alterado_em": agora, "alterado_por": ator, "motivo": payload.motivo.strip()}
    if payload.acao == "autorizar_sinteticamente":
        campos.update({"autorizada_em": agora, "autorizada_por": ator, "validacao": "demonstrativo"})
    if payload.acao == "publicar":
        campos.update({"publicada_em": agora})
    if await atualizar_por_revisao(db, PreparoVersao, int(alvo.id), int(alvo.revisao), campos) is None:
        raise HTTPException(status_code=409, detail="A revisão mudou. Confira o preparo novamente.")
    alvo_novo = (await db.execute(select(PreparoVersao).where(PreparoVersao.id == alvo.id))).scalar_one()
    novos.append(_dump_preparo(alvo_novo))
    await _evento(db, tipo="preparo", setor_id=payload.setor_id, chave=payload.chave, acao=payload.acao,
                  ator_id=ator, motivo=payload.motivo.strip(), anterior=anteriores, novo=novos)
    await registrar_auditoria(db, usuario=sessao["username"], categoria="NEGOCIO", acao="PREPARO_COMANDO",
        recurso=f"preparo:{payload.chave}", dados_novos={"acao": payload.acao, "versao_id": payload.versao_id, "setor_id": payload.setor_id})
    return {"ok": True}


@router.get("/prioridade")
async def obter_prioridade(
    setor_id: str = Query(...),
    db: AsyncSession = Depends(get_app_db_session),
    sessao: dict = Depends(exigir_capacidade("prioridade.configurar")),
):
    exigir_setor_do_recurso(sessao, setor_id)
    res = await db.execute(select(PrioridadeVersao).where(PrioridadeVersao.setor_id == setor_id).order_by(PrioridadeVersao.versao.desc()))
    versoes = list(res.scalars().all())
    def dump(v: PrioridadeVersao):
        return {"id": v.id, "setorId": v.setor_id, "versao": v.versao, "revisao": v.revisao,
                "pesos": {"sid": v.peso_sid, "localizacao": v.peso_localizacao, "especialidade": v.peso_especialidade},
                "regras": v.regras, "autoraId": v.autora_id,
                "publicadaEm": v.publicada_em.isoformat() if v.publicada_em else None,
                "motivo": v.motivo, "situacao": v.situacao}
    vigente = next((v for v in versoes if v.situacao == "vigente"), None)
    historico = [v for v in versoes if v.situacao != "vigente"]
    eventos = (await db.execute(select(EventoConfiguracao).where(EventoConfiguracao.tipo=="prioridade", EventoConfiguracao.setor_id==setor_id).order_by(EventoConfiguracao.horario.desc()).limit(50))).scalars().all()
    return {
        "setorId": setor_id,
        "vigente": dump(vigente) if vigente else None,
        "historico": [dump(v) for v in historico],
        "eventos": [{"id":e.id,"acao":e.acao,"atorId":e.ator_id,"horario":e.horario.isoformat() if e.horario else None,"motivo":e.motivo,"anterior":e.anterior,"novo":e.novo} for e in eventos],
    }


@router.post("/prioridade/publicar")
async def publicar_prioridade(
    payload: PublicarPrioridadeRequest,
    db: AsyncSession = Depends(get_app_db_session),
    sessao: dict = Depends(exigir_capacidade("prioridade.configurar")),
):
    exigir_setor_do_recurso(sessao, payload.setor_id)
    if payload.peso_sid + payload.peso_localizacao + payload.peso_especialidade != 100:
        raise HTTPException(status_code=400, detail="Os pesos devem somar 100%.")
    if not payload.confirmada:
        raise HTTPException(status_code=400, detail="Confirme a simulação antes de publicar.")
    res = await db.execute(select(PrioridadeVersao).where(PrioridadeVersao.setor_id == payload.setor_id).order_by(PrioridadeVersao.versao.desc()))
    versoes = list(res.scalars().all())
    vigente = next((v for v in versoes if v.situacao == "vigente"), None)
    if vigente and vigente.revisao != payload.revisao:
        raise HTTPException(status_code=409, detail="A revisão mudou. Confira a prioridade novamente.")
    agora = datetime.now(timezone.utc)
    ator = sessao["identidade_id"]
    anteriores = []
    novos = []
    if vigente:
        anteriores.append({"id":vigente.id,"versao":vigente.versao,"situacao":vigente.situacao,"pesos":{"sid":vigente.peso_sid,"localizacao":vigente.peso_localizacao,"especialidade":vigente.peso_especialidade}})
        if await atualizar_por_revisao(db, PrioridadeVersao, int(vigente.id), int(vigente.revisao), {"situacao":"anterior"}) is None:
            raise HTTPException(status_code=409, detail="A revisão mudou. Confira a prioridade novamente.")
        vig_n = (await db.execute(select(PrioridadeVersao).where(PrioridadeVersao.id==vigente.id))).scalar_one()
        novos.append({"id":vig_n.id,"versao":vig_n.versao,"situacao":vig_n.situacao})
    nova_versao = (vigente.versao if vigente else 0) + 1
    v = PrioridadeVersao(setor_id=payload.setor_id, versao=nova_versao, revisao=1,
                         peso_sid=payload.peso_sid, peso_localizacao=payload.peso_localizacao, peso_especialidade=payload.peso_especialidade,
                         regras="Prioridade = (SID*peso SID + Localização*peso Localização + Especialidade*peso Especialidade) / 100",
                         autora_id=ator, publicada_em=agora, motivo=payload.motivo.strip(), situacao="vigente")
    db.add(v); await db.flush()
    novos.append({"id":v.id,"versao":v.versao,"situacao":v.situacao,"pesos":{"sid":v.peso_sid,"localizacao":v.peso_localizacao,"especialidade":v.peso_especialidade}})
    await _evento(db, tipo="prioridade", setor_id=payload.setor_id, chave=None, acao="publicar_prioridade",
                  ator_id=ator, motivo=payload.motivo.strip(), anterior=anteriores, novo=novos)
    await registrar_auditoria(db, usuario=sessao["username"], categoria="NEGOCIO", acao="PRIORIDADE_PUBLICAR",
        recurso=f"prioridade:{payload.setor_id}", dados_novos={"versao": nova_versao, "pesos":[payload.peso_sid,payload.peso_localizacao,payload.peso_especialidade]})
    return {"ok": True, "versao": nova_versao}
