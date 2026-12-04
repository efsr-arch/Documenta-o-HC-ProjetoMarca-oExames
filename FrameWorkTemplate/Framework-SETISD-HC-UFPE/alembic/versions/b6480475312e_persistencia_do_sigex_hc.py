"""persistencia do SIGEx HC

Revision ID: b6480475312e
Revises: 8a2efbe37bb6
Create Date: 2026-12-03 23:12:57.146044

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b6480475312e'
down_revision: Union[str, Sequence[str], None] = '8a2efbe37bb6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    context = op.get_context()
    inspector = None if context.as_sql else sa.inspect(op.get_bind())
    existing = set(inspector.get_table_names()) if inspector else set()
    if "audit_logs" not in existing:
        op.create_table('audit_logs',
            sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('usuario', sa.String(), nullable=False),
            sa.Column('categoria', sa.String(), nullable=False),
            sa.Column('acao', sa.String(), nullable=False),
            sa.Column('recurso', sa.String(), nullable=False),
            sa.Column('dados_anteriores', sa.Text(), nullable=True),
            sa.Column('dados_novos', sa.Text(), nullable=True),
            sa.Column('ip_origem', sa.String(), nullable=True),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_audit_logs_acao'), 'audit_logs', ['acao'], unique=False)
        op.create_index(op.f('ix_audit_logs_categoria'), 'audit_logs', ['categoria'], unique=False)
        op.create_index(op.f('ix_audit_logs_id'), 'audit_logs', ['id'], unique=False)
        op.create_index(op.f('ix_audit_logs_recurso'), 'audit_logs', ['recurso'], unique=False)
        op.create_index(op.f('ix_audit_logs_usuario'), 'audit_logs', ['usuario'], unique=False)
    if inspector and "refresh_tokens" in existing:
        columns = {column["name"] for column in inspector.get_columns("refresh_tokens")}
        if "groups" not in columns:
            op.add_column("refresh_tokens", sa.Column("groups", sa.JSON(), nullable=True))
    if "refresh_tokens" not in existing:
        op.create_table('refresh_tokens',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.String(), nullable=True),
            sa.Column('token', sa.String(), nullable=True),
            sa.Column('groups', sa.JSON(), nullable=True),
            sa.Column('expires_at', sa.DateTime(), nullable=False),
            sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=True),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_refresh_tokens_id'), 'refresh_tokens', ['id'], unique=False)
        op.create_index(op.f('ix_refresh_tokens_token'), 'refresh_tokens', ['token'], unique=True)
        op.create_index(op.f('ix_refresh_tokens_user_id'), 'refresh_tokens', ['user_id'], unique=False)
    if "sigex_action_receipts" not in existing:
        op.create_table('sigex_action_receipts',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('actor', sa.String(length=128), nullable=False),
            sa.Column('request_key', sa.String(length=96), nullable=False),
            sa.Column('signature', sa.String(length=64), nullable=False),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('actor', 'request_key')
        )
    if "sigex_exams" not in existing:
        op.create_table('sigex_exams',
            sa.Column('code', sa.String(length=64), nullable=False),
            sa.Column('name', sa.String(length=255), nullable=False),
            sa.Column('unit', sa.String(length=255), nullable=False),
            sa.Column('area', sa.String(length=255), nullable=True),
            sa.Column('duration_minutes', sa.Integer(), nullable=True),
            sa.Column('source', sa.String(length=255), nullable=False),
            sa.Column('active', sa.Boolean(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.Column('updated_by', sa.String(length=128), nullable=False),
            sa.CheckConstraint('duration_minutes IS NULL OR duration_minutes BETWEEN 1 AND 1440'),
            sa.PrimaryKeyConstraint('code')
        )
    if "sigex_intake_batches" not in existing:
        op.create_table('sigex_intake_batches',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('digest', sa.String(length=64), nullable=False),
            sa.Column('content_hash', sa.String(length=64), nullable=True),
            sa.Column('source', sa.String(length=30), nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('created_by', sa.String(length=150), nullable=False),
            sa.Column('totals', sa.JSON(), nullable=False),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('digest')
        )
        op.create_index(op.f('ix_sigex_intake_batches_created_at'), 'sigex_intake_batches', ['created_at'], unique=False)
    if "sigex_items" not in existing:
        op.create_table('sigex_items',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('request_code', sa.String(length=100), nullable=False),
            sa.Column('patient_name', sa.String(length=250), nullable=True),
            sa.Column('prontuario', sa.String(length=100), nullable=True),
            sa.Column('exam_code', sa.String(length=100), nullable=False),
            sa.Column('exam_name', sa.String(length=250), nullable=False),
            sa.Column('unit', sa.String(length=250), nullable=True),
            sa.Column('professional_id', sa.String(length=100), nullable=True),
            sa.Column('professional_name', sa.String(length=250), nullable=True),
            sa.Column('requested_at', sa.DateTime(), nullable=False),
            sa.Column('imported_at', sa.DateTime(), nullable=False),
            sa.Column('source', sa.String(length=30), nullable=False),
            sa.Column('source_identity', sa.String(length=120), nullable=True),
            sa.Column('status', sa.String(length=30), nullable=False),
            sa.Column('version', sa.Integer(), nullable=False),
            sa.Column('issues', sa.JSON(), nullable=False),
            sa.Column('phone', sa.String(length=30), nullable=True),
            sa.Column('sid', sa.String(length=80), nullable=True),
            sa.Column('location_category', sa.String(length=80), nullable=True),
            sa.Column('specialty_category', sa.String(length=80), nullable=True),
            sa.Column('age_years', sa.Integer(), nullable=True),
            sa.Column('contact_outcome', sa.String(length=30), nullable=True),
            sa.Column('contact_slot_id', sa.Integer(), nullable=True),
            sa.Column('priority_score', sa.Float(), nullable=True),
            sa.Column('priority_result', sa.JSON(), nullable=True),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('source_identity')
        )
        op.create_index(op.f('ix_sigex_items_exam_code'), 'sigex_items', ['exam_code'], unique=False)
        op.create_index(op.f('ix_sigex_items_prontuario'), 'sigex_items', ['prontuario'], unique=False)
        op.create_index(op.f('ix_sigex_items_request_code'), 'sigex_items', ['request_code'], unique=False)
        op.create_index('ix_sigex_queue', 'sigex_items', ['status', 'requested_at', 'id'], unique=False)
    if "sigex_memberships" not in existing:
        op.create_table('sigex_memberships',
            sa.Column('username', sa.String(length=150), nullable=False),
            sa.Column('role', sa.String(length=30), nullable=False),
            sa.Column('active', sa.Boolean(), nullable=False),
            sa.PrimaryKeyConstraint('username')
        )
    if "sigex_priority_versions" not in existing:
        op.create_table('sigex_priority_versions',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('settings', sa.JSON(), nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('created_by', sa.String(length=150), nullable=False),
            sa.Column('published_at', sa.DateTime(), nullable=True),
            sa.Column('published_by', sa.String(length=150), nullable=True),
            sa.PrimaryKeyConstraint('id')
        )
    if "sigex_intake_lines" not in existing:
        op.create_table('sigex_intake_lines',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('batch_id', sa.Integer(), nullable=False),
            sa.Column('line', sa.Integer(), nullable=False),
            sa.Column('result', sa.String(length=20), nullable=False),
            sa.Column('item_id', sa.Integer(), nullable=True),
            sa.Column('issues', sa.JSON(), nullable=False),
            sa.Column('declared', sa.JSON(), nullable=False),
            sa.Column('candidates', sa.JSON(), nullable=False),
            sa.ForeignKeyConstraint(['batch_id'], ['sigex_intake_batches.id'], ),
            sa.ForeignKeyConstraint(['item_id'], ['sigex_items.id'], ),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('batch_id', 'line', name='uq_sigex_intake_line')
        )
        op.create_index(op.f('ix_sigex_intake_lines_item_id'), 'sigex_intake_lines', ['item_id'], unique=False)
    if "sigex_preparations" not in existing:
        op.create_table('sigex_preparations',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('exam_code', sa.String(length=64), nullable=False),
            sa.Column('version', sa.Integer(), nullable=False),
            sa.Column('instructions', sa.Text(), nullable=False),
            sa.Column('recommendations', sa.Text(), nullable=True),
            sa.Column('source', sa.String(length=255), nullable=False),
            sa.Column('status', sa.String(length=16), nullable=False),
            sa.Column('created_by', sa.String(length=128), nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('validation_reference', sa.String(length=255), nullable=True),
            sa.Column('validated_at', sa.DateTime(), nullable=True),
            sa.Column('validated_by', sa.String(length=128), nullable=True),
            sa.CheckConstraint("status != 'vigente' OR (validated_at IS NOT NULL AND validation_reference IS NOT NULL)"),
            sa.CheckConstraint("status IN ('rascunho','vigente','arquivada')"),
            sa.CheckConstraint('version >= 1'),
            sa.ForeignKeyConstraint(['exam_code'], ['sigex_exams.code'], ),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('exam_code', 'version')
        )
        op.create_index('ix_sigex_preparation_vigente', 'sigex_preparations', ['exam_code'], unique=True, sqlite_where=sa.text("status = 'vigente'"), postgresql_where=sa.text("status = 'vigente'"))
    if "sigex_rules" not in existing:
        op.create_table('sigex_rules',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('exam_a', sa.String(length=64), nullable=False),
            sa.Column('exam_b', sa.String(length=64), nullable=False),
            sa.Column('min_gap_minutes', sa.Integer(), nullable=False),
            sa.Column('mandatory', sa.Boolean(), nullable=False),
            sa.Column('reason', sa.String(length=500), nullable=False),
            sa.Column('source', sa.String(length=255), nullable=False),
            sa.Column('active', sa.Boolean(), nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('created_by', sa.String(length=128), nullable=False),
            sa.CheckConstraint('min_gap_minutes BETWEEN 1 AND 525600'),
            sa.ForeignKeyConstraint(['exam_a'], ['sigex_exams.code'], ),
            sa.ForeignKeyConstraint(['exam_b'], ['sigex_exams.code'], ),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index('ix_sigex_rules_exam_pair', 'sigex_rules', ['exam_a', 'exam_b'], unique=False)
    if "sigex_slots" not in existing:
        op.create_table('sigex_slots',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('exam_code', sa.String(length=64), nullable=False),
            sa.Column('unit', sa.String(length=255), nullable=False),
            sa.Column('resource', sa.String(length=255), nullable=True),
            sa.Column('starts_at', sa.DateTime(), nullable=False),
            sa.Column('ends_at', sa.DateTime(), nullable=False),
            sa.Column('capacity', sa.Integer(), nullable=False),
            sa.Column('blocked', sa.Boolean(), nullable=False),
            sa.Column('source', sa.String(length=255), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.Column('updated_by', sa.String(length=128), nullable=False),
            sa.CheckConstraint('capacity BETWEEN 1 AND 1000'),
            sa.CheckConstraint('starts_at < ends_at'),
            sa.ForeignKeyConstraint(['exam_code'], ['sigex_exams.code'], ),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index('ix_sigex_slot_exam_start', 'sigex_slots', ['exam_code', 'starts_at'], unique=False)
        op.create_index('ix_sigex_slot_unit_resource_start', 'sigex_slots', ['unit', 'resource', 'starts_at'], unique=False)
    if "sigex_bookings" not in existing:
        op.create_table('sigex_bookings',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('item_id', sa.Integer(), nullable=False),
            sa.Column('slot_id', sa.Integer(), nullable=False),
            sa.Column('status', sa.String(length=16), nullable=False),
            sa.Column('confirmed_at', sa.DateTime(), nullable=False),
            sa.Column('confirmed_by', sa.String(length=128), nullable=False),
            sa.Column('preparation_id', sa.Integer(), nullable=True),
            sa.Column('aghu_reference', sa.String(length=128), nullable=True),
            sa.Column('aghu_at', sa.DateTime(), nullable=True),
            sa.Column('aghu_by', sa.String(length=128), nullable=True),
            sa.Column('prep_sent_version_id', sa.Integer(), nullable=True),
            sa.Column('prep_sent_at', sa.DateTime(), nullable=True),
            sa.Column('prep_sent_by', sa.String(length=128), nullable=True),
            sa.Column('closed_at', sa.DateTime(), nullable=True),
            sa.Column('closed_by', sa.String(length=128), nullable=True),
            sa.Column('reused', sa.Boolean(), nullable=False),
            sa.CheckConstraint("status IN ('confirmada','agendada','realizada','ausencia','cancelada','reagendada')"),
            sa.ForeignKeyConstraint(['item_id'], ['sigex_items.id'], ),
            sa.ForeignKeyConstraint(['prep_sent_version_id'], ['sigex_preparations.id'], ),
            sa.ForeignKeyConstraint(['preparation_id'], ['sigex_preparations.id'], ),
            sa.ForeignKeyConstraint(['slot_id'], ['sigex_slots.id'], ),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index('ix_sigex_booking_active_item', 'sigex_bookings', ['item_id'], unique=True, sqlite_where=sa.text("status IN ('confirmada', 'agendada')"), postgresql_where=sa.text("status IN ('confirmada', 'agendada')"))
        op.create_index('ix_sigex_booking_slot_status', 'sigex_bookings', ['slot_id', 'status'], unique=False)
        op.create_index(op.f('ix_sigex_bookings_item_id'), 'sigex_bookings', ['item_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_sigex_bookings_item_id'), table_name='sigex_bookings')
    op.drop_index('ix_sigex_booking_slot_status', table_name='sigex_bookings')
    op.drop_index('ix_sigex_booking_active_item', table_name='sigex_bookings', sqlite_where=sa.text("status IN ('confirmada', 'agendada')"), postgresql_where=sa.text("status IN ('confirmada', 'agendada')"))
    op.drop_table('sigex_bookings')
    op.drop_index('ix_sigex_slot_unit_resource_start', table_name='sigex_slots')
    op.drop_index('ix_sigex_slot_exam_start', table_name='sigex_slots')
    op.drop_table('sigex_slots')
    op.drop_index('ix_sigex_rules_exam_pair', table_name='sigex_rules')
    op.drop_table('sigex_rules')
    op.drop_index('ix_sigex_preparation_vigente', table_name='sigex_preparations', sqlite_where=sa.text("status = 'vigente'"), postgresql_where=sa.text("status = 'vigente'"))
    op.drop_table('sigex_preparations')
    op.drop_index(op.f('ix_sigex_intake_lines_item_id'), table_name='sigex_intake_lines')
    op.drop_table('sigex_intake_lines')
    op.drop_table('sigex_priority_versions')
    op.drop_table('sigex_memberships')
    op.drop_index('ix_sigex_queue', table_name='sigex_items')
    op.drop_index(op.f('ix_sigex_items_request_code'), table_name='sigex_items')
    op.drop_index(op.f('ix_sigex_items_prontuario'), table_name='sigex_items')
    op.drop_index(op.f('ix_sigex_items_exam_code'), table_name='sigex_items')
    op.drop_table('sigex_items')
    op.drop_index(op.f('ix_sigex_intake_batches_created_at'), table_name='sigex_intake_batches')
    op.drop_table('sigex_intake_batches')
    op.drop_table('sigex_exams')
    op.drop_table('sigex_action_receipts')
    # As tabelas institucionais podem anteceder esta revisão.
