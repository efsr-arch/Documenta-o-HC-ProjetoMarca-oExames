"""Regras de negócio de Confirmação do Paciente, Painel AGHU e Acompanhamento."""

from datetime import datetime, timezone
from typing import List, Optional
from fastapi import HTTPException, status

from sqlalchemy import select

from ..helpers.audit_helper import registrar_auditoria
from ..models.acompanhamento import (
    AcompanhamentoExame,
    AgendamentoExame,
    ContatoPaciente,
    EventoAcompanhamento,
)
from ..models.fila import ItemSolicitacao, Solicitacao
from ..models.configuracao import PreparoCatalogo, PreparoVersao
from ..providers.implementations.acompanhamento_sqlite_provider import (
    AcompanhamentoSqliteProvider,
)
from ..schemas.acompanhamento import (
    AcompanhamentoDetalheResponse,
    AcompanhamentoResumoResponse,
    AgendamentoResponse,
    CancelarOuReagendarRequest,
    ConfirmarPacienteRequest,
    ContatoResponse,
    EventoResponse,
    GarantirAcompanhamentoRequest,
    PreparoResponse,
    RegistrarAghuRequest,
    RegistrarContatoRequest,
    RegistrarDesfechoRequest,
    RegistrarPreparoRequest,
)


STATUS_PERMITIDOS_CONTATO = {"PENDENTE", "EM_ANALISE", "CONTATO_EM_ANDAMENTO"}
STATUS_PERMITIDOS_CONFIRMACAO = {"PENDENTE", "EM_ANALISE", "CONTATO_EM_ANDAMENTO"}
STATUS_PERMITIDOS_CANCELAMENTO = {
    "PENDENTE",
    "EM_ANALISE",
    "CONTATO_EM_ANDAMENTO",
    "CONFIRMADO_PACIENTE",
    "AGENDADO_AGHU",
}
STATUS_PERMITIDOS_REAGENDAMENTO = {"CONFIRMADO_PACIENTE", "AGENDADO_AGHU"}

ROTULOS_CANAL = {
    "WHATSAPP_INSTITUCIONAL": "WhatsApp institucional",
    "TELEFONE": "Telefone",
    "PRESENCIAL": "Presencial",
}

ROTULOS_RESULTADO_CONTATO = {
    "ACEITE": "Aceite do paciente",
    "RECUSA": "Recusa do paciente",
    "SEM_RESPOSTA": "Sem resposta",
    "OUTRA_DATA": "Solicitou outra data",
    "INDISPONIVEL": "Contato indisponível",
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _nome_usuario(current_user: dict) -> str:
    display = current_user.get("displayName")
    if isinstance(display, list) and display:
        return str(display[0])
    if isinstance(display, str) and display.strip():
        return display.strip()
    return str(current_user.get("sub") or current_user.get("username") or "usuario")


def _status_inicial(situacao: Optional[str]) -> str:
    if situacao and situacao.strip().lower() == "em análise":
        return "EM_ANALISE"
    return "PENDENTE"


def _validar_versao(registro: AcompanhamentoExame, versao_informada: Optional[int]) -> None:
    if versao_informada is not None and registro.versao != versao_informada:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Este exame foi atualizado em outra tela ou por outra profissional. "
                "Recarregue os dados antes de tentar novamente."
            ),
        )


def _obter_agendamento_ativo(registro: AcompanhamentoExame) -> Optional[AgendamentoExame]:
    for agendamento in registro.agendamentos:
        if agendamento.ativo:
            return agendamento
    return None


