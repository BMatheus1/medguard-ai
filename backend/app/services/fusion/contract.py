from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from app.services.contracts import DetectedEvent


class MultimodalFusionService(Protocol):
    def fuse(self, patient_id: UUID, events: Sequence[DetectedEvent]) -> list[DetectedEvent]:
        """Return correlated events with source evidence or raise ProcessingError."""
        ...
