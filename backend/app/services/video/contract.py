from collections.abc import Callable
from typing import Protocol

from app.schemas.video import Exercise, Reference, VideoReport
from app.services.contracts import MediaInput


class VideoAnalysisService(Protocol):
    def analyze(
        self,
        media: MediaInput,
        exercise: Exercise,
        reference: Reference,
        progress: Callable[[int], None],
    ) -> VideoReport:
        """Measure one selected exercise or raise ProcessingError."""
        ...