async def _buscar_preparo_vigente_f07(provider: AcompanhamentoSqliteProvider, registro: AcompanhamentoExame, setor_id: str | None):
    if provider.escopo_demo or not setor_id or not registro.exame_codigo:
        return None
    chave = f'["AGHU", "{registro.exame_codigo}"]' if registro.exame_codigo else None
    # tenta chave JSON exata; fallback por codigo
    cat = None
    if chave:
        cat = (await provider.session.execute(select(PreparoCatalogo).where(PreparoCatalogo.chave == chave))).scalar_one_or_none()
    if not cat:
        cat = (await provider.session.execute(select(PreparoCatalogo).where(PreparoCatalogo.codigo == registro.exame_codigo, PreparoCatalogo.sistema == 'AGHU'))).scalars().first()
    if not cat:
        return None
    v = (await provider.session.execute(
        select(PreparoVersao).where(PreparoVersao.catalogo_id == cat.id, PreparoVersao.setor_id == setor_id, PreparoVersao.estado == 'vigente')
        .order_by(PreparoVersao.numero.desc())
    )).scalars().first()
    if not v:
        return None
    # adapta para PreparoResponse esperado
    from types import SimpleNamespace
    return SimpleNamespace(id=v.id, exame_chave=cat.codigo, exame_nome=cat.nome_exame, versao=v.numero,
                           titulo=f"Preparo - {cat.nome_exame}", instrucoes=v.instrucoes,
                           demonstrativo=(v.validacao != 'oficial'), ativo=True, updated_at=v.alterado_em or v.criada_em)

async def _montar_detalhe(
    provider: AcompanhamentoSqliteProvider, registro: AcompanhamentoExame, setor_id: str | None = None
) -> AcompanhamentoDetalheResponse:
    agendamento_ativo = _obter_agendamento_ativo(registro)
    agendamentos_anteriores = [ag for ag in registro.agendamentos if not ag.ativo]
    preparo = None
    if not provider.escopo_demo:
        sid = setor_id
        if not sid and registro.item_solicitacao_id:
            row = (await provider.session.execute(
                select(Solicitacao.setor_id).join(ItemSolicitacao, ItemSolicitacao.solicitacao_id == Solicitacao.id)
                .where(ItemSolicitacao.id == registro.item_solicitacao_id)
            )).first()
            sid = row[0] if row else None
        preparo = await _buscar_preparo_vigente_f07(provider, registro, sid)
        if not preparo:
            preparo = await provider.buscar_preparo_para_exame(registro.exame_nome, registro.exame_codigo)
    return AcompanhamentoDetalheResponse(
        acompanhamento=AcompanhamentoResumoResponse.model_validate(registro),
        agendamento_ativo=(
            AgendamentoResponse.model_validate(agendamento_ativo)
            if agendamento_ativo
            else None
        ),
        agendamentos_anteriores=[
            AgendamentoResponse.model_validate(ag) for ag in agendamentos_anteriores
        ],
        contatos=[ContatoResponse.model_validate(c) for c in registro.contatos],
        preparo_sugerido=(
            PreparoResponse.model_validate(preparo) if preparo else None
        ),
        eventos=[EventoResponse.model_validate(e) for e in registro.eventos],
    )


async def _obter_ou_404(
    provider: AcompanhamentoSqliteProvider, acompanhamento_id: int
) -> AcompanhamentoExame:
    registro = await provider.buscar_por_id(acompanhamento_id)
    if not registro:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Acompanhamento de exame não encontrado.",
        )
    return registro


async def listar_acompanhamentos(
    provider: AcompanhamentoSqliteProvider,
) -> List[AcompanhamentoResumoResponse]:
    """Lista os acompanhamentos persistidos para sincronização com a fila."""
    registros = await provider.listar_acompanhamentos()
    return [AcompanhamentoResumoResponse.model_validate(r) for r in registros]


async def listar_preparos(
    provider: AcompanhamentoSqliteProvider,
) -> List[PreparoResponse]:
    """Lista os preparos ativos disponíveis no catálogo local."""
    if provider.escopo_demo:
        return []
    preparos = await provider.listar_preparos()
    return [PreparoResponse.model_validate(p) for p in preparos]


