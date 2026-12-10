"""
Modelos de Identidade e Acesso (F07.1 / F07.2)
==============================================
Setores, identidades institucionais, vínculos por setor, pedidos de acesso e
trilhas de decisão. A autorização efetiva é derivada de `vinculos` no servidor.
"""

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String, text, true,
)

from ..resources.database import Base
from ._comum import coluna_criado_em, utcnow

PERFIS = ("marcadora", "coordenadora", "administrador")
SITUACOES_PEDIDO = ("pendente", "aprovado", "recusado")


class Setor(Base):
    """Setor institucional ao qual vínculos, filas e configurações pertencem."""

    __tablename__ = "setores"

    id = Column(String(64), primary_key=True)
    nome = Column(String(180), nullable=False, unique=True)
    ativo = Column(Boolean, nullable=False, default=True, server_default=true())
    criado_em = coluna_criado_em()


class Identidade(Base):
    """Pessoa autenticável. `usuario` corresponde ao login do AD (claim `sub` do JWT)."""

    __tablename__ = "identidades"

    id = Column(String(80), primary_key=True)
    usuario = Column(String(80), nullable=False, unique=True)
    nome = Column(String(180), nullable=False)
    email = Column(String(254), nullable=True, unique=True)
    ativo = Column(Boolean, nullable=False, default=True, server_default=true())
    criado_em = coluna_criado_em()


class Vinculo(Base):
    """Perfil de uma identidade em um setor. Uma identidade possui no máximo um vínculo."""

    __tablename__ = "vinculos"
    __table_args__ = (
        CheckConstraint("perfil IN ('marcadora','coordenadora','administrador')", name="perfil"),
        CheckConstraint(
            "(perfil = 'administrador' AND setor_id IS NULL) "
            "OR (perfil <> 'administrador' AND setor_id IS NOT NULL)",
            name="perfil_setor",
        ),
        CheckConstraint("revisao > 0", name="revisao"),
        Index("ix_vinculos_setor_perfil_ativo", "setor_id", "perfil", "ativo"),
    )

    id = Column(String(100), primary_key=True)
    identidade_id = Column(String(80), ForeignKey("identidades.id", ondelete="RESTRICT"), nullable=False, unique=True)
    perfil = Column(String(20), nullable=False)
    setor_id = Column(String(64), ForeignKey("setores.id", ondelete="RESTRICT"), nullable=True)
    ativo = Column(Boolean, nullable=False, default=True, server_default=true())
    revisao = Column(Integer, nullable=False, default=1, server_default=text("1"))
    ingresso_em = Column(DateTime(timezone=True), nullable=True)
    criado_em = coluna_criado_em()
    atualizado_em = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class PedidoAcesso(Base):
    """Solicitação pública de acesso, decidida pela coordenação do setor."""

    __tablename__ = "pedidos_acesso"
    __table_args__ = (
        CheckConstraint("situacao IN ('pendente','aprovado','recusado')", name="situacao"),
        CheckConstraint(
            "situacao = 'pendente' OR (decidido_por IS NOT NULL AND decidido_em IS NOT NULL)",
            name="decisao_completa",
        ),
        CheckConstraint("situacao <> 'recusado' OR motivo IS NOT NULL", name="recusa_motivada"),
        CheckConstraint("revisao > 0", name="revisao"),
        Index("ix_pedidos_acesso_setor_situacao", "setor_id", "situacao"),
    )

    id = Column(String(36), primary_key=True)
    nome = Column(String(120), nullable=False)
    email = Column(String(254), nullable=False, unique=True)
    identificacao_funcional = Column(String(64), nullable=False, unique=True)
    setor_id = Column(String(64), ForeignKey("setores.id", ondelete="RESTRICT"), nullable=False)
    situacao = Column(String(12), nullable=False, default="pendente", server_default="pendente")
    revisao = Column(Integer, nullable=False, default=1, server_default=text("1"))
    solicitado_em = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    decidido_por = Column(String(80), ForeignKey("identidades.id", ondelete="RESTRICT"), nullable=True)
    decidido_em = Column(DateTime(timezone=True), nullable=True)
    motivo = Column(String(300), nullable=True)


class EventoAcesso(Base):
    """Trilha imutável das decisões sobre pedidos de acesso."""

    __tablename__ = "eventos_acesso"
    __table_args__ = (
        CheckConstraint("origem IN ('publica','coordenacao')", name="origem"),
        CheckConstraint("acao IN ('solicitado','aprovado','recusado')", name="acao"),
        Index("ix_eventos_acesso_pedido_horario", "pedido_id", "horario"),
    )

    id = Column(String(36), primary_key=True)
    pedido_id = Column(String(36), ForeignKey("pedidos_acesso.id", ondelete="RESTRICT"), nullable=False)
    setor_id = Column(String(64), ForeignKey("setores.id", ondelete="RESTRICT"), nullable=False)
    ator_id = Column(String(80), ForeignKey("identidades.id", ondelete="RESTRICT"), nullable=True)
    origem = Column(String(12), nullable=False)
    acao = Column(String(12), nullable=False)
    motivo = Column(String(300), nullable=True)
    anterior = Column(JSON, nullable=True)
    novo = Column(JSON, nullable=False)
    vinculo_novo = Column(JSON, nullable=True)
    horario = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class EventoEquipe(Base):
    """Trilha imutável de ativação e desativação de vínculos da equipe."""

    __tablename__ = "eventos_equipe"
    __table_args__ = (
        CheckConstraint("acao IN ('desativar','reativar')", name="acao"),
        Index("ix_eventos_equipe_vinculo_horario", "vinculo_id", "horario"),
    )

    id = Column(String(36), primary_key=True)
    vinculo_id = Column(String(100), ForeignKey("vinculos.id", ondelete="RESTRICT"), nullable=False)
    setor_id = Column(String(64), ForeignKey("setores.id", ondelete="RESTRICT"), nullable=False)
    ator_id = Column(String(80), ForeignKey("identidades.id", ondelete="RESTRICT"), nullable=False)
    acao = Column(String(12), nullable=False)
    motivo = Column(String(300), nullable=False)
    anterior = Column(JSON, nullable=False)
    novo = Column(JSON, nullable=False)
    horario = Column(DateTime(timezone=True), nullable=False, default=utcnow)
