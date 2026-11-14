"""Deterministic labeled scenarios for rules and the causal statistical baseline."""

import json
from datetime import UTC, datetime, timedelta
from time import perf_counter
from typing import Any
from uuid import UUID, uuid5

from app.schemas.clinical import PrescriptionOut, VitalOut
from app.services.anomalies.rules import Movements, Prescriptions, Rules, Vitals
from app.services.contracts import MovementSample

OWNER = UUID(int=1)
START = datetime(2026, 1, 1, 9, tzinfo=UTC)


def vital_samples(case: str):
    for index in range(24):
        unusual = index == 23
        spike = 125 if unusual and case == "limit" else 95 if unusual and case == "joint" else 72
        yield VitalOut(
            id=uuid5(OWNER, f"vital/{index}"),
            patient_id=OWNER,
            timestamp=START + timedelta(minutes=index * 30 + index % 3),
            heart_rate=spike,
            systolic=144 if unusual and case == "joint" else 120,
            diastolic=94 if unusual and case == "joint" else 78,
            spo2=92 if unusual and case == "joint" else 98,
            source="demo",
        )


def prescription_samples(case: str):
    before = {
        "medication": "Composto fictício",
        "dose": "10 mg",
        "frequency": "1x/dia",
        "start_date": START.date().isoformat(),
        "end_date": None,
        "suspended": False,
    }
    after = {**before, "dose": "20 mg"} if case == "dose" else before
    history = [{"version": 1, "at": START.isoformat(), "before": None, "after": before}]
    if case == "dose":
        history.append(
            {
                "version": 2,
                "at": (START + timedelta(hours=1)).isoformat(),
                "before": before,
                "after": after,
            }
        )
    for index in range(2 if case == "duplicate" else 1):
        yield PrescriptionOut(
            id=uuid5(OWNER, f"rx/{index}"), patient_id=OWNER, changes=history, **after
        )


def movement_samples(case: str):
    for day in range(8):
        if case == "gap" and day in (5, 6):
            continue
        hours = range(8) if case == "burst" and day == 6 else (0, 1, 2)
        for hour in hours:
            yield MovementSample(timestamp=START + timedelta(days=day, hours=hour), evidence={})


def evaluate():
    rules = Rules()
    scenarios: dict[str, Any] = {
        "vitals_rules": (
            Vitals(rules),
            vital_samples,
            {"normal": False, "limit": True, "joint": False},
            {"outside_limits"},
        ),
        "vitals_statistics": (
            Vitals(rules),
            vital_samples,
            {"normal": False, "joint": True},
            {"multivariate"},
        ),
        "prescription": (
            Prescriptions(rules, START),
            prescription_samples,
            {"normal": False, "dose": True, "duplicate": True},
            {"dose_jump", "duplicate"},
        ),
        "movement": (
            Movements(rules),
            movement_samples,
            {"normal": False, "gap": True, "burst": True},
            {"unusual_record_gap", "frequency_change"},
        ),
    }
    results = {}
    for name, (detector, build, expected, target) in scenarios.items():
        tn = fp = fn = tp = false_alerts = 0
        started = perf_counter()
        for case, label in expected.items():
            events = [
                event
                for event in detector.detect(OWNER, list(build(case)))
                if event.evidence["rule"] in target
            ]
            predicted = bool(events)
            tn += int(not label and not predicted)
            fp += int(not label and predicted)
            fn += int(label and not predicted)
            tp += int(label and predicted)
            false_alerts += sum(event.severity == "warning" for event in events) if not label else 0
        results[name] = {
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
            "confusion_matrix": [[tn, fp], [fn, tp]],
            "false_alerts": false_alerts,
            "milliseconds": round((perf_counter() - started) * 1000, 2),
        }
    return results


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