async def garantir_acompanhamento(
    payload: GarantirAcompanhamentoRequest,
    provider: AcompanhamentoSqliteProvider,
    current_user: dict,
    ip_origem: Optional[str],
) -> AcompanhamentoDetalheResponse:
    """Garante de forma idempotente o registro de acompanhamento para o item."""
    # F07.5: quando informado item_solicitacao_id, valida vínculo e escopo do setor antes de criar/vincular.
    if payload.item_solicitacao_id:
        item = (await provider.session.execute(
            select(ItemSolicitacao, Solicitacao)
            .join(Solicitacao, Solicitacao.id == ItemSolicitacao.solicitacao_id)
            .where(ItemSolicitacao.id == payload.item_solicitacao_id)
        )).first()
        if not item:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item de solicitação não encontrado.")
        _item_obj, solicitacao_obj = item
        if str(solicitacao_obj.id) != str(payload.solicitacao_id):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Item não pertence à solicitação informada.")
        setor_sessao = current_user.get("setor_id")
        perfil = current_user.get("perfil")
        if not current_user.get("escopo_demo") and perfil != "administrador" and setor_sessao and solicitacao_obj.setor_id != setor_sessao:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso não autorizado.")

    existente = await provider.buscar_por_item_key(payload.item_key)
    if not existente and payload.item_solicitacao_id:
        existente = await provider.buscar_por_item_solicitacao_id(payload.item_solicitacao_id)
    if existente:
        if payload.item_solicitacao_id and not existente.item_solicitacao_id:
            existente.item_solicitacao_id = payload.item_solicitacao_id
            existente.versao += 1
            existente.updated_at = _utcnow()
            await provider.salvar()
            existente = await _obter_ou_404(provider, existente.id)
        return await _montar_detalhe(provider, existente)

    usuario = _nome_usuario(current_user)
    status_inicial = _status_inicial(payload.situacao_inicial)

    novo = AcompanhamentoExame(
        item_key=provider.chave_armazenada(payload.item_key),
        item_solicitacao_id=payload.item_solicitacao_id,
        solicitacao_id=payload.solicitacao_id,
        codigo_externo=payload.codigo_externo,
        paciente=payload.paciente,
        prontuario=payload.prontuario,
        exame_codigo=payload.exame_codigo,
        exame_nome=payload.exame_nome,
        clinica=payload.clinica,
        unidade_solicitante=payload.unidade_solicitante,
        data_solicitacao=payload.data_solicitacao,
        responsavel=payload.responsavel or "Não atribuído",
        status=status_inicial,
        versao=1,
    )
    await provider.criar_acompanhamento(novo)
    await provider.adicionar_evento(
        EventoAcompanhamento(
            acompanhamento_id=novo.id,
            tipo_evento="ACOMPANHAMENTO_INICIADO",
            descricao="Acompanhamento operacional aberto para o exame.",
            status_anterior=None,
            status_novo=status_inicial,
            usuario=usuario,
        )
    )
    await registrar_auditoria(
        db=provider.session,
        usuario=usuario,
        categoria="NEGOCIO_CLINICO",
        acao="INICIAR_ACOMPANHAMENTO_EXAME",
        recurso=f"acompanhamento:{novo.id}",
        dados_anteriores=None,
        dados_novos={
            "item_key": novo.item_key,
            "item_solicitacao_id": novo.item_solicitacao_id,
            "solicitacao_id": novo.solicitacao_id,
            "exame_nome": novo.exame_nome,
            "status": novo.status,
        },
        ip_origem=ip_origem,
    )
    recarregado = await _obter_ou_404(provider, novo.id)
    return await _montar_detalhe(provider, recarregado)


async def obter_detalhe(
    acompanhamento_id: int,
    provider: AcompanhamentoSqliteProvider,
) -> AcompanhamentoDetalheResponse:
    """Retorna o detalhamento completo de um acompanhamento."""
    registro = await _obter_ou_404(provider, acompanhamento_id)
    return await _montar_detalhe(provider, registro)


