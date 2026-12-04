from datetime import datetime

import pytest

from src.controllers.sigex_intake import IntakeError, parse_intake_csv


HEADER = (
    "prontuario,nome,telefone,cidade,estado,codigo_solicitacao,data_solicitao,"
    "unidade_solicitante,codigo_exame,nome_exame,id_funcionario,nome_funcionario"
)
ROW = (
    "0001,Paciente Fictício,81999999999,Recife,Pernambuco,0002,"
    "2025-12-31 23:59:59.123,Unidade Sintética,0003,Exame Sintético,0004,"
    '"Profissional, Fictício"'
)


def test_contrato_aghu_preserva_identificadores_e_trata_constantes_como_desconhecidas():
    batch = parse_intake_csv("\ufeff" + HEADER + "\r\n" + ROW)
    [record] = batch.rows
    assert record.result == "valida"
    assert record.fields == {
        "prontuario": "0001",
        "patient_name": "Paciente Fictício",
        "request_code": "0002",
        "requested_at": datetime(2026, 1, 1, 2, 59, 59, 123000),
        "unit": "Unidade Sintética",
        "exam_code": "0003",
        "exam_name": "Exame Sintético",
        "professional_id": "0004",
        "professional_name": "Profissional, Fictício",
    }
    assert record.source_data == {}


def test_repeticao_preserva_ocorrencias_e_nao_confunde_exames_da_mesma_solicitacao():
    second_exam = ROW.replace(",0003,", ",0050,")
    missing_chart = ROW.removeprefix("0001").replace(",0002,", ",0006,")
    batch = parse_intake_csv("\n".join([HEADER, ROW, second_exam, ROW, missing_chart]))
    first, second, third, fourth = batch.rows
    assert [row.result for row in batch.rows] == ["conferencia", "valida", "conferencia", "conferencia"]
    assert first.occurrence == 1
    assert first.fingerprint == third.fingerprint
    assert third.occurrence == 2
    assert second.fields["request_code"] == first.fields["request_code"]
    assert second.fields["exam_code"] == "0050"
    assert fourth.fields["prontuario"] is None
    assert "prontuario_ausente" in fourth.issues


def test_divergencia_de_prontuario_encaminha_itens_para_conferencia():
    counterpart = ROW.replace("0001,", "0005,").replace(",0003,", ",0050,")
    batch = parse_intake_csv("\n".join([HEADER, ROW, counterpart]))
    assert all("prontuario_divergente" in row.issues for row in batch.rows)


def test_data_e_quantidade_de_campos_invalidas_nao_exportam_conteudo_bruto():
    invalid_date = ROW.replace("2025-12-31", "2025-02-30")
    batch = parse_intake_csv("\n".join([HEADER, invalid_date, "identificador privado"]))
    assert [row.result for row in batch.rows] == ["rejeitada", "rejeitada"]
    assert [row.issues for row in batch.rows] == [["data_invalida"], ["quantidade_campos"]]
    assert all(row.fields is None for row in batch.rows)


def test_captacao_exige_mapeamento_explicito_e_guarda_contato_como_declarado():
    mapping = {
        "patient_name": "Nome completo",
        "requested_at": "Carimbo",
        "request_code": "Código do pedido",
        "prontuario": "Pront.",
        "exam_code": "Código do exame",
        "exam_name": "Exame",
        "phone": "Contato declarado",
    }
    csv = "Nome completo;Carimbo;Código do pedido;Pront.;Código do exame;Exame;Contato declarado\n"
    csv += "Paciente Sintético;31/12/2025 23:25:10;009;008;001;Exame Sintético;(81) 99999-9999"
    with pytest.raises(IntakeError, match="mapeamento"):
        parse_intake_csv(csv, source="captacao")
    [row] = parse_intake_csv(csv, source="captacao", mapping=mapping).rows
    assert row.fields["requested_at"] == datetime(2026, 1, 1, 2, 25, 10)
    assert row.result == "conferencia"
    assert "confirmar_captacao" in row.issues
    assert "phone" not in row.fields
    assert row.source_data["phone_declared"] == "81999999999"


@pytest.mark.parametrize("header", [HEADER.replace("nome,", "nomes,"), HEADER + ",prontuario"])
def test_cabecalho_aghu_invalido(header):
    with pytest.raises(IntakeError, match="cabeçalho"):
        parse_intake_csv(f"{header}\n{ROW}")


def test_digest_independe_do_bom_e_dos_fins_de_linha():
    before = parse_intake_csv(f"{HEADER}\n{ROW}\n")
    after = parse_intake_csv(f"\ufeff{HEADER}\r\n{ROW}\r\n")
    assert before.digest == after.digest


