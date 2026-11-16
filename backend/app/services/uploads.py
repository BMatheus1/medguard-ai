import re
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.config import MAX_UPLOAD_BYTES, UPLOAD_DIR
from app.models.clinical import Analysis, Patient, UploadedFile
from app.schemas.clinical import UploadOut
from app.schemas.video import Exercise, Side

FORMATS = {
    "video": {".mp4": "video/mp4", ".webm": "video/webm"},
    "audio": {".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4"},
}


def media_header(ext: str, header: bytes) -> bool:
    if ext == ".wav":
        return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE"
    if ext in (".mp4", ".m4a"):
        return len(header) >= 16 and header[4:8] == b"ftyp" and int.from_bytes(header[:4]) >= 16
    if ext == ".webm":
        return header.startswith(b"\x1a\x45\xdf\xa3") and b"webm" in header
    return (len(header) >= 10 and header.startswith(b"ID3")) or (
        len(header) >= 4
        and header[0] == 255
        and header[1] & 224 == 224
        and header[1] & 6 != 0
        and header[2] >> 4 not in (0, 15)
    )


def store(
    db: Session,
    patient: Patient,
    modality: str,
    file: UploadFile,
    exercise: Exercise | None = None,
    active_side: Side | None = None,
) -> UploadOut:
    filename = (file.filename or "").replace("\\", "/").split("/")[-1]
    ext = Path(filename).suffix.lower()
    mime_override: str | None
    if modality == "audio" and ext == ".m4a" and file.content_type in ("audio/x-m4a", "video/mp4"):
        mime_override = "audio/mp4"
    else:
        mime_override = file.content_type
    mime = FORMATS[modality].get(ext)
    declared = mime_override
    if declared == "audio/x-wav":
        declared = "audio/wav"
    if mime is None or declared != mime or not media_header(ext, file.file.read(4096)):
        raise HTTPException(415, "Formato ou assinatura de arquivo incompatível.")
    file.file.seek(0)
    filename = re.sub(r"[^\w .-]", "_", Path(filename).stem).strip(" .")[:150] or "arquivo"
    identifier = uuid4()
    storage_key = str(identifier)
    UPLOAD_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = UPLOAD_DIR / storage_key
    size = 0
    with path.open("xb") as destination:
        try:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Arquivo acima do limite configurado.")
                destination.write(chunk)
            destination.flush()
            row = UploadedFile(
                id=identifier,
                patient_id=patient.id,
                filename=filename + ext,
                mime=mime,
                size=size,
                storage_key=storage_key,
            )
            analysis = Analysis(
                patient_id=patient.id,
                file_id=identifier,
                modality=modality,
                status="pending",
                exercise=exercise if modality == "video" else None,
                active_side=active_side if modality == "video" else None,
            )
            db.add(row)
            db.flush()
            db.add(analysis)
            db.flush()
            result = UploadOut.model_validate({"file": row, "analysis": analysis})
            db.commit()
        except BaseException:
            destination.close()
            path.unlink(missing_ok=True)
            db.rollback()
            raise
    return result