async def registrar_contato(
    acompanhamento_id: int,
    payload: RegistrarContatoRequest,
    provider: AcompanhamentoSqliteProvider,
    current_user: dict,
    ip_origem: Optional[str],
) -> AcompanhamentoDetalheResponse:
    """Registra uma tentativa manual de contato com o paciente."""
    registro = await _obter_ou_404(provider, acompanhamento_id)
    _validar_versao(registro, payload.versao)

    if registro.status not in STATUS_PERMITIDOS_CONTATO:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Não é possível registrar contato de confirmação com status '{registro.status}'.",
        )

    usuario = _nome_usuario(current_user)
    status_anterior = registro.status
    novo_status = "CONTATO_EM_ANDAMENTO"

    contato = ContatoPaciente(
        acompanhamento_id=registro.id,
        canal=payload.canal,
        resultado=payload.resultado,
        data_proposta=payload.data_proposta,
        hora_proposta=payload.hora_proposta,
        observacao=payload.observacao.strip() if payload.observacao else None,
        registrado_por=usuario,
    )
    await provider.adicionar_contato(contato)

    registro.status = novo_status
    if registro.responsavel == "Não atribuído":
        registro.responsavel = usuario
    registro.versao += 1
    registro.updated_at = _utcnow()

    canal_txt = ROTULOS_CANAL.get(payload.canal, payload.canal)
    resultado_txt = ROTULOS_RESULTADO_CONTATO.get(payload.resultado, payload.resultado)
    await provider.adicionar_evento(
        EventoAcompanhamento(
            acompanhamento_id=registro.id,
            tipo_evento="CONTATO_PACIENTE",
            descricao=f"Contato via {canal_txt}: {resultado_txt}.",
            status_anterior=status_anterior,
            status_novo=novo_status,
            motivo=contato.observacao,
            usuario=usuario,
        )
    )
    await registrar_auditoria(
        db=provider.session,
        usuario=usuario,
        categoria="NEGOCIO_CLINICO",
        acao="REGISTRAR_CONTATO_PACIENTE",
        recurso=f"acompanhamento:{registro.id}",
        dados_anteriores={"status": status_anterior, "versao": registro.versao - 1},
        dados_novos={
            "status": novo_status,
            "versao": registro.versao,
            "canal": payload.canal,
            "resultado": payload.resultado,
            "data_proposta": payload.data_proposta,
            "hora_proposta": payload.hora_proposta,
        },
        ip_origem=ip_origem,
    )
    recarregado = await _obter_ou_404(provider, registro.id)
    return await _montar_detalhe(provider, recarregado)


