from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.clinical import Analysis, Patient


def enqueue_fusion(db: Session, patient_id: UUID) -> Analysis:
    db.execute(
        select(Patient.id).where(Patient.id == patient_id).with_for_update(key_share=True)
    ).one()
    pending = db.scalar(
        select(Analysis)
        .where(
            Analysis.patient_id == patient_id,
            Analysis.modality == "fusion",
            Analysis.status == "pending",
        )
        .limit(1)
    )
    if pending is not None:
        return pending
    job = Analysis(patient_id=patient_id, modality="fusion")
    db.add(job)
    return job
