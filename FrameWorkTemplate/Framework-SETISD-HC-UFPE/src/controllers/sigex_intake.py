"""Adapter de captação e AGHU e reconciliação conservadora de itens importados."""

from collections import Counter, defaultdict
import csv
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
import hashlib
from io import StringIO
import json
import re
from typing import Literal
from unicodedata import category, normalize
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from ..models.sigex import Item, utc_now
from ..models.sigex_intake import IntakeBatch, IntakeLine
from ..providers.implementations import sigex_intake_local as repository
from ..providers.implementations.sigex_local import audit, require_item, write_transaction
from .sigex_management import date_bounds


RECIFE = ZoneInfo("America/Recife")
MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 3000

AGHU_MAPPING = {
    "prontuario": "prontuario",
    "patient_name": "nome",
    "request_code": "codigo_solicitacao",
    "requested_at": "data_solicitao",
    "unit": "unidade_solicitante",
    "exam_code": "codigo_exame",
    "exam_name": "nome_exame",
    "professional_id": "id_funcionario",
    "professional_name": "nome_funcionario",
}
AGHU_CONSTANTS = {"telefone", "cidade", "estado"}
REQUIRED = {"patient_name", "request_code", "exam_code", "exam_name", "requested_at"}
OPTIONAL_DECLARED = {"phone", "city", "state"}
CODES = {"prontuario", "request_code", "exam_code", "professional_id"}
CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,63}")
ISO_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})?")
BRAZILIAN_DATE_FORMATS = ("%d/%m/%Y %H:%M:%S.%f", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M")
REASONS = {
    "prontuario_ausente": "Prontuário ausente. Confira a identificação institucional.",
    "prontuario_divergente": "A solicitação possui prontuários divergentes.",
    "item_ambiguo": "A combinação de solicitação e exame tem mais de uma ocorrência. Confira cada item no AGHU.",
    "item_preexistente": "Há outro item com identificação compatível. Confira a associação antes de encaminhar.",
    "ja_importado": "Esta ocorrência já consta no sistema.",
    "data_invalida": "Data da solicitação inválida.",
    "quantidade_campos": "Quantidade de campos diferente do cabeçalho.",
    "confirmar_captacao": "Confira no AGHU os dados declarados na planilha de captação.",
    "confirmar_manual": "Confira no AGHU os dados registrados manualmente.",
    "contato_invalido": "Telefone declarado tem formato inválido.",
}
Result = Literal["valida", "conferencia", "rejeitada", "repetida"]


class IntakeError(ValueError):
    """Erro de entrada com mensagem que pode ser exibida à usuária."""


class IntakeConflict(IntakeError):
    """Identifica divergência em uma tentativa de repetir uma operação."""


@dataclass
class IntakeRecord:
    """Registro de entrada com campos operacionais e evidências de conferência."""

    line: int
    fields: dict | None = None
    source_data: dict[str, str] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)
    fingerprint: str | None = None
    occurrence: int = 0

    @property
    def result(self) -> Result:
        """Classifica o registro antes da consulta dos itens existentes."""
        if self.fields is None:
            return "rejeitada"
        return "conferencia" if self.issues else "valida"

    @property
    def pair(self) -> tuple[str, str] | None:
        """Identifica o grupo a conferir, independente da identidade do item."""
        if self.fields is None:
            return None
        return self.fields["request_code"], self.fields["exam_code"]

    @property
    def identity(self) -> str | None:
        """Retorna identificador de reconciliação da ocorrência, quando aceita."""
        if self.fingerprint is None:
            return None
        return f"{self.fingerprint}:{self.occurrence}"


@dataclass
class IntakeInput:
    """Resultado sem efeitos colaterais da análise do arquivo."""

    source: str
    rows: list[IntakeRecord]
    digest: str


