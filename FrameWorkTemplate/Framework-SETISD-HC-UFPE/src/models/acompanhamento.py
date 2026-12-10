"""Modelos SQLAlchemy de Confirmação do Paciente, Painel AGHU e Acompanhamento."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from ..resources.database import Base


def _utcnow() -> datetime:
    """Retorna o instante atual em UTC."""
    return datetime.now(timezone.utc)


class AcompanhamentoExame(Base):
    """Estado operacional persistido de cada item de exame acompanhado."""

    __tablename__ = "acompanhamentos_exame"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    item_key = Column(String(180), nullable=False, unique=True, index=True)
    item_solicitacao_id = Column(Integer, ForeignKey("itens_solicitacao.id", ondelete="SET NULL"), nullable=True, index=True)
    solicitacao_id = Column(String(120), nullable=False, index=True)
    codigo_externo = Column(String(120), nullable=True, index=True)
    paciente = Column(String(255), nullable=False)
    prontuario = Column(String(64), nullable=True, index=True)
    exame_codigo = Column(String(80), nullable=True)
    exame_nome = Column(String(255), nullable=False)
    clinica = Column(String(180), nullable=True)
    unidade_solicitante = Column(String(180), nullable=True)
    data_solicitacao = Column(String(32), nullable=True)
    responsavel = Column(String(180), nullable=False, default="Não atribuído")
    status = Column(String(40), nullable=False, default="PENDENTE", index=True)
    versao = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    agendamentos = relationship(
        "AgendamentoExame",
        back_populates="acompanhamento",
        order_by="desc(AgendamentoExame.id)",
    )
    contatos = relationship(
        "ContatoPaciente",
        back_populates="acompanhamento",
        order_by="desc(ContatoPaciente.id)",
    )
    eventos = relationship(
        "EventoAcompanhamento",
        back_populates="acompanhamento",
        order_by="desc(EventoAcompanhamento.id)",
    )


class PreparoExame(Base):
    """Catálogo local versionado de instruções de preparo por exame."""

    __tablename__ = "preparos_exame"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    exame_chave = Column(String(120), nullable=False, index=True)
    exame_nome = Column(String(255), nullable=False)
    versao = Column(Integer, nullable=False, default=1)
    titulo = Column(String(255), nullable=False)
    instrucoes = Column(Text, nullable=False)
    demonstrativo = Column(Boolean, nullable=False, default=True)
    ativo = Column(Boolean, nullable=False, default=True, index=True)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class AgendamentoExame(Base):
    """Compromisso de agendamento de um exame, preservando histórico em reagendamentos."""

    __tablename__ = "agendamentos_exame"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    acompanhamento_id = Column(
        Integer,
        ForeignKey("acompanhamentos_exame.id"),
        nullable=False,
        index=True,
    )
    ativo = Column(Boolean, nullable=False, default=True, index=True)
    data_agendada = Column(String(10), nullable=False)
    hora_agendada = Column(String(5), nullable=False)
    local_execucao = Column(String(255), nullable=False)
    slot_referencia = Column(String(120), nullable=True)
    observacao_vaga = Column(Text, nullable=True)

    confirmado_paciente_em = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    confirmado_por = Column(String(180), nullable=False)

    aghu_conferido = Column(Boolean, nullable=False, default=False)
    aghu_referencia = Column(String(120), nullable=True)
    aghu_registrado_em = Column(DateTime(timezone=True), nullable=True)
    aghu_registrado_por = Column(String(180), nullable=True)

    preparo_id = Column(Integer, ForeignKey("preparos_exame.id"), nullable=True)
    preparo_versao = Column(Integer, nullable=True)
    preparo_canal = Column(String(60), nullable=True)
    preparo_enviado_em = Column(DateTime(timezone=True), nullable=True)
    preparo_enviado_por = Column(String(180), nullable=True)

    desfecho = Column(String(40), nullable=True)
    desfecho_em = Column(DateTime(timezone=True), nullable=True)
    desfecho_por = Column(String(180), nullable=True)
    motivo_desfecho = Column(Text, nullable=True)
    aghu_liberacao_conferida = Column(Boolean, nullable=False, default=False)

    acompanhamento = relationship("AcompanhamentoExame", back_populates="agendamentos")


class ContatoPaciente(Base):
    """Registro imutável das tentativas manuais de contato com o paciente."""

    __tablename__ = "contatos_paciente"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    acompanhamento_id = Column(
        Integer,
        ForeignKey("acompanhamentos_exame.id"),
        nullable=False,
        index=True,
    )
    canal = Column(String(60), nullable=False)
    resultado = Column(String(40), nullable=False)
    data_proposta = Column(String(10), nullable=True)
    hora_proposta = Column(String(5), nullable=True)
    observacao = Column(Text, nullable=True)
    registrado_por = Column(String(180), nullable=False)
    registrado_em = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    acompanhamento = relationship("AcompanhamentoExame", back_populates="contatos")


class EventoAcompanhamento(Base):
    """Linha do tempo operacional de cada item de exame."""

    __tablename__ = "eventos_acompanhamento"

    id = Column(Integer, primary_key=True, autoincrement=True, index=True)
    acompanhamento_id = Column(
        Integer,
        ForeignKey("acompanhamentos_exame.id"),
        nullable=False,
        index=True,
    )
    tipo_evento = Column(String(60), nullable=False, index=True)
    descricao = Column(String(255), nullable=False)
    status_anterior = Column(String(40), nullable=True)
    status_novo = Column(String(40), nullable=True)
    motivo = Column(Text, nullable=True)
    usuario = Column(String(180), nullable=False)
    criado_em = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    acompanhamento = relationship("AcompanhamentoExame", back_populates="eventos")
