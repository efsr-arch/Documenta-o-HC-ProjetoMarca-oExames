"""
Modelos de Entrada e Filas (F07.1 / F07.3)
==========================================
Lotes de importação, solicitações, itens de exame, pendências e movimentações.
Todas as solicitações pertencem a um setor; `protocolo` é a chave local e
`codigo_externo` (AGHU) nunca é inventado: fica nulo quando ausente.
"""

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, Index, Integer, String,
    Text, UniqueConstraint, false, text,
)

from sqlalchemy.orm import relationship

from ..resources.database import Base
from ._comum import coluna_criado_em, utcnow

TIPOS_MOVIMENTACAO = ("importacao", "atribuicao", "redistribuicao", "situacao", "pendencia")


class LoteImportacao(Base):
    """Lote importado. O hash do conteúdo por setor garante idempotência da importação."""

    __tablename__ = "lotes_importacao"
    __table_args__ = (
        UniqueConstraint("setor_id", "hash_conteudo", name="setor_hash"),
        CheckConstraint("origem IN ('AGHU')", name="origem"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    setor_id = Column(String(64), ForeignKey("setores.id", ondelete="RESTRICT"), nullable=False, index=True)
    origem = Column(String(20), nullable=False, default="AGHU", server_default="AGHU")
    arquivo_nome = Column(String(255), nullable=True)
    hash_conteudo = Column(String(64), nullable=False)
    total_linhas = Column(Integer, nullable=False, default=0, server_default=text("0"))
    total_solicitacoes = Column(Integer, nullable=False, default=0, server_default=text("0"))
    criado_por = Column(String(80), ForeignKey("identidades.id", ondelete="RESTRICT"), nullable=True)
    criado_em = coluna_criado_em()


class Solicitacao(Base):
    """Solicitação de exame em fila, isolada por setor."""

    __tablename__ = "solicitacoes"
    __table_args__ = (
        UniqueConstraint("setor_id", "protocolo", name="setor_protocolo"),
        # Duplicidade por código externo só é verificável quando ele existe.
        Index(
            "uq_solicitacoes_setor_codigo_externo", "setor_id", "codigo_externo", unique=True,
            sqlite_where=text("codigo_externo IS NOT NULL"),
            postgresql_where=text("codigo_externo IS NOT NULL"),
        ),
        CheckConstraint("origem IS NULL OR origem IN ('AGHU')", name="origem"),
        CheckConstraint("revisao > 0 AND atribuicao_revisao > 0", name="revisao"),
        CheckConstraint(
            "atribuicao_vinculo_id IS NULL OR responsavel_legado IS NULL", name="responsavel_unico",
        ),
        Index("ix_solicitacoes_setor_situacao", "setor_id", "situacao"),
        Index("ix_solicitacoes_setor_data", "setor_id", "data_solicitacao"),
        Index("ix_solicitacoes_atribuicao", "atribuicao_vinculo_id"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    setor_id = Column(String(64), ForeignKey("setores.id", ondelete="RESTRICT"), nullable=False)
    protocolo = Column(String(64), nullable=False)
    codigo_externo = Column(String(120), nullable=True)
    origem = Column(String(20), nullable=True)
    paciente = Column(String(255), nullable=False)
    prontuario = Column(String(64), nullable=True)
    codigo_paciente = Column(String(64), nullable=True)
    exame = Column(String(255), nullable=False)
    codigo_preparo_local = Column(String(120), nullable=True)
    contexto_preparo = Column(String(255), nullable=True)
    clinica = Column(String(180), nullable=False)
    unidade_solicitante = Column(String(180), nullable=True)
    solicitante_codigo = Column(String(64), nullable=True)
    solicitante_nome = Column(String(180), nullable=True)
    data_solicitacao = Column(Date, nullable=False)
    data_original = Column(String(32), nullable=True)
    situacao = Column(String(40), nullable=False, default="Pendente", server_default="Pendente")
    # Responsável verificável (vínculo) ou rótulo legado não verificado; nunca ambos.
    atribuicao_vinculo_id = Column(String(100), ForeignKey("vinculos.id", ondelete="RESTRICT"), nullable=True)
    atribuicao_revisao = Column(Integer, nullable=False, default=1, server_default=text("1"))
    responsavel_legado = Column(String(180), nullable=True)
    lote_id = Column(Integer, ForeignKey("lotes_importacao.id", ondelete="RESTRICT"), nullable=True, index=True)
    informacoes_pendentes = Column(JSON, nullable=True)
    evidencias_prioridade = Column(JSON, nullable=True)
    prioridade_congelada = Column(JSON, nullable=True)
    revisao = Column(Integer, nullable=False, default=1, server_default=text("1"))
    criado_em = coluna_criado_em()
    atualizado_em = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    itens = relationship("ItemSolicitacao", cascade="all, delete-orphan", order_by="ItemSolicitacao.linha")
    pendencias = relationship("PendenciaSolicitacao", cascade="all, delete-orphan", order_by="PendenciaSolicitacao.id")


class ItemSolicitacao(Base):
    """Exame individual de uma solicitação, na ordem da linha importada."""

    __tablename__ = "itens_solicitacao"
    __table_args__ = (UniqueConstraint("solicitacao_id", "linha", name="solicitacao_linha"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    solicitacao_id = Column(Integer, ForeignKey("solicitacoes.id", ondelete="CASCADE"), nullable=False)
    linha = Column(Integer, nullable=False)
    codigo = Column(String(80), nullable=False)
    nome = Column(String(255), nullable=True)
    contexto_preparo = Column(String(255), nullable=True)
    evidencias_prioridade = Column(JSON, nullable=True)
    prioridade_congelada = Column(JSON, nullable=True)


class PendenciaSolicitacao(Base):
    """Pendência de dados ou duplicidade, resolvida com registro da decisão."""

    __tablename__ = "pendencias_solicitacao"
    __table_args__ = (
        CheckConstraint(
            "NOT resolvida OR (resolvido_por IS NOT NULL AND resolvido_em IS NOT NULL AND decisao IS NOT NULL)",
            name="resolucao_completa",
        ),
        Index("ix_pendencias_solicitacao_estado", "solicitacao_id", "resolvida"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    solicitacao_id = Column(Integer, ForeignKey("solicitacoes.id", ondelete="CASCADE"), nullable=False)
    tipo = Column(String(40), nullable=False)
    descricao = Column(String(255), nullable=False)
    resolvida = Column(Boolean, nullable=False, default=False, server_default=false())
    decisao = Column(Text, nullable=True)
    resolvido_por = Column(String(80), ForeignKey("identidades.id", ondelete="RESTRICT"), nullable=True)
    resolvido_em = Column(DateTime(timezone=True), nullable=True)
    criado_em = coluna_criado_em()


class MovimentacaoFila(Base):
    """Histórico imutável de importações, atribuições, redistribuições e mudanças de situação."""

    __tablename__ = "movimentacoes_fila"
    __table_args__ = (
        CheckConstraint(
            "tipo IN ('importacao','atribuicao','redistribuicao','situacao','pendencia')", name="tipo",
        ),
        Index("ix_movimentacoes_fila_solicitacao_horario", "solicitacao_id", "horario"),
        Index("ix_movimentacoes_fila_setor_horario", "setor_id", "horario"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    solicitacao_id = Column(Integer, ForeignKey("solicitacoes.id", ondelete="RESTRICT"), nullable=False)
    setor_id = Column(String(64), ForeignKey("setores.id", ondelete="RESTRICT"), nullable=False)
    tipo = Column(String(20), nullable=False)
    vinculo_origem_id = Column(String(100), ForeignKey("vinculos.id", ondelete="RESTRICT"), nullable=True)
    vinculo_destino_id = Column(String(100), ForeignKey("vinculos.id", ondelete="RESTRICT"), nullable=True)
    situacao_anterior = Column(String(40), nullable=True)
    situacao_nova = Column(String(40), nullable=True)
    motivo = Column(Text, nullable=True)
    ator_id = Column(String(80), ForeignKey("identidades.id", ondelete="RESTRICT"), nullable=True)
    dados = Column(JSON, nullable=True)
    horario = Column(DateTime(timezone=True), nullable=False, default=utcnow)
