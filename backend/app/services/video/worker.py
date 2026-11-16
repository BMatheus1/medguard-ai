import argparse
import logging
import os
import time
from dataclasses import dataclass
from datetime import UTC, timedelta
from pathlib import Path
from typing import cast
from uuid import UUID, uuid4, uuid5

from sqlalchemy import and_, or_, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import UPLOAD_DIR
from app.db.session import engine
from app.models.clinical import Alert, Analysis, ClinicalEvent, UploadedFile, now
from app.schemas.video import Exercise, Reference, Side, VideoReport
from app.services.contracts import MediaInput, ProcessingError
from app.services.fusion.queue import enqueue_fusion
from app.services.video.config import DEFAULTS, references, unilateral_references
from app.services.video.contract import VideoAnalysisService

logger = logging.getLogger(__name__)
ATTEMPTS = 3
LEASE = timedelta(minutes=5)
LABELS = {"reduced_rom": "Amplitude reduzida", "asymmetry": "Assimetria de movimento"}
MESSAGES = {
    "invalid_input": "Vídeo inválido, incompleto ou fora dos limites de processamento.",
    "unavailable": "O processamento está temporariamente indisponível.",
    "processing_failed": "Falha no processamento do vídeo.",
}


@dataclass(frozen=True)
class Job:
    id: UUID
    token: UUID
    patient_id: UUID
    exercise: Exercise
    media: MediaInput | None


def claim(db: Session, modality: str = "video", directory: Path | None = None) -> Job | None:
    current = now()
    expired = and_(Analysis.status == "processing", Analysis.lease_until < current)
    db.execute(
        update(Analysis)
        .where(Analysis.modality == modality, expired, Analysis.attempts >= ATTEMPTS)
        .values(
            status="failed",
            claim_token=None,
            lease_until=None,
            completed_at=current,
            error="O prazo de processamento expirou.",
        )
    )
    row = db.scalars(
        select(Analysis)
        .where(
            Analysis.modality == modality,
            Analysis.exercise.in_(tuple(DEFAULTS))
            if modality == "video"
            else Analysis.file_id.is_not(None)
            if modality == "audio"
            else Analysis.file_id.is_(None),
            Analysis.attempts < ATTEMPTS,
            or_(Analysis.status == "pending", expired),
        )
        .order_by(Analysis.created_at, Analysis.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    ).first()
    if row is None:
        db.commit()
        return None
    token = uuid4()
    row.status, row.progress, row.claim_token = "processing", 0, token
    row.lease_until = current + LEASE
    row.attempts += 1
    media_file = db.get(UploadedFile, row.file_id) if row.file_id else None
    media = (
        MediaInput(
            analysis_id=row.id,
            patient_id=row.patient_id,
            path=(directory or UPLOAD_DIR) / str(media_file.id),
            mime=media_file.mime,
            active_side=cast(Side | None, row.active_side) if modality == "video" else None,
        )
        if media_file
        else None
    )
    job = Job(row.id, token, row.patient_id, cast(Exercise, row.exercise), media)
    db.commit()
    return job


def owned_job(job: Job):
    return (
        Analysis.id == job.id,
        Analysis.claim_token == job.token,
        Analysis.status == "processing",
    )


def complete(db: Session, job: Job, report: VideoReport):
    row = db.scalars(select(Analysis).where(*owned_job(job)).with_for_update()).first()
    if not row:
        return
    anchor = row.created_at.replace(tzinfo=row.created_at.tzinfo or UTC)
    for index, interval in enumerate(report.intervals):
        if interval.kind not in LABELS:
            continue
        event_id = uuid5(row.id, f"video/{index}")
        evidence = {
            **interval.model_dump(mode="json"),
            "exercise": report.exercise,
            "joint": "shoulder" if report.exercise == "lateral_arm_raise" else "knee",
            "unit": "deg",
            **({"active_side": report.active_side} if report.active_side else {"synthetic_media": True}),
        }
        severity = "warning" if interval.alert else "info"
        db.add(
            ClinicalEvent(
                id=event_id,
                patient_id=row.patient_id,
                analysis_id=row.id,
                modality="video",
                event_type=LABELS[interval.kind],
                severity=severity,
                source="real",
                evidence=evidence,
                algorithm_version=report.algorithm_version,
                timestamp=anchor + timedelta(seconds=interval.start),
            )
        )
        db.flush()
        if interval.alert:
            db.add(
                Alert(
                    id=uuid5(event_id, "review"),
                    patient_id=row.patient_id,
                    event_id=event_id,
                    severity="warning",
                    description=f"{LABELS[interval.kind]} — revisão técnica do vídeo.",
                )
            )
    if any(interval.kind in LABELS for interval in report.intervals):
        enqueue_fusion(db, row.patient_id)
    row.video_report = report.model_dump(mode="json")
    row.status, row.progress, row.completed_at = "completed", 100, now()
    row.error, row.claim_token, row.lease_until = None, None, None
    db.commit()


def fail(db: Session, job: Job, error: ProcessingError, message: str | None = None):
    row = db.scalars(select(Analysis).where(*owned_job(job)).with_for_update()).first()
    if row is None:
        return
    retry = error.retryable and row.attempts < ATTEMPTS
    row.status = "pending" if retry else "failed"
    row.error = message or MESSAGES[error.code]
    row.completed_at = None if retry else now()
    row.claim_token, row.lease_until = None, None
    db.commit()


def process_one(
    database: Engine, service: VideoAnalysisService, patterns: dict[Exercise, Reference]
) -> bool:
    with Session(database) as db:
        job = claim(db)
    if job is None:
        return False

    latest = -5

    def progress(value: int):
        nonlocal latest
        if value < latest + 5:
            return
        with Session(database) as db:
            updated = db.execute(
                update(Analysis)
                .where(*owned_job(job))
                .values(progress=value, lease_until=now() + LEASE)
                .returning(Analysis.id)
            ).scalar_one_or_none()
            db.commit()
        if updated is None:
            raise ProcessingError("unavailable", True)
        latest = value

    try:
        if job.media is None:
            raise ProcessingError("invalid_input", False)
        result = service.analyze(job.media, job.exercise, patterns[job.exercise], progress)
        with Session(database) as db:
            complete(db, job, result)
    except ProcessingError as error:
        with Session(database) as db:
            fail(db, job, error)
    except Exception:
        logger.exception("Falha na análise %s", job.id)
        with Session(database) as db:
            fail(db, job, ProcessingError("processing_failed", True))
    return True


def main():
    from app.services.video.pose import MediaPipeVideo

    parser = argparse.ArgumentParser(description="Processa vídeos pendentes.")
    parser.add_argument("--once", action="store_true", help="Processa até um vídeo e encerra.")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    service = MediaPipeVideo(Path(os.environ["POSE_MODEL_PATH"]), unilateral_references())
    patterns = references()
    while True:
        try:
            worked = process_one(engine, service, patterns)
        except Exception:
            if args.once:
                raise
            logger.exception("Falha ao consultar a fila de vídeo.")
            worked = False
        if args.once:
            break
        if not worked:
            time.sleep(2)


if __name__ == "__main__":
    main()
