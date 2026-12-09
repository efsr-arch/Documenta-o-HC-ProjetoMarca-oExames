"""f07_5_vinculo_acompanhamento_item

Revision ID: b8d4f02a1c33
Revises: a7c3e91b2d10
Create Date: 2026-12-09 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'b8d4f02a1c33'
down_revision: Union[str, Sequence[str], None] = 'a7c3e91b2d10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    cols = {c['name'] for c in insp.get_columns('acompanhamentos_exame')}
    if 'item_solicitacao_id' not in cols:
        with op.batch_alter_table('acompanhamentos_exame', schema=None) as batch_op:
            batch_op.add_column(sa.Column('item_solicitacao_id', sa.Integer(), nullable=True))
            batch_op.create_index('ix_acompanhamentos_exame_item_solicitacao_id', ['item_solicitacao_id'], unique=False)
            batch_op.create_foreign_key(
                'fk_acompanhamentos_exame_item_solicitacao_id_itens_solicitacao',
                'itens_solicitacao', ['item_solicitacao_id'], ['id'], ondelete='SET NULL'
            )


def downgrade() -> None:
    with op.batch_alter_table('acompanhamentos_exame', schema=None) as batch_op:
        batch_op.drop_constraint('fk_acompanhamentos_exame_item_solicitacao_id_itens_solicitacao', type_='foreignkey')
        batch_op.drop_index('ix_acompanhamentos_exame_item_solicitacao_id')
        batch_op.drop_column('item_solicitacao_id')
