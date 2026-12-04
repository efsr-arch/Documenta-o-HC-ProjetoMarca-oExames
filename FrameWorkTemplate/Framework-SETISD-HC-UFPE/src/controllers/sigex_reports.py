"""Indicadores agregados sobre fatos operacionais e capacidade local."""

import csv
import io
import json
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from statistics import median

from sqlalchemy import String, cast, func, literal, or_, select

from ..models.audit_log import AuditLog
from ..models.sigex import Item, utc_now
from ..models.sigex_workflow import BOOKING_OCCUPIES, Booking, Slot
from .sigex_management import RECIFE, apply_dates, date_bounds, filtered_items, utc_iso


def group_period(day: date, span: int) -> str:
    """Determina a granularidade de uma série no intervalo solicitado."""
    if span <= 45:
        return day.isoformat()
    if span <= 180:
        return (day - timedelta(days=day.weekday())).isoformat()
    if span <= 730:
        return day.strftime("%Y-%m")
    return str(day.year)


def ratio(count: int, denominator: int) -> float | None:
    """Retorna taxa percentual quando há base observada."""
    return round(count * 100 / denominator, 1) if denominator else None


async def report(db, start, end, unit, exam, compare_start=None, compare_end=None) -> dict:
    """Agrega fatos com sua própria dimensão temporal."""
    bounds = date_bounds(start, end)
    cohort = filtered_items(None, unit, exam, None).with_only_columns(Item.id).subquery()
    received = apply_dates(select(Item).join(cohort, Item.id == cohort.c.id), Item.requested_at, bounds)
    labels = (await db.execute(received.with_only_columns(
        Item.requested_at, Item.unit, Item.exam_name, Item.request_code, Item.prontuario,
    ))).all()
    imported = await db.scalar(apply_dates(
        select(func.count(Item.id)).join(cohort, Item.id == cohort.c.id), Item.imported_at, bounds
    ))
    instances = select(Booking, Slot, Item.requested_at).join(
        Slot, Booking.slot_id == Slot.id
    ).join(Item, Booking.item_id == Item.id).join(cohort, Item.id == cohort.c.id)

    def in_period(moment: datetime | None) -> bool:
        """Verifica se um fato ocorreu dentro dos limites."""
        return bool(moment and (not bounds[0] or moment >= bounds[0]) and (not bounds[1] or moment < bounds[1]))

    bookings = (await db.execute(instances.where(or_(*(
        column.is_not(None) & (column >= bounds[0] if bounds[0] else True)
        & (column < bounds[1] if bounds[1] else True)
        for column in (Slot.starts_at, Booking.confirmed_at, Booking.aghu_at, Booking.prep_sent_at, Booking.closed_at)
    ))))).all()
    slot_stmt = apply_dates(select(Slot).where(Slot.blocked.is_(False)), Slot.starts_at, bounds)
    if exam:
        slot_stmt = slot_stmt.where(Slot.exam_code.icontains(exam, autoescape=True))
    # Unidade solicitante filtra demanda. Sem alocação por origem, não há
    # capacidade atribuível a esse recorte.
    slots = [] if unit else (await db.scalars(slot_stmt)).all()
    counts = Counter()
    by_unit = Counter()
    by_exam = Counter()
    time_waiting = []
    time_to_register = []
    dates = defaultdict(Counter)
    request_keys = set()
    for moment, item_unit, name, request_code, prontuario in labels:
        request_keys.add((request_code, prontuario))
        by_unit[item_unit or "Unidade desconhecida"] += 1
        by_exam[name] += 1
        dates[moment.replace(tzinfo=UTC).astimezone(RECIFE).date()]["received"] += 1

    def date_fact(moment: datetime, key: str, amount: int = 1) -> None:
        """Incrementa uma dimensão diária no horário institucional."""
        dates[moment.replace(tzinfo=UTC).astimezone(RECIFE).date()][key] += amount

    for booking, slot, requested_at in bookings:
        if in_period(booking.confirmed_at):
            counts["confirmed"] += 1
        if in_period(booking.aghu_at):
            counts["aghu"] += 1
            date_fact(booking.aghu_at, "aghu")
            if booking.aghu_at >= requested_at:
                time_to_register.append((booking.aghu_at - requested_at).total_seconds() / 86400)
        if in_period(booking.prep_sent_at):
            counts["prep_sent"] += 1
        if in_period(booking.closed_at):
            counts[booking.status] += 1
            if booking.status == "realizada" and slot.starts_at >= requested_at:
                time_waiting.append((slot.starts_at - requested_at).total_seconds() / 86400)
        if in_period(slot.starts_at) and booking.status in BOOKING_OCCUPIES and booking.aghu_at:
            counts["planned"] += 1
    # Reconstitui a ocupação no início de cada vaga pelos tempos de confirmação
    # e encerramento persistidos. Um cancelamento ocorrido depois do início não
    # apaga retrospectivamente a capacidade que foi consumida naquele horário.
    historical_bookings = []
    if slots:
        historical_bookings = (await db.execute(
            select(Booking.id, Booking.slot_id).join(Slot, Booking.slot_id == Slot.id).where(
                Slot.id.in_([slot.id for slot in slots]),
                Booking.confirmed_at <= Slot.starts_at,
                or_(Booking.closed_at.is_(None), Booking.closed_at > Slot.starts_at),
            )
        )).all()
    capacity = sum(slot.capacity for slot in slots)
    used = len(historical_bookings)
    for slot in slots:
        date_fact(slot.starts_at, "capacity", slot.capacity)

    events = select(AuditLog.created_at, AuditLog.acao, AuditLog.recurso, AuditLog.dados_novos).where(
        AuditLog.recurso.in_(select(literal("item:") + cast(cohort.c.id, String))), AuditLog.categoria == "NEGOCIO_CLINICO",
    )
    last_states = {}
    for created_at, action, resource, after in await db.execute(
        apply_dates(events, AuditLog.created_at, (None, bounds[1])).order_by(AuditLog.id)
    ):
        state = (json.loads(after) if after else {}).get("status")
        if state:
            last_states[resource] = state
        if in_period(created_at):
            counts[f"event:{action}"] += 1
    stock = Counter(last_states.values())
    current = dict((await db.execute(
        select(Item.status, func.count()).join(cohort, Item.id == cohort.c.id).group_by(Item.status)
    )).all())
    aggregates = defaultdict(Counter)
    if dates:
        start_day = start or min(dates)
        end_day = end or max(dates)
        span = (end_day - start_day).days + 1
        for day, values in dates.items():
            aggregates[group_period(day, span)].update(values)
    result = {
        "generated_at": utc_iso(utc_now()),
        "filters": {"start": start, "end": end, "unit": unit, "exam": exam},
        "metrics": {
            "received_requests": len(request_keys), "received_items": len(labels), "imported": imported,
            "confirmed": counts["confirmed"], "aghu": counts["aghu"], "planned": counts["planned"],
            "attended": counts["realizada"], "no_show": counts["ausencia"],
            "canceled": counts["cancelada"], "rescheduled": counts["reagendada"],
            "contacts": counts["event:CONTATO"], "prep_sent": counts["prep_sent"],
            "attendance_rate": ratio(counts["realizada"], counts["realizada"] + counts["ausencia"]),
            "no_show_rate": ratio(counts["ausencia"], counts["realizada"] + counts["ausencia"]),
            "mean_wait": round(sum(time_waiting) / len(time_waiting), 1) if time_waiting else None,
            "median_wait": round(median(time_waiting), 1) if time_waiting else None,
            "mean_registration": round(sum(time_to_register) / len(time_to_register), 1) if time_to_register else None,
            "capacity": None if unit else capacity, "occupied": None if unit else used,
            "available": None if unit else capacity - used,
            "occupancy": ratio(used, capacity),
            "reused": sum(booking.reused and in_period(booking.confirmed_at) for booking, _, _ in bookings),
        },
        "current": current, "closing_stock": dict(stock), "events": {
            action.removeprefix("event:"): count for action, count in counts.items() if action.startswith("event:")
        },
        "by_exam": dict(by_exam.most_common()), "by_unit": dict(by_unit.most_common()),
        "series": [{"period": key, **{name: values[name] for name in ("received", "aghu", "capacity")}}
                   for key, values in sorted(aggregates.items())],
    }
    if compare_start is not None or compare_end is not None:
        comparison = await report(db, compare_start, compare_end, unit, exam)
        result["comparison"] = {
            "filters": {"start": compare_start, "end": compare_end},
            "metrics": comparison["metrics"],
            "series": comparison["series"],
        }
    return result


