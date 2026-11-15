"""Reproduce synthetic fusion scenarios and measure pair matching."""

import argparse
import json
from datetime import UTC, datetime, timedelta
from time import perf_counter
from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy.orm import Session

from app.core.config import operator_keys
from app.db.session import engine
from app.models.clinical import ClinicalEvent, Patient
from app.schemas.clinical import EventOut
from app.services.fusion.queue import enqueue_fusion
from app.services.fusion.rules import RuleFusion, Settings

CASES = {
    "isolated": [("video", 0)],
    "coincident": [("audio", 0), ("vitals", 5)],
    "distant": [("audio", 0), ("vitals", 60)],
    "isolated_patient": [("vitals", 0)],
    "duplicate": [("video", 0), ("movement", 2)],
    "insufficient": [("audio", 0), ("vitals", 5)],
    "late": [("vitals", 5), ("audio", 0)],
}
EXPECTED = {"coincident", "duplicate", "insufficient", "late"}


def samples(patient: UUID, case: str, at: datetime) -> list[EventOut]:
    rows = []
    for modality, minutes in CASES[case]:
        evidence = {
            "synthetic": True,
            "data_quality": "observed",
            "term": "falta de ar",
            "confidence": 0.3 if case == "insufficient" else 0.95,
            "quality": 0.9,
            "kind": "asymmetry",
            "rule": "unusual_record_gap",
        }
        rows.append(
            EventOut(
                id=uuid5(patient, modality),
                patient_id=patient,
                analysis_id=None,
                modality=modality,
                timestamp=at + timedelta(minutes=minutes),
                event_type="Evento sintético de " + modality,
                severity="info",
                evidence=evidence,
                source="demo",
                algorithm_version="fusion-fixture-v1",
            )
        )
    return rows


def evaluate():
    service = RuleFusion(Settings())
    at = datetime(2026, 1, 1, tzinfo=UTC)
    start = perf_counter()
    tp = fp = fn = unpaired = 0
    for case in CASES:
        patient = uuid5(NAMESPACE_URL, case)
        rows = samples(patient, case, at)
        found = service.fuse(patient, rows + rows if case == "duplicate" else rows)
        tp += min(len(found), int(case in EXPECTED))
        fp += max(0, len(found) - int(case in EXPECTED))
        fn += int(case in EXPECTED and not found)
        unpaired += len(
            {row.id for row in rows}
            - {identifier for item in found for identifier in item.event_ids}
        )
    return {
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn),
        "f1": 2 * tp / (2 * tp + fp + fn),
        "false_groups": fp,
        "unassociated": unpaired,
        "milliseconds": round((perf_counter() - start) * 1000, 3),
    }


def seed(owner: str, at: datetime):
    with Session(engine) as db:
        for case in CASES:
            identity = uuid5(NAMESPACE_URL, f"medguard/{owner}/fusion/{case}")
            if db.get(Patient, identity) is None:
                db.add(
                    Patient(
                        id=identity,
                        owner=owner,
                        name=f"Fusão sintética · {case}",
                        record_code=f"FUS-{case.replace('_', '-')}",
                        birth_date=at.date().replace(year=1990, month=1, day=1),
                        monitoring=True,
                    )
                )
                db.flush()
            for event in samples(identity, case, at):
                if db.get(ClinicalEvent, event.id) is None:
                    db.add(ClinicalEvent(**event.model_dump()))
            enqueue_fusion(db, identity)
        db.commit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--owner")
    args = parser.parse_args()
    if args.owner:
        if args.owner not in operator_keys().values():
            parser.error("Configure o operador no ambiente.")
        seed(args.owner, datetime.now(UTC).replace(hour=12, minute=0, second=0, microsecond=0))
    else:
        print(json.dumps(evaluate(), indent=2))


if __name__ == "__main__":
    main()