def _date_to_utc(value: str, source: str) -> datetime:
    """Interpreta data/hora sem fuso como hora civil de Recife."""
    if ISO_TIMESTAMP.fullmatch(value):
        parsed = datetime.fromisoformat(value)
    elif source == "manual" and re.fullmatch(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})?", value):
        parsed = datetime.fromisoformat(value)
    elif source == "captacao":
        for fmt in BRAZILIAN_DATE_FORMATS:
            try:
                parsed = datetime.strptime(value, fmt)
                break
            except ValueError:
                continue
        else:
            raise ValueError
    else:
        raise ValueError
    if parsed.year < 1900 or parsed.year > 9998:
        raise ValueError
    aware = parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=RECIFE)
    return aware.astimezone(timezone.utc).replace(tzinfo=None)


def _hash(value: object) -> str:
    """Gera impressão determinística para comparação, sem publicar valores da origem."""
    canonical = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def _reader(content: str, expected: set[str], *, exact: bool) -> tuple:
    """Identifica o separador pelo cabeçalho esperado e valida colunas únicas."""
    for separator in (",", ";"):
        reader = csv.reader(StringIO(content, newline=""), delimiter=separator, strict=True)
        try:
            headers = [normalize("NFC", cell.strip()) for cell in next(reader)]
        except (csv.Error, StopIteration):
            continue
        header_set = set(headers)
        if len(headers) != len(header_set) or not all(headers):
            continue
        matches = expected == header_set if exact else expected <= header_set
        if matches:
            return reader, headers
    raise IntakeError("Confira o cabeçalho do CSV, incluindo colunas obrigatórias e nomes únicos.")


def _allowed_mapping(source: str, mapping: dict[str, str] | None) -> dict[str, str]:
    """Mantém o contrato AGHU e exige mapeamento explícito para cada planilha de captação."""
    if source == "aghu" and mapping is None:
        return AGHU_MAPPING
    if source != "captacao":
        raise IntakeError("Fonte ou mapeamento incompatível com a importação.")
    allowed = set(AGHU_MAPPING) | OPTIONAL_DECLARED
    if (
        not mapping
        or not REQUIRED <= mapping.keys()
        or not mapping.keys() <= allowed
        or any(not isinstance(target, str) or not target.strip() for target in mapping.values())
    ):
        raise IntakeError("Informe o mapeamento dos campos obrigatórios para os cabeçalhos da planilha.")
    cleaned = {field_name: normalize("NFC", header.strip()) for field_name, header in mapping.items()}
    if len(set(cleaned.values())) != len(cleaned):
        raise IntakeError("Cada campo do mapeamento exige um cabeçalho distinto.")
    return cleaned


def adapt_source_row(line: int, cells: dict[str, str], source: str) -> IntakeRecord:
    """Normaliza os campos de uma fonte autorizada mapeados para o contrato interno."""
    row = IntakeRecord(line)
    fields = {}
    source_data = {}
    fatal = False
    for key, raw in cells.items():
        value = normalize("NFC", raw.strip())
        if not value and key in REQUIRED:
            row.issues.append(f"ausente:{key}")
            fatal = True
            continue
        if value and (len(value) > 250 or any(category(char) == "Cc" for char in value)):
            row.issues.append(f"invalido:{key}")
            fatal = True
            continue
        if value and key in CODES and not CODE.fullmatch(value):
            row.issues.append(f"invalido:{key}")
            fatal = True
            continue
        if value and key == "requested_at":
            try:
                fields[key] = _date_to_utc(value, source)
            except (ValueError, OverflowError):
                row.issues.append("data_invalida")
                fatal = True
            continue
        if key in OPTIONAL_DECLARED:
            if key == "phone" and value:
                value = re.sub(r"[ ()+.-]", "", value)
                if not re.fullmatch(r"[0-9]{10,13}", value):
                    row.issues.append("contato_invalido")
                    continue
            if value:
                source_data[f"{key}_declared"] = value
            continue
        fields[key] = value or None
    if fatal:
        return row
    for key in AGHU_MAPPING:
        fields.setdefault(key, None)
    if not fields["prontuario"]:
        row.issues.append("prontuario_ausente")
    if source == "captacao":
        row.issues.append("confirmar_captacao")
        if fields["prontuario"]:
            source_data["prontuario_declared"] = fields["prontuario"]
    row.fields = fields
    row.source_data = source_data
    row.fingerprint = _hash((source, fields, source_data))
    return row


