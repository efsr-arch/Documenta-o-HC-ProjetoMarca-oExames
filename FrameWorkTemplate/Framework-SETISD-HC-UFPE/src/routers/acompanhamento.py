"""Roteador REST Default-Private para Confirmação do Paciente, Painel AGHU e Acompanhamento."""

from typing import List
from fastapi import APIRouter, Depends, Request

from ..auth.auth import auth_handler
from ..controllers import acompanhamento_controller
from ..dependencies import get_acompanhamento_provider
from ..providers.implementations.acompanhamento_sqlite_provider import (
    AcompanhamentoSqliteProvider,
)
from ..schemas.acompanhamento import (
    AcompanhamentoDetalheResponse,
    AcompanhamentoResumoResponse,
    CancelarOuReagendarRequest,
    ConfirmarPacienteRequest,
    GarantirAcompanhamentoRequest,
    PreparoResponse,
    RegistrarAghuRequest,
    RegistrarContatoRequest,
    RegistrarDesfechoRequest,
    RegistrarPreparoRequest,
)


router = APIRouter(
    prefix="/api/acompanhamento",
    tags=["Acompanhamento"],
    dependencies=[Depends(auth_handler.decode_token)],
)


def _ip_cliente(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("", response_model=List[AcompanhamentoResumoResponse])
async def listar_acompanhamentos(
    provider: AcompanhamentoSqliteProvider = Depends(get_acompanhamento_provider),
):
    """Lista os resumos de acompanhamento persistidos no banco local."""
    return await acompanhamento_controller.listar_acompanhamentos(provider)


@router.get("/preparos", response_model=List[PreparoResponse])
async def listar_preparos(
    provider: AcompanhamentoSqliteProvider = Depends(get_acompanhamento_provider),
):
    """Lista o catálogo local de preparos ativos por exame."""
    return await acompanhamento_controller.listar_preparos(provider)


@router.post("/garantir", response_model=AcompanhamentoDetalheResponse)
async def garantir_acompanhamento(
    payload: GarantirAcompanhamentoRequest,
    request: Request,
    current_user: dict = Depends(auth_handler.decode_token),
    provider: AcompanhamentoSqliteProvider = Depends(get_acompanhamento_provider),
):
    """Inicializa ou recupera de forma idempotente o acompanhamento de um exame."""
    return await acompanhamento_controller.garantir_acompanhamento(
        payload=payload,
        provider=provider,
        current_user=current_user,
        ip_origem=_ip_cliente(request),
    )


@router.get("/{acompanhamento_id}", response_model=AcompanhamentoDetalheResponse)
async def obter_detalhe_acompanhamento(
    acompanhamento_id: int,
    provider: AcompanhamentoSqliteProvider = Depends(get_acompanhamento_provider),
):
    """Obtém o detalhamento completo (contatos, agendamento, preparo e linha do tempo)."""
    return await acompanhamento_controller.obter_detalhe(acompanhamento_id, provider)


@router.post("/{acompanhamento_id}/contatos", response_model=AcompanhamentoDetalheResponse)
async def registrar_contato_paciente(
    acompanhamento_id: int,
    payload: RegistrarContatoRequest,
    request: Request,
    current_user: dict = Depends(auth_handler.decode_token),
    provider: AcompanhamentoSqliteProvider = Depends(get_acompanhamento_provider),
):
    """Registra uma tentativa manual de contato com o paciente."""
    return await acompanhamento_controller.registrar_contato(
        acompanhamento_id=acompanhamento_id,
        payload=payload,
        provider=provider,
        current_user=current_user,
        ip_origem=_ip_cliente(request),
    )


@router.post(
    "/{acompanhamento_id}/confirmar-paciente",
    response_model=AcompanhamentoDetalheResponse,
)
async def confirmar_vaga_paciente(
    acompanhamento_id: int,
    payload: ConfirmarPacienteRequest,
    request: Request,
    current_user: dict = Depends(auth_handler.decode_token),
    provider: AcompanhamentoSqliteProvider = Depends(get_acompanhamento_provider),
):
    """Registra a confirmação do paciente para a vaga e libera o Painel AGHU."""
    return await acompanhamento_controller.confirmar_paciente(
        acompanhamento_id=acompanhamento_id,
        payload=payload,
        provider=provider,
        current_user=current_user,
        ip_origem=_ip_cliente(request),
    )


@router.post(
    "/{acompanhamento_id}/registrar-aghu",
    response_model=AcompanhamentoDetalheResponse,
)
async def registrar_marcacao_aghu(
    acompanhamento_id: int,
    payload: RegistrarAghuRequest,
    request: Request,
    current_user: dict = Depends(auth_handler.decode_token),
    provider: AcompanhamentoSqliteProvider = Depends(get_acompanhamento_provider),
):
    """Confirma que o agendamento foi realizado manualmente no AGHU."""
    return await acompanhamento_controller.registrar_aghu(
        acompanhamento_id=acompanhamento_id,
        payload=payload,
        provider=provider,
        current_user=current_user,
        ip_origem=_ip_cliente(request),
    )


@router.post(
    "/{acompanhamento_id}/registrar-preparo",
    response_model=AcompanhamentoDetalheResponse,
)
async def registrar_envio_preparo(
    acompanhamento_id: int,
    payload: RegistrarPreparoRequest,
    request: Request,
    current_user: dict = Depends(auth_handler.decode_token),
    provider: AcompanhamentoSqliteProvider = Depends(get_acompanhamento_provider),
):
    """Registra o envio das instruções de preparo ao paciente."""
    return await acompanhamento_controller.registrar_envio_preparo(
        acompanhamento_id=acompanhamento_id,
        payload=payload,
        provider=provider,
        current_user=current_user,
        ip_origem=_ip_cliente(request),
    )


@router.post(
    "/{acompanhamento_id}/desfecho",
    response_model=AcompanhamentoDetalheResponse,
)
async def registrar_desfecho_exame(
    acompanhamento_id: int,
    payload: RegistrarDesfechoRequest,
    request: Request,
    current_user: dict = Depends(auth_handler.decode_token),
    provider: AcompanhamentoSqliteProvider = Depends(get_acompanhamento_provider),
):
    """Registra comparecimento (REALIZADO) ou ausência (NAO_COMPARECEU)."""
    return await acompanhamento_controller.registrar_desfecho(
        acompanhamento_id=acompanhamento_id,
        payload=payload,
        provider=provider,
        current_user=current_user,
        ip_origem=_ip_cliente(request),
    )


@router.post(
    "/{acompanhamento_id}/cancelar",
    response_model=AcompanhamentoDetalheResponse,
)
async def cancelar_exame(
    acompanhamento_id: int,
    payload: CancelarOuReagendarRequest,
    request: Request,
    current_user: dict = Depends(auth_handler.decode_token),
    provider: AcompanhamentoSqliteProvider = Depends(get_acompanhamento_provider),
):
    """Cancela o exame com motivo obrigatório preservando o histórico."""
    return await acompanhamento_controller.cancelar_acompanhamento(
        acompanhamento_id=acompanhamento_id,
        payload=payload,
        provider=provider,
        current_user=current_user,
        ip_origem=_ip_cliente(request),
    )


@router.post(
    "/{acompanhamento_id}/reagendar",
    response_model=AcompanhamentoDetalheResponse,
)
async def reagendar_exame(
    acompanhamento_id: int,
    payload: CancelarOuReagendarRequest,
    request: Request,
    current_user: dict = Depends(auth_handler.decode_token),
    provider: AcompanhamentoSqliteProvider = Depends(get_acompanhamento_provider),
):
    """Inicia reagendamento preservando o agendamento anterior no histórico."""
    return await acompanhamento_controller.reagendar_acompanhamento(
        acompanhamento_id=acompanhamento_id,
        payload=payload,
        provider=provider,
        current_user=current_user,
        ip_origem=_ip_cliente(request),
    )
