import argparse
import logging
import time
from datetime import UTC, timedelta
from uuid import uuid5

import httpx
from sqlalchemy import select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import UPLOAD_DIR
from app.db.session import engine
from app.models.clinical import Alert, Analysis, ClinicalEvent, now
from app.services.audio.azure import AzureAudio
from app.services.audio.config import AudioError, endpoint
from app.services.audio.contract import AudioAnalysisService, AudioResult
from app.services.fusion.queue import enqueue_fusion
from app.services.video.worker import ATTEMPTS, LEASE, Job, claim, owned_job

logger = logging.getLogger(__name__)


def complete(db: Session, job: Job, result: AudioResult):
    row = db.scalars(select(Analysis).where(*owned_job(job)).with_for_update()).first()
    if row is None:
        return
    anchor = row.created_at.replace(tzinfo=row.created_at.tzinfo or UTC)
    for match in result.critical_terms:
        segment = result.segments[match.segment]
        event_id = uuid5(row.id, f"audio/{match.segment}/{match.term}")
        severity = "warning" if match.review else "info"
        db.add(
            ClinicalEvent(
                id=event_id,
                patient_id=row.patient_id,
                analysis_id=row.id,
                modality="audio",
                event_type="Expressão identificada na transcrição",
                source="real",
                severity=severity,
                timestamp=anchor + timedelta(seconds=segment.start),
                algorithm_version=result.algorithm_version,
                evidence={
                    **segment.model_dump(),
                    "term": match.term,
                    "service": "Azure AI Speech",
                    "file_id": str(row.file_id),
                    "synthetic_media": True,
                },
            )
        )
        db.flush()
        if match.review:
            db.add(
                Alert(
                    id=uuid5(event_id, "review"),
                    patient_id=row.patient_id,
                    event_id=event_id,
                    severity="warning",
                    description="Expressão na transcrição para revisão técnica.",
                )
            )
    if result.critical_terms:
        enqueue_fusion(db, row.patient_id)
    row.audio_report = result.model_dump(mode="json")
    row.status, row.progress, row.completed_at = "completed", 100, now()
    row.error, row.claim_token, row.lease_until = None, None, None
    db.commit()


def process_one(database: Engine, service: AudioAnalysisService) -> bool:
    with Session(database) as db:
        job = claim(db, "audio", UPLOAD_DIR)
    if job is None:
        return False

    def progress(value: int):
        with Session(database) as db:
            found = db.execute(
                update(Analysis)
                .where(*owned_job(job))
                .values(progress=value, lease_until=now() + LEASE)
                .returning(Analysis.id)
            ).scalar_one_or_none()
            db.commit()
        if found is None:
            raise AudioError("O prazo de processamento expirou.", True)

    try:
        if job.media is None:
            raise AudioError("Arquivo de áudio indisponível.")
        result = service.analyze(job.media, progress)
        with Session(database) as db:
            complete(db, job, result)
    except Exception as error:
        if not isinstance(error, AudioError):
            logger.error("Falha inesperada no trabalho %s (%s)", job.id, type(error).__name__)
            error = AudioError("Falha no processamento do áudio.", True)
        with Session(database) as db:
            row = db.scalars(select(Analysis).where(*owned_job(job)).with_for_update()).first()
            if row:
                retry = error.retryable and row.attempts < ATTEMPTS
                row.status = "pending" if retry else "failed"
                row.error = error.message
                row.completed_at = None if retry else now()
                row.lease_until, row.claim_token = None, None
                db.commit()
        if error.retryable:
            time.sleep(5)
    return True


def main():
    parser = argparse.ArgumentParser(description="Processa áudios pendentes.")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    speech, language = endpoint("SPEECH"), endpoint("LANGUAGE")
    if not speech or not language:
        logger.info("Azure Speech e Language precisam ser configurados para processar a fila.")
        return
    with httpx.Client(timeout=httpx.Timeout(65, connect=10), trust_env=False) as client:
        service = AzureAudio(client, speech, language)
        while True:
            try:
                processed = process_one(engine, service)
            except Exception as error:
                if args.once:
                    raise
                logger.error("Fila de áudio indisponível (%s)", type(error).__name__)
                processed = False
            if args.once:
                break
            time.sleep(2 if processed else 5)


if __name__ == "__main__":
    main()
