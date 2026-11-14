from typing import Protocol
from uuid import UUID

from app.services.contracts import AlertDraft, DetectedEvent


class AlertService(Protocol):
    def evaluate(self, event_id: UUID, event: DetectedEvent) -> AlertDraft | None:
        """Return a review draft when warranted or raise ProcessingError."""
        ...