def csv_cell(value) -> str:
    """Previne interpretação de texto externo como fórmula de planilha."""
    if value is None:
        return ""
    text = str(value)
    if isinstance(value, str) and (text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\r", "\n", "\t"))):
        return "'" + text
    return text


def report_rows(data: dict) -> list[list]:
    """Produz as linhas agregadas que compõem a exportação."""
    rows = [["SIGEx-HC — Relatório operacional"], ["Gerado em", data["generated_at"]]]
    rows.extend([["Filtro", REPORT_LABELS.get(key, key), value] for key, value in data["filters"].items()])
    for key in ("metrics", "current", "closing_stock", "by_exam", "by_unit", "events"):
        rows += [[], [REPORT_LABELS.get(key, key)]]
        rows.extend([[REPORT_LABELS.get(label, label), value] for label, value in data[key].items()])
    rows += [[], ["Período", "Itens solicitados", "Registros AGHU", "Capacidade local"]]
    rows.extend([[row["period"], row["received"], row["aghu"], row["capacity"]] for row in data["series"]])
    if comparison := data.get("comparison"):
        rows += [[], ["Período comparativo", comparison["filters"].get("start"), comparison["filters"].get("end")],
                 ["Indicador comparado", "Período anterior"]]
        rows.extend([[REPORT_LABELS.get(key, key), value]
                     for key, value in comparison["metrics"].items()])
    return rows


def csv_report(data: dict) -> str:
    """Exporta somente indicadores agregados e metadados dos filtros."""
    stream = io.StringIO()
    csv.writer(stream, delimiter=";").writerows([csv_cell(cell) for cell in row] for row in report_rows(data))
    return "\ufeff" + stream.getvalue()

REPORT_LABELS = {
    "metrics": "Indicadores do período", "current": "Situação atual", "closing_stock": "Estoque no fim do período",
    "by_exam": "Itens por exame", "by_unit": "Itens por unidade solicitante", "events": "Operações registradas",
    "received_requests": "Solicitações com data original no período", "received_items": "Itens com data original no período",
    "imported": "Itens recebidos pelo SIGEx", "confirmed": "Aceites confirmados", "aghu": "Registros no AGHU",
    "planned": "Previsão atual de realização", "attended": "Comparecimentos", "no_show": "Ausências",
    "canceled": "Agendamentos cancelados", "rescheduled": "Reagendamentos", "contacts": "Contatos",
    "prep_sent": "Preparos enviados", "attendance_rate": "Comparecimento (%)", "no_show_rate": "Ausência (%)",
    "mean_wait": "Espera média (dias)", "median_wait": "Espera mediana (dias)",
    "mean_registration": "Tempo até registro (dias)", "capacity": "Capacidade local", "occupied": "Vagas preenchidas",
    "available": "Capacidade livre", "occupancy": "Ocupação histórica das vagas do período (%)", "reused": "Vagas reaproveitadas",
    "conferencia": "Em conferência", "marcacao": "Aguardando marcação", "espera": "Em espera",
    "confirmada": "Aguardando registro no AGHU", "agendada": "Agendada", "realizada": "Realizada",
    "ausencia": "Não compareceu", "cancelada": "Cancelada", "start": "Data inicial", "end": "Data final",
    "unit": "Unidade solicitante", "exam": "Código de exame",
}


def pdf_report(data: dict) -> bytes:
    """Exporta um PDF paginado com texto agregado e fonte padrão PDF."""
    from textwrap import wrap

    lines = []
    for row in report_rows(data):
        line = "  |  ".join(str(value) if value is not None else "—" for value in row)
        lines.extend(wrap(line, 92) or [""])

    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    pages = []
    page_length = 48
    for offset in range(0, len(lines), page_length):
        page_id = len(objects) + 1
        pages.append(page_id)
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {page_id + 1} 0 R >>".encode()
        )
        page_lines = ["SIGEx-HC — Relatório operacional"] if offset else []
        page_lines.extend(lines[offset:offset + page_length])
        page_lines.extend(["", f"Página {len(pages)}"])
        stream = [b"BT /F1 10 Tf 14 TL 46 793 Td"]
        for line in page_lines:
            escaped = line.encode("cp1252", errors="replace")
            for old, new in ((b"\\", b"\\\\"), (b"(", b"\\("), (b")", b"\\)")):
                escaped = escaped.replace(old, new)
            stream.append(b"(" + escaped + b") Tj T*")
        stream.append(b"ET")
        content = b"\n".join(stream)
        objects.append(f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream")
    kids = " ".join(f"{page} 0 R" for page in pages)
    objects[1] = f"<< /Type /Pages /Count {len(pages)} /Kids [{kids}] >>".encode()
    output = io.BytesIO()
    output.write(b"%PDF-1.4\n%\xc2\xb5\xe9\xf4\n")
    positions = [0]
    for index, value in enumerate(objects, 1):
        positions.append(output.tell())
        output.write(f"{index} 0 obj\n".encode() + value + b"\nendobj\n")
    xref = output.tell()
    output.write(f"xref\n0 {len(positions)}\n0000000000 65535 f \n".encode())
    for position in positions[1:]:
        output.write(f"{position:010d} 00000 n \n".encode())
    output.write(f"trailer\n<< /Size {len(positions)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return output.getvalue()
