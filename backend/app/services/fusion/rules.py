import hashlib
import json
import os
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.clinical import EventOut

SOURCES = {"audio", "video", "vitals", "movement", "prescription"}


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    audio_vitals_minutes: int = Field(default=15, ge=1, le=1440)
    video_movement_minutes: int = Field(default=30, ge=1, le=1440)
    general_minutes: int = Field(default=10, ge=1, le=1440)


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=value.tzinfo or UTC).astimezone(UTC)


class Association(BaseModel):
    id: UUID
    rule: str
    version: str
    event_ids: tuple[UUID, UUID]
    modalities: tuple[str, str]
    start: datetime
    end: datetime
    gap_seconds: float
    window_minutes: int
    interpretation: Literal["info", "warning", "inconclusive"]
    explanation: str
    quality: dict[str, str]


def bounds(event: EventOut) -> tuple[datetime, datetime]:
    start = utc(event.timestamp)
    if event.modality in {"audio", "video"}:
        left, right = event.evidence.get("start"), event.evidence.get("end")
        if (
            isinstance(left, (int, float))
            and isinstance(right, (int, float))
            and 0 <= left <= right <= 3600
        ):
            return start, start + timedelta(seconds=right - left)
    return start, start


def quality(event: EventOut) -> str:
    data = event.evidence
    if data.get("data_quality") in ("insufficient", "low", "unknown"):
        return "insuficiente"
    if event.modality in {"audio", "video"}:
        value = data.get("confidence" if event.modality == "audio" else "quality")
        return (
            "adequada" if isinstance(value, (int, float)) and 0.6 <= value <= 1 else "insuficiente"
        )
    return (
        "adequada"
        if data.get("data_quality")
        in {
            "observed",
            "temporal",
            "baseline",
            "structured",
            "versioned",
            "manual",
        }
        else "insuficiente"
    )


class RuleFusion:
    def __init__(self, config: Settings):
        self.config = config
        encoded = json.dumps(config.model_dump(), sort_keys=True)
        self.version = "fusion-v1/" + hashlib.sha256(encoded.encode()).hexdigest()[:12]

    def fuse(self, patient_id: UUID, events: Sequence[EventOut]) -> list[Association]:
        unique = {
            event.id: event
            for event in events
            if event.patient_id == patient_id
            and event.modality in SOURCES
            and not (
                event.modality == "movement" and event.event_type == "Registro de movimentação"
            )
        }
        rows = sorted(unique.values(), key=lambda event: (utc(event.timestamp), event.id))
        result = []
        largest = max(self.config.model_dump().values())
        for index, left in enumerate(rows):
            start, left_end = bounds(left)
            for right_index in range(index + 1, len(rows)):
                right = rows[right_index]
                right_start, right_end = bounds(right)
                gap = max(0.0, (right_start - left_end).total_seconds())
                if gap > largest * 60:
                    break
                if left.modality == right.modality:
                    continue
                modalities = {left.modality, right.modality}
                rule, window = "distinct_sources", self.config.general_minutes
                by_source = {item.modality: item for item in (left, right)}
                if modalities == {"audio", "vitals"} and by_source["audio"].evidence.get("term"):
                    rule, window = "audio_vitals", self.config.audio_vitals_minutes
                if (
                    modalities == {"video", "movement"}
                    and by_source["video"].evidence.get("kind")
                    in {
                        "asymmetry",
                        "reduced_rom",
                    }
                    and by_source["movement"].evidence.get("rule")
                    in {
                        "unusual_record_gap",
                        "frequency_change",
                        "outside_period",
                    }
                ):
                    rule, window = "video_movement", self.config.video_movement_minutes
                if gap > window * 60:
                    continue
                ids = tuple(sorted((left.id, right.id)))
                grades = {str(item.id): quality(item) for item in (left, right)}
                interpretation: Literal["info", "warning", "inconclusive"] = "info"
                if "insuficiente" in grades.values():
                    interpretation = "inconclusive"
                elif rule != "distinct_sources":
                    interpretation = "warning"
                result.append(
                    Association(
                        id=uuid5(patient_id, f"fusion/{rule}/{ids[0]}/{ids[1]}"),
                        rule=rule,
                        version=self.version,
                        event_ids=(ids[0], ids[1]),
                        modalities=(left.modality, right.modality),
                        start=start,
                        end=max(left_end, right_end),
                        gap_seconds=gap,
                        window_minutes=window,
                        interpretation=interpretation,
                        explanation=f"Eventos de {left.modality} e {right.modality} separados por {gap:g} s, "
                        f"dentro da janela de {window} min. Associação temporal para revisão.",
                        quality=grades,
                    )
                )
        return result


def settings() -> Settings:
    return Settings.model_validate_json(os.getenv("FUSION_RULES") or "{}")