def parse_intake_csv(
    content: str,
    source: str = "aghu",
    mapping: dict[str, str] | None = None,
) -> IntakeInput:
    """Analisa CSV sem persistir dados e sem descartar ocorrências ambíguas."""
    if len(content.encode()) > MAX_BYTES:
        raise IntakeError("O CSV ultrapassa o limite de 2 MiB.")
    content = content.lstrip("\ufeff")
    field_map = _allowed_mapping(source, mapping)
    expected = set(field_map.values())
    if source == "aghu":
        expected |= AGHU_CONSTANTS
    reader, headers = _reader(content, expected, exact=source == "aghu")
    rows = []
    occurrences = Counter()
    pairs = Counter()
    charts = defaultdict(set)
    try:
        for cells in reader:
            line = reader.line_num
            if not cells or (len(cells) == 1 and not cells[0].strip()):
                continue
            if len(rows) >= MAX_ROWS:
                raise IntakeError(f"O CSV ultrapassa o limite de {MAX_ROWS} registros.")
            if len(headers) != len(cells):
                rows.append(IntakeRecord(line, issues=["quantidade_campos"]))
                continue
            originals = dict(zip(headers, cells, strict=True))
            mapped = {key: originals[column] for key, column in field_map.items()}
            row = adapt_source_row(line, mapped, source)
            if row.fields is not None:
                occurrences[row.fingerprint] += 1
                row.occurrence = occurrences[row.fingerprint]
                pairs[row.pair] += 1
                if row.fields["prontuario"]:
                    charts[row.fields["request_code"]].add(row.fields["prontuario"])
            rows.append(row)
    except csv.Error as error:
        raise IntakeError("Estrutura CSV inválida. Confira as aspas e os separadores.") from error
    if not rows:
        raise IntakeError("O CSV contém apenas o cabeçalho.")
    for row in rows:
        if row.fields is None:
            continue
        if pairs[row.pair] > 1:
            row.issues.append("item_ambiguo")
        if len(charts[row.fields["request_code"]]) > 1:
            row.issues.append("prontuario_divergente")
    content_for_digest = content.replace("\r\n", "\n").replace("\r", "\n")
    return IntakeInput(source, rows, _hash(("sigex-csv-1", source, field_map, content_for_digest)))


@dataclass
class IntakeDecision:
    """Resultado da comparação de uma ocorrência com o acervo do sistema."""

    record: IntakeRecord
    result: Result
    issues: list[str]
    item_id: int | None = None
    candidates: set[int] = field(default_factory=set)


async def _compare(db: AsyncSession, intake: IntakeInput) -> list[IntakeDecision]:
    """Identifica ocorrências repetidas e encaminha divergências à conferência."""
    requests = {row.fields["request_code"] for row in intake.rows if row.fields is not None}
    existing_by_request = defaultdict(list)
    existing_by_identity = {}
    for entry in await repository.find_items(db, requests):
        existing_by_request[entry.request_code].append(entry)
        existing_by_identity[entry.source_identity] = entry.id

    decisions = []
    for row in intake.rows:
        if row.fields is None:
            decisions.append(IntakeDecision(row, "rejeitada", row.issues))
            continue
        item_id = existing_by_identity.get(row.identity)
        if item_id is not None:
            decisions.append(IntakeDecision(row, "repetida", [*row.issues, "ja_importado"], item_id))
            continue
        issues = set(row.issues)
        candidates = set()
        for item in existing_by_request[row.fields["request_code"]]:
            if item.exam_code == row.fields["exam_code"]:
                issues.add("item_preexistente")
                candidates.add(item.id)
            if item.prontuario and row.fields["prontuario"] and item.prontuario != row.fields["prontuario"]:
                issues.add("prontuario_divergente")
                candidates.add(item.id)
        decisions.append(IntakeDecision(row, "conferencia" if issues else "valida", sorted(issues), candidates=candidates))
    return decisions


