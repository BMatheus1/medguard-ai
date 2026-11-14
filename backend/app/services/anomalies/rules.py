import hashlib
import json
import math
import os
import re
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from statistics import median
from typing import Literal, cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from app.schemas.clinical import PrescriptionOut, VitalOut
from app.services.contracts import DetectedEvent, MovementSample

Modality = Literal["vitals", "prescription", "movement"]
VERSION = "anomaly-v1"
UNITS = {"heart_rate": "bpm", "systolic": "mmHg", "diastolic": "mmHg", "spo2": "%"}
FLOORS = {"heart_rate": 5, "systolic": 7, "diastolic": 5, "spo2": 1}


class Rules(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    vital_limits: dict[str, tuple[float, float]] = Field(
        default_factory=lambda: {
            "heart_rate": (50.0, 110.0),
            "systolic": (90.0, 155.0),
            "diastolic": (55.0, 100.0),
            "spo2": (92.0, 100.0),
        }
    )
    max_gap_minutes: float = Field(default=180, gt=0)
    jump_score: float = Field(default=4, gt=0)
    joint_score: float = Field(default=4, gt=0)
    dose_ratio: float = Field(default=1.5, gt=1)
    allowed_frequencies: dict[str, list[str]] = Field(default_factory=dict)
    movement_hours: tuple[int, int] = (6, 22)
    movement_gap_ratio: float = Field(default=3, gt=1)
    movement_count_ratio: float = Field(default=2, gt=1)
    review_rules: list[str] = Field(
        default_factory=lambda: [
            "outside_limits",
            "dose_jump",
            "duplicate",
            "unusual_record_gap",
        ]
    )

    @model_validator(mode="after")
    def validate_rules(self):
        if self.vital_limits.keys() != UNITS.keys() or any(
            a >= b for a, b in self.vital_limits.values()
        ):
            raise ValueError("Configure quatro intervalos válidos para sinais vitais.")
        if not 0 <= self.movement_hours[0] < self.movement_hours[1] <= 24:
            raise ValueError("Configure um intervalo UTC válido para movimentação.")
        return self

    @property
    def version(self) -> str:
        encoded = json.dumps(self.model_dump(mode="json"), sort_keys=True)
        return VERSION + "/" + hashlib.sha256(encoded.encode()).hexdigest()[:12]


def settings() -> Rules:
    return Rules.model_validate_json(os.getenv("ANOMALY_RULES") or "{}")


def instant(value: datetime) -> datetime:
    return value.replace(tzinfo=value.tzinfo or UTC).astimezone(UTC)


def event(
    patient: UUID,
    modality: Modality,
    timestamp: datetime,
    rule: str,
    anchor: str,
    description: str,
    rules: Rules,
    quality: str,
    **details: JsonValue,
) -> DetectedEvent:
    return DetectedEvent(
        patient_id=patient,
        analysis_id=None,
        modality=modality,
        timestamp=instant(timestamp),
        event_type=description,
        severity="warning" if rule in rules.review_rules else "info",
        source="real",
        algorithm_version=rules.version,
        evidence={
            "rule": rule,
            "anchor": anchor,
            "data_quality": quality,
            "input_origin": "demo",
            **details,
        },
    )


def profile(values: Sequence[float], floor: float) -> tuple[float, float]:
    center = median(values)
    return center, max(floor, 1.4826 * median(abs(value - center) for value in values))


class Vitals:
    def __init__(self, rules: Rules):
        self.rules = rules

    def detect(self, patient_id: UUID, samples: Sequence[VitalOut]) -> list[DetectedEvent]:
        rules = self.rules
        rows = sorted(samples, key=lambda row: (instant(row.timestamp), row.id))
        result = []
        past: list[VitalOut] = []
        rates: dict[str, list[float]] = {key: [] for key in UNITS}
        groups = Counter(instant(row.timestamp) for row in rows)
        for row in rows:
            timestamp = instant(row.timestamp)
            previous = past[-1] if past else None
            minutes = (
                (timestamp - instant(previous.timestamp)).total_seconds() / 60 if previous else 0
            )
            scores = []
            for key, unit in UNITS.items():
                value = getattr(row, key)
                lower, upper = rules.vital_limits[key]
                if not lower <= value <= upper:
                    result.append(
                        event(
                            patient_id,
                            "vitals",
                            timestamp,
                            "outside_limits",
                            f"{row.id}/{key}",
                            "Valor fora da referência",
                            rules,
                            "observed",
                            variable=key,
                            observed=value,
                            unit=unit,
                            lower=lower,
                            upper=upper,
                        )
                    )
                if previous and 0 < minutes <= rules.max_gap_minutes and groups[timestamp] == 1:
                    rate = (value - getattr(previous, key)) * 60 / minutes
                    if len(rates[key]) >= 5:
                        center, scale = profile(rates[key][-30:], FLOORS[key])
                        score = abs(rate - center) / scale
                        if score >= rules.jump_score:
                            result.append(
                                event(
                                    patient_id,
                                    "vitals",
                                    timestamp,
                                    "abrupt_change",
                                    f"{row.id}/{key}",
                                    "Mudança abrupta no sinal vital",
                                    rules,
                                    "temporal",
                                    variable=key,
                                    observed=value,
                                    unit=unit,
                                    previous=getattr(previous, key),
                                    minutes=minutes,
                                    rate_per_hour=rate,
                                    baseline_rate=center,
                                    scale=scale,
                                    score=score,
                                    threshold=rules.jump_score,
                                )
                            )
                    rates[key].append(rate)
                if len(past) >= 20:
                    center, scale = profile(
                        [getattr(item, key) for item in past[-60:]], FLOORS[key]
                    )
                    scores.append(((value - center) / scale, center, scale))
            if scores:
                distance = math.sqrt(sum(score**2 for score, _, _ in scores) / len(scores))
                if distance >= rules.joint_score:
                    result.append(
                        event(
                            patient_id,
                            "vitals",
                            timestamp,
                            "multivariate",
                            str(row.id),
                            "Perfil multivariado atípico",
                            rules,
                            "baseline",
                            score=distance,
                            threshold=rules.joint_score,
                            variables={
                                key: {
                                    "observed": getattr(row, key),
                                    "unit": UNITS[key],
                                    "center": data[1],
                                    "scale": data[2],
                                }
                                for key, data in zip(UNITS, scores, strict=True)
                            },
                        )
                    )
            if groups[timestamp] == 1:
                past.append(row)
        return result


def quantity(value: str) -> tuple[float, str] | None:
    match = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*([a-zA-Zµμ]+)", value.strip())
    if not match:
        return None
    amount = float(match[1].replace(",", "."))
    return (amount, match[2].casefold()) if math.isfinite(amount) and amount > 0 else None


class Prescriptions:
    def __init__(self, rules: Rules, at: datetime):
        self.rules, self.at = rules, at

    def detect(self, patient_id: UUID, samples: Sequence[PrescriptionOut]) -> list[DetectedEvent]:
        rules = self.rules
        result = []
        active: dict[tuple[str, ...], UUID] = {}
        for row in sorted(samples, key=lambda item: item.id):
            versions = [
                change for change in row.changes if "version" in change and "after" in change
            ]
            for revision in versions:
                before, after = revision["before"], revision["after"]
                if not before:
                    continue
                timestamp = datetime.fromisoformat(revision["at"])
                anchor = f"{row.id}/{revision['version']}"
                changes = {
                    key: {"before": before[key], "after": after[key]}
                    for key in after
                    if before[key] != after[key]
                }
                old, new = quantity(before["dose"]), quantity(after["dose"])
                criteria: list[tuple[str, str, JsonValue]] = []
                if (
                    old
                    and new
                    and old[1] == new[1]
                    and max(old[0], new[0]) / min(old[0], new[0]) >= rules.dose_ratio
                ):
                    criteria.append(
                        ("dose_jump", "Alteração de dose acima da referência", rules.dose_ratio)
                    )
                if "frequency" in changes:
                    criteria.append(
                        ("frequency_change", "Frequência alterada", before["frequency"])
                    )
                if "suspended" in changes:
                    label = "Suspensão registrada" if after["suspended"] else "Reinício registrado"
                    criteria.append(("status_change", label, before["suspended"]))
                allowed = rules.allowed_frequencies.get(after["medication"].casefold())
                if allowed and after["frequency"].casefold() not in {
                    item.casefold() for item in allowed
                }:
                    criteria.append(
                        (
                            "frequency_policy",
                            "Frequência fora da regra demonstrativa",
                            cast(JsonValue, allowed),
                        )
                    )
                for name, description, reference in criteria:
                    result.append(
                        event(
                            patient_id,
                            "prescription",
                            timestamp,
                            name,
                            anchor,
                            description,
                            rules,
                            "versioned",
                            prescription_id=str(row.id),
                            changes=cast(JsonValue, changes),
                            reference=reference,
                        )
                    )
            today = self.at.date()
            if row.suspended or row.start_date > today or (row.end_date and row.end_date < today):
                continue
            key = tuple(
                " ".join(value.casefold().split())
                for value in (row.medication, row.dose, row.frequency)
            )
            other = active.setdefault(key, row.id)
            if other != row.id:
                result.append(
                    event(
                        patient_id,
                        "prescription",
                        self.at,
                        "duplicate",
                        f"{other}/{row.id}/{'/'.join(key)}",
                        "Prescrições ativas duplicadas",
                        rules,
                        "structured",
                        prescription_id=str(row.id),
                        duplicate_id=str(other),
                        medication=row.medication,
                        dose=row.dose,
                        frequency=row.frequency,
                    )
                )
        return result


class Movements:
    def __init__(self, rules: Rules):
        self.rules = rules

    def detect(self, patient_id: UUID, samples: Sequence[MovementSample]) -> list[DetectedEvent]:
        rules = self.rules
        times = sorted({instant(row.timestamp) for row in samples})
        result = []
        gaps: list[float] = []
        for index, timestamp in enumerate(times):
            if not rules.movement_hours[0] <= timestamp.hour < rules.movement_hours[1]:
                result.append(
                    event(
                        patient_id,
                        "movement",
                        timestamp,
                        "outside_period",
                        timestamp.isoformat(),
                        "Registro fora do período configurado",
                        rules,
                        "manual",
                        hours_utc=list(rules.movement_hours),
                    )
                )
            if index == 0:
                continue
            previous = times[index - 1]
            gap = (timestamp - previous).total_seconds() / 3600
            if len(gaps) >= 5:
                baseline = median(gaps[-30:])
                threshold = max(24.0, baseline * rules.movement_gap_ratio)
                if gap > threshold:
                    result.append(
                        event(
                            patient_id,
                            "movement",
                            timestamp,
                            "unusual_record_gap",
                            timestamp.isoformat(),
                            "Intervalo incomum sem registros",
                            rules,
                            "manual",
                            start=previous.isoformat(),
                            hours=gap,
                            baseline_hours=baseline,
                            threshold_hours=threshold,
                        )
                    )
            gaps.append(gap)

        if times:
            counts = Counter(timestamp.date() for timestamp in times)
            day = max(times[0].date(), times[-1].date() - timedelta(days=365))
            daily: list[int] = []
            while day < times[-1].date():
                count = counts[day]
                if len(daily) >= 5:
                    reference = median(daily[-14:])
                    deviation = abs(count - reference)
                    if (
                        reference > 0
                        and deviation >= max(2, reference * (1 - 1 / rules.movement_count_ratio))
                        and (
                            count >= reference * rules.movement_count_ratio
                            or count <= reference / rules.movement_count_ratio
                        )
                    ):
                        result.append(
                            event(
                                patient_id,
                                "movement",
                                datetime.combine(day, datetime.min.time(), UTC),
                                "frequency_change",
                                day.isoformat(),
                                "Frequência de registros atípica",
                                rules,
                                "manual",
                                count=count,
                                baseline_count=reference,
                                threshold_ratio=rules.movement_count_ratio,
                            )
                        )
                daily.append(count)
                day += timedelta(days=1)
        return result