async def confirmar_paciente(
    acompanhamento_id: int,
    payload: ConfirmarPacienteRequest,
    provider: AcompanhamentoSqliteProvider,
    current_user: dict,
    ip_origem: Optional[str],
) -> AcompanhamentoDetalheResponse:
    """Confirma a vaga aceita pelo paciente e libera o Painel AGHU."""
    registro = await _obter_ou_404(provider, acompanhamento_id)
    _validar_versao(registro, payload.versao)

    if registro.status not in STATUS_PERMITIDOS_CONFIRMACAO:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Não é possível confirmar com o paciente a partir do status '{registro.status}'."
            ),
        )
    if _obter_agendamento_ativo(registro) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe um agendamento ativo para este exame. Use reagendamento se precisar alterar.",
        )

    usuario = _nome_usuario(current_user)
    status_anterior = registro.status
    local_limpo = payload.local_execucao.strip()
    obs_limpa = payload.observacao_vaga.strip() if payload.observacao_vaga else None

    await provider.adicionar_contato(
        ContatoPaciente(
            acompanhamento_id=registro.id,
            canal=payload.canal_contato or "WHATSAPP_INSTITUCIONAL",
            resultado="ACEITE",
            data_proposta=payload.data_agendada,
            hora_proposta=payload.hora_agendada,
            observacao=obs_limpa or f"Vaga confirmada em {local_limpo}.",
            registrado_por=usuario,
        )
    )

    agendamento = AgendamentoExame(
        acompanhamento_id=registro.id,
        ativo=True,
        data_agendada=payload.data_agendada,
        hora_agendada=payload.hora_agendada,
        local_execucao=local_limpo,
        slot_referencia=payload.slot_referencia.strip() if payload.slot_referencia else None,
        observacao_vaga=obs_limpa,
        confirmado_paciente_em=_utcnow(),
        confirmado_por=usuario,
    )
    await provider.adicionar_agendamento(agendamento)

    registro.status = "CONFIRMADO_PACIENTE"
    registro.responsavel = usuario
    registro.versao += 1
    registro.updated_at = _utcnow()

    await provider.adicionar_evento(
        EventoAcompanhamento(
            acompanhamento_id=registro.id,
            tipo_evento="CONFIRMACAO_PACIENTE",
            descricao=(
                f"Paciente confirmou vaga para {payload.data_agendada} às "
                f"{payload.hora_agendada} ({local_limpo})."
            ),
            status_anterior=status_anterior,
            status_novo="CONFIRMADO_PACIENTE",
            motivo=obs_limpa,
            usuario=usuario,
        )
    )
    await registrar_auditoria(
        db=provider.session,
        usuario=usuario,
        categoria="NEGOCIO_CLINICO",
        acao="CONFIRMAR_VAGA_PACIENTE",
        recurso=f"acompanhamento:{registro.id}",
        dados_anteriores={"status": status_anterior, "versao": registro.versao - 1},
        dados_novos={
            "status": registro.status,
            "versao": registro.versao,
            "agendamento_id": agendamento.id,
            "data_agendada": agendamento.data_agendada,
            "hora_agendada": agendamento.hora_agendada,
            "local_execucao": agendamento.local_execucao,
        },
        ip_origem=ip_origem,
    )
    recarregado = await _obter_ou_404(provider, registro.id)
    return await _montar_detalhe(provider, recarregado)


async def registrar_aghu(
    acompanhamento_id: int,
    payload: RegistrarAghuRequest,
    provider: AcompanhamentoSqliteProvider,
    current_user: dict,
    ip_origem: Optional[str],
) -> AcompanhamentoDetalheResponse:
    """Confirma que a marcação oficial foi realizada manualmente no AGHU."""
    registro = await _obter_ou_404(provider, acompanhamento_id)
    _validar_versao(registro, payload.versao)

    if registro.status != "CONFIRMADO_PACIENTE":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O registro no AGHU só pode ser concluído após a confirmação do paciente.",
        )
    if not payload.aghu_conferido:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="É obrigatório confirmar que a vaga foi conferida e agendada manualmente no AGHU.",
        )

    agendamento = _obter_agendamento_ativo(registro)
    if not agendamento:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nenhum agendamento ativo encontrado para registrar no AGHU.",
        )

    usuario = _nome_usuario(current_user)
    status_anterior = registro.status
    ref_limpa = payload.aghu_referencia.strip() if payload.aghu_referencia else None

    agendamento.aghu_conferido = True
    agendamento.aghu_referencia = ref_limpa
    agendamento.aghu_registrado_em = _utcnow()
    agendamento.aghu_registrado_por = usuario

    registro.status = "AGENDADO_AGHU"
    registro.versao += 1
    registro.updated_at = _utcnow()

    sufixo_ref = f" (Ref. AGHU: {ref_limpa})" if ref_limpa else ""
    await provider.adicionar_evento(
        EventoAcompanhamento(
            acompanhamento_id=registro.id,
            tipo_evento="REGISTRO_AGHU",
            descricao=f"Marcação manual confirmada no AGHU{sufixo_ref}.",
            status_anterior=status_anterior,
            status_novo="AGENDADO_AGHU",
            usuario=usuario,
        )
    )
    await registrar_auditoria(
        db=provider.session,
        usuario=usuario,
        categoria="NEGOCIO_CLINICO",
        acao="REGISTRAR_MARCACAO_AGHU",
        recurso=f"acompanhamento:{registro.id}",
        dados_anteriores={
            "status": status_anterior,
            "aghu_conferido": False,
            "aghu_referencia": None,
        },
        dados_novos={
            "status": registro.status,
            "agendamento_id": agendamento.id,
            "aghu_conferido": True,
            "aghu_referencia": ref_limpa,
        },
        ip_origem=ip_origem,
    )
    recarregado = await _obter_ou_404(provider, registro.id)
    return await _montar_detalhe(provider, recarregado)


