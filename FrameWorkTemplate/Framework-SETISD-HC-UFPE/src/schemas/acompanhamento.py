"""Schemas Pydantic para o módulo de Confirmação do Paciente, Painel AGHU e Acompanhamento."""

from datetime import date, datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


StatusAcompanhamento = Literal[
    "PENDENTE",
    "EM_ANALISE",
    "CONTATO_EM_ANDAMENTO",
    "CONFIRMADO_PACIENTE",
    "AGENDADO_AGHU",
    "REALIZADO",
    "NAO_COMPARECEU",
    "CANCELADO",
]

CanalContato = Literal["WHATSAPP_INSTITUCIONAL", "TELEFONE", "PRESENCIAL"]

ResultadoContato = Literal[
    "ACEITE",
    "RECUSA",
    "SEM_RESPOSTA",
    "OUTRA_DATA",
    "INDISPONIVEL",
]

DesfechoFinal = Literal["REALIZADO", "NAO_COMPARECEU"]


def _validar_data_iso(valor: Optional[str]) -> Optional[str]:
    if valor is None or valor == "":
        return None
    try:
        date.fromisoformat(valor)
    except ValueError as exc:
        raise ValueError("Data inválida. Use o formato AAAA-MM-DD.") from exc
    return valor


def _validar_hora_hhmm(valor: Optional[str]) -> Optional[str]:
    if valor is None or valor == "":
        return None
    partes = valor.split(":")
    if len(partes) != 2 or not all(p.isdigit() and len(p) == 2 for p in partes):
        raise ValueError("Horário inválido. Use o formato HH:MM.")
    hora, minuto = int(partes[0]), int(partes[1])
    if not (0 <= hora <= 23 and 0 <= minuto <= 59):
        raise ValueError("Horário inválido. Use o formato HH:MM.")
    return valor


class GarantirAcompanhamentoRequest(BaseModel):
    """Payload idempotente para iniciar ou recuperar o acompanhamento de um exame."""

    item_key: str = Field(..., min_length=1, max_length=180)
    item_solicitacao_id: Optional[int] = Field(default=None, ge=1)
    solicitacao_id: str = Field(..., min_length=1, max_length=120)
    codigo_externo: Optional[str] = Field(default=None, max_length=120)
    paciente: str = Field(..., min_length=1, max_length=255)
    prontuario: Optional[str] = Field(default=None, max_length=64)
    exame_codigo: Optional[str] = Field(default=None, max_length=80)
    exame_nome: str = Field(..., min_length=1, max_length=255)
    clinica: Optional[str] = Field(default=None, max_length=180)
    unidade_solicitante: Optional[str] = Field(default=None, max_length=180)
    data_solicitacao: Optional[str] = Field(default=None, max_length=32)
    responsavel: Optional[str] = Field(default="Não atribuído", max_length=180)
    situacao_inicial: Optional[str] = Field(default="Pendente", max_length=60)


class RegistrarContatoRequest(BaseModel):
    """Registro de tentativa manual de contato com o paciente."""

    canal: CanalContato
    resultado: ResultadoContato
    data_proposta: Optional[str] = None
    hora_proposta: Optional[str] = None
    observacao: Optional[str] = Field(default=None, max_length=1000)
    versao: Optional[int] = Field(default=None, ge=1)

    @field_validator("data_proposta")
    @classmethod
    def validar_data(cls, v: Optional[str]) -> Optional[str]:
        return _validar_data_iso(v)

    @field_validator("hora_proposta")
    @classmethod
    def validar_hora(cls, v: Optional[str]) -> Optional[str]:
        return _validar_hora_hhmm(v)


class ConfirmarPacienteRequest(BaseModel):
    """Confirmação de vaga aceita pelo paciente."""

    data_agendada: str
    hora_agendada: str
    local_execucao: str = Field(..., min_length=2, max_length=255)
    slot_referencia: Optional[str] = Field(default=None, max_length=120)
    observacao_vaga: Optional[str] = Field(default=None, max_length=1000)
    canal_contato: Optional[CanalContato] = Field(default="WHATSAPP_INSTITUCIONAL")
    versao: Optional[int] = Field(default=None, ge=1)

    @field_validator("data_agendada")
    @classmethod
    def validar_data(cls, v: str) -> str:
        res = _validar_data_iso(v)
        if not res:
            raise ValueError("Data do exame é obrigatória.")
        return res

    @field_validator("hora_agendada")
    @classmethod
    def validar_hora(cls, v: str) -> str:
        res = _validar_hora_hhmm(v)
        if not res:
            raise ValueError("Horário do exame é obrigatório.")
        return res


