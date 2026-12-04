"""API autenticada de importação e conferência de solicitações."""

from collections.abc import AsyncGenerator
from datetime import date
import json
from pathlib import PurePath
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, StringConstraints
from python_multipart.exceptions import MultipartParseError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from ..auth.auth import auth_handler
from ..controllers.sigex_intake import (
    MAX_BYTES,
    IntakeConflict,
    IntakeError,
    IntakeInput,
    batch_detail,
    confirm_intake,
    create_manual,
    history,
    item_origins,
    parse_intake_csv,
    preview_intake,
)
from ..providers.implementations.sigex_local import require_role
from ..resources.database import get_app_db_session


router = APIRouter(
    prefix="/api/sigex/importacoes",
    tags=["SIGEx-HC · Importações"],
    dependencies=[Depends(auth_handler.decode_token)],
)
Operator = Annotated[dict, Depends(require_role("marcadora", "coordenadora"))]
DB = Annotated[AsyncSession, Depends(get_app_db_session)]
MAX_REQUEST = MAX_BYTES + 16 * 1024
FILE_SCHEMA = {"type": "string", "format": "binary"}
SOURCE_SCHEMA = {"type": "string", "enum": ["aghu", "captacao"], "default": "aghu"}
MAPPING_SCHEMA = {"type": "string", "description": "Objeto JSON campo interno → cabeçalho."}


class _UploadLimit(MultiPartException):
    """Interrompe a leitura antes de aceitar um corpo maior que o limite."""


class _MemoryMultipart(MultiPartParser):
    """Mantém temporariamente o CSV em memória até o limite controlado."""
    spool_max_size = MAX_REQUEST


def _upload_docs(confirmation: bool = False) -> dict:
    """Descreve o multipart limitado no OpenAPI do framework."""
    required = ["arquivo", "digest"] if confirmation else ["arquivo"]
    fields = {"arquivo": FILE_SCHEMA, "fonte": SOURCE_SCHEMA, "mapeamento": MAPPING_SCHEMA}
    if confirmation:
        fields["digest"] = {"type": "string", "description": "Digest da prévia."}
    return {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": required, "properties": fields,
    }}}}}


async def _limited_stream(request: Request) -> AsyncGenerator[bytes, None]:
    """Conta os bytes recebidos antes de repassá-los ao parser multipart."""
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > MAX_REQUEST:
            raise _UploadLimit("O envio excede o limite de 2 MiB.")
        yield chunk


async def _parse_upload(request: Request) -> tuple[IntakeInput, str | None]:
    """Valida um único arquivo UTF-8 e descarta o upload após a análise."""
    media_type = request.headers.get("content-type", "").partition(";")[0].lower()
    if media_type != "multipart/form-data":
        raise HTTPException(415, "Envie o CSV usando multipart/form-data.")
    parser = _MemoryMultipart(
        request.headers, _limited_stream(request), max_files=1, max_fields=3, max_part_size=8192,
    )
    try:
        form = await parser.parse()
    except _UploadLimit as error:
        raise HTTPException(413, "O upload excede o limite de 2 MiB.") from error
    except (MultiPartException, MultipartParseError) as error:
        raise HTTPException(400, "Estrutura de upload inválida.") from error

    try:
        for key in form:
            if key not in {"arquivo", "fonte", "mapeamento", "digest"} or len(form.getlist(key)) != 1:
                raise HTTPException(400, "Campos de importação desconhecidos ou repetidos.")
        file = form.get("arquivo")
        if not isinstance(file, UploadFile) or PurePath(file.filename or "").suffix.lower() != ".csv":
            raise HTTPException(400, "Selecione um arquivo com extensão .csv.")
        data = await file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "O CSV ultrapassa o limite de 2 MiB.")
        raw_map = form.get("mapeamento")
        mapping = json.loads(raw_map) if raw_map else None
        if mapping is not None and not isinstance(mapping, dict):
            raise IntakeError("Informe o mapeamento como um objeto JSON.")
        source = form.get("fonte", "aghu")
        digest = form.get("digest")
        return parse_intake_csv(data.decode("utf-8-sig"), source, mapping), digest
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        raise HTTPException(400, "Confira a codificação UTF-8 do CSV e o formato do mapeamento.") from error
    except IntakeError as error:
        raise HTTPException(400, str(error)) from error
    finally:
        await form.close()


@router.post("/previa", openapi_extra=_upload_docs())
async def preview(request: Request, db: DB, _user: Operator) -> dict:
    """Analisa o CSV e compara itens existentes sem alterar dados."""
    intake, _ = await _parse_upload(request)
    return await preview_intake(db, intake)


@router.post("", openapi_extra=_upload_docs(confirmation=True))
async def import_csv(request: Request, db: DB, user: Operator) -> dict:
    """Confirma o CSV previamente conferido, sem duplicar uma importação repetida."""
    intake, digest = await _parse_upload(request)
    if not digest:
        raise HTTPException(400, "Gere a prévia antes de confirmar a importação.")
    try:
        return await confirm_intake(db, intake, digest, user, ip=request.client.host if request.client else None)
    except IntakeError as error:
        raise HTTPException(409, str(error)) from error


@router.get("")
async def list_batches(
    db: DB,
    _user: Operator,
    data_inicial: date | None = None,
    data_final: date | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict:
    """Lista os lotes confirmados por intervalo de datas inclusivo em Recife."""
    return await history(db, data_inicial, data_final, page, page_size)


@router.get("/{batch_id}")
async def get_batch(batch_id: int, db: DB, _user: Operator) -> dict:
    """Consulta as decisões preservadas para cada linha de um lote."""
    result = await batch_detail(db, batch_id)
    if result is None:
        raise HTTPException(404, "Importação não encontrada.")
    return result



Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]
DateTimeText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=16, max_length=35)]


class ManualIntake(BaseModel):
    """Dados mínimos de um registro complementar da operação."""

    model_config = ConfigDict(extra="forbid")
    request_key: UUID
    request_code: Code
    patient_name: Label
    exam_code: Code
    exam_name: Label
    requested_at: DateTimeText
    prontuario: Code | None = None
    unit: Label | None = None
    professional_id: Code | None = None
    professional_name: Label | None = None


@router.post("/manual", status_code=201)
async def manual(payload: ManualIntake, request: Request, db: DB, user: Operator) -> dict:
    """Cria uma solicitação complementar que aguarda conferência."""
    try:
        return await create_manual(
            db, payload.model_dump(exclude={"request_key"}, exclude_none=True),
            str(payload.request_key), user,
            ip=request.client.host if request.client else None,
        )
    except IntakeConflict as error:
        raise HTTPException(409, str(error)) from error
    except IntakeError as error:
        raise HTTPException(400, str(error)) from error


@router.get("/item/{item_id}/origens")
async def get_origins(item_id: int, db: DB, _user: Operator) -> dict:
    """Lista proveniência e candidatos para conferência da solicitação."""
    return await item_origins(db, item_id)