async def registrar_envio_preparo(
    acompanhamento_id: int,
    payload: RegistrarPreparoRequest,
    provider: AcompanhamentoSqliteProvider,
    current_user: dict,
    ip_origem: Optional[str],
) -> AcompanhamentoDetalheResponse:
    """Registra explicitamente o envio das orientações de preparo ao paciente."""
    registro = await _obter_ou_404(provider, acompanhamento_id)
    _validar_versao(registro, payload.versao)

    if registro.status not in {"CONFIRMADO_PACIENTE", "AGENDADO_AGHU"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O envio de preparo só pode ser registrado para um exame com agendamento ativo.",
        )

    agendamento = _obter_agendamento_ativo(registro)
    if not agendamento:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nenhum agendamento ativo encontrado para registrar envio de preparo.",
        )

    preparo = None
    preparo_catalogo_demo = payload.preparo_catalogo_demo
    if (preparo_catalogo_demo and not provider.escopo_demo) or (
        provider.escopo_demo and payload.preparo_id is not None
    ):
        raise HTTPException(status_code=400, detail="O preparo informado não pertence ao catálogo da sessão.")
    if payload.preparo_id is not None:
        preparo = await provider.buscar_preparo_por_id(payload.preparo_id)
        if not preparo:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Instrução de preparo informada não encontrada.",
            )
    elif not provider.escopo_demo:
        preparo = await provider.buscar_preparo_para_exame(
            registro.exame_nome, registro.exame_codigo
        )

    usuario = _nome_usuario(current_user)
    estado_anterior = {
        "preparo_id": agendamento.preparo_id,
        "preparo_versao": agendamento.preparo_versao,
        "preparo_enviado_em": agendamento.preparo_enviado_em,
    }

    agendamento.preparo_id = preparo.id if preparo else None
    agendamento.preparo_versao = preparo_catalogo_demo.versao if preparo_catalogo_demo else (
        preparo.versao if preparo else None
    )
    agendamento.preparo_canal = payload.canal
    agendamento.preparo_enviado_em = _utcnow()
    agendamento.preparo_enviado_por = usuario

    registro.versao += 1
    registro.updated_at = _utcnow()

    canal_txt = ROTULOS_CANAL.get(payload.canal, payload.canal)
    versao_txt = (
        f" (versão {agendamento.preparo_versao})"
        if agendamento.preparo_versao else " (orientação da unidade)"
    )
    await provider.adicionar_evento(
        EventoAcompanhamento(
            acompanhamento_id=registro.id,
            tipo_evento="ENVIO_PREPARO",
            descricao=f"Preparo enviado ao paciente via {canal_txt}{versao_txt}.",
            status_anterior=registro.status,
            status_novo=registro.status,
            motivo=payload.observacao.strip() if payload.observacao else None,
            usuario=usuario,
        )
    )
    await registrar_auditoria(
        db=provider.session,
        usuario=usuario,
        categoria="NEGOCIO_CLINICO",
        acao="REGISTRAR_ENVIO_PREPARO",
        recurso=f"acompanhamento:{registro.id}",
        dados_anteriores=estado_anterior,
        dados_novos={
            "agendamento_id": agendamento.id,
            "preparo_id": agendamento.preparo_id,
            "preparo_versao": agendamento.preparo_versao,
            "preparo_canal": agendamento.preparo_canal,
            "preparo_enviado_em": agendamento.preparo_enviado_em,
            "preparo_catalogo_demo": preparo_catalogo_demo.model_dump() if preparo_catalogo_demo else None,
        },
        ip_origem=ip_origem,
    )
    recarregado = await _obter_ou_404(provider, registro.id)
    return await _montar_detalhe(provider, recarregado)


