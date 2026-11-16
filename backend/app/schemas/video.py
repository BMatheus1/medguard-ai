from typing import Literal

from pydantic import BaseModel, Field, model_validator

Exercise = Literal["lateral_arm_raise", "knee_flexion_extension"]
Side = Literal["left", "right"]
VideoMode = Literal["bilateral", "unilateral"]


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


class UnilateralReference(BaseModel, extra="forbid"):
    min_visibility: float = Field(default=0.6, ge=0.1, le=1)
    min_coverage: float = Field(default=0.7, ge=0.1, le=1)
    min_observation_seconds: float = Field(default=2, ge=1, le=120)
    min_excursion: float = Field(default=20, gt=0, le=180)
    return_tolerance: float = Field(default=15, gt=0, le=180)
    min_phase_seconds: float = Field(default=0.25, gt=0, le=60)
    minimum_rom: float | None = Field(default=None, gt=0, le=180)
    source: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def validate_protocol(self):
        if self.return_tolerance >= self.min_excursion:
            raise ValueError("A tolerância de retorno deve ser menor que a excursão mínima.")
        if self.minimum_rom is not None and (
            not self.source or not self.source.strip() or self.minimum_rom < self.min_excursion
        ):
            raise ValueError("Informe a origem da ROM mínima e respeite a excursão detectável.")
        return self


class Repetition(BaseModel):
    start: float
    peak: float
    end: float
    minimum_angle: float
    maximum_angle: float
    rom: float
    below_reference: bool | None = None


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
    reference: Reference | None = None
    active_side: Side | None = None
    unilateral_reference: UnilateralReference | None = None
    repetitions: list[Repetition] = Field(default_factory=list)
    assessment: Literal["measured", "insufficient_quality", "no_complete_cycle"] | None = None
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
    mode: VideoMode | None = None
    active_side: Side | None = None

    @model_validator(mode="after")
    def validate_side(self):
        if (self.mode == "unilateral") != (self.active_side is not None):
            raise ValueError("Selecione um lado apenas para o modo unilateral.")
        return self
