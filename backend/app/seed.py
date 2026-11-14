import argparse
from datetime import UTC, date, datetime, timedelta
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy.orm import Session

from app.core.config import operator_keys
from app.db.session import engine
from app.models.clinical import Alert, ClinicalEvent, Patient, Prescription, VitalSign

NAMES = (
    "Ana Ribeiro",
    "Bruno Ferreira",
    "Camila Duarte",
    "Daniel Costa",
    "Elisa Martins",
    "Felipe Nunes",
    "Gabriela Alves",
    "Henrique Lima",
    "Isabela Rocha",
    "João Mendes",
    "Lara Barbosa",
    "Miguel Azevedo",
)


def seed(db: Session, owner: str, reference: date):
    base = datetime.combine(reference, datetime.min.time(), UTC) + timedelta(hours=12)

    def identifier(label: str):
        return uuid5(NAMESPACE_URL, f"medguard-demo/{owner}/{label}")

    for index, name in enumerate(NAMES):
        patient_id = identifier(f"patient/{index}")
        if db.get(Patient, patient_id):
            continue
        db.add(
            Patient(
                id=patient_id,
                owner=owner,
                name=name,
                record_code=f"MG-{index + 1:04d}",
                birth_date=date(1950 + index * 3, 4, 12),
                monitoring=index < 8,
                created_at=base - timedelta(days=21 - index),
            )
        )
        db.flush()
        for day in range(7):
            db.add(
                VitalSign(
                    id=identifier(f"vital/{index}/{day}"),
                    patient_id=patient_id,
                    timestamp=base - timedelta(days=6 - day),
                    heart_rate=67 + (index * 3 + day * 7) % 18,
                    systolic=110 + (index * 2 + day * 8) % 25,
                    diastolic=68 + (index * 2 + day * 3) % 14,
                    spo2=95 + (index + day) % 5,
                    source="demo",
                )
            )
        db.add(
            Prescription(
                id=identifier(f"prescription/{index}"),
                patient_id=patient_id,
                medication=f"Composto fictício {index + 1:02d}",
                dose="Unidade de demonstração",
                frequency="Frequência de exemplo",
                start_date=reference - timedelta(days=10),
            )
        )
        if index < 6:
            event_id = identifier(f"event/{index}")
            severity = ("warning", "critical", "info", "warning", "info", "critical")[index]
            modality, event_type = (
                ("vitals", "Variação de sinal vital"),
                ("movement", "Movimentação para revisão"),
                ("prescription", "Revisão de prescrição"),
            )[index % 3]
            timestamp = base - timedelta(hours=index * 3)
            db.add(
                ClinicalEvent(
                    id=event_id,
                    patient_id=patient_id,
                    modality=modality,
                    event_type=event_type,
                    timestamp=timestamp,
                    severity=severity,
                    source="demo",
                    evidence={"description": "Cenário sintético inserido pelo seed."},
                )
            )
            db.flush()
            db.add(
                Alert(
                    id=identifier(f"alert/{index}"),
                    patient_id=patient_id,
                    event_id=event_id,
                    severity=severity,
                    description=f"{event_type} — exemplo sintético.",
                    status="in_review" if index == 2 else "open",
                    created_at=timestamp,
                )
            )
    db.commit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Insere dados sintéticos para um operador.")
    parser.add_argument("--owner", required=True)
    parser.add_argument("--reference-date", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    if args.owner not in operator_keys().values():
        parser.error("Operador ausente em DEMO_OPERATORS.")
    with Session(engine) as session:
        seed(session, args.owner, args.reference_date)
