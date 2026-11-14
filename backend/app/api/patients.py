from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError
from sqlalchemy import or_, select

from app.api.dependencies import DB, Owner, Paging
from app.models.clinical import (
    Alert,
    Analysis,
    ClinicalEvent,
    Patient,
    Prescription,
    UploadedFile,
    VitalSign,
    now,
)
from app.repositories.clinical import alert_out, page, patient, save, scoped
from app.schemas.clinical import (
    Page,
    PatientDetail,
    PatientInput,
    PatientOut,
    PatientPatch,
    PrescriptionInput,
    PrescriptionOut,
    VitalInput,
    VitalOut,
)
from app.services.anomalies.worker import enqueue

router = APIRouter(prefix="/patients", tags=["Pacientes"])


@router.get("", response_model=Page[PatientOut])
def list_patients(
    db: DB, owner: Owner, paging: Paging, q: str = "", monitoring: bool | None = None
):
    query = scoped(Patient, owner)
    if q.strip():
        query = query.where(
            or_(
                Patient.name.icontains(q.strip(), autoescape=True),
                Patient.record_code.icontains(q.strip(), autoescape=True),
            )
        )
    if monitoring is not None:
        query = query.where(Patient.monitoring == monitoring)
    return page(db, query.order_by(Patient.name, Patient.id), paging)


@router.post("", response_model=PatientOut, status_code=201)
def create_patient(data: PatientInput, db: DB, owner: Owner):
    return save(db, Patient(owner=owner, **data.model_dump()))


@router.get("/{id}", response_model=PatientDetail)
def detail(id: UUID, db: DB, owner: Owner):
    row = patient(db, owner, id)
    alerts = (
        scoped(Alert, owner)
        .add_columns(ClinicalEvent)
        .join(ClinicalEvent, Alert.event_id == ClinicalEvent.id)
    )
    return {
        "patient": row,
        "files": list(
            db.scalars(
                scoped(UploadedFile, owner)
                .where(UploadedFile.patient_id == id)
                .order_by(UploadedFile.created_at.desc())
                .limit(25)
            )
        ),
        "analyses": list(
            db.scalars(
                scoped(Analysis, owner)
                .where(Analysis.patient_id == id)
                .order_by(Analysis.created_at.desc())
                .limit(25)
            )
        ),
        "events": list(
            db.scalars(
                scoped(ClinicalEvent, owner)
                .where(ClinicalEvent.patient_id == id)
                .order_by(ClinicalEvent.timestamp.desc())
                .limit(25)
            )
        ),
        "vitals": list(
            db.scalars(
                scoped(VitalSign, owner)
                .where(VitalSign.patient_id == id)
                .order_by(VitalSign.timestamp.desc())
                .limit(25)
            )
        ),
        "prescriptions": list(
            db.scalars(
                scoped(Prescription, owner)
                .where(Prescription.patient_id == id)
                .order_by(Prescription.start_date.desc())
                .limit(25)
            )
        ),
        "alerts": [
            alert_out(alert, event)
            for alert, event in db.execute(
                alerts.where(Alert.patient_id == id).order_by(Alert.created_at.desc()).limit(25)
            )
        ],
    }


@router.patch("/{id}", response_model=PatientOut)
def update_patient(id: UUID, data: PatientPatch, db: DB, owner: Owner):
    row = patient(db, owner, id)
    updates = data.model_dump(exclude_unset=True)
    try:
        PatientInput.model_validate(
            {
                **PatientOut.model_validate(row).model_dump(include=set(PatientInput.model_fields)),
                **updates,
            }
        )
    except ValidationError as exc:
        raise HTTPException(
            422, exc.errors(include_context=False, include_input=False, include_url=False)
        ) from exc
    for key, value in updates.items():
        setattr(row, key, value)
    return save(db, row)


@router.get("/{id}/vitals", response_model=Page[VitalOut])
def vitals(id: UUID, db: DB, owner: Owner, paging: Paging):
    patient(db, owner, id)
    return page(
        db,
        scoped(VitalSign, owner)
        .where(VitalSign.patient_id == id)
        .order_by(VitalSign.timestamp.desc(), VitalSign.id),
        paging,
    )


@router.post("/{id}/vitals", response_model=VitalOut, status_code=201)
def add_vital(id: UUID, data: VitalInput, db: DB, owner: Owner):
    patient(db, owner, id)
    return save(
        db, VitalSign(patient_id=id, source="demo", **data.model_dump()), enqueue(id, "vitals")
    )


@router.get("/{id}/prescriptions", response_model=Page[PrescriptionOut])
def prescriptions(id: UUID, db: DB, owner: Owner, paging: Paging):
    patient(db, owner, id)
    return page(
        db,
        scoped(Prescription, owner)
        .where(Prescription.patient_id == id)
        .order_by(Prescription.start_date.desc(), Prescription.id),
        paging,
    )


@router.post("/{id}/prescriptions", response_model=PrescriptionOut, status_code=201)
def add_prescription(id: UUID, data: PrescriptionInput, db: DB, owner: Owner):
    patient(db, owner, id)
    values = data.model_dump(mode="json")
    changes = [{"version": 1, "at": now().isoformat(), "before": None, "after": values}]
    return save(
        db,
        Prescription(patient_id=id, changes=changes, **data.model_dump()),
        enqueue(id, "prescription"),
    )


@router.put("/{id}/prescriptions/{prescription_id}", response_model=PrescriptionOut)
def revise_prescription(
    id: UUID, prescription_id: UUID, data: PrescriptionInput, db: DB, owner: Owner
):
    patient(db, owner, id)
    row = db.scalar(
        select(Prescription)
        .where(Prescription.patient_id == id, Prescription.id == prescription_id)
        .with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Prescrição não encontrada.")
    before = PrescriptionInput.model_validate(row, from_attributes=True).model_dump(mode="json")
    after = data.model_dump(mode="json")
    if before == after:
        return row
    version = max(
        (
            revision["version"]
            for revision in row.changes
            if isinstance(revision.get("version"), int)
        ),
        default=0,
    )
    changes = row.changes
    if version == 0:
        version = 1
        changes = [*changes, {"version": 1, "at": None, "before": None, "after": before}]
    row.changes = [
        *changes,
        {"version": version + 1, "at": now().isoformat(), "before": before, "after": after},
    ]
    for key, value in data.model_dump().items():
        setattr(row, key, value)
    return save(db, row, enqueue(id, "prescription"))
