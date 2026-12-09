"""Testes da F07.1: migrations, restrições, transações e seed reproduzível."""

import asyncio
import hashlib
import json
import sqlite3

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError

from src.helpers.concorrencia import ConflitoDeRevisao, atualizar_por_revisao
from src.models.acesso import Identidade, PedidoAcesso, Setor, Vinculo
from src.models.configuracao import PrioridadeVersao
from src.models.fila import PendenciaSolicitacao, Solicitacao
from src.resources.database import Base, DatabaseManager
from src.resources.migrations import atualizar_banco, configuracao_alembic
from src.seeds import demo

REVISAO_F07_1 = "a7c3e91b2d10"
REVISAO_F05 = "f5a1c9d2e4b0"
TABELAS_F07 = {
    "setores", "identidades", "vinculos", "pedidos_acesso", "eventos_acesso", "eventos_equipe",
    "lotes_importacao", "solicitacoes", "itens_solicitacao", "pendencias_solicitacao",
    "movimentacoes_fila", "preparos_catalogo", "preparos_versao", "prioridade_versoes",
    "eventos_configuracao",
}


def dsn(caminho) -> str:
    return f"sqlite+aiosqlite:///{caminho}"


def sync(caminho):
    return sqlite3.connect(caminho)


@pytest.fixture
def banco(tmp_path):
    caminho = tmp_path / "app.db"
    atualizar_banco(dsn(caminho))
    return caminho


def executar(caminho, coroutine_factory):
    async def principal():
        gerenciador = DatabaseManager(dsn(caminho))
        try:
            return await coroutine_factory(gerenciador)
        finally:
            await gerenciador.close_connection()
    return asyncio.run(principal())


def test_migrations_criam_modelo_completo_sem_divergencia(banco):
    engine = create_engine(f"sqlite:///{banco}")
    with engine.connect() as conexao:
        assert TABELAS_F07 <= set(inspect(conexao).get_table_names())
        revisao = conexao.execute(text("SELECT version_num FROM alembic_version")).scalar()
        assert revisao == REVISAO_F07_1
        contexto = MigrationContext.configure(conexao, opts={"compare_type": True})
        assert compare_metadata(contexto, Base.metadata) == []
    engine.dispose()


def test_upgrade_idempotente_e_ciclo_downgrade_upgrade_preserva_dados(tmp_path):
    caminho = tmp_path / "app.db"
    atualizar_banco(dsn(caminho), REVISAO_F05)
    with sync(caminho) as c:
        c.execute("INSERT INTO refresh_tokens (user_id, token, expires_at) VALUES ('u','t','2030-01-01')")
        c.execute(
            "INSERT INTO acompanhamentos_exame (item_key, solicitacao_id, paciente, exame_nome, responsavel, status, versao,"
            " created_at, updated_at) VALUES ('k1','s1','Paciente X','Tomografia','Não atribuído','PENDENTE',1,"
            "'2026-01-01','2026-01-01')"
        )
        # audit_logs criada antes pelo create_all legado: não pode ser recriada nem perdida.
        c.execute("CREATE TABLE audit_logs (id INTEGER PRIMARY KEY, created_at DATETIME NOT NULL, usuario VARCHAR NOT NULL,"
                  " categoria VARCHAR NOT NULL, acao VARCHAR NOT NULL, recurso VARCHAR NOT NULL, dados_anteriores TEXT,"
                  " dados_novos TEXT, ip_origem VARCHAR)")
        c.execute("INSERT INTO audit_logs (created_at, usuario, categoria, acao, recurso) VALUES ('2026-01-01','u','SEGURANCA','A','r')")

    def contagens():
        with sync(caminho) as c:
            return [c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                    for t in ("refresh_tokens", "acompanhamentos_exame", "audit_logs")]

    atualizar_banco(dsn(caminho))
    assert contagens() == [1, 1, 1]
    atualizar_banco(dsn(caminho))  # reaplicar não altera nada
    command.downgrade(configuracao_alembic(dsn(caminho)), REVISAO_F05)
    with sync(caminho) as c:
        tabelas = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert not (TABELAS_F07 & tabelas) and "audit_logs" in tabelas
    assert contagens() == [1, 1, 1]
    atualizar_banco(dsn(caminho))
    assert contagens() == [1, 1, 1]


