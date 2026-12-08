"""create acompanhamento tables for feat-05

Revision ID: f5a1c9d2e4b0
Revises: 8a2efbe37bb6
Create Date: 2026-12-07 23:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f5a1c9d2e4b0"
down_revision: Union[str, Sequence[str], None] = "8a2efbe37bb6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Cria as tabelas de confirmação do paciente, painel AGHU e acompanhamento."""
    bind = op.get_bind()
    existing_tables = set(sa.inspect(bind).get_table_names())

    if "acompanhamentos_exame" not in existing_tables:
        op.create_table(
            "acompanhamentos_exame",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("item_key", sa.String(length=180), nullable=False),
            sa.Column("solicitacao_id", sa.String(length=120), nullable=False),
            sa.Column("codigo_externo", sa.String(length=120), nullable=True),
            sa.Column("paciente", sa.String(length=255), nullable=False),
            sa.Column("prontuario", sa.String(length=64), nullable=True),
            sa.Column("exame_codigo", sa.String(length=80), nullable=True),
            sa.Column("exame_nome", sa.String(length=255), nullable=False),
            sa.Column("clinica", sa.String(length=180), nullable=True),
            sa.Column("unidade_solicitante", sa.String(length=180), nullable=True),
            sa.Column("data_solicitacao", sa.String(length=32), nullable=True),
            sa.Column("responsavel", sa.String(length=180), nullable=False),
            sa.Column("status", sa.String(length=40), nullable=False),
            sa.Column("versao", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_acompanhamentos_exame_id", "acompanhamentos_exame", ["id"], unique=False)
        op.create_index("ix_acompanhamentos_exame_item_key", "acompanhamentos_exame", ["item_key"], unique=True)
        op.create_index("ix_acompanhamentos_exame_solicitacao_id", "acompanhamentos_exame", ["solicitacao_id"], unique=False)
        op.create_index("ix_acompanhamentos_exame_codigo_externo", "acompanhamentos_exame", ["codigo_externo"], unique=False)
        op.create_index("ix_acompanhamentos_exame_prontuario", "acompanhamentos_exame", ["prontuario"], unique=False)
        op.create_index("ix_acompanhamentos_exame_status", "acompanhamentos_exame", ["status"], unique=False)

    if "preparos_exame" not in existing_tables:
        op.create_table(
            "preparos_exame",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("exame_chave", sa.String(length=120), nullable=False),
            sa.Column("exame_nome", sa.String(length=255), nullable=False),
            sa.Column("versao", sa.Integer(), nullable=False),
            sa.Column("titulo", sa.String(length=255), nullable=False),
            sa.Column("instrucoes", sa.Text(), nullable=False),
            sa.Column("demonstrativo", sa.Boolean(), nullable=False),
            sa.Column("ativo", sa.Boolean(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_preparos_exame_id", "preparos_exame", ["id"], unique=False)
        op.create_index("ix_preparos_exame_exame_chave", "preparos_exame", ["exame_chave"], unique=False)
        op.create_index("ix_preparos_exame_ativo", "preparos_exame", ["ativo"], unique=False)

    if "agendamentos_exame" not in existing_tables:
        op.create_table(
            "agendamentos_exame",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("acompanhamento_id", sa.Integer(), nullable=False),
            sa.Column("ativo", sa.Boolean(), nullable=False),
            sa.Column("data_agendada", sa.String(length=10), nullable=False),
            sa.Column("hora_agendada", sa.String(length=5), nullable=False),
            sa.Column("local_execucao", sa.String(length=255), nullable=False),
            sa.Column("slot_referencia", sa.String(length=120), nullable=True),
            sa.Column("observacao_vaga", sa.Text(), nullable=True),
            sa.Column("confirmado_paciente_em", sa.DateTime(timezone=True), nullable=False),
            sa.Column("confirmado_por", sa.String(length=180), nullable=False),
            sa.Column("aghu_conferido", sa.Boolean(), nullable=False),
            sa.Column("aghu_referencia", sa.String(length=120), nullable=True),
            sa.Column("aghu_registrado_em", sa.DateTime(timezone=True), nullable=True),
            sa.Column("aghu_registrado_por", sa.String(length=180), nullable=True),
            sa.Column("preparo_id", sa.Integer(), nullable=True),
            sa.Column("preparo_versao", sa.Integer(), nullable=True),
            sa.Column("preparo_canal", sa.String(length=60), nullable=True),
            sa.Column("preparo_enviado_em", sa.DateTime(timezone=True), nullable=True),
            sa.Column("preparo_enviado_por", sa.String(length=180), nullable=True),
            sa.Column("desfecho", sa.String(length=40), nullable=True),
            sa.Column("desfecho_em", sa.DateTime(timezone=True), nullable=True),
            sa.Column("desfecho_por", sa.String(length=180), nullable=True),
            sa.Column("motivo_desfecho", sa.Text(), nullable=True),
            sa.Column("aghu_liberacao_conferida", sa.Boolean(), nullable=False),
            sa.ForeignKeyConstraint(["acompanhamento_id"], ["acompanhamentos_exame.id"]),
            sa.ForeignKeyConstraint(["preparo_id"], ["preparos_exame.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_agendamentos_exame_id", "agendamentos_exame", ["id"], unique=False)
        op.create_index("ix_agendamentos_exame_acompanhamento_id", "agendamentos_exame", ["acompanhamento_id"], unique=False)
        op.create_index("ix_agendamentos_exame_ativo", "agendamentos_exame", ["ativo"], unique=False)

    if "contatos_paciente" not in existing_tables:
        op.create_table(
            "contatos_paciente",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("acompanhamento_id", sa.Integer(), nullable=False),
            sa.Column("canal", sa.String(length=60), nullable=False),
            sa.Column("resultado", sa.String(length=40), nullable=False),
            sa.Column("data_proposta", sa.String(length=10), nullable=True),
            sa.Column("hora_proposta", sa.String(length=5), nullable=True),
            sa.Column("observacao", sa.Text(), nullable=True),
            sa.Column("registrado_por", sa.String(length=180), nullable=False),
            sa.Column("registrado_em", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["acompanhamento_id"], ["acompanhamentos_exame.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_contatos_paciente_id", "contatos_paciente", ["id"], unique=False)
        op.create_index("ix_contatos_paciente_acompanhamento_id", "contatos_paciente", ["acompanhamento_id"], unique=False)

    if "eventos_acompanhamento" not in existing_tables:
        op.create_table(
            "eventos_acompanhamento",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("acompanhamento_id", sa.Integer(), nullable=False),
            sa.Column("tipo_evento", sa.String(length=60), nullable=False),
            sa.Column("descricao", sa.String(length=255), nullable=False),
            sa.Column("status_anterior", sa.String(length=40), nullable=True),
            sa.Column("status_novo", sa.String(length=40), nullable=True),
            sa.Column("motivo", sa.Text(), nullable=True),
            sa.Column("usuario", sa.String(length=180), nullable=False),
            sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["acompanhamento_id"], ["acompanhamentos_exame.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_eventos_acompanhamento_id", "eventos_acompanhamento", ["id"], unique=False)
        op.create_index("ix_eventos_acompanhamento_acompanhamento_id", "eventos_acompanhamento", ["acompanhamento_id"], unique=False)
        op.create_index("ix_eventos_acompanhamento_tipo_evento", "eventos_acompanhamento", ["tipo_evento"], unique=False)


def downgrade() -> None:
    """Remove as tabelas criadas nesta revisão."""
    bind = op.get_bind()
    existing_tables = set(sa.inspect(bind).get_table_names())

    for table in (
        "eventos_acompanhamento",
        "contatos_paciente",
        "agendamentos_exame",
        "preparos_exame",
        "acompanhamentos_exame",
    ):
        if table in existing_tables:
            op.drop_table(table)
