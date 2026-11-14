from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.clinical import Alert, ClinicalEvent, Patient
from app.schemas.clinical import AlertOut, Page


def scoped(model, owner: str) -> Select:
    if model is Patient:
        return select(Patient).where(Patient.owner == owner)
    return select(model).join(Patient, Patient.id == model.patient_id).where(Patient.owner == owner)


def require(db: Session, query: Select):
    row = db.scalars(query).first()
    if row is None:
        raise HTTPException(404, "Registro não encontrado.")
    return row


def patient(db: Session, owner: str, patient_id: UUID) -> Patient:
    return require(db, scoped(Patient, owner).where(Patient.id == patient_id))


def count(db: Session, query: Select) -> int:
    return db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0


def page(db: Session, query: Select, paging) -> Page:
    return Page(
        items=list(db.scalars(query.offset(paging.offset).limit(paging.limit))),
        total=count(db, query),
        offset=paging.offset,
        limit=paging.limit,
    )


def save(db: Session, record, *related):
    db.add(record)
    db.add_all(related)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "O registro conflita com dados existentes.") from exc
    db.refresh(record)
    return record


def alert_out(alert: Alert, event: ClinicalEvent) -> AlertOut:
    return AlertOut.model_validate(
        {
            **{column.name: getattr(alert, column.name) for column in Alert.__table__.columns},
            "event": event,
        }
    )
