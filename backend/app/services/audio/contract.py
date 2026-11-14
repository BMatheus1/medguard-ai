from collections.abc import Callable
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from app.services.contracts import MediaInput


class Segment(BaseModel):
    text: str = Field(min_length=1)
    start: float = Field(ge=0)
    end: float = Field(ge=0)
    confidence: float | None = Field(default=None, ge=0, le=1)


class Span(BaseModel):
    start: float
    end: float


class Energy(BaseModel):
    start: float
    dbfs: float


class AcousticFeatures(BaseModel):
    duration: float
    sample_rate: int
    channels: int
    rms_dbfs: float
    silence: list[Span]
    energy: list[Energy]
    words_per_minute: float | None = None


class Match(BaseModel):
    term: str
    segment: int
    review: bool


class Sentiment(BaseModel):
    label: Literal["positive", "neutral", "negative", "mixed"]
    scores: dict[str, float]


class AudioResult(BaseModel):
    transcript: str
    segments: list[Segment]
    critical_terms: list[Match]
    key_phrases: list[str]
    sentiments: list[Sentiment]
    acoustic_features: AcousticFeatures
    algorithm_version: str
    language_models: dict[str, str]


class AudioAnalysisService(Protocol):
    def analyze(self, media: MediaInput, progress: Callable[[int], None]) -> AudioResult:
        """Analyze a validated recording or raise AudioError."""
        ...