def _totals(decisions: list[IntakeDecision]) -> dict[str, int]:
    """Produz contagens explícitas para todos os resultados de importação."""
    counts = Counter(decision.result for decision in decisions)
    return {
        "total": len(decisions), "validas": counts["valida"],
        "conferencia": counts["conferencia"], "rejeitadas": counts["rejeitada"],
        "repetidas": counts["repetida"],
    }


FIELD_LABELS = {
    "prontuario": "prontuário", "exam_code": "código do exame", "exam_name": "nome do exame",
    "request_code": "código da solicitação", "requested_at": "data da solicitação",
    "patient_name": "nome do paciente", "professional_id": "identificação do profissional",
    "professional_name": "nome do profissional", "unit": "unidade solicitante",
    "city": "cidade declarada", "state": "estado declarado", "phone": "telefone declarado",
}


def _message(issue: str) -> str:
    """Traduz códigos internos sem interpolar dados submetidos pela usuária."""
    if issue in REASONS:
        return REASONS[issue]
    kind, _, key = issue.partition(":")
    label = FIELD_LABELS.get(key, "campo")
    if kind == "ausente":
        return f"Campo obrigatório ausente: {label}."
    return f"Formato inválido no campo: {label}."


async def preview_intake(db: AsyncSession, intake: IntakeInput) -> dict:
    """Pré-visualiza o resultado sem inserir, revisar ou mover itens."""
    decisions = await _compare(db, intake)
    return {
        "digest": intake.digest,
        "fonte": intake.source,
        "totais": _totals(decisions),
        "linhas": [
            {
                "linha": decision.record.line,
                "resultado": decision.result,
                "request_code": (decision.record.fields or {}).get("request_code"),
                "exam_code": (decision.record.fields or {}).get("exam_code"),
                "motivos": [_message(issue) for issue in decision.issues],
                "item_id": decision.item_id,
                "candidatos": sorted(decision.candidates),
            }
            for decision in decisions
        ],
    }


def _batch_result(batch: IntakeBatch, *, repeated: bool = False) -> dict:
    """Expõe metadados do lote sem nomes de arquivos ou valores declarados."""
    return {
        "id": batch.id,
        "fonte": batch.source,
        "criada_em": batch.created_at.replace(tzinfo=timezone.utc),
        "usuario": batch.created_by,
        "totais": batch.totals,
        "digest": batch.digest,
        "repeticao": repeated,
    }


async def confirm_intake(
    db: AsyncSession, intake: IntakeInput, digest: str, user: dict, *, ip: str | None = None,
) -> dict:
    """Revalida e confirma o lote com transação única e estado operacional inicial."""
    if intake.digest != digest:
        raise IntakeConflict("O arquivo ou o mapeamento mudou desde a prévia. Gere uma nova prévia.")
    return await _save_intake(db, intake, digest, user, ip=ip)


async def create_manual(
    db: AsyncSession, fields: dict[str, str], request_key: str, user: dict, *, ip: str | None = None,
) -> dict:
    """Registra uma entrada complementar vinculada ao identificador da tentativa."""
    record = adapt_source_row(1, fields, "manual")
    if record.fields is None:
        raise IntakeError(" ".join(_message(issue) for issue in record.issues))
    if record.fields["prontuario"]:
        record.source_data["prontuario_declared"] = record.fields["prontuario"]
    record.issues.append("confirmar_manual")
    record.occurrence = 1
    content_digest = record.fingerprint
    operation_key = _hash(("sigex-manual-1", user["sub"].lower(), request_key))
    record.fingerprint = operation_key
    intake = IntakeInput("manual", [record], content_digest)
    return await _save_intake(db, intake, operation_key, user, ip=ip)


