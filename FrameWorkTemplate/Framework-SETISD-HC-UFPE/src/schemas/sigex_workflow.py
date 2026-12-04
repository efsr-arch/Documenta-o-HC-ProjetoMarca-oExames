"""Validated request payloads for the local agenda and operational workflow."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Instructions = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]
ContactOutcome = Literal["aceitou", "recusou", "outra_data", "indisponivel", "sem_resposta"]
ActionName = Literal[
    "concluir_conferencia", "contato", "confirmar", "registrar_aghu", "enviar_preparo", "reagendar",
    "cancelar", "compareceu", "faltou", "mover_espera", "voltar_marcacao",
]


class InputModel(BaseModel):
    """Reject unknown keys in mutation payloads."""

    model_config = ConfigDict(extra="forbid")


class ExamineSlot(InputModel):
    """Check a specific local slot."""

    slot_id: Annotated[int, Field(gt=0)]


class WorkflowAction(InputModel):
    """Explicit operation on the current item revision."""

    action: ActionName
    version: Annotated[int, Field(ge=0)]
    slot_id: Annotated[int, Field(gt=0)] | None = None
    outcome: ContactOutcome | None = None
    reason: Reason | None = None
    aghu_reference: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)] | None = None
    aghu_checked: bool = False
    prontuario: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,63}$")] | None = None
    patient_name: Label | None = None
    preparation_id: Annotated[int, Field(gt=0)] | None = None
    request_key: Annotated[str, StringConstraints(pattern=r"^[0-9a-zA-Z_-]{1,96}$")] | None = None


class ExamInput(InputModel):
    """Exam parameters supplied by the coordination team."""

    code: Code
    name: Label
    unit: Label
    area: Label | None = None
    duration_minutes: Annotated[int, Field(ge=1, le=1440)] | None = None
    source: Label
    active: bool = True


class SlotInput(InputModel):
    """One operating period and its associated simultaneous capacity."""

    exam_code: Code
    unit: Label
    resource: Label | None = None
    starts_at: datetime
    ends_at: datetime
    capacity: Annotated[int, Field(ge=1, le=1000)]
    source: Label


class SlotBlock(InputModel):
    """Close or reopen a slot with traceable justification."""

    blocked: bool
    reason: Reason


class PreparationInput(InputModel):
    """A preparation text supplied by a coordinator."""

    exam_code: Code
    instructions: Instructions
    recommendations: Instructions | None = None
    source: Label
    validation_reference: Label | None = None


class PreparationActivation(InputModel):
    """Explicitly publish a draft or retire a preparation version."""

    active: bool
    validation_reference: Label | None = None


class RuleInput(InputModel):
    """A sourced interval for an exam pair."""

    exam_a: Code
    exam_b: Code
    min_gap_minutes: Annotated[int, Field(ge=1, le=525600)]
    mandatory: bool
    reason: Reason
    source: Label


class RuleActivation(InputModel):
    """Enable or disable a previously sourced rule."""

    active: bool