async def registrar_desfecho(
    acompanhamento_id: int,
    payload: RegistrarDesfechoRequest,
    provider: AcompanhamentoSqliteProvider,
    current_user: dict,
    ip_origem: Optional[str],
) -> AcompanhamentoDetalheResponse:
    """Registra comparecimento (REALIZADO) ou ausência (NAO_COMPARECEU)."""
    registro = await _obter_ou_404(provider, acompanhamento_id)
    _validar_versao(registro, payload.versao)

    if registro.status != "AGENDADO_AGHU":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O desfecho só pode ser registrado para exames já marcados no AGHU.",
        )

    agendamento = _obter_agendamento_ativo(registro)
    if not agendamento:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nenhum agendamento ativo encontrado para registrar desfecho.",
        )

    usuario = _nome_usuario(current_user)
    status_anterior = registro.status
    obs_limpa = payload.observacao.strip() if payload.observacao else None

    agendamento.desfecho = payload.desfecho
    agendamento.desfecho_em = _utcnow()
    agendamento.desfecho_por = usuario
    agendamento.motivo_desfecho = obs_limpa
    agendamento.ativo = False

    registro.status = payload.desfecho
    registro.versao += 1
    registro.updated_at = _utcnow()

    descricao = (
        "Comparecimento registrado: exame realizado."
        if payload.desfecho == "REALIZADO"
        else "Ausência registrada: paciente não compareceu ao exame."
    )
    await provider.adicionar_evento(
        EventoAcompanhamento(
            acompanhamento_id=registro.id,
            tipo_evento="DESFECHO_EXAME",
            descricao=descricao,
            status_anterior=status_anterior,
            status_novo=payload.desfecho,
            motivo=obs_limpa,
            usuario=usuario,
        )
    )
    await registrar_auditoria(
        db=provider.session,
        usuario=usuario,
        categoria="NEGOCIO_CLINICO",
        acao=f"REGISTRAR_{payload.desfecho}",
        recurso=f"acompanhamento:{registro.id}",
        dados_anteriores={"status": status_anterior, "agendamento_ativo": True},
        dados_novos={
            "status": registro.status,
            "agendamento_id": agendamento.id,
            "desfecho": payload.desfecho,
            "motivo_desfecho": obs_limpa,
        },
        ip_origem=ip_origem,
    )
    recarregado = await _obter_ou_404(provider, registro.id)
    return await _montar_detalhe(provider, recarregado)


async def cancelar_acompanhamento(
    acompanhamento_id: int,
    payload: CancelarOuReagendarRequest,
    provider: AcompanhamentoSqliteProvider,
    current_user: dict,
    ip_origem: Optional[str],
) -> AcompanhamentoDetalheResponse:
    """Cancela o exame preservando histórico e exigindo conferência no AGHU quando aplicável."""
    registro = await _obter_ou_404(provider, acompanhamento_id)
    _validar_versao(registro, payload.versao)

    if registro.status not in STATUS_PERMITIDOS_CANCELAMENTO:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Não é possível cancelar um exame com status '{registro.status}'.",
        )
    if registro.status == "AGENDADO_AGHU" and not payload.aghu_liberacao_conferida:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Para cancelar um exame já marcado no AGHU, confirme que a liberação da vaga foi verificada no AGHU.",
        )

    usuario = _nome_usuario(current_user)
    status_anterior = registro.status
    motivo = payload.motivo.strip()
    agendamento = _obter_agendamento_ativo(registro)
    if agendamento:
        agendamento.ativo = False
        agendamento.desfecho = "CANCELADO"
        agendamento.desfecho_em = _utcnow()
        agendamento.desfecho_por = usuario
        agendamento.motivo_desfecho = motivo
        agendamento.aghu_liberacao_conferida = payload.aghu_liberacao_conferida

    registro.status = "CANCELADO"
    registro.versao += 1
    registro.updated_at = _utcnow()

    await provider.adicionar_evento(
        EventoAcompanhamento(
            acompanhamento_id=registro.id,
            tipo_evento="CANCELAMENTO",
            descricao="Exame cancelado.",
            status_anterior=status_anterior,
            status_novo="CANCELADO",
            motivo=motivo,
            usuario=usuario,
        )
    )
    await registrar_auditoria(
        db=provider.session,
        usuario=usuario,
        categoria="NEGOCIO_CLINICO",
        acao="CANCELAR_EXAME",
        recurso=f"acompanhamento:{registro.id}",
        dados_anteriores={
            "status": status_anterior,
            "agendamento_id": agendamento.id if agendamento else None,
        },
        dados_novos={
            "status": "CANCELADO",
            "motivo": motivo,
            "aghu_liberacao_conferida": payload.aghu_liberacao_conferida,
        },
        ip_origem=ip_origem,
    )
    recarregado = await _obter_ou_404(provider, registro.id)
    return await _montar_detalhe(provider, recarregado)