async def _save_intake(
    db: AsyncSession, intake: IntakeInput, digest: str, user: dict, *, ip: str | None = None,
) -> dict:
    """Mantém lote, itens, ingestão e trilha de mudanças na mesma transação."""
    manual = intake.source == "manual"
    async with write_transaction(db):
        existing_batch = await repository.find_batch(db, digest)
        if existing_batch:
            if not manual:
                return _batch_result(existing_batch, repeated=True)
            if existing_batch.content_hash != intake.digest:
                raise IntakeConflict("O identificador da tentativa já foi usado com outros dados.")
            lines = await repository.batch_lines(db, existing_batch.id)
            return {**_batch_result(existing_batch, repeated=True), "item_id": lines[0][0].item_id}
        decisions = await _compare(db, intake)
        now = utc_now()
        batch = IntakeBatch(
            digest=digest, source=intake.source, created_by=user["sub"],
            created_at=now, totals=_totals(decisions), content_hash=intake.digest if manual else None,
        )
        db.add(batch)
        new_items = []
        for decision in decisions:
            if decision.result not in {"valida", "conferencia"}:
                continue
            item = Item(
                **decision.record.fields,
                source=intake.source,
                source_identity=decision.record.identity,
                status="conferencia" if decision.issues else "marcacao",
                issues=[_message(issue) for issue in decision.issues],
                imported_at=now,
            )
            db.add(item)
            new_items.append((decision, item))
        await db.flush()

        incoming_ids = defaultdict(set)
        for decision, item in new_items:
            decision.item_id = item.id
            incoming_ids[decision.record.pair].add(item.id)
            await audit(db, user, "IMPORTAR_ITEM", f"item:{item.id}", after={
                "status": item.status, "origem": intake.source, "lote": batch.id,
            }, ip=ip)

        db.add_all(
            IntakeLine(
                batch_id=batch.id, line=decision.record.line, result=decision.result,
                item_id=decision.item_id, issues=decision.issues,
                declared=decision.record.source_data if decision.result != "repetida" else {},
                candidates=sorted(
                    decision.candidates | (incoming_ids[decision.record.pair] - {decision.item_id})
                ),
            )
            for decision in decisions
        )
        await audit(db, user, "IMPORTAR_LOTE", f"importacao:{batch.id}", after={
            "origem": intake.source, "totais": batch.totals,
        }, ip=ip)
        result = _batch_result(batch)
        if manual:
            result["item_id"] = decisions[0].item_id
        return result


async def history(
    db: AsyncSession, start: date | None, end: date | None, page: int, page_size: int,
) -> dict:
    """Lista lotes filtrados pela data local de confirmação."""
    lower, upper = date_bounds(start, end)
    batches, total = await repository.page_batches(db, lower, upper, page, page_size)
    return {"items": [_batch_result(item) for item in batches], "total": total, "page": page, "page_size": page_size}


async def batch_detail(db: AsyncSession, batch_id: int) -> dict | None:
    """Recupera o resultado de cada linha do lote com referências de conferência."""
    batch = await db.get(IntakeBatch, batch_id)
    if batch is None:
        return None
    lines = await repository.batch_lines(db, batch.id)
    return {
        **_batch_result(batch),
        "linhas": [
            {
                "linha": line.line, "resultado": line.result, "item_id": line.item_id,
                "request_code": request_code, "exam_code": exam_code,
                "motivos": [_message(issue) for issue in line.issues], "candidatos": line.candidates,
            }
            for line, request_code, exam_code in lines
        ],
    }



async def item_origins(db: AsyncSession, item_id: int) -> dict:
    """Recupera dados declarados, candidatos e origem para revisão autorizada."""
    await require_item(db, item_id)
    origins = await repository.item_origins(db, item_id)
    return {"items": [
        {
            "lote": batch.id, "linha": line.line, "fonte": batch.source,
            "criada_em": batch.created_at.replace(tzinfo=timezone.utc), "resultado": line.result,
            "motivos": [_message(issue) for issue in line.issues],
            "declarado": line.declared, "candidatos": line.candidates,
        }
        for line, batch in origins
    ]}
