from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Receive, Scope, Send

from app.api import anomalies, fusion, media, monitoring, patients
from app.api.dependencies import DB, Owner
from app.core.config import MAX_UPLOAD_BYTES
from app.services.audio.config import configured, endpoint


class UploadLimit:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or not scope["path"].startswith("/api/uploads/")
        ):
            await self.app(scope, receive, send)
            return
        limit = MAX_UPLOAD_BYTES + 64 * 1024
        size = 0

        async def bounded_receive():
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > limit:
                raise HTTPException(413, "Requisição de upload acima do limite.")
            return message

        await self.app(scope, bounded_receive, send)


app = FastAPI(title="MedGuard AI — demonstração", version="0.1.0")
app.add_middleware(UploadLimit)
for router in (patients.router, media.router, monitoring.router, anomalies.router, fusion.router):
    app.include_router(router, prefix="/api")


@app.exception_handler(HTTPException)
async def http_error(_request: Request, exc: HTTPException):
    message = exc.detail if isinstance(exc.detail, str) else "Verifique os campos informados."
    fields: list[dict] = [] if isinstance(exc.detail, str) else exc.detail
    return JSONResponse(
        {"error": {"message": message, "fields": fields}},
        status_code=exc.status_code,
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    fields = [{"loc": issue["loc"], "msg": issue["msg"]} for issue in exc.errors()]
    return JSONResponse(
        {"error": {"message": "Verifique os campos informados.", "fields": fields}}, status_code=422
    )


@app.get("/api/health", tags=["Sistema"])
def health(db: DB):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Banco indisponível.") from exc
    return {"status": "ok"}


@app.get("/api/integrations/status", tags=["Sistema"])
def integrations(owner: Owner):
    return {
        "environment": "demo",
        "azure_speech": "configured" if endpoint("SPEECH") else "not_configured",
        "azure_language": "configured" if endpoint("LANGUAGE") else "not_configured",
        "inference": "video_audio" if configured() else "video_only",
        "max_upload_bytes": MAX_UPLOAD_BYTES,
    }
