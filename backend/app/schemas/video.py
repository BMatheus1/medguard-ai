from typing import Literal

from pydantic import BaseModel, Field, model_validator

Exercise = Literal["lateral_arm_raise", "knee_flexion_extension"]


class Reference(BaseModel):
    minimum_rom: float = Field(gt=0, le=180)
    max_asymmetry: float = Field(gt=0, le=180)
    min_visibility: float = Field(default=0.6, ge=0.1, le=1)
    min_coverage: float = Field(default=0.7, ge=0.1, le=1)
    min_observation_seconds: float = Field(default=2, ge=1, le=120)
    asymmetry_seconds: float = Field(default=0.5, gt=0, le=120)
    alert_seconds: float = Field(default=1, gt=0, le=120)
    alert_rom_deficit: float = Field(default=15, gt=0, le=180)

    @model_validator(mode="after")
    def validate_thresholds(self):
        if self.alert_seconds < self.asymmetry_seconds:
            raise ValueError("alert_seconds deve ser maior ou igual a asymmetry_seconds.")
        return self


class Sample(BaseModel):
    time: float
    left: float | None
    right: float | None
    left_quality: float
    right_quality: float
    skeleton: dict[int, tuple[float, float]]


class Interval(BaseModel):
    kind: Literal["asymmetry", "reduced_rom", "low_confidence"]
    side: Literal["left", "right", "bilateral"]
    start: float
    end: float
    measured: float
    reference: float
    quality: float
    alert: bool = False


class VideoReport(BaseModel):
    exercise: Exercise
    algorithm_version: str
    reference: Reference
    width: int
    height: int
    duration: float
    sample_hz: float
    coverage: dict[str, float]
    rom: dict[str, float | None]
    intervals: list[Interval]
    samples: list[Sample]


class QueueVideo(BaseModel):
    exercise: Exercise | None = None