@pytest.mark.asyncio
async def test_previa_escrita_idempotente_e_reconciliacao_entre_lotes(tmp_path):
    from sqlalchemy import func, select
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from src.controllers.sigex_intake import confirm_intake, preview_intake
    from src.models.audit_log import AuditLog
    from src.models.sigex import Item
    from src.resources.database import Base

    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'intake.db'}")
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        user = {"sub": "marcadora.test"}
        async with sessions() as db:
            content = parse_intake_csv("\n".join((HEADER, ROW, ROW, ROW.replace(",0003,", ",0050,"))))
            preview = await preview_intake(db, content)
            assert preview["totais"] == {"total": 3, "validas": 1, "conferencia": 2, "rejeitadas": 0, "repetidas": 0}
            assert await db.scalar(select(func.count(Item.id))) == 0
            with pytest.raises(IntakeError, match="prévia"):
                await confirm_intake(db, content, "digest-diferente", user)
            batch = await confirm_intake(db, content, preview["digest"], user)
            retry = await confirm_intake(db, content, preview["digest"], user)
            assert batch["id"] == retry["id"]
            assert retry["repeticao"] is True
            assert await db.scalar(select(func.count(Item.id))) == 3
            assert await db.scalar(select(func.count(AuditLog.id))) == 4

            update = parse_intake_csv("\n".join((HEADER, ROW, ROW.replace("Exame Sintético", "Exame Atualizado"))))
            comparison = await preview_intake(db, update)
            assert comparison["totais"]["repetidas"] == 1
            assert comparison["totais"]["conferencia"] == 1
            await confirm_intake(db, update, comparison["digest"], user)
            updated_items = (await db.scalars(select(Item).order_by(Item.id))).all()
            assert len(updated_items) == 4
            assert updated_items[0].exam_name == "Exame Sintético"
            assert updated_items[-1].exam_name == "Exame Atualizado"
            assert updated_items[-1].status == "conferencia"
            assert updated_items[-1].phone is None
            assert updated_items[-1].sid is None
            assert updated_items[-1].location_category is None
            assert updated_items[-1].specialty_category is None
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_endpoint_manual_conserva_fonte_e_evidencia_entre_reinicios(tmp_path):
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from src.auth.auth import auth_handler
    from src.providers.implementations.sigex_local import current_role
    from src.resources.database import Base, get_app_db_session
    from src.routers.sigex_intake import router

    payload = {
        "request_key": "69c8730e-5c4e-40f7-954a-2d1fbbcd00ca",
        "request_code": "0002",
        "patient_name": "Paciente Fictício",
        "exam_code": "0003",
        "exam_name": "Exame Sintético",
        "requested_at": "2025-12-31T23:30",
        "prontuario": "0001",
    }
    dsn = f"sqlite+aiosqlite:///{tmp_path / 'app.db'}"
    app = FastAPI()
    app.include_router(router)
    role = {"sub": "marcadora.test", "role": "marcadora"}

    async def exercise(engine, first_run):
        sessions = async_sessionmaker(engine, expire_on_commit=False)

        async def db_fixture():
            async with sessions() as db:
                yield db

        app.dependency_overrides[get_app_db_session] = db_fixture
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            if first_run:
                denied = await client.post("/api/sigex/importacoes/manual", json=payload)
                assert denied.status_code == 401
                app.dependency_overrides[auth_handler.decode_token] = lambda: role
                app.dependency_overrides[current_role] = lambda: role
                role["role"] = "administrador"
                denied = await client.post("/api/sigex/importacoes/manual", json=payload)
                assert denied.status_code == 403
                role["role"] = "marcadora"
            written = await client.post("/api/sigex/importacoes/manual", json=payload)
            assert written.status_code == 201
            batch = written.json()
            assert batch["fonte"] == "manual"
            assert batch["totais"]["conferencia"] == 1
            assert batch["repeticao"] == (not first_run)
            changed = await client.post("/api/sigex/importacoes/manual", json=payload | {"exam_name": "Outro"})
            assert changed.status_code == 409
            assert (await client.get("/api/sigex/importacoes")).json()["total"] == 1
            origins = (await client.get(f"/api/sigex/importacoes/item/{batch['item_id']}/origens")).json()
            assert origins["items"][0]["motivos"]
            assert origins["items"][0]["fonte"] == "manual"
            return batch["item_id"]

    first_engine = create_async_engine(dsn)
    try:
        async with first_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        first_id = await exercise(first_engine, True)
    finally:
        await first_engine.dispose()
    reopened = create_async_engine(dsn)
    try:
        assert await exercise(reopened, False) == first_id
    finally:
        await reopened.dispose()


@pytest.mark.asyncio
async def test_csv_http_limita_upload_e_serializa_confirmacoes_concorrentes(tmp_path):
    from asyncio import gather

    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import func, select
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from src.auth.auth import auth_handler
    from src.controllers.sigex_intake import MAX_BYTES
    from src.models.sigex import Item
    from src.providers.implementations.sigex_local import current_role
    from src.resources.database import Base, get_app_db_session
    from src.routers.sigex_intake import router

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[auth_handler.decode_token] = lambda: {"sub": "marcadora.test"}
    app.dependency_overrides[current_role] = lambda: {"sub": "marcadora.test", "role": "marcadora"}
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'multipart.db'}")
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def db_fixture():
        async with sessions() as db:
            yield db

    app.dependency_overrides[get_app_db_session] = db_fixture
    url = "/api/sigex/importacoes"
    files = {"arquivo": ("sintetico.csv", (HEADER + "\n" + ROW).encode(), "text/csv")}
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            preview = await client.post(f"{url}/previa", files=files)
            assert preview.status_code == 200
            assert preview.json()["linhas"][0]["request_code"] == "0002"
            assert (await client.get(url)).json()["total"] == 0
            missing_digest = await client.post(url, files=files)
            assert missing_digest.status_code == 400
            overly_large = {"arquivo": ("grande.csv", b"x" * (MAX_BYTES + 1), "text/csv")}
            assert (await client.post(f"{url}/previa", files=overly_large)).status_code == 413
            data = {"digest": preview.json()["digest"]}
            first, second = await gather(client.post(url, files=files, data=data), client.post(url, files=files, data=data))
            assert [first.status_code, second.status_code] == [200, 200]
            assert first.json()["id"] == second.json()["id"]
            assert {first.json()["repeticao"], second.json()["repeticao"]} == {False, True}
            detail = await client.get(f"{url}/{first.json()['id']}")
            assert detail.json()["linhas"][0]["item_id"] == 1
        async with sessions() as db:
            assert await db.scalar(select(func.count(Item.id))) == 1
    finally:
        await engine.dispose()
