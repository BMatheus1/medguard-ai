from datetime import UTC
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime
from sqlalchemy import literal, select, union_all

from app.api.dependencies import DB, Owner, Paging
from app.models.clinical import Alert, AlertReview, ClinicalEvent
from app.repositories.clinical import alert_out, count, patient, require, scoped
from app.schemas.clinical import EventOut, Modality, Severity
from app.services.fusion.queue import enqueue_fusion

router = APIRouter(prefix="/monitoring", tags=["Monitoramento integrado"])


@router.get("/timeline")
def timeline(
    db: DB,
    owner: Owner,
    paging: Paging,
    patient_id: UUID | None = None,
    modality: Modality | None = None,
    severity: Severity | Literal["inconclusive"] | None = None,
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
):
    if start and end and start > end:
        raise HTTPException(422, "O início deve anteceder o fim do período.")
    events = scoped(ClinicalEvent, owner)
    alerts = scoped(Alert, owner).join(ClinicalEvent, Alert.event_id == ClinicalEvent.id)
    for column, value in (
        (ClinicalEvent.patient_id, patient_id),
        (ClinicalEvent.modality, modality),
    ):
        if value is not None:
            events = events.where(column == value)
            alerts = alerts.where(column == value)
    if severity == "inconclusive":
        events = events.where(
            ClinicalEvent.modality == "fusion",
            ClinicalEvent.evidence["interpretation"].as_string() == "inconclusive",
        )
        alerts = alerts.where(literal(False))
    elif severity:
        events = events.where(ClinicalEvent.severity == severity)
        alerts = alerts.where(Alert.severity == severity)

    reviews = alerts.join(AlertReview, AlertReview.alert_id == Alert.id)
    legacy = alerts.where(
        Alert.resolved_at.is_not(None),
        ~select(AlertReview.id)
        .where(AlertReview.alert_id == Alert.id, AlertReview.status == "resolved")
        .exists(),
    )

    def select_item(query, identifier, timestamp, kind):
        result = query.with_only_columns(
            identifier.label("id"),
            timestamp.label("timestamp"),
            literal(kind).label("kind"),
            maintain_column_froms=True,
        )
        if start:
            result = result.where(timestamp >= start.astimezone(UTC))
        if end:
            result = result.where(timestamp <= end.astimezone(UTC))
        return result

    entries = union_all(
        select_item(events, ClinicalEvent.id, ClinicalEvent.timestamp, "event"),
        select_item(alerts, Alert.id, Alert.created_at, "alert"),
        select_item(legacy, Alert.id, Alert.resolved_at, "resolution"),
        select_item(reviews, AlertReview.id, AlertReview.timestamp, "review"),
    ).subquery()
    query = select(entries)
    rows = db.execute(
        query.order_by(entries.c.timestamp.desc(), entries.c.kind, entries.c.id)
        .offset(paging.offset)
        .limit(paging.limit)
    )
    items = []
    for item in rows:
        data: EventOut | dict
        if item.kind == "event":
            data = EventOut.model_validate(db.get_one(ClinicalEvent, item.id))
        elif item.kind == "review":
            review = db.get_one(AlertReview, item.id)
            alert = db.get_one(Alert, review.alert_id)
            data = {
                **alert_out(alert, db.get_one(ClinicalEvent, alert.event_id)).model_dump(),
                "review_status": review.status,
                "review_note": review.note,
            }
        else:
            alert = db.get_one(Alert, item.id)
            data = alert_out(alert, db.get_one(ClinicalEvent, alert.event_id)).model_dump()
        items.append(
            {
                "id": item.id,
                "kind": item.kind,
                "timestamp": item.timestamp.replace(tzinfo=item.timestamp.tzinfo or UTC).astimezone(
                    UTC
                ),
                "data": data,
            }
        )
    return {
        "items": items,
        "total": count(db, query),
        "offset": paging.offset,
        "limit": paging.limit,
    }


@router.get("/occurrences/{id}")
def occurrence(id: UUID, db: DB, owner: Owner):
    event = require(
        db,
        scoped(ClinicalEvent, owner).where(
            ClinicalEvent.id == id, ClinicalEvent.modality == "fusion"
        ),
    )
    ids = [UUID(value) for value in event.evidence["event_ids"]]
    sources = db.scalars(
        scoped(ClinicalEvent, owner)
        .where(ClinicalEvent.patient_id == event.patient_id, ClinicalEvent.id.in_(ids))
        .order_by(ClinicalEvent.timestamp, ClinicalEvent.id)
    )
    alert = db.scalar(scoped(Alert, owner).where(Alert.event_id == id))
    return {
        "occurrence": EventOut.model_validate(event),
        "sources": [EventOut.model_validate(item) for item in sources],
        "review": alert_out(alert, event) if alert else None,
    }


@router.post("/patients/{id}/reprocess", status_code=202)
def reprocess(id: UUID, db: DB, owner: Owner):
    patient(db, owner, id)
    job = enqueue_fusion(db, id)
    db.commit()
    return {"id": job.id, "status": job.status}
