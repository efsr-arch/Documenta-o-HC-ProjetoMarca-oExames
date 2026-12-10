"""f07_1_fundacao_relacional

Revision ID: a7c3e91b2d10
Revises: f5a1c9d2e4b0
Create Date: 2026-12-09 11:20:26.216228

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a7c3e91b2d10'
down_revision: Union[str, Sequence[str], None] = 'f5a1c9d2e4b0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Cria o modelo relacional da F07 (acesso, filas e configurações)."""
    # audit_logs pode já existir (criada antes por create_all); nunca recriar nem remover.
    if 'audit_logs' not in set(sa.inspect(op.get_bind()).get_table_names()):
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
        sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_logs'))
        )
        with op.batch_alter_table('audit_logs', schema=None) as batch_op:
            batch_op.create_index(batch_op.f('ix_audit_logs_acao'), ['acao'], unique=False)
            batch_op.create_index(batch_op.f('ix_audit_logs_categoria'), ['categoria'], unique=False)
            batch_op.create_index(batch_op.f('ix_audit_logs_id'), ['id'], unique=False)
            batch_op.create_index(batch_op.f('ix_audit_logs_recurso'), ['recurso'], unique=False)
            batch_op.create_index(batch_op.f('ix_audit_logs_usuario'), ['usuario'], unique=False)

    op.create_table('identidades',
    sa.Column('id', sa.String(length=80), nullable=False),
    sa.Column('usuario', sa.String(length=80), nullable=False),
    sa.Column('nome', sa.String(length=180), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=True),
    sa.Column('ativo', sa.Boolean(), server_default=sa.true(), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_identidades')),
    sa.UniqueConstraint('email', name=op.f('uq_identidades_email')),
    sa.UniqueConstraint('usuario', name=op.f('uq_identidades_usuario'))
    )
    op.create_table('preparos_catalogo',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('chave', sa.String(length=300), nullable=False),
    sa.Column('sistema', sa.String(length=10), nullable=False),
    sa.Column('codigo', sa.String(length=120), nullable=False),
    sa.Column('contexto', sa.String(length=255), nullable=True),
    sa.Column('nome_exame', sa.String(length=255), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("sistema IN ('AGHU','local')", name=op.f('ck_preparos_catalogo_sistema')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_preparos_catalogo')),
    sa.UniqueConstraint('chave', name=op.f('uq_preparos_catalogo_chave'))
    )
    op.create_table('setores',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('nome', sa.String(length=180), nullable=False),
    sa.Column('ativo', sa.Boolean(), server_default=sa.true(), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_setores')),
    sa.UniqueConstraint('nome', name=op.f('uq_setores_nome'))
    )
    op.create_table('eventos_configuracao',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('tipo', sa.String(length=12), nullable=False),
    sa.Column('setor_id', sa.String(length=64), nullable=False),
    sa.Column('chave', sa.String(length=300), nullable=True),
    sa.Column('acao', sa.String(length=40), nullable=False),
    sa.Column('ator_id', sa.String(length=80), nullable=False),
    sa.Column('motivo', sa.String(length=300), nullable=False),
    sa.Column('anterior', sa.JSON(), nullable=True),
    sa.Column('novo', sa.JSON(), nullable=True),
    sa.Column('resultados', sa.JSON(), nullable=True),
    sa.Column('horario', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("tipo IN ('preparo','prioridade')", name=op.f('ck_eventos_configuracao_tipo')),
    sa.ForeignKeyConstraint(['ator_id'], ['identidades.id'], name=op.f('fk_eventos_configuracao_ator_id_identidades'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['setor_id'], ['setores.id'], name=op.f('fk_eventos_configuracao_setor_id_setores'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_eventos_configuracao'))
    )
    with op.batch_alter_table('eventos_configuracao', schema=None) as batch_op:
        batch_op.create_index('ix_eventos_configuracao_tipo_setor_horario', ['tipo', 'setor_id', 'horario'], unique=False)

    op.create_table('lotes_importacao',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('setor_id', sa.String(length=64), nullable=False),
    sa.Column('origem', sa.String(length=20), server_default='AGHU', nullable=False),
    sa.Column('arquivo_nome', sa.String(length=255), nullable=True),
    sa.Column('hash_conteudo', sa.String(length=64), nullable=False),
    sa.Column('total_linhas', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('total_solicitacoes', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('criado_por', sa.String(length=80), nullable=True),
    sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("origem IN ('AGHU')", name=op.f('ck_lotes_importacao_origem')),
    sa.ForeignKeyConstraint(['criado_por'], ['identidades.id'], name=op.f('fk_lotes_importacao_criado_por_identidades'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['setor_id'], ['setores.id'], name=op.f('fk_lotes_importacao_setor_id_setores'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_lotes_importacao')),
    sa.UniqueConstraint('setor_id', 'hash_conteudo', name='setor_hash')
    )
    with op.batch_alter_table('lotes_importacao', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_lotes_importacao_setor_id'), ['setor_id'], unique=False)

    op.create_table('pedidos_acesso',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('nome', sa.String(length=120), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('identificacao_funcional', sa.String(length=64), nullable=False),
    sa.Column('setor_id', sa.String(length=64), nullable=False),
    sa.Column('situacao', sa.String(length=12), server_default='pendente', nullable=False),
    sa.Column('revisao', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('solicitado_em', sa.DateTime(timezone=True), nullable=False),
    sa.Column('decidido_por', sa.String(length=80), nullable=True),
    sa.Column('decidido_em', sa.DateTime(timezone=True), nullable=True),
    sa.Column('motivo', sa.String(length=300), nullable=True),
    sa.CheckConstraint("situacao <> 'recusado' OR motivo IS NOT NULL", name=op.f('ck_pedidos_acesso_recusa_motivada')),
    sa.CheckConstraint("situacao = 'pendente' OR (decidido_por IS NOT NULL AND decidido_em IS NOT NULL)", name=op.f('ck_pedidos_acesso_decisao_completa')),
    sa.CheckConstraint("situacao IN ('pendente','aprovado','recusado')", name=op.f('ck_pedidos_acesso_situacao')),
    sa.CheckConstraint('revisao > 0', name=op.f('ck_pedidos_acesso_revisao')),
    sa.ForeignKeyConstraint(['decidido_por'], ['identidades.id'], name=op.f('fk_pedidos_acesso_decidido_por_identidades'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['setor_id'], ['setores.id'], name=op.f('fk_pedidos_acesso_setor_id_setores'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_pedidos_acesso')),
    sa.UniqueConstraint('email', name=op.f('uq_pedidos_acesso_email')),
    sa.UniqueConstraint('identificacao_funcional', name=op.f('uq_pedidos_acesso_identificacao_funcional'))
    )
    with op.batch_alter_table('pedidos_acesso', schema=None) as batch_op:
        batch_op.create_index('ix_pedidos_acesso_setor_situacao', ['setor_id', 'situacao'], unique=False)

    op.create_table('preparos_versao',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('catalogo_id', sa.Integer(), nullable=False),
    sa.Column('setor_id', sa.String(length=64), nullable=False),
    sa.Column('numero', sa.Integer(), nullable=False),
    sa.Column('tipo', sa.String(length=24), server_default='instrucoes', nullable=False),
    sa.Column('estado', sa.String(length=16), server_default='rascunho', nullable=False),
    sa.Column('instrucoes', sa.Text(), nullable=False),
    sa.Column('recomendacoes', sa.Text(), nullable=True),
    sa.Column('fonte', sa.String(length=240), nullable=False),
    sa.Column('validacao', sa.String(length=16), server_default='demonstrativo', nullable=False),
    sa.Column('autora_id', sa.String(length=80), nullable=True),
    sa.Column('motivo', sa.String(length=300), nullable=False),
    sa.Column('revisao', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('criada_em', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('alterado_em', sa.DateTime(timezone=True), nullable=True),
    sa.Column('alterado_por', sa.String(length=80), nullable=True),
    sa.Column('autorizada_em', sa.DateTime(timezone=True), nullable=True),
    sa.Column('autorizada_por', sa.String(length=80), nullable=True),
    sa.Column('publicada_em', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("estado IN ('rascunho','aguardando','autorizada','vigente','anterior','substituida','desativada')", name=op.f('ck_preparos_versao_estado')),
    sa.CheckConstraint("tipo IN ('instrucoes','sem_preparo_explicito')", name=op.f('ck_preparos_versao_tipo')),
    sa.CheckConstraint("validacao IN ('demonstrativo','oficial')", name=op.f('ck_preparos_versao_validacao')),
    sa.CheckConstraint('numero > 0 AND revisao > 0', name=op.f('ck_preparos_versao_numeracao')),
    sa.ForeignKeyConstraint(['alterado_por'], ['identidades.id'], name=op.f('fk_preparos_versao_alterado_por_identidades'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['autora_id'], ['identidades.id'], name=op.f('fk_preparos_versao_autora_id_identidades'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['autorizada_por'], ['identidades.id'], name=op.f('fk_preparos_versao_autorizada_por_identidades'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['catalogo_id'], ['preparos_catalogo.id'], name=op.f('fk_preparos_versao_catalogo_id_preparos_catalogo'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['setor_id'], ['setores.id'], name=op.f('fk_preparos_versao_setor_id_setores'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_preparos_versao')),
    sa.UniqueConstraint('catalogo_id', 'setor_id', 'numero', name='catalogo_setor_numero')
    )
    with op.batch_alter_table('preparos_versao', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_preparos_versao_setor_id'), ['setor_id'], unique=False)
        batch_op.create_index('uq_preparos_versao_vigente', ['catalogo_id', 'setor_id'], unique=True, sqlite_where=sa.text("estado = 'vigente'"), postgresql_where=sa.text("estado = 'vigente'"))

    op.create_table('prioridade_versoes',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('setor_id', sa.String(length=64), nullable=False),
    sa.Column('versao', sa.Integer(), nullable=False),
    sa.Column('revisao', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('peso_sid', sa.Integer(), nullable=False),
    sa.Column('peso_localizacao', sa.Integer(), nullable=False),
    sa.Column('peso_especialidade', sa.Integer(), nullable=False),
    sa.Column('regras', sa.String(length=255), nullable=False),
    sa.Column('autora_id', sa.String(length=80), nullable=True),
    sa.Column('publicada_em', sa.DateTime(timezone=True), nullable=True),
    sa.Column('motivo', sa.String(length=300), nullable=False),
    sa.Column('situacao', sa.String(length=10), server_default='vigente', nullable=False),
    sa.CheckConstraint("situacao IN ('vigente','anterior')", name=op.f('ck_prioridade_versoes_situacao')),
    sa.CheckConstraint('peso_sid + peso_localizacao + peso_especialidade = 100', name=op.f('ck_prioridade_versoes_soma_pesos')),
    sa.CheckConstraint('peso_sid BETWEEN 0 AND 100 AND peso_localizacao BETWEEN 0 AND 100 AND peso_especialidade BETWEEN 0 AND 100', name=op.f('ck_prioridade_versoes_faixa_pesos')),
    sa.CheckConstraint('versao > 0 AND revisao > 0', name=op.f('ck_prioridade_versoes_numeracao')),
    sa.ForeignKeyConstraint(['autora_id'], ['identidades.id'], name=op.f('fk_prioridade_versoes_autora_id_identidades'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['setor_id'], ['setores.id'], name=op.f('fk_prioridade_versoes_setor_id_setores'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_prioridade_versoes')),
    sa.UniqueConstraint('setor_id', 'versao', name='setor_versao')
    )
    with op.batch_alter_table('prioridade_versoes', schema=None) as batch_op:
        batch_op.create_index('uq_prioridade_versoes_vigente', ['setor_id'], unique=True, sqlite_where=sa.text("situacao = 'vigente'"), postgresql_where=sa.text("situacao = 'vigente'"))

    op.create_table('vinculos',
    sa.Column('id', sa.String(length=100), nullable=False),
    sa.Column('identidade_id', sa.String(length=80), nullable=False),
    sa.Column('perfil', sa.String(length=20), nullable=False),
    sa.Column('setor_id', sa.String(length=64), nullable=True),
    sa.Column('ativo', sa.Boolean(), server_default=sa.true(), nullable=False),
    sa.Column('revisao', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('ingresso_em', sa.DateTime(timezone=True), nullable=True),
    sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('atualizado_em', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("(perfil = 'administrador' AND setor_id IS NULL) OR (perfil <> 'administrador' AND setor_id IS NOT NULL)", name=op.f('ck_vinculos_perfil_setor')),
    sa.CheckConstraint("perfil IN ('marcadora','coordenadora','administrador')", name=op.f('ck_vinculos_perfil')),
    sa.CheckConstraint('revisao > 0', name=op.f('ck_vinculos_revisao')),
    sa.ForeignKeyConstraint(['identidade_id'], ['identidades.id'], name=op.f('fk_vinculos_identidade_id_identidades'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['setor_id'], ['setores.id'], name=op.f('fk_vinculos_setor_id_setores'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_vinculos')),
    sa.UniqueConstraint('identidade_id', name=op.f('uq_vinculos_identidade_id'))
    )
    with op.batch_alter_table('vinculos', schema=None) as batch_op:
        batch_op.create_index('ix_vinculos_setor_perfil_ativo', ['setor_id', 'perfil', 'ativo'], unique=False)

    op.create_table('eventos_acesso',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('pedido_id', sa.String(length=36), nullable=False),
    sa.Column('setor_id', sa.String(length=64), nullable=False),
    sa.Column('ator_id', sa.String(length=80), nullable=True),
    sa.Column('origem', sa.String(length=12), nullable=False),
    sa.Column('acao', sa.String(length=12), nullable=False),
    sa.Column('motivo', sa.String(length=300), nullable=True),
    sa.Column('anterior', sa.JSON(), nullable=True),
    sa.Column('novo', sa.JSON(), nullable=False),
    sa.Column('vinculo_novo', sa.JSON(), nullable=True),
    sa.Column('horario', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("acao IN ('solicitado','aprovado','recusado')", name=op.f('ck_eventos_acesso_acao')),
    sa.CheckConstraint("origem IN ('publica','coordenacao')", name=op.f('ck_eventos_acesso_origem')),
    sa.ForeignKeyConstraint(['ator_id'], ['identidades.id'], name=op.f('fk_eventos_acesso_ator_id_identidades'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['pedido_id'], ['pedidos_acesso.id'], name=op.f('fk_eventos_acesso_pedido_id_pedidos_acesso'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['setor_id'], ['setores.id'], name=op.f('fk_eventos_acesso_setor_id_setores'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_eventos_acesso'))
    )
    with op.batch_alter_table('eventos_acesso', schema=None) as batch_op:
        batch_op.create_index('ix_eventos_acesso_pedido_horario', ['pedido_id', 'horario'], unique=False)

    op.create_table('eventos_equipe',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('vinculo_id', sa.String(length=100), nullable=False),
    sa.Column('setor_id', sa.String(length=64), nullable=False),
    sa.Column('ator_id', sa.String(length=80), nullable=False),
    sa.Column('acao', sa.String(length=12), nullable=False),
    sa.Column('motivo', sa.String(length=300), nullable=False),
    sa.Column('anterior', sa.JSON(), nullable=False),
    sa.Column('novo', sa.JSON(), nullable=False),
    sa.Column('horario', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("acao IN ('desativar','reativar')", name=op.f('ck_eventos_equipe_acao')),
    sa.ForeignKeyConstraint(['ator_id'], ['identidades.id'], name=op.f('fk_eventos_equipe_ator_id_identidades'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['setor_id'], ['setores.id'], name=op.f('fk_eventos_equipe_setor_id_setores'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['vinculo_id'], ['vinculos.id'], name=op.f('fk_eventos_equipe_vinculo_id_vinculos'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_eventos_equipe'))
    )
    with op.batch_alter_table('eventos_equipe', schema=None) as batch_op:
        batch_op.create_index('ix_eventos_equipe_vinculo_horario', ['vinculo_id', 'horario'], unique=False)

    op.create_table('solicitacoes',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('setor_id', sa.String(length=64), nullable=False),
    sa.Column('protocolo', sa.String(length=64), nullable=False),
    sa.Column('codigo_externo', sa.String(length=120), nullable=True),
    sa.Column('origem', sa.String(length=20), nullable=True),
    sa.Column('paciente', sa.String(length=255), nullable=False),
    sa.Column('prontuario', sa.String(length=64), nullable=True),
    sa.Column('codigo_paciente', sa.String(length=64), nullable=True),
    sa.Column('exame', sa.String(length=255), nullable=False),
    sa.Column('codigo_preparo_local', sa.String(length=120), nullable=True),
    sa.Column('contexto_preparo', sa.String(length=255), nullable=True),
    sa.Column('clinica', sa.String(length=180), nullable=False),
    sa.Column('unidade_solicitante', sa.String(length=180), nullable=True),
    sa.Column('solicitante_codigo', sa.String(length=64), nullable=True),
    sa.Column('solicitante_nome', sa.String(length=180), nullable=True),
    sa.Column('data_solicitacao', sa.Date(), nullable=False),
    sa.Column('data_original', sa.String(length=32), nullable=True),
    sa.Column('situacao', sa.String(length=40), server_default='Pendente', nullable=False),
    sa.Column('atribuicao_vinculo_id', sa.String(length=100), nullable=True),
    sa.Column('atribuicao_revisao', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('responsavel_legado', sa.String(length=180), nullable=True),
    sa.Column('lote_id', sa.Integer(), nullable=True),
    sa.Column('informacoes_pendentes', sa.JSON(), nullable=True),
    sa.Column('evidencias_prioridade', sa.JSON(), nullable=True),
    sa.Column('prioridade_congelada', sa.JSON(), nullable=True),
    sa.Column('revisao', sa.Integer(), server_default=sa.text('1'), nullable=False),
    sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('atualizado_em', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("origem IS NULL OR origem IN ('AGHU')", name=op.f('ck_solicitacoes_origem')),
    sa.CheckConstraint('atribuicao_vinculo_id IS NULL OR responsavel_legado IS NULL', name=op.f('ck_solicitacoes_responsavel_unico')),
    sa.CheckConstraint('revisao > 0 AND atribuicao_revisao > 0', name=op.f('ck_solicitacoes_revisao')),
    sa.ForeignKeyConstraint(['atribuicao_vinculo_id'], ['vinculos.id'], name=op.f('fk_solicitacoes_atribuicao_vinculo_id_vinculos'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['lote_id'], ['lotes_importacao.id'], name=op.f('fk_solicitacoes_lote_id_lotes_importacao'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['setor_id'], ['setores.id'], name=op.f('fk_solicitacoes_setor_id_setores'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_solicitacoes')),
    sa.UniqueConstraint('setor_id', 'protocolo', name='setor_protocolo')
    )
    with op.batch_alter_table('solicitacoes', schema=None) as batch_op:
        batch_op.create_index('ix_solicitacoes_atribuicao', ['atribuicao_vinculo_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_solicitacoes_lote_id'), ['lote_id'], unique=False)
        batch_op.create_index('ix_solicitacoes_setor_data', ['setor_id', 'data_solicitacao'], unique=False)
        batch_op.create_index('ix_solicitacoes_setor_situacao', ['setor_id', 'situacao'], unique=False)
        batch_op.create_index('uq_solicitacoes_setor_codigo_externo', ['setor_id', 'codigo_externo'], unique=True, sqlite_where=sa.text('codigo_externo IS NOT NULL'), postgresql_where=sa.text('codigo_externo IS NOT NULL'))

    op.create_table('itens_solicitacao',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('solicitacao_id', sa.Integer(), nullable=False),
    sa.Column('linha', sa.Integer(), nullable=False),
    sa.Column('codigo', sa.String(length=80), nullable=False),
    sa.Column('nome', sa.String(length=255), nullable=True),
    sa.Column('contexto_preparo', sa.String(length=255), nullable=True),
    sa.Column('evidencias_prioridade', sa.JSON(), nullable=True),
    sa.Column('prioridade_congelada', sa.JSON(), nullable=True),
    sa.ForeignKeyConstraint(['solicitacao_id'], ['solicitacoes.id'], name=op.f('fk_itens_solicitacao_solicitacao_id_solicitacoes'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_itens_solicitacao')),
    sa.UniqueConstraint('solicitacao_id', 'linha', name='solicitacao_linha')
    )
    op.create_table('movimentacoes_fila',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('solicitacao_id', sa.Integer(), nullable=False),
    sa.Column('setor_id', sa.String(length=64), nullable=False),
    sa.Column('tipo', sa.String(length=20), nullable=False),
    sa.Column('vinculo_origem_id', sa.String(length=100), nullable=True),
    sa.Column('vinculo_destino_id', sa.String(length=100), nullable=True),
    sa.Column('situacao_anterior', sa.String(length=40), nullable=True),
    sa.Column('situacao_nova', sa.String(length=40), nullable=True),
    sa.Column('motivo', sa.Text(), nullable=True),
    sa.Column('ator_id', sa.String(length=80), nullable=True),
    sa.Column('dados', sa.JSON(), nullable=True),
    sa.Column('horario', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("tipo IN ('importacao','atribuicao','redistribuicao','situacao','pendencia')", name=op.f('ck_movimentacoes_fila_tipo')),
    sa.ForeignKeyConstraint(['ator_id'], ['identidades.id'], name=op.f('fk_movimentacoes_fila_ator_id_identidades'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['setor_id'], ['setores.id'], name=op.f('fk_movimentacoes_fila_setor_id_setores'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['solicitacao_id'], ['solicitacoes.id'], name=op.f('fk_movimentacoes_fila_solicitacao_id_solicitacoes'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['vinculo_destino_id'], ['vinculos.id'], name=op.f('fk_movimentacoes_fila_vinculo_destino_id_vinculos'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['vinculo_origem_id'], ['vinculos.id'], name=op.f('fk_movimentacoes_fila_vinculo_origem_id_vinculos'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_movimentacoes_fila'))
    )
    with op.batch_alter_table('movimentacoes_fila', schema=None) as batch_op:
        batch_op.create_index('ix_movimentacoes_fila_setor_horario', ['setor_id', 'horario'], unique=False)
        batch_op.create_index('ix_movimentacoes_fila_solicitacao_horario', ['solicitacao_id', 'horario'], unique=False)

    op.create_table('pendencias_solicitacao',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('solicitacao_id', sa.Integer(), nullable=False),
    sa.Column('tipo', sa.String(length=40), nullable=False),
    sa.Column('descricao', sa.String(length=255), nullable=False),
    sa.Column('resolvida', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('decisao', sa.Text(), nullable=True),
    sa.Column('resolvido_por', sa.String(length=80), nullable=True),
    sa.Column('resolvido_em', sa.DateTime(timezone=True), nullable=True),
    sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint('NOT resolvida OR (resolvido_por IS NOT NULL AND resolvido_em IS NOT NULL AND decisao IS NOT NULL)', name=op.f('ck_pendencias_solicitacao_resolucao_completa')),
    sa.ForeignKeyConstraint(['resolvido_por'], ['identidades.id'], name=op.f('fk_pendencias_solicitacao_resolvido_por_identidades'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['solicitacao_id'], ['solicitacoes.id'], name=op.f('fk_pendencias_solicitacao_solicitacao_id_solicitacoes'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_pendencias_solicitacao'))
    )
    with op.batch_alter_table('pendencias_solicitacao', schema=None) as batch_op:
        batch_op.create_index('ix_pendencias_solicitacao_estado', ['solicitacao_id', 'resolvida'], unique=False)



def downgrade() -> None:
    """Remove somente as tabelas criadas pela F07.1, preservando dados anteriores."""
    with op.batch_alter_table('pendencias_solicitacao', schema=None) as batch_op:
        batch_op.drop_index('ix_pendencias_solicitacao_estado')

    op.drop_table('pendencias_solicitacao')
    with op.batch_alter_table('movimentacoes_fila', schema=None) as batch_op:
        batch_op.drop_index('ix_movimentacoes_fila_solicitacao_horario')
        batch_op.drop_index('ix_movimentacoes_fila_setor_horario')

    op.drop_table('movimentacoes_fila')
    op.drop_table('itens_solicitacao')
    with op.batch_alter_table('solicitacoes', schema=None) as batch_op:
        batch_op.drop_index('uq_solicitacoes_setor_codigo_externo', sqlite_where=sa.text('codigo_externo IS NOT NULL'), postgresql_where=sa.text('codigo_externo IS NOT NULL'))
        batch_op.drop_index('ix_solicitacoes_setor_situacao')
        batch_op.drop_index('ix_solicitacoes_setor_data')
        batch_op.drop_index(batch_op.f('ix_solicitacoes_lote_id'))
        batch_op.drop_index('ix_solicitacoes_atribuicao')

    op.drop_table('solicitacoes')
    with op.batch_alter_table('eventos_equipe', schema=None) as batch_op:
        batch_op.drop_index('ix_eventos_equipe_vinculo_horario')

    op.drop_table('eventos_equipe')
    with op.batch_alter_table('eventos_acesso', schema=None) as batch_op:
        batch_op.drop_index('ix_eventos_acesso_pedido_horario')

    op.drop_table('eventos_acesso')
    with op.batch_alter_table('vinculos', schema=None) as batch_op:
        batch_op.drop_index('ix_vinculos_setor_perfil_ativo')

    op.drop_table('vinculos')
    with op.batch_alter_table('prioridade_versoes', schema=None) as batch_op:
        batch_op.drop_index('uq_prioridade_versoes_vigente', sqlite_where=sa.text("situacao = 'vigente'"), postgresql_where=sa.text("situacao = 'vigente'"))

    op.drop_table('prioridade_versoes')
    with op.batch_alter_table('preparos_versao', schema=None) as batch_op:
        batch_op.drop_index('uq_preparos_versao_vigente', sqlite_where=sa.text("estado = 'vigente'"), postgresql_where=sa.text("estado = 'vigente'"))
        batch_op.drop_index(batch_op.f('ix_preparos_versao_setor_id'))

    op.drop_table('preparos_versao')
    with op.batch_alter_table('pedidos_acesso', schema=None) as batch_op:
        batch_op.drop_index('ix_pedidos_acesso_setor_situacao')

    op.drop_table('pedidos_acesso')
    with op.batch_alter_table('lotes_importacao', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_lotes_importacao_setor_id'))

    op.drop_table('lotes_importacao')
    with op.batch_alter_table('eventos_configuracao', schema=None) as batch_op:
        batch_op.drop_index('ix_eventos_configuracao_tipo_setor_horario')

    op.drop_table('eventos_configuracao')
    op.drop_table('setores')
    op.drop_table('preparos_catalogo')
    op.drop_table('identidades')
    # audit_logs é preservada: contém a trilha de auditoria e é anterior a esta revisão.
