import argparse
import logging
import time

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models.clinical import Alert, Analysis, ClinicalEvent, Patient, now
from app.schemas.clinical import EventOut
from app.services.contracts import ProcessingError
from app.services.fusion.contract import MultimodalFusionService
from app.services.fusion.rules import SOURCES, RuleFusion, settings
from app.services.video.worker import claim, fail, owned_job

logger = logging.getLogger(__name__)


def process_one(database: Engine, service: MultimodalFusionService) -> bool:
    with Session(database) as db:
        job = claim(db, "fusion")
    if job is None:
        return False
    try:
        with Session(database) as db:
            db.execute(
                select(Patient.id)
                .where(Patient.id == job.patient_id)
                .with_for_update(key_share=True)
            ).one()
            row = db.scalar(select(Analysis).where(*owned_job(job)).with_for_update())
            if row is None:
                return True
            inputs = db.scalars(
                select(ClinicalEvent).where(
                    ClinicalEvent.patient_id == job.patient_id, ClinicalEvent.modality.in_(SOURCES)
                )
            )
            events = [EventOut.model_validate(item) for item in inputs]
            for association in service.fuse(job.patient_id, events):
                evidence = association.model_dump(mode="json")
                warning = association.interpretation == "warning"
                severity = "warning" if warning else "info"
                occurrence = db.get(ClinicalEvent, association.id)
                if occurrence is None:
                    occurrence = ClinicalEvent(
                        id=association.id,
                        patient_id=job.patient_id,
                        analysis_id=job.id,
                        modality="fusion",
                        event_type="Associação multimodal",
                        timestamp=association.start,
                        severity=severity,
                        source="real",
                        evidence={
                            **evidence,
                            "created_at": now().isoformat(),
                            "updated_at": now().isoformat(),
                        },
                        algorithm_version=association.version,
                    )
                    db.add(occurrence)
                elif any(occurrence.evidence.get(key) != value for key, value in evidence.items()):
                    occurrence.evidence = {
                        **occurrence.evidence,
                        **evidence,
                        "updated_at": now().isoformat(),
                    }
                    occurrence.algorithm_version = association.version
                    occurrence.severity = severity
                if warning and not db.scalar(
                    select(Alert.id).where(Alert.event_id == association.id)
                ):
                    db.flush()
                    db.add(
                        Alert(
                            patient_id=job.patient_id,
                            event_id=association.id,
                            severity="warning",
                            description="Combinação multimodal para revisão técnica.",
                        )
                    )
            row.status, row.progress, row.completed_at = "completed", 100, now()
            row.claim_token, row.lease_until, row.error = None, None, None
            db.commit()
    except Exception:
        logger.exception("Falha na fusão %s", job.id)
        with Session(database) as db:
            fail(
                db,
                job,
                ProcessingError("processing_failed", True),
                "Falha na associação multimodal.",
            )
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    service = RuleFusion(settings())
    while True:
        try:
            worked = process_one(engine, service)
        except Exception:
            if args.once:
                raise
            logger.exception("Fila de fusão indisponível.")
            worked = False
        if args.once:
            return
        if not worked:
            time.sleep(2)


if __name__ == "__main__":
    main()