async def reagendar_acompanhamento(
    acompanhamento_id: int,
    payload: CancelarOuReagendarRequest,
    provider: AcompanhamentoSqliteProvider,
    current_user: dict,
    ip_origem: Optional[str],
) -> AcompanhamentoDetalheResponse:
    """Encerra o agendamento atual como REAGENDADO e reabre para nova confirmação."""
    registro = await _obter_ou_404(provider, acompanhamento_id)
    _validar_versao(registro, payload.versao)

    if registro.status not in STATUS_PERMITIDOS_REAGENDAMENTO:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O reagendamento só está disponível para exames confirmados ou agendados no AGHU.",
        )
    if registro.status == "AGENDADO_AGHU" and not payload.aghu_liberacao_conferida:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Para reagendar um exame já marcado no AGHU, confirme que a vaga anterior foi verificada/liberada no AGHU.",
        )

    agendamento = _obter_agendamento_ativo(registro)
    if not agendamento:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nenhum agendamento ativo encontrado para reagendar.",
        )

    usuario = _nome_usuario(current_user)
    status_anterior = registro.status
    motivo = payload.motivo.strip()

    agendamento.ativo = False
    agendamento.desfecho = "REAGENDADO"
    agendamento.desfecho_em = _utcnow()
    agendamento.desfecho_por = usuario
    agendamento.motivo_desfecho = motivo
    agendamento.aghu_liberacao_conferida = payload.aghu_liberacao_conferida

    registro.status = "EM_ANALISE"
    registro.versao += 1
    registro.updated_at = _utcnow()

    await provider.adicionar_evento(
        EventoAcompanhamento(
            acompanhamento_id=registro.id,
            tipo_evento="REAGENDAMENTO",
            descricao=(
                f"Reagendamento iniciado. Agendamento anterior ({agendamento.data_agendada} "
                f"{agendamento.hora_agendada}) preservado no histórico."
            ),
            status_anterior=status_anterior,
            status_novo="EM_ANALISE",
            motivo=motivo,
            usuario=usuario,
        )
    )
    await registrar_auditoria(
        db=provider.session,
        usuario=usuario,
        categoria="NEGOCIO_CLINICO",
        acao="REAGENDAR_EXAME",
        recurso=f"acompanhamento:{registro.id}",
        dados_anteriores={
            "status": status_anterior,
            "agendamento_id": agendamento.id,
            "data_agendada": agendamento.data_agendada,
            "hora_agendada": agendamento.hora_agendada,
        },
        dados_novos={
            "status": "EM_ANALISE",
            "motivo": motivo,
            "aghu_liberacao_conferida": payload.aghu_liberacao_conferida,
        },
        ip_origem=ip_origem,
    )
    recarregado = await _obter_ou_404(provider, registro.id)
    return await _montar_detalhe(provider, recarregado)
