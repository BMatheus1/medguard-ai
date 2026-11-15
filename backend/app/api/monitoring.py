from collections import defaultdict
from datetime import UTC, date, timedelta
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from app.api.dependencies import DB, Owner, Paging
from app.models.clinical import (
    Alert,
    AlertReview,
    Analysis,
    ClinicalEvent,
    Patient,
    UploadedFile,
    VitalSign,
    now,
)
from app.repositories.clinical import alert_out, count, page, patient, save, scoped
from app.schemas.clinical import (
    AlertOut,
    AlertPatch,
    AlertStatus,
    DashboardOut,
    EventOut,
    Modality,
    MovementInput,
    Page,
    Severity,
)
from app.services.anomalies.worker import enqueue

router = APIRouter(tags=["Monitoramento"])


@router.get("/dashboard/summary", response_model=DashboardOut)
def dashboard(db: DB, owner: Owner):
    patients = scoped(Patient, owner)
    monitored = patients.where(Patient.monitoring.is_(True))
    alerts = scoped(Alert, owner).where(Alert.status != "resolved")
    active = alerts.subquery()
    distribution = dict(
        db.execute(select(active.c.severity, func.count()).group_by(active.c.severity))
        .tuples()
        .all()
    )
    vitals = scoped(VitalSign, owner).where(VitalSign.timestamp >= now() - timedelta(days=14))
    by_day: dict[date, list[VitalSign]] = defaultdict(list)
    for vital in db.scalars(vitals):
        by_day[
            vital.timestamp.replace(tzinfo=vital.timestamp.tzinfo or UTC).astimezone(UTC).date()
        ].append(vital)
    return {
        "total_patients": count(db, patients),
        "monitored_patients": count(db, monitored),
        "active_alerts": sum(distribution.values()),
        "completed_analyses": count(
            db,
            scoped(Analysis, owner).where(
                Analysis.status == "completed", Analysis.modality != "fusion"
            ),
        ),
        "total_uploads": count(db, scoped(UploadedFile, owner)),
        "alert_distribution": distribution,
        "vitals": [
            {
                "date": day,
                **{
                    field: round(sum(getattr(row, field) for row in rows) / len(rows), 1)
                    for field in ("heart_rate", "spo2", "systolic", "diastolic")
                },
            }
            for day, rows in sorted(by_day.items())
        ],
        "recent_events": list(
            db.scalars(
                scoped(ClinicalEvent, owner).order_by(ClinicalEvent.timestamp.desc()).limit(5)
            )
        ),
        "monitored": list(db.scalars(monitored.order_by(Patient.name, Patient.id).limit(5))),
    }


@router.get("/events", response_model=Page[EventOut])
def events(
    db: DB,
    owner: Owner,
    paging: Paging,
    patient_id: UUID | None = None,
    modality: Modality | None = None,
    manual: bool = False,
):
    query = scoped(ClinicalEvent, owner)
    if manual:
        query = query.where(
            ClinicalEvent.event_type == "Registro de movimentação", ClinicalEvent.source == "demo"
        )
    if patient_id is not None:
        query = query.where(ClinicalEvent.patient_id == patient_id)
    if modality is not None:
        query = query.where(ClinicalEvent.modality == modality)
    return page(db, query.order_by(ClinicalEvent.timestamp.desc(), ClinicalEvent.id), paging)


@router.post("/patients/{id}/movements", response_model=EventOut, status_code=201)
def movement(id: UUID, data: MovementInput, db: DB, owner: Owner):
    patient(db, owner, id)
    return save(
        db,
        ClinicalEvent(
            patient_id=id,
            modality="movement",
            timestamp=data.timestamp,
            severity="info",
            event_type="Registro de movimentação",
            evidence={"description": data.description},
            source="demo",
        ),
        enqueue(id, "movement"),
    )


def alert_query(owner: str):
    return (
        scoped(Alert, owner)
        .add_columns(ClinicalEvent)
        .join(ClinicalEvent, Alert.event_id == ClinicalEvent.id)
    )


@router.get("/alerts", response_model=Page[AlertOut])
def alerts(
    db: DB,
    owner: Owner,
    paging: Paging,
    severity: Severity | None = None,
    status: AlertStatus | None = None,
    patient_id: UUID | None = None,
    modality: Modality | None = None,
):
    query = alert_query(owner)
    for column, value in (
        (Alert.severity, severity),
        (Alert.status, status),
        (Alert.patient_id, patient_id),
        (ClinicalEvent.modality, modality),
    ):
        if value is not None:
            query = query.where(column == value)
    rows = db.execute(
        query.order_by(Alert.created_at.desc(), Alert.id).offset(paging.offset).limit(paging.limit)
    )
    return {
        "items": [alert_out(alert, event) for alert, event in rows],
        "total": count(db, query),
        "offset": paging.offset,
        "limit": paging.limit,
    }


def find_alert(id: UUID, db: DB, owner: str, lock: bool = False):
    query = alert_query(owner).where(Alert.id == id)
    if lock:
        query = query.with_for_update(of=Alert)
    row = db.execute(query).first()
    if row is None:
        raise HTTPException(404, "Registro não encontrado.")
    return row


@router.get("/alerts/{id}", response_model=AlertOut)
def get_alert(id: UUID, db: DB, owner: Owner):
    return alert_out(*find_alert(id, db, owner))


@router.patch("/alerts/{id}", response_model=AlertOut)
def update_alert(id: UUID, data: AlertPatch, db: DB, owner: Owner):
    alert, event = find_alert(id, db, owner, lock=True)
    changed = data.status is not None and data.status != alert.status
    if changed and data.status:
        alert.status = data.status
        alert.resolved_at = now() if data.status == "resolved" else None
    if data.note:
        alert.notes = [*alert.notes, {"text": data.note, "timestamp": now().isoformat()}]
    if changed or data.note:
        db.add(
            AlertReview(
                patient_id=alert.patient_id, alert_id=alert.id, status=alert.status, note=data.note
            )
        )
    save(db, alert)
    return alert_out(alert, event)
