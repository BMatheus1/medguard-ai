import argparse
import logging
import time
from collections import Counter
from datetime import datetime, timedelta
from uuid import UUID, uuid5

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models.clinical import (
    Alert,
    Analysis,
    ClinicalEvent,
    Patient,
    Prescription,
    VitalSign,
    now,
)
from app.schemas.clinical import PrescriptionOut, VitalOut
from app.services.anomalies.rules import (
    Modality,
    Movements,
    Prescriptions,
    Rules,
    Vitals,
    instant,
    settings,
)
from app.services.contracts import MovementSample, ProcessingError
from app.services.fusion.queue import enqueue_fusion
from app.services.video.worker import claim, fail, owned_job

logger = logging.getLogger(__name__)
MODALITIES: tuple[Modality, ...] = ("vitals", "prescription", "movement")


def enqueue(patient_id: UUID, modality: Modality) -> Analysis:
    return Analysis(patient_id=patient_id, modality=modality)


def movement_activity(times: list[datetime]) -> list[dict]:
    if not times:
        return []
    counts = Counter(value.date() for value in times)
    end = times[-1].date()
    start = max(times[0].date(), end - timedelta(days=30))
    rows = []
    while start <= end:
        rows.append({"date": start.isoformat(), "count": counts[start], "partial": start == end})
        start += timedelta(days=1)
    return rows


def process_one(database: Engine, rules: Rules) -> bool:
    for modality in MODALITIES:
        with Session(database) as db:
            job = claim(db, modality)
        if job:
            break
    else:
        return False
    try:
        with Session(database) as db:
            row = db.scalar(select(Analysis).where(*owned_job(job)).with_for_update())
            if row is None:
                return True
            row.progress = 25
            db.commit()
        with Session(database) as db:
            # Serialize publishing and deduplication per patient across workers.
            db.execute(
                select(Patient.id)
                .where(Patient.id == job.patient_id)
                .with_for_update(key_share=True)
            ).one()
            row = db.scalar(select(Analysis).where(*owned_job(job)).with_for_update())
            if row is None:
                return True
            patient_id = row.patient_id
            activity: list[dict] = []
            if modality == "vitals":
                records = db.scalars(
                    select(VitalSign).where(
                        VitalSign.patient_id == patient_id, VitalSign.source == "demo"
                    )
                ).all()
                samples = [VitalOut.model_validate(record) for record in records]
                found = Vitals(rules).detect(patient_id, samples)
                distinct = sorted({instant(sample.timestamp) for sample in samples})
                checks = {
                    "abrupt_change": sum(
                        0 < (end - start).total_seconds() <= 60 * rules.max_gap_minutes
                        for start, end in zip(distinct, distinct[1:])
                    )
                    >= 6,
                    "multivariate": len(distinct) >= 21,
                }
            elif modality == "prescription":
                records_rx = db.scalars(
                    select(Prescription).where(Prescription.patient_id == patient_id)
                ).all()
                prescriptions = [PrescriptionOut.model_validate(record) for record in records_rx]
                found = Prescriptions(rules, instant(row.created_at)).detect(
                    patient_id, prescriptions
                )
                checks = {
                    "version_comparison": any(len(item.changes) >= 2 for item in prescriptions)
                }
            else:
                records_mv = db.scalars(
                    select(ClinicalEvent).where(
                        ClinicalEvent.patient_id == patient_id,
                        ClinicalEvent.modality == "movement",
                        ClinicalEvent.event_type == "Registro de movimentação",
                        ClinicalEvent.source == "demo",
                    )
                ).all()
                movements = [
                    MovementSample(timestamp=instant(record.timestamp), evidence=record.evidence)
                    for record in records_mv
                ]
                found = Movements(rules).detect(patient_id, movements)
                times = sorted({item.timestamp for item in movements})
                activity = movement_activity(times)
                checks = {
                    "individual_gap": len(times) >= 7,
                    "daily_frequency": bool(
                        times and (times[-1].date() - times[0].date()).days >= 6
                    ),
                }
            added = False
            for detection in found:
                evidence = detection.evidence
                stable = f"{modality}/{evidence['rule']}/{evidence['anchor']}/{rules.version}"
                event_id = uuid5(patient_id, stable)
                if db.get(ClinicalEvent, event_id):
                    continue
                added = True
                db.add(
                    ClinicalEvent(
                        id=event_id,
                        patient_id=patient_id,
                        analysis_id=row.id,
                        modality=modality,
                        event_type=detection.event_type,
                        timestamp=detection.timestamp,
                        source=detection.source,
                        severity=detection.severity,
                        evidence=evidence,
                        algorithm_version=rules.version,
                    )
                )
                db.flush()
                if detection.severity == "warning":
                    db.add(
                        Alert(
                            id=uuid5(event_id, "review"),
                            patient_id=patient_id,
                            event_id=event_id,
                            severity="warning",
                            description=detection.event_type + " · revisão técnica",
                        )
                    )
            if added:
                enqueue_fusion(db, patient_id)
            row.anomaly_report = {
                "available_checks": checks,
                "detections": len(found),
                "version": rules.version,
                "rules": rules.model_dump(mode="json"),
                "activity": activity,
            }
            row.status, row.progress, row.completed_at = "completed", 100, now()
            row.error, row.claim_token, row.lease_until = None, None, None
            db.commit()
    except Exception:
        logger.exception("Falha na análise estruturada %s", job.id)
        with Session(database) as db:
            fail(
                db, job, ProcessingError("processing_failed", True), "Falha na análise estruturada."
            )
    return True


def main():
    parser = argparse.ArgumentParser(description="Processa anomalias estruturadas.")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    rules = settings()
    while True:
        try:
            worked = process_one(engine, rules)
        except Exception:
            if args.once:
                raise
            logger.exception("Fila de anomalias indisponível.")
            worked = False
        if args.once:
            return
        time.sleep(0.1 if worked else 2)


if __name__ == "__main__":
    main()
