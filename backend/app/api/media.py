from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import update

from app.api.dependencies import DB, Owner, Paging
from app.core.config import UPLOAD_DIR
from app.models.clinical import Analysis, UploadedFile
from app.repositories.clinical import page, patient, require, scoped
from app.schemas.clinical import AnalysisOut, FileOut, Page, UploadOut
from app.schemas.video import Exercise, QueueVideo, Side, VideoMode, VideoReport
from app.services.audio.config import configured
from app.services.audio.contract import AudioResult
from app.services.uploads import store

router = APIRouter(tags=["Mídia"])


@router.post("/uploads/{modality}", status_code=201, response_model=UploadOut)
def upload(
    modality: Literal["video", "audio"],
    db: DB,
    owner: Owner,
    patient_id: Annotated[UUID, Form()],
    file: Annotated[UploadFile, File()],
    exercise: Annotated[Exercise | None, Form()] = None,
    mode: Annotated[VideoMode | None, Form()] = None,
    active_side: Annotated[Side | None, Form()] = None,
):
    if (mode == "unilateral") != (active_side is not None) or (
        mode is not None and (modality != "video" or exercise is None)
    ):
        raise HTTPException(422, "Informe o exercício e selecione um lado apenas no modo unilateral.")
    return store(db, patient(db, owner, patient_id), modality, file, exercise, active_side)


@router.get("/uploads/{id}", response_model=FileOut)
def file_metadata(id: UUID, db: DB, owner: Owner):
    return require(db, scoped(UploadedFile, owner).where(UploadedFile.id == id))


@router.get("/uploads/{id}/download", response_class=FileResponse)
def download(id: UUID, db: DB, owner: Owner):
    row = file_metadata(id, db, owner)
    path = UPLOAD_DIR / str(row.id)
    if path.is_symlink() or not path.is_file():
        raise HTTPException(404, "Arquivo indisponível.")
    return FileResponse(
        path,
        media_type="application/octet-stream",
        filename=row.filename,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
            "X-MedGuard-Media-Type": row.mime,
        },
    )


@router.get("/analyses", response_model=Page[AnalysisOut])
def analyses(
    db: DB,
    owner: Owner,
    paging: Paging,
    patient_id: UUID | None = None,
    modality: Literal["audio", "video"] | None = None,
):
    query = scoped(Analysis, owner)
    if patient_id is not None:
        query = query.where(Analysis.patient_id == patient_id)
    if modality is not None:
        query = query.where(Analysis.modality == modality)
    return page(db, query.order_by(Analysis.created_at.desc(), Analysis.id), paging)


@router.get("/analyses/{id}", response_model=AnalysisOut)
def analysis(id: UUID, db: DB, owner: Owner):
    return require(db, scoped(Analysis, owner).where(Analysis.id == id))


@router.get("/analyses/{id}/video-report", response_model=VideoReport)
def video_report(id: UUID, db: DB, owner: Owner):
    row = require(
        db, scoped(Analysis, owner).where(Analysis.id == id, Analysis.modality == "video")
    )
    if row.status != "completed" or row.video_report is None:
        raise HTTPException(409, "Relatório ainda indisponível.")
    return row.video_report


@router.get("/analyses/{id}/audio-report", response_model=AudioResult)
def audio_report(id: UUID, db: DB, owner: Owner):
    row = require(
        db, scoped(Analysis, owner).where(Analysis.id == id, Analysis.modality == "audio")
    )
    if row.status != "completed" or row.audio_report is None:
        raise HTTPException(409, "Relatório ainda indisponível.")
    return row.audio_report


@router.post("/analyses/{id}/requeue", response_model=AnalysisOut)
def requeue(id: UUID, data: QueueVideo, db: DB, owner: Owner):
    row = require(
        db,
        scoped(Analysis, owner).where(Analysis.id == id, Analysis.modality.in_(("audio", "video"))),
    )
    exercise = data.exercise or row.exercise if row.modality == "video" else None
    if row.modality == "audio" and data.mode is not None:
        raise HTTPException(422, "O modo de exercício é aplicável somente a vídeo.")
    if row.modality == "audio" and not configured():
        raise HTTPException(503, "Configure Azure Speech e Language para reprocessar o áudio.")
    if (row.modality == "video" and not exercise) or row.file_id is None:
        raise HTTPException(422, "Informe o exercício e associe um vídeo.")
    if row.status != "failed" and not (
        row.modality == "video" and row.status == "pending" and row.exercise is None
    ):
        raise HTTPException(409, "Apenas falhas e vídeos sem exercício podem voltar à fila.")
    updated = db.execute(
        update(Analysis)
        .where(
            Analysis.id == id,
            Analysis.status == row.status,
            Analysis.exercise == row.exercise,
            Analysis.active_side == row.active_side,
        )
        .values(
            status="pending",
            exercise=exercise,
            active_side=data.active_side if data.mode is not None else row.active_side,
            attempts=0,
            progress=0,
            completed_at=None,
            error=None,
            lease_until=None,
            claim_token=None,
        )
        .returning(Analysis.id)
    ).scalar_one_or_none()
    if updated is None:
        raise HTTPException(409, "A análise já foi atualizada.")
    db.commit()
    db.refresh(row)
    return row