class RegistrarAghuRequest(BaseModel):
    """Confirmação de que o agendamento foi realizado manualmente no AGHU."""

    aghu_conferido: bool
    aghu_referencia: Optional[str] = Field(default=None, max_length=120)
    versao: Optional[int] = Field(default=None, ge=1)


class PreparoCatalogoDemoRequest(BaseModel):
    """Versão sintética apresentada à operadora no registro de envio."""

    versao: int = Field(ge=1)
    texto: str = Field(min_length=1, max_length=19000)
    fonte: str = Field(min_length=1, max_length=240)


class RegistrarPreparoRequest(BaseModel):
    """Registro explícito do envio das orientações de preparo ao paciente."""

    preparo_id: Optional[int] = None
    preparo_catalogo_demo: Optional[PreparoCatalogoDemoRequest] = None
    canal: CanalContato = "WHATSAPP_INSTITUCIONAL"
    observacao: Optional[str] = Field(default=None, max_length=500)
    versao: Optional[int] = Field(default=None, ge=1)


class RegistrarDesfechoRequest(BaseModel):
    """Registro de comparecimento ou ausência após marcação no AGHU."""

    desfecho: DesfechoFinal
    observacao: Optional[str] = Field(default=None, max_length=1000)
    versao: Optional[int] = Field(default=None, ge=1)


class CancelarOuReagendarRequest(BaseModel):
    """Payload para cancelar ou iniciar reagendamento preservando o histórico."""

    motivo: str = Field(..., min_length=3, max_length=1000)
    aghu_liberacao_conferida: bool = False
    versao: Optional[int] = Field(default=None, ge=1)


class PreparoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    exame_chave: str
    exame_nome: str
    versao: int
    titulo: str
    instrucoes: str
    demonstrativo: bool
    ativo: bool
    updated_at: datetime


class AgendamentoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    acompanhamento_id: int
    ativo: bool
    data_agendada: str
    hora_agendada: str
    local_execucao: str
    slot_referencia: Optional[str] = None
    observacao_vaga: Optional[str] = None
    confirmado_paciente_em: datetime
    confirmado_por: str
    aghu_conferido: bool
    aghu_referencia: Optional[str] = None
    aghu_registrado_em: Optional[datetime] = None
    aghu_registrado_por: Optional[str] = None
    preparo_id: Optional[int] = None
    preparo_versao: Optional[int] = None
    preparo_canal: Optional[str] = None
    preparo_enviado_em: Optional[datetime] = None
    preparo_enviado_por: Optional[str] = None
    desfecho: Optional[str] = None
    desfecho_em: Optional[datetime] = None
    desfecho_por: Optional[str] = None
    motivo_desfecho: Optional[str] = None
    aghu_liberacao_conferida: bool


class ContatoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    acompanhamento_id: int
    canal: str
    resultado: str
    data_proposta: Optional[str] = None
    hora_proposta: Optional[str] = None
    observacao: Optional[str] = None
    registrado_por: str
    registrado_em: datetime


class EventoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    acompanhamento_id: int
    tipo_evento: str
    descricao: str
    status_anterior: Optional[str] = None
    status_novo: Optional[str] = None
    motivo: Optional[str] = None
    usuario: str
    criado_em: datetime


class AcompanhamentoResumoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_key: str
    item_solicitacao_id: Optional[int] = None
    solicitacao_id: str
    codigo_externo: Optional[str] = None
    paciente: str
    prontuario: Optional[str] = None
    exame_codigo: Optional[str] = None
    exame_nome: str
    clinica: Optional[str] = None
    unidade_solicitante: Optional[str] = None
    data_solicitacao: Optional[str] = None
    responsavel: str
    status: str
    versao: int
    created_at: datetime
    updated_at: datetime


class AcompanhamentoDetalheResponse(BaseModel):
    acompanhamento: AcompanhamentoResumoResponse
    agendamento_ativo: Optional[AgendamentoResponse] = None
    agendamentos_anteriores: List[AgendamentoResponse] = Field(default_factory=list)
    contatos: List[ContatoResponse] = Field(default_factory=list)
    preparo_sugerido: Optional[PreparoResponse] = None
    eventos: List[EventoResponse] = Field(default_factory=list)
