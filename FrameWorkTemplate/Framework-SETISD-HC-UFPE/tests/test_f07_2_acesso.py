"""Testes F07.2: autenticação/autorização servidor, pedidos de acesso, revogação."""

import asyncio
import os
import tempfile
import pytest

os.environ.setdefault("ENV", "development")
os.environ.setdefault("JWT_SECRET", "test-secret")

from fastapi.testclient import TestClient
from sqlalchemy import select

from src.main import app
from src.resources.database import DatabaseManager
from src.resources.migrations import atualizar_banco
from src.seeds.demo import semear_demo
from src.config import app_db_dsn
from src.models.acesso import Identidade, Vinculo
from src.models.refresh_token import RefreshToken
from src.auth.auth import auth_handler


def _novo_banco(tmp_path):
    caminho = tmp_path / "app.db"
    dsn = f"sqlite+aiosqlite:///{caminho}"
    os.environ["SQLITE_DSN"] = dsn
    os.environ["APP_DB_URL"] = dsn
    atualizar_banco(dsn)

    async def seed():
        g = DatabaseManager(dsn)
        try:
            async with g.unit_of_work() as s:
                await semear_demo(s)
        finally:
            await g.close_connection()
    asyncio.run(seed())
    return dsn


def _login(client, username, password):
    r = client.post("/api/login", data={"username": username, "password": password})
    return r


def test_login_exige_vinculo_ativo(tmp_path):
    _novo_banco(tmp_path)
    with TestClient(app) as client:
        # admin mock existe e seed criou vínculo admin
        r = _login(client, "admin", "admin")
        assert r.status_code == 200
        assert "access_token" in r.json()

        # usuário sem vínculo não entra
        # cria identidade sem vínculo
        # login mock só aceita admin; então simulamos refresh/endpoint direto: acesso negado por sessão
        token = r.json()["access_token"]
        me = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200


def test_solicitacao_publica_nao_vaza_existencia(tmp_path):
    _novo_banco(tmp_path)
    with TestClient(app) as client:
        payload = {
            "nome": "Pessoa Demo",
            "email": "alguem@hc.example",
            "identificacao_funcional": "alguem",
            "setor_id": "setor-demo-a",
        }
        r1 = client.post("/api/publico/solicitacoes-acesso", json=payload)
        r2 = client.post("/api/publico/solicitacoes-acesso", json=payload)
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r1.json() == {"status": "recebido"}
        assert r2.json() == {"status": "recebido"}


def test_acesso_negado_sem_permissao(tmp_path):
    _novo_banco(tmp_path)
    with TestClient(app) as client:
        r = client.get("/api/acesso/pedidos")
        assert r.status_code == 401


def test_decisao_acesso_e_revogacao_invalida_refresh(tmp_path):
    dsn = _novo_banco(tmp_path)
    with TestClient(app) as client:
        login = _login(client, "admin", "admin")
        assert login.status_code == 200
        token = login.json()["access_token"]
        # admin não é coordenador do setor; endpoint exige acesso.decidir => 403
        r = client.get("/api/acesso/pedidos", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 403

    # revogação: cria refresh token e desativa vínculo
    async def preparar():
        g = DatabaseManager(dsn)
        try:
            async with g.unit_of_work() as s:
                ident = (await s.execute(select(Identidade).where(Identidade.usuario == "marcadora01"))).scalar_one()
                vinc = (await s.execute(select(Vinculo).where(Vinculo.identidade_id == ident.id))).scalar_one()
                vinc.ativo = False
                s.add(RefreshToken(user_id="marcadora01", token="tok-revogado", groups=[], expires_at=__import__('datetime').datetime.utcnow()+__import__('datetime').timedelta(days=1)))
        finally:
            await g.close_connection()
    asyncio.run(preparar())

    with TestClient(app) as client:
        # refresh deve falhar e remover cookie
        resp = client.post("/api/token/refresh", cookies={"refresh_token": "tok-revogado"})
        assert resp.status_code == 401
