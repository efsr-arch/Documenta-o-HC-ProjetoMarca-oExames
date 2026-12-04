from datetime import date, datetime

import pytest
from pydantic import ValidationError

from src.controllers.sigex_management import PriorityInput, calculate_priority, date_bounds


def test_priority_preserves_unknown_and_ignores_disabled_criteria():
    config = PriorityInput(
        weights={"sid": 60, "location": 40, "specialty": 0},
        categories={"sid": {"S1": 100}, "location": {"perto": 25}, "specialty": {}},
    )
    assert calculate_priority(config, {"sid": "S1", "location": "perto"})["score"] == 70
    result = calculate_priority(config, {"sid": "S1"})
    assert result["score"] is None
    assert result["contributions"] == {"sid": 60, "location": None, "specialty": 0}


def test_priority_rejects_invalid_weights():
    with pytest.raises(ValidationError):
        PriorityInput(
            weights={"sid": 101, "location": 0, "specialty": 0},
            categories={"sid": {"S1": 100}, "location": {}, "specialty": {}},
        )


def test_recife_date_bounds_are_half_open_and_support_single_dates():
    assert date_bounds(date(2026, 12, 31), date(2026, 12, 31)) == (
        datetime(2026, 12, 31, 3), datetime(2027, 1, 1, 3)
    )
    assert date_bounds(None, date(2026, 1, 31)) == (None, datetime(2026, 2, 1, 3))
    assert date_bounds(date(2026, 2, 1), None) == (datetime(2026, 2, 1, 3), None)


def test_report_exports_share_the_filtered_aggregate_and_quote_csv_formulas():
    from src.controllers.sigex_reports import csv_report, pdf_report

    aggregate = {
        "generated_at": "2026-12-04T04:00:00Z", "filters": {"exam": "=1+1", "start": date(2026, 12, 3)},
        "metrics": {"capacity": 7}, "current": {}, "closing_stock": {}, "by_exam": {},
        "by_unit": {}, "events": {}, "series": [{"period": "2026-12-03", "received": 2, "aghu": 1, "capacity": 7}],
    }
    exported_csv = csv_report(aggregate)
    assert "'=1+1" in exported_csv
    assert "2026-12-03;2;1;7" in exported_csv
    exported_pdf = pdf_report(aggregate)
    assert exported_pdf.startswith(b"%PDF-1.4")
    assert b"2026-12-03  |  2  |  1  |  7" in exported_pdf


def test_reports_work_with_temporal_cutoff_and_access_control(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from src.auth.auth import auth_handler
    from src.main import app

    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("SIGEX_DEMO", "1")
    monkeypatch.setenv("SQLITE_DSN", f"sqlite+aiosqlite:///{tmp_path / 'management.db'}")
    monkeypatch.delenv("POSTGRES_DSN", raising=False)
    with TestClient(app) as client:
        def headers(role):
            token = auth_handler.create_access_token({"username": role, "sigex_provider": "demo"})
            return {"Authorization": f"Bearer {token}"}

        coordinator = headers("coordenadora")
        scheduler = headers("marcadora")
        assert client.get("/api/sigex/reports").status_code == 401
        assert client.get("/api/sigex/reports", headers=scheduler).status_code == 403
        assert client.post("/api/sigex/items/search", json={}, headers=headers("administrador")).status_code == 403
        assert client.get("/api/sigex/reports?start=2026-12-02&end=2026-12-01", headers=coordinator).status_code == 400
        csv_content = (
            "prontuario,nome,telefone,cidade,estado,codigo_solicitacao,data_solicitao,"
            "unidade_solicitante,codigo_exame,nome_exame,id_funcionario,nome_funcionario\n"
            "0099,Pessoa Sintetica,,,,0123,2026-12-03 23:59:59.900,Unidade Sintetica,E001,Exame Sintetico,001,Profissional Sintetico\n"
        )
        files = {"arquivo": ("sintetico.csv", csv_content, "text/csv")}
        preview = client.post("/api/sigex/importacoes/previa", files=files, headers=scheduler)
        assert preview.status_code == 200
        upload = client.post("/api/sigex/importacoes", files=files, data={"digest": preview.json()["digest"]}, headers=scheduler)
        assert upload.status_code in (200, 201)
        query = "/api/sigex/reports?start=2026-12-03&end=2026-12-03&exam=E001"
        result = client.get(query, headers=coordinator).json()
        assert result["metrics"]["received_items"] == 1
        assert result["metrics"]["occupancy"] is None
        assert result["series"][0]["period"] == "2026-12-03"
        assert client.get(query + "&export=csv", headers=coordinator).content.startswith(b"\xef\xbb\xbf")
        assert client.get(query + "&export=pdf", headers=coordinator).content.startswith(b"%PDF")
        compared_query = query + "&compare_start=2000-01-01&compare_end=2000-01-03"
        compared = client.get(compared_query, headers=coordinator).json()
        assert compared["comparison"]["metrics"]["received_items"] == 0
        assert b"comparativo" in client.get(compared_query + "&export=pdf", headers=coordinator).content
        assert client.get(query + "&compare_start=2026-12-04&compare_end=2026-12-03",
                          headers=coordinator).status_code == 400
        assert client.get("/api/sigex/reports?end=2026-12-02", headers=coordinator).json()["metrics"]["received_items"] == 0


@pytest.mark.asyncio
async def test_historical_occupancy_uses_booking_intervals_and_period_comparison(tmp_path):
    from src.controllers.sigex_reports import csv_report, report
    from src.models.sigex import Item
    from src.models.sigex_workflow import Booking, Exam, Slot
    from src.resources.database import Base, DatabaseManager

    manager = DatabaseManager(f"sqlite+aiosqlite:///{tmp_path / 'historical-occupancy.db'}")
    starts = datetime(2030, 3, 2, 12)
    try:
        async with manager.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with manager.async_session_maker() as db:
            db.add(Exam(code="SYN-OCC", name="Exame sintético", unit="Unidade sintética",
                        duration_minutes=30, source="Teste", updated_by="coordenacao"))
            slot = Slot(exam_code="SYN-OCC", unit="Unidade sintética", resource="Sala sintética",
                        starts_at=starts, ends_at=starts.replace(minute=30), capacity=4,
                        source="Teste", updated_by="coordenacao")
            db.add(slot)
            await db.flush()
            for number, (confirmed, closed, status) in enumerate((
                (starts.replace(hour=10), starts.replace(hour=12, minute=15), "cancelada"),
                (starts.replace(hour=10), starts.replace(hour=11), "cancelada"),
                (starts.replace(hour=10), None, "agendada"),
                (starts.replace(hour=12, minute=1), None, "agendada"),
                (starts.replace(hour=10), starts, "cancelada"),
            )):
                item = Item(request_code=f"SYN-{number}", patient_name=f"Pessoa sintética {number}",
                            exam_code="SYN-OCC", exam_name="Exame sintético", requested_at=starts,
                            source="sintetico", status="marcacao")
                db.add(item)
                await db.flush()
                db.add(Booking(item_id=item.id, slot_id=slot.id, status=status, confirmed_at=confirmed,
                               confirmed_by="marcadora-sintetica", closed_at=closed))
            await db.commit()
            current = await report(db, date(2030, 3, 2), date(2030, 3, 2), None, None,
                                   date(2030, 3, 2), date(2030, 3, 2))
            assert current["metrics"]["capacity"] == 4
            assert current["metrics"]["occupied"] == 2
            assert current["metrics"]["occupancy"] == 50
            assert current["comparison"]["metrics"]["occupancy"] == 50
            assert "Período comparativo" in csv_report(current)
    finally:
        await manager.close_connection()
