"""
Modelos de Configurações (F07.1 / F07.4)
========================================
Preparos versionados, versões de prioridade por setor e trilha de configuração.
Coexistem com `preparos_exame` (F05); a conciliação ocorre na F07.4.
"""

from sqlalchemy import (
    JSON, CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String, Text,
    UniqueConstraint, text,
)

from ..resources.database import Base
from ._comum import coluna_criado_em, utcnow

ESTADOS_PREPARO = ("rascunho", "aguardando", "autorizada", "vigente", "anterior", "substituida", "desativada")


class PreparoCatalogo(Base):
    """Identidade estável de um preparo: sistema, código e contexto opcional."""

    __tablename__ = "preparos_catalogo"
    __table_args__ = (CheckConstraint("sistema IN ('AGHU','local')", name="sistema"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    chave = Column(String(300), nullable=False, unique=True)
    sistema = Column(String(10), nullable=False)
    codigo = Column(String(120), nullable=False)
    contexto = Column(String(255), nullable=True)
    nome_exame = Column(String(255), nullable=False)
    criado_em = coluna_criado_em()


class PreparoVersao(Base):
    """Versão de um preparo em um setor. No máximo uma versão vigente por preparo e setor."""

    __tablename__ = "preparos_versao"
    __table_args__ = (
        UniqueConstraint("catalogo_id", "setor_id", "numero", name="catalogo_setor_numero"),
        Index(
            "uq_preparos_versao_vigente", "catalogo_id", "setor_id", unique=True,
            sqlite_where=text("estado = 'vigente'"), postgresql_where=text("estado = 'vigente'"),
        ),
        CheckConstraint(
            "estado IN ('rascunho','aguardando','autorizada','vigente','anterior','substituida','desativada')",
            name="estado",
        ),
        CheckConstraint("tipo IN ('instrucoes','sem_preparo_explicito')", name="tipo"),
        CheckConstraint("validacao IN ('demonstrativo','oficial')", name="validacao"),
        CheckConstraint("numero > 0 AND revisao > 0", name="numeracao"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    catalogo_id = Column(Integer, ForeignKey("preparos_catalogo.id", ondelete="RESTRICT"), nullable=False)
    setor_id = Column(String(64), ForeignKey("setores.id", ondelete="RESTRICT"), nullable=False, index=True)
    numero = Column(Integer, nullable=False)
    tipo = Column(String(24), nullable=False, default="instrucoes", server_default="instrucoes")
    estado = Column(String(16), nullable=False, default="rascunho", server_default="rascunho")
    instrucoes = Column(Text, nullable=False)
    recomendacoes = Column(Text, nullable=True)
    fonte = Column(String(240), nullable=False)
    validacao = Column(String(16), nullable=False, default="demonstrativo", server_default="demonstrativo")
    autora_id = Column(String(80), ForeignKey("identidades.id", ondelete="RESTRICT"), nullable=True)
    motivo = Column(String(300), nullable=False)
    revisao = Column(Integer, nullable=False, default=1, server_default=text("1"))
    criada_em = coluna_criado_em()
    alterado_em = Column(DateTime(timezone=True), nullable=True)
    alterado_por = Column(String(80), ForeignKey("identidades.id", ondelete="RESTRICT"), nullable=True)
    autorizada_em = Column(DateTime(timezone=True), nullable=True)
    autorizada_por = Column(String(80), ForeignKey("identidades.id", ondelete="RESTRICT"), nullable=True)
    publicada_em = Column(DateTime(timezone=True), nullable=True)


class PrioridadeVersao(Base):
    """Pesos de prioridade por setor. Pesos somam 100 e há uma única versão vigente por setor."""

    __tablename__ = "prioridade_versoes"
    __table_args__ = (
        UniqueConstraint("setor_id", "versao", name="setor_versao"),
        Index(
            "uq_prioridade_versoes_vigente", "setor_id", unique=True,
            sqlite_where=text("situacao = 'vigente'"), postgresql_where=text("situacao = 'vigente'"),
        ),
        CheckConstraint("situacao IN ('vigente','anterior')", name="situacao"),
        CheckConstraint(
            "peso_sid BETWEEN 0 AND 100 AND peso_localizacao BETWEEN 0 AND 100 "
            "AND peso_especialidade BETWEEN 0 AND 100",
            name="faixa_pesos",
        ),
        CheckConstraint("peso_sid + peso_localizacao + peso_especialidade = 100", name="soma_pesos"),
        CheckConstraint("versao > 0 AND revisao > 0", name="numeracao"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    setor_id = Column(String(64), ForeignKey("setores.id", ondelete="RESTRICT"), nullable=False)
    versao = Column(Integer, nullable=False)
    revisao = Column(Integer, nullable=False, default=1, server_default=text("1"))
    peso_sid = Column(Integer, nullable=False)
    peso_localizacao = Column(Integer, nullable=False)
    peso_especialidade = Column(Integer, nullable=False)
    regras = Column(String(255), nullable=False)
    autora_id = Column(String(80), ForeignKey("identidades.id", ondelete="RESTRICT"), nullable=True)
    publicada_em = Column(DateTime(timezone=True), nullable=True)
    motivo = Column(String(300), nullable=False)
    situacao = Column(String(10), nullable=False, default="vigente", server_default="vigente")


class EventoConfiguracao(Base):
    """Trilha imutável de alterações de preparos e prioridade, com estado anterior e novo."""

    __tablename__ = "eventos_configuracao"
    __table_args__ = (
        CheckConstraint("tipo IN ('preparo','prioridade')", name="tipo"),
        Index("ix_eventos_configuracao_tipo_setor_horario", "tipo", "setor_id", "horario"),
    )

    id = Column(String(36), primary_key=True)
    tipo = Column(String(12), nullable=False)
    setor_id = Column(String(64), ForeignKey("setores.id", ondelete="RESTRICT"), nullable=False)
    chave = Column(String(300), nullable=True)
    acao = Column(String(40), nullable=False)
    ator_id = Column(String(80), ForeignKey("identidades.id", ondelete="RESTRICT"), nullable=False)
    motivo = Column(String(300), nullable=False)
    anterior = Column(JSON, nullable=True)
    novo = Column(JSON, nullable=True)
    resultados = Column(JSON, nullable=True)
    horario = Column(DateTime(timezone=True), nullable=False, default=utcnow)
