from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Record:
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)


class Patient(Record, Base):
    __tablename__ = "patients"
    __table_args__ = (UniqueConstraint("owner", "record_code"),)
    owner: Mapped[str] = mapped_column(String(80), index=True)
    name: Mapped[str] = mapped_column(String(120))
    birth_date: Mapped[date]
    sex: Mapped[str | None] = mapped_column(String(24))
    record_code: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    monitoring: Mapped[bool] = mapped_column(default=False)


class PatientRecord(Record):
    patient_id: Mapped[UUID] = mapped_column(ForeignKey("patients.id"), index=True)


class UploadedFile(PatientRecord, Base):
    __tablename__ = "uploaded_files"
    __table_args__ = (UniqueConstraint("patient_id", "id"),)
    filename: Mapped[str] = mapped_column(String(180))
    mime: Mapped[str] = mapped_column(String(64))
    size: Mapped[int]
    storage_key: Mapped[str] = mapped_column(String(36), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Analysis(PatientRecord, Base):
    __tablename__ = "analyses"
    __table_args__ = (
        Index("ix_analyses_queue", "modality", "status", "created_at"),
        UniqueConstraint("patient_id", "id"),
        ForeignKeyConstraint(
            ["patient_id", "file_id"], ["uploaded_files.patient_id", "uploaded_files.id"]
        ),
    )
    file_id: Mapped[UUID | None]
    modality: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(24), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
    exercise: Mapped[str | None] = mapped_column(String(32))
    active_side: Mapped[str | None] = mapped_column(String(5))
    progress: Mapped[int] = mapped_column(default=0, server_default="0")
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claim_token: Mapped[UUID | None]
    audio_report: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    anomaly_report: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    video_report: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


class ClinicalEvent(PatientRecord, Base):
    __tablename__ = "clinical_events"
    __table_args__ = (
        Index("ix_clinical_events_patient_time", "patient_id", "timestamp"),
        UniqueConstraint("patient_id", "id"),
        ForeignKeyConstraint(["patient_id", "analysis_id"], ["analyses.patient_id", "analyses.id"]),
    )
    analysis_id: Mapped[UUID | None]
    modality: Mapped[str] = mapped_column(String(24))
    event_type: Mapped[str] = mapped_column(String(80))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    severity: Mapped[str] = mapped_column(String(16))
    evidence: Mapped[dict] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(24), default="demo")
    algorithm_version: Mapped[str | None] = mapped_column(String(40))


class Alert(PatientRecord, Base):
    __tablename__ = "alerts"
    __table_args__ = (
        UniqueConstraint("patient_id", "id", name="uq_alerts_patient_id"),
        ForeignKeyConstraint(
            ["patient_id", "event_id"], ["clinical_events.patient_id", "clinical_events.id"]
        ),
        CheckConstraint("status in ('open', 'in_review', 'resolved')"),
    )
    event_id: Mapped[UUID] = mapped_column(index=True)
    severity: Mapped[str] = mapped_column(String(16), index=True)
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="open", index=True)
    notes: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AlertReview(PatientRecord, Base):
    __tablename__ = "alert_reviews"
    __table_args__ = (
        ForeignKeyConstraint(["patient_id", "alert_id"], ["alerts.patient_id", "alerts.id"]),
    )
    alert_id: Mapped[UUID] = mapped_column(index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    status: Mapped[str] = mapped_column(String(16))
    note: Mapped[str | None] = mapped_column(Text)


class VitalSign(PatientRecord, Base):
    __tablename__ = "vital_signs"
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    heart_rate: Mapped[int]
    systolic: Mapped[int]
    diastolic: Mapped[int]
    spo2: Mapped[int]
    source: Mapped[str] = mapped_column(String(24), default="demo")


class Prescription(PatientRecord, Base):
    __tablename__ = "prescriptions"
    medication: Mapped[str] = mapped_column(String(120))
    dose: Mapped[str] = mapped_column(String(80))
    frequency: Mapped[str] = mapped_column(String(80))
    start_date: Mapped[date]
    end_date: Mapped[date | None]
    suspended: Mapped[bool] = mapped_column(default=False, server_default="false")
    changes: Mapped[list] = mapped_column(JSON, default=list)