def test_fk_ativas_e_restricoes_de_integridade(banco):
    async def cenario(g):
        async with g.unit_of_work() as s:
            s.add(Setor(id="s1", nome="S1"))
            s.add(Identidade(id="i1", usuario="u1", nome="N1"))
            s.add(Identidade(id="i2", usuario="u2", nome="N2"))
        casos = {
            "fk": lambda s: s.add(Vinculo(id="v0", identidade_id="inexistente", perfil="marcadora", setor_id="s1")),
            "perfil": lambda s: s.add(Vinculo(id="v0", identidade_id="i1", perfil="root", setor_id="s1")),
            "marcadora sem setor": lambda s: s.add(Vinculo(id="v0", identidade_id="i1", perfil="marcadora", setor_id=None)),
            "admin com setor": lambda s: s.add(Vinculo(id="v0", identidade_id="i1", perfil="administrador", setor_id="s1")),
            "recusa sem motivo": lambda s: s.add(PedidoAcesso(id="p0", nome="n", email="e@hc.example", identificacao_funcional="f",
                                                              setor_id="s1", situacao="recusado", decidido_por="i1",
                                                              decidido_em=demo.INSTANTE)),
            "pesos != 100": lambda s: s.add(PrioridadeVersao(setor_id="s1", versao=1, peso_sid=50, peso_localizacao=50,
                                                             peso_especialidade=50, regras="r", motivo="m")),
        }
        for nome, adicionar in casos.items():
            with pytest.raises(IntegrityError):
                async with g.unit_of_work() as s:
                    adicionar(s)
        async with g.unit_of_work() as s:
            s.add(Vinculo(id="v1", identidade_id="i1", perfil="marcadora", setor_id="s1"))
        with pytest.raises(IntegrityError):  # uma identidade, um vínculo
            async with g.unit_of_work() as s:
                s.add(Vinculo(id="v2", identidade_id="i1", perfil="coordenadora", setor_id="s1"))
        # no máximo uma versão vigente de prioridade por setor
        base = dict(setor_id="s1", peso_sid=34, peso_localizacao=33, peso_especialidade=33, regras="r", motivo="m")
        async with g.unit_of_work() as s:
            s.add(PrioridadeVersao(versao=1, situacao="vigente", **base))
        with pytest.raises(IntegrityError):
            async with g.unit_of_work() as s:
                s.add(PrioridadeVersao(versao=2, situacao="vigente", **base))
        async with g.unit_of_work() as s:
            s.add(PrioridadeVersao(versao=2, situacao="anterior", **base))
        # código externo: nulo repetido é permitido; valor repetido no mesmo setor, não
        dados = dict(setor_id="s1", paciente="P", exame="E", clinica="C", data_solicitacao=demo.INSTANTE.date())
        async with g.unit_of_work() as s:
            s.add(Solicitacao(protocolo="1", **dados)); s.add(Solicitacao(protocolo="2", **dados))
            s.add(Solicitacao(protocolo="3", codigo_externo="X", **dados))
        for protocolo, externo in (("4", "X"), ("1", None)):
            with pytest.raises(IntegrityError):
                async with g.unit_of_work() as s:
                    s.add(Solicitacao(protocolo=protocolo, codigo_externo=externo, **dados))
        # pendência resolvida exige decisão registrada
        async with g.unit_of_work() as s:
            solicitacao_id = (await s.execute(select(Solicitacao.id).limit(1))).scalar_one()
        with pytest.raises(IntegrityError):
            async with g.unit_of_work() as s:
                s.add(PendenciaSolicitacao(solicitacao_id=solicitacao_id, tipo="dados", descricao="d", resolvida=True))
        # responsável: vínculo verificável ou rótulo legado, nunca ambos
        with pytest.raises(IntegrityError):
            async with g.unit_of_work() as s:
                s.add(Solicitacao(protocolo="5", atribuicao_vinculo_id="v1", responsavel_legado="x", **dados))
    executar(banco, cenario)


