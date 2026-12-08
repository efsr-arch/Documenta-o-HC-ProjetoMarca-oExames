"""Testes automatizados para Confirmação do Paciente, Painel AGHU e Acompanhamento."""

import sqlite3
import pytest
from fastapi.testclient import TestClient

from src.config import settings
from src.main import app


@pytest.fixture
def isolated_client(tmp_path, monkeypatch):
    """Cria TestClient apontando para um banco SQLite temporário isolado."""
    db_file = tmp_path / "test_acompanhamento.db"
    monkeypatch.setenv("SQLITE_DSN", f"sqlite+aiosqlite:///{db_file.as_posix()}")
    with TestClient(app) as client:
        yield client, db_file


def _auth_headers(client: TestClient) -> dict:
    resp = client.post(
        "/api/login",
        data={"username": "admin", "password": "admin"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _payload_base(item_key: str = "000134::tomografia", exame_nome: str = "Tomografia Computadorizada") -> dict:
    return {
        "item_key": item_key,
        "solicitacao_id": "000134",
        "codigo_externo": "000134",
        "paciente": "Paciente Teste 001",
        "prontuario": "1234567",
        "exame_codigo": "TC01",
        "exame_nome": exame_nome,
        "clinica": "Oncologia",
        "unidade_solicitante": "UDI",
        "data_solicitacao": "2026-10-22",
        "responsavel": "Não atribuído",
        "situacao_inicial": "Pendente",
    }


def test_rotas_acompanhamento_exigem_autenticacao(isolated_client):
    client, _ = isolated_client
    assert client.get("/api/acompanhamento").status_code == 401
    assert client.get("/api/acompanhamento/preparos").status_code == 401
    assert client.post("/api/acompanhamento/garantir", json=_payload_base()).status_code == 401


def test_acompanhamento_demo_mantem_escopos_independentes(isolated_client, monkeypatch):
    """Verifica que o catálogo e os acompanhamentos demo respeitam o escopo do dev.sh."""
    client, _ = isolated_client
    headers_a = {
        "X-Sigex-Demo-Proxy": "proxy-sintetico-teste",
        "X-Sigex-Demo-Escopo": "a" * 32,
        "X-Sigex-Demo-Identidade": "demo-marcadora",
    }
    headers_b = {
        **headers_a,
        "X-Sigex-Demo-Escopo": "b" * 32,
        "X-Sigex-Demo-Identidade": "demo-marcadora-c",
    }
    assert client.get("/api/acompanhamento", headers=headers_a).status_code == 401
    monkeypatch.setattr(settings, "SIGEX_DEMO_PROXY_TOKEN", headers_a["X-Sigex-Demo-Proxy"])

    resposta_a = client.post("/api/acompanhamento/garantir", json=_payload_base(), headers=headers_a)
    assert resposta_a.status_code == 200
    detalhe_a = resposta_a.json()
    assert detalhe_a["preparo_sugerido"] is None
    assert client.get("/api/acompanhamento/preparos", headers=headers_a).json() == []
    assert client.get("/api/acompanhamento", headers=headers_b).json() == []

    detalhe_url = f"/api/acompanhamento/{detalhe_a['acompanhamento']['id']}"
    assert client.get(detalhe_url, headers=headers_b).status_code == 404
    assert client.get(detalhe_url, headers=headers_a).status_code == 200
    resposta_b = client.post("/api/acompanhamento/garantir", json=_payload_base(), headers=headers_b)
    assert resposta_b.status_code == 200
    assert resposta_b.json()["acompanhamento"]["id"] != detalhe_a["acompanhamento"]["id"]


def test_fluxo_completo_confirmacao_aghu_preparo_desfecho_e_auditoria(isolated_client):
    client, db_file = isolated_client
    headers = _auth_headers(client)

    # 1. Garantir item (idempotente) + preparo sugerido
    r1 = client.post("/api/acompanhamento/garantir", json=_payload_base(), headers=headers)
    assert r1.status_code == 200, r1.text
    dados = r1.json()
    acomp_id = dados["acompanhamento"]["id"]
    assert dados["acompanhamento"]["status"] == "PENDENTE"
    assert dados["preparo_sugerido"] is not None
    assert dados["preparo_sugerido"]["exame_chave"] == "tomografia"

    # Chamada idempotente retorna o mesmo registro
    r1_dup = client.post("/api/acompanhamento/garantir", json=_payload_base(), headers=headers)
    assert r1_dup.status_code == 200
    assert r1_dup.json()["acompanhamento"]["id"] == acomp_id

    # 2. Registrar tentativa de contato
    r_contato = client.post(
        f"/api/acompanhamento/{acomp_id}/contatos",
        json={
            "canal": "WHATSAPP_INSTITUCIONAL",
            "resultado": "SEM_RESPOSTA",
            "data_proposta": "2026-11-10",
            "hora_proposta": "08:30",
            "observacao": "Primeira tentativa via WhatsApp institucional.",
            "versao": dados["acompanhamento"]["versao"],
        },
        headers=headers,
    )
    assert r_contato.status_code == 200, r_contato.text
    dados = r_contato.json()
    assert dados["acompanhamento"]["status"] == "CONTATO_EM_ANDAMENTO"
    assert len(dados["contatos"]) == 1

    # 3. Controle otimista de versão rejeita versão antiga
    r_stale = client.post(
        f"/api/acompanhamento/{acomp_id}/confirmar-paciente",
        json={
            "data_agendada": "2026-11-12",
            "hora_agendada": "09:00",
            "local_execucao": "UDI · Sala 02",
            "versao": 1,
        },
        headers=headers,
    )
    assert r_stale.status_code == 409

    # 4. Confirmar vaga com o paciente
    r_conf = client.post(
        f"/api/acompanhamento/{acomp_id}/confirmar-paciente",
        json={
            "data_agendada": "2026-11-12",
            "hora_agendada": "09:00",
            "local_execucao": "UDI · Sala 02",
            "slot_referencia": "GRADE-TC-02",
            "observacao_vaga": "Paciente confirmou presença.",
            "canal_contato": "WHATSAPP_INSTITUCIONAL",
            "versao": dados["acompanhamento"]["versao"],
        },
        headers=headers,
    )
    assert r_conf.status_code == 200, r_conf.text
    dados = r_conf.json()
    assert dados["acompanhamento"]["status"] == "CONFIRMADO_PACIENTE"
    assert dados["agendamento_ativo"]["data_agendada"] == "2026-11-12"
    assert dados["agendamento_ativo"]["aghu_conferido"] is False

    # Não permite registrar desfecho antes do registro no AGHU
    r_desfecho_cedo = client.post(
        f"/api/acompanhamento/{acomp_id}/desfecho",
        json={"desfecho": "REALIZADO", "versao": dados["acompanhamento"]["versao"]},
        headers=headers,
    )
    assert r_desfecho_cedo.status_code == 400

    # 5. Rejeita registro no AGHU sem checkbox explícito
    r_aghu_err = client.post(
        f"/api/acompanhamento/{acomp_id}/registrar-aghu",
        json={"aghu_conferido": False, "versao": dados["acompanhamento"]["versao"]},
        headers=headers,
    )
    assert r_aghu_err.status_code == 400

    # Registra marcação manual no AGHU com sucesso
    r_aghu = client.post(
        f"/api/acompanhamento/{acomp_id}/registrar-aghu",
        json={
            "aghu_conferido": True,
            "aghu_referencia": "AGHU-2026-5541",
            "versao": dados["acompanhamento"]["versao"],
        },
        headers=headers,
    )
    assert r_aghu.status_code == 200, r_aghu.text
    dados = r_aghu.json()
    assert dados["acompanhamento"]["status"] == "AGENDADO_AGHU"
    assert dados["agendamento_ativo"]["aghu_referencia"] == "AGHU-2026-5541"

    # 6. Registra envio do preparo ao paciente
    r_prep = client.post(
        f"/api/acompanhamento/{acomp_id}/registrar-preparo",
        json={
            "preparo_id": dados["preparo_sugerido"]["id"],
            "canal": "WHATSAPP_INSTITUCIONAL",
            "observacao": "Enviado PDF/texto de jejum.",
            "versao": dados["acompanhamento"]["versao"],
        },
        headers=headers,
    )
    assert r_prep.status_code == 200, r_prep.text
    dados = r_prep.json()
    assert dados["agendamento_ativo"]["preparo_enviado_em"] is not None
    assert dados["agendamento_ativo"]["preparo_versao"] == 1

    # 7. Registra comparecimento (REALIZADO)
    r_fim = client.post(
        f"/api/acompanhamento/{acomp_id}/desfecho",
        json={
            "desfecho": "REALIZADO",
            "observacao": "Exame concluído sem intercorrências.",
            "versao": dados["acompanhamento"]["versao"],
        },
        headers=headers,
    )
    assert r_fim.status_code == 200, r_fim.text
    dados = r_fim.json()
    assert dados["acompanhamento"]["status"] == "REALIZADO"
    assert dados["agendamento_ativo"] is None
    assert len(dados["agendamentos_anteriores"]) == 1
    assert dados["agendamentos_anteriores"][0]["desfecho"] == "REALIZADO"
    assert len(dados["eventos"]) >= 6

    # 8. Verifica trilha de auditoria gravada no SQLite
    conn = sqlite3.connect(db_file)
    try:
        rows = conn.execute(
            "SELECT categoria, acao, dados_novos FROM audit_logs WHERE recurso = ?",
            (f"acompanhamento:{acomp_id}",),
        ).fetchall()
    finally:
        conn.close()

    acoes = {row[1] for row in rows}
    assert all(row[0] == "NEGOCIO_CLINICO" for row in rows)
    assert {
        "INICIAR_ACOMPANHAMENTO_EXAME",
        "REGISTRAR_CONTATO_PACIENTE",
        "CONFIRMAR_VAGA_PACIENTE",
        "REGISTRAR_MARCACAO_AGHU",
        "REGISTRAR_ENVIO_PREPARO",
        "REGISTRAR_REALIZADO",
    }.issubset(acoes)


def test_reagendamento_e_cancelamento_preservam_historico_e_exigem_conferencia_aghu(isolated_client):
    client, _ = isolated_client
    headers = _auth_headers(client)

    # Cria e confirma item + registra no AGHU
    r = client.post(
        "/api/acompanhamento/garantir",
        json=_payload_base(item_key="000135::ressonancia", exame_nome="Ressonância"),
        headers=headers,
    )
    acomp_id = r.json()["acompanhamento"]["id"]

    r = client.post(
        f"/api/acompanhamento/{acomp_id}/confirmar-paciente",
        json={
            "data_agendada": "2026-11-15",
            "hora_agendada": "10:00",
            "local_execucao": "UDI · RM 01",
        },
        headers=headers,
    )
    assert r.status_code == 200

    r = client.post(
        f"/api/acompanhamento/{acomp_id}/registrar-aghu",
        json={"aghu_conferido": True, "aghu_referencia": "AGHU-RM-10"},
        headers=headers,
    )
    assert r.status_code == 200

    # Reagendar após AGHU exige aghu_liberacao_conferida=True
    r_reag_err = client.post(
        f"/api/acompanhamento/{acomp_id}/reagendar",
        json={"motivo": "Paciente precisou remarcar", "aghu_liberacao_conferida": False},
        headers=headers,
    )
    assert r_reag_err.status_code == 400

    # Reagenda com conferência no AGHU
    r_reag = client.post(
        f"/api/acompanhamento/{acomp_id}/reagendar",
        json={"motivo": "Paciente solicitou nova data", "aghu_liberacao_conferida": True},
        headers=headers,
    )
    assert r_reag.status_code == 200
    dados = r_reag.json()
    assert dados["acompanhamento"]["status"] == "EM_ANALISE"
    assert dados["agendamento_ativo"] is None
    assert len(dados["agendamentos_anteriores"]) == 1
    assert dados["agendamentos_anteriores"][0]["desfecho"] == "REAGENDADO"

    # Confirma nova vaga e depois cancela com motivo
    r_conf2 = client.post(
        f"/api/acompanhamento/{acomp_id}/confirmar-paciente",
        json={
            "data_agendada": "2026-11-20",
            "hora_agendada": "14:00",
            "local_execucao": "UDI · RM 01",
        },
        headers=headers,
    )
    assert r_conf2.status_code == 200

    r_canc = client.post(
        f"/api/acompanhamento/{acomp_id}/cancelar",
        json={"motivo": "Exame realizado em serviço externo", "aghu_liberacao_conferida": False},
        headers=headers,
    )
    assert r_canc.status_code == 200
    dados_fim = r_canc.json()
    assert dados_fim["acompanhamento"]["status"] == "CANCELADO"
    assert len(dados_fim["agendamentos_anteriores"]) == 2


def test_registrar_ausencia_e_listar_preparos_seed_idempotente(isolated_client):
    client, _ = isolated_client
    headers = _auth_headers(client)

    p1 = client.get("/api/acompanhamento/preparos", headers=headers)
    p2 = client.get("/api/acompanhamento/preparos", headers=headers)
    assert p1.status_code == 200
    assert len(p1.json()) == 4
    assert len(p2.json()) == 4

    r = client.post(
        "/api/acompanhamento/garantir",
        json=_payload_base(item_key="000136::exame-sem-preparo", exame_nome="Exame Especial Novo"),
        headers=headers,
    )
    assert r.status_code == 200
    assert r.json()["preparo_sugerido"] is None
    acomp_id = r.json()["acompanhamento"]["id"]

    client.post(
        f"/api/acompanhamento/{acomp_id}/confirmar-paciente",
        json={"data_agendada": "2026-11-18", "hora_agendada": "11:15", "local_execucao": "Bloco B"},
        headers=headers,
    )
    client.post(
        f"/api/acompanhamento/{acomp_id}/registrar-aghu",
        json={"aghu_conferido": True},
        headers=headers,
    )
    r_aus = client.post(
        f"/api/acompanhamento/{acomp_id}/desfecho",
        json={"desfecho": "NAO_COMPARECEU", "observacao": "Paciente não compareceu no horário."},
        headers=headers,
    )
    assert r_aus.status_code == 200
    assert r_aus.json()["acompanhamento"]["status"] == "NAO_COMPARECEU"

    lista = client.get("/api/acompanhamento", headers=headers)
    assert lista.status_code == 200
    assert any(item["id"] == acomp_id and item["status"] == "NAO_COMPARECEU" for item in lista.json())
