from datetime import UTC, date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Code = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9-]{1,32}$")]
Sex = Literal["female", "male", "other"]
Severity = Literal["info", "warning", "critical"]
AlertStatus = Literal["open", "in_review", "resolved"]
Modality = Literal["video", "audio", "vitals", "prescription", "movement", "fusion"]


class Page[T](BaseModel):
    items: list[T]
    total: int
    offset: int
    limit: int


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PatientInput(Input):
    name: Text
    birth_date: date
    sex: Sex | None = None
    record_code: Code
    monitoring: bool = False

    @model_validator(mode="after")
    def validate_birth_date(self):
        if self.birth_date > datetime.now(UTC).date():
            raise ValueError("A data de nascimento não pode estar no futuro.")
        return self


class PatientPatch(Input):
    name: Text | None = None
    birth_date: date | None = None
    sex: Sex | None = None
    record_code: Code | None = None
    monitoring: bool | None = None


class PatientOut(PatientInput):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    created_at: datetime


class OwnedOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    patient_id: UUID


class FileOut(OwnedOut):
    filename: str
    mime: str
    size: int
    created_at: datetime


class AnalysisOut(OwnedOut):
    file_id: UUID | None
    exercise: str | None
    active_side: Literal["left", "right"] | None = None
    progress: int
    attempts: int
    modality: str
    status: str
    created_at: datetime
    completed_at: datetime | None
    error: str | None


class UploadOut(BaseModel):
    file: FileOut
    analysis: AnalysisOut


class VitalInput(Input):
    timestamp: AwareDatetime
    heart_rate: int = Field(ge=1, le=300)
    systolic: int = Field(ge=1, le=350)
    diastolic: int = Field(ge=1, le=300)
    spo2: int = Field(ge=1, le=100)

    @model_validator(mode="after")
    def validate_pressure(self):
        if self.diastolic >= self.systolic:
            raise ValueError("A pressão diastólica deve ser menor que a sistólica.")
        return self


class VitalOut(OwnedOut):
    timestamp: datetime
    heart_rate: int
    systolic: int
    diastolic: int
    spo2: int
    source: str


class PrescriptionInput(Input):
    medication: Text
    dose: Annotated[Text, Field(max_length=80)]
    frequency: Annotated[Text, Field(max_length=80)]
    start_date: date
    end_date: date | None = None
    suspended: bool = False

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("A data de término deve ser posterior ou igual à data de início.")
        return self


class PrescriptionOut(OwnedOut):
    medication: str
    dose: str
    frequency: str
    start_date: date
    end_date: date | None
    suspended: bool
    changes: list[dict]


class MovementInput(Input):
    timestamp: AwareDatetime
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]


class EventOut(OwnedOut):
    analysis_id: UUID | None
    modality: str
    event_type: str
    timestamp: datetime
    severity: str
    evidence: dict
    source: str
    algorithm_version: str | None


class AlertPatch(Input):
    status: AlertStatus | None = None
    note: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
        | None
    ) = None

    @model_validator(mode="after")
    def require_change(self):
        if self.status is None and self.note is None:
            raise ValueError("Informe um status ou uma observação.")
        return self


class AlertOut(OwnedOut):
    event_id: UUID
    severity: str
    description: str
    status: str
    notes: list[dict]
    created_at: datetime
    resolved_at: datetime | None
    event: EventOut


class PatientDetail(BaseModel):
    patient: PatientOut
    files: list[FileOut]
    analyses: list[AnalysisOut]
    events: list[EventOut]
    vitals: list[VitalOut]
    prescriptions: list[PrescriptionOut]
    alerts: list[AlertOut]


class VitalPoint(BaseModel):
    date: date
    heart_rate: float
    spo2: float
    systolic: float
    diastolic: float


class DashboardOut(BaseModel):
    total_patients: int
    monitored_patients: int
    active_alerts: int
    completed_analyses: int
    total_uploads: int
    alert_distribution: dict[str, int]
    vitals: list[VitalPoint]
    recent_events: list[EventOut]
    monitored: list[PatientOut]