def test_unit_of_work_desfaz_tudo_em_caso_de_erro(banco):
    async def cenario(g):
        with pytest.raises(RuntimeError):
            async with g.unit_of_work() as s:
                s.add(Setor(id="s1", nome="S1"))
                await s.flush()
                raise RuntimeError("falha no meio da operação")
        async with g.unit_of_work() as s:
            return (await s.execute(select(Setor))).scalars().all()
    assert executar(banco, cenario) == []


def test_revisao_otimista_impede_atualizacao_perdida(banco):
    async def cenario(g):
        async with g.unit_of_work() as s:
            s.add(Setor(id="s1", nome="S1")); s.add(Identidade(id="i1", usuario="u1", nome="N"))
            s.add(Vinculo(id="v1", identidade_id="i1", perfil="marcadora", setor_id="s1"))

        async def desativar():
            try:
                async with g.unit_of_work() as s:
                    await atualizar_por_revisao(s, Vinculo, {"id": "v1"}, 1, {"ativo": False})
                return "ok"
            except ConflitoDeRevisao:
                return "conflito"

        resultados = await asyncio.gather(desativar(), desativar())
        async with g.unit_of_work() as s:
            vinculo = await s.get(Vinculo, "v1")
        return sorted(resultados), vinculo.revisao, vinculo.ativo
    assert executar(banco, cenario) == (["conflito", "ok"], 2, False)


def test_sqlite_usa_fk_wal_e_busy_timeout(banco):
    async def cenario(g):
        async with g.unit_of_work() as s:
            return [(await s.execute(text(f"PRAGMA {p}"))).scalar() for p in ("foreign_keys", "journal_mode", "busy_timeout")]
    assert executar(banco, cenario) == [1, "wal", 5000]


def _impressao(caminho) -> str:
    resumo = {}
    with sync(caminho) as c:
        for (tabela,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'alembic%' "
                                   "AND name NOT LIKE 'sqlite%' ORDER BY name").fetchall():
            resumo[tabela] = c.execute(f"SELECT * FROM {tabela} ORDER BY 1").fetchall()
    return hashlib.sha256(json.dumps(resumo, default=str, sort_keys=True).encode()).hexdigest()


def test_seed_idempotente_e_reproduzivel(tmp_path):
    caminhos = [tmp_path / "a.db", tmp_path / "b.db"]
    for caminho in caminhos:
        atualizar_banco(dsn(caminho))

        async def semear(g):
            async with g.unit_of_work() as s:
                return await demo.semear_demo(s)
        primeira = executar(caminho, semear)
        assert primeira["solicitacoes"] == 12 and primeira["vinculos"] == 6 and primeira["setores"] == 2
        assert executar(caminho, semear) == {}  # segunda execução não cria nada
    assert _impressao(caminhos[0]) == _impressao(caminhos[1])
    with sync(caminhos[0]) as c:
        legado, = c.execute("SELECT COUNT(*) FROM solicitacoes WHERE responsavel_legado IS NOT NULL").fetchone()
        sem_resp, = c.execute("SELECT COUNT(*) FROM solicitacoes WHERE atribuicao_vinculo_id IS NULL "
                              "AND responsavel_legado IS NULL").fetchone()
        assert (legado, sem_resp) == (2, 4)


def test_seed_recusado_em_producao(banco, monkeypatch):
    monkeypatch.setattr(demo.settings, "ENV", "production")

    async def semear(g):
        async with g.unit_of_work() as s:
            await demo.semear_demo(s)
    with pytest.raises(RuntimeError):
        executar(banco, semear)
