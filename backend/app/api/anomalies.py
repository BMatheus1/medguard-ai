from uuid import UUID

from fastapi import APIRouter

from app.api.dependencies import DB, Owner, Paging
from app.models.clinical import Analysis, ClinicalEvent
from app.repositories.clinical import page, patient, save, scoped
from app.schemas.clinical import AnalysisOut, EventOut, Page
from app.services.anomalies.rules import Modality
from app.services.anomalies.worker import enqueue

router = APIRouter(prefix="/patients/{id}/anomalies", tags=["Anomalias"])


@router.get("/{modality}")
def report(id: UUID, modality: Modality, db: DB, owner: Owner):
    patient(db, owner, id)
    query = scoped(Analysis, owner).where(Analysis.patient_id == id, Analysis.modality == modality)
    latest = db.scalars(query.order_by(Analysis.created_at.desc(), Analysis.id).limit(1)).first()
    completed = db.scalars(
        query.where(Analysis.status == "completed")
        .order_by(Analysis.completed_at.desc(), Analysis.id)
        .limit(1)
    ).first()
    return {
        "job": AnalysisOut.model_validate(latest) if latest else None,
        "report": completed.anomaly_report if completed else None,
    }


@router.post("/{modality}", status_code=202, response_model=AnalysisOut)
def reprocess(id: UUID, modality: Modality, db: DB, owner: Owner):
    patient(db, owner, id)
    return save(db, enqueue(id, modality))


@router.get("/{modality}/events", response_model=Page[EventOut])
def detections(id: UUID, modality: Modality, db: DB, owner: Owner, paging: Paging):
    patient(db, owner, id)
    query = (
        scoped(ClinicalEvent, owner)
        .where(
            ClinicalEvent.patient_id == id,
            ClinicalEvent.modality == modality,
            ClinicalEvent.algorithm_version.like("anomaly-%"),
        )
        .order_by(ClinicalEvent.timestamp.desc(), ClinicalEvent.id)
    )
    return page(db, query, paging)
