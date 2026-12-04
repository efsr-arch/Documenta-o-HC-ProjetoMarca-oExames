# tests/test_auth.py

def test_login_mock_success(client):
    """
    Testa o login com credenciais de mock válidas (admin / admin).
    """
    response = client.post(
        "/api/login",
        data={"username": "admin", "password": "admin"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

def test_login_mock_invalid_credentials(client):
    """
    Testa o login com credenciais inválidas.
    """
    response = client.post(
        "/api/login",
        data={"username": "invalid_user", "password": "wrong_password"}
    )
    assert response.status_code == 401
    data = response.json()
    assert "detail" in data

def test_read_users_me_with_token(client):
    """
    Testa a rota /api/users/me enviando um token de acesso válido.
    """
    # 1. Faz login para obter o token
    login_response = client.post(
        "/api/login",
        data={"username": "admin", "password": "admin"}
    )
    token = login_response.json()["access_token"]

    # 2. Chama a rota /api/users/me enviando o Header Authorization
    headers = {"Authorization": f"Bearer {token}"}
    me_response = client.get("/api/users/me", headers=headers)
    
    assert me_response.status_code == 200
    user_data = me_response.json()
    assert user_data["username"] == "admin"


def test_sigex_demo_accounts_receive_persisted_profiles_and_role_permissions(client):
    """Regresses the successful framework login that previously lacked a SIGEx profile."""
    profiles = {
        "admin": ("admin", "administrador"),
        "coordenadora": ("coordenadora", "coordenadora"),
        "marcadora": ("marcadora", "marcadora"),
    }
    tokens = {}
    for username, (password, role) in profiles.items():
        response = client.post("/api/login", data={"username": username, "password": password})
        assert response.status_code == 200
        token = response.json()["access_token"]
        tokens[username] = token
        headers = {"Authorization": f"Bearer {token}"}
        session = client.get("/api/sigex/session", headers=headers)
        assert session.status_code == 200
        assert session.json()["role"] == role
        assert client.get("/api/sigex/overview", headers=headers).status_code == 200

    marker_headers = {"Authorization": f"Bearer {tokens['marcadora']}"}
    coordinator_headers = {"Authorization": f"Bearer {tokens['coordenadora']}"}
    admin_headers = {"Authorization": f"Bearer {tokens['admin']}"}
    assert client.get("/api/sigex/reports", headers=marker_headers).status_code == 403
    assert client.get("/api/sigex/reports", headers=coordinator_headers).status_code == 200
    assert client.post("/api/sigex/items/search", json={}, headers=admin_headers).status_code == 403
    from src.auth.auth import auth_handler
    no_profile = auth_handler.create_access_token({"username": "sem.perfil", "sigex_provider": "demo"})
    assert client.get("/api/sigex/session", headers={"Authorization": f"Bearer {no_profile}"}).status_code == 403
    legacy_token = auth_handler.create_access_token({"username": "marcadora.demo", "sigex_provider": "demo"})
    assert client.get("/api/sigex/session", headers={"Authorization": f"Bearer {legacy_token}"}).status_code == 403


def test_demo_authentication_is_disabled_without_explicit_local_switch(monkeypatch):
    from fastapi import HTTPException
    from src.auth.auth import MockAuthProvider

    provider = MockAuthProvider()
    for environment, enabled in (("development", "0"), ("production", "1")):
        monkeypatch.setenv("ENV", environment)
        monkeypatch.setenv("SIGEX_DEMO", enabled)
        try:
            provider.authenticate_user("admin", "admin")
        except HTTPException as error:
            assert error.status_code == 401
        else:
            raise AssertionError("Credenciais demonstrativas não podem autenticar fora da demonstração local.")


def test_demo_membership_seed_is_idempotent_and_preserves_existing_state(tmp_path, monkeypatch):
    import sqlite3
    from fastapi.testclient import TestClient
    from src.config import settings
    from src.main import app

    db_path = tmp_path / "demo-seed.db"
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("SIGEX_DEMO", "1")
    monkeypatch.setenv("POSTGRES_DSN", "")
    monkeypatch.setenv("SQLITE_DSN", f"sqlite+aiosqlite:///{db_path}")
    monkeypatch.setattr(settings, "ENV", "development")
    with TestClient(app) as local_client:
        for username, password in (("admin", "admin"), ("coordenadora", "coordenadora"), ("marcadora", "marcadora")):
            assert local_client.post("/api/login", data={"username": username, "password": password}).status_code == 200

    with sqlite3.connect(db_path) as connection:
        connection.execute("UPDATE sigex_memberships SET active = 0 WHERE username = 'marcadora'")
        connection.execute("INSERT INTO sigex_memberships(username, role, active) VALUES ('existing.user', 'coordenadora', 1)")
        connection.commit()

    with TestClient(app) as local_client:
        assert local_client.post("/api/login", data={"username": "marcadora", "password": "marcadora"}).status_code == 403
        assert local_client.post("/api/login", data={"username": "admin", "password": "admin"}).status_code == 200

    with sqlite3.connect(db_path) as connection:
        memberships = dict(connection.execute("SELECT username, active FROM sigex_memberships"))
        seed_audits = connection.execute(
            "SELECT count(*) FROM audit_logs WHERE acao = 'PERFIL_DEMO_INICIAL'"
        ).fetchone()[0]
    assert memberships["marcadora"] == 0
    assert memberships["existing.user"] == 1
    assert seed_audits == 3
