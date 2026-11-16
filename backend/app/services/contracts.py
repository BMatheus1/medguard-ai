from datetime import datetime
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, JsonValue

from app.schemas.clinical import Modality, Severity
from app.schemas.video import Side


class ProcessingError(Exception):
    """A failure safe to map to an analysis status and a sanitized message."""

    def __init__(
        self, code: Literal["invalid_input", "unavailable", "processing_failed"], retryable: bool
    ):
        self.code = code
        self.retryable = retryable
        super().__init__(code)


class MediaInput(BaseModel):
    analysis_id: UUID
    patient_id: UUID
    path: Path
    mime: str
    active_side: Side | None = None


class MovementSample(BaseModel):
    timestamp: AwareDatetime
    evidence: dict[str, JsonValue]


class DetectedEvent(BaseModel):
    patient_id: UUID
    analysis_id: UUID | None
    modality: Modality
    event_type: str
    timestamp: AwareDatetime
    severity: Severity
    evidence: dict[str, JsonValue]
    source: Literal["demo", "real"]
    algorithm_version: str


class AlertDraft(BaseModel):
    patient_id: UUID
    event_id: UUID
    severity: Severity
    description: str
    created_at: datetime
