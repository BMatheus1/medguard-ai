from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from app.schemas.clinical import EventOut
from app.services.fusion.rules import Association


class MultimodalFusionService(Protocol):
    def fuse(self, patient_id: UUID, events: Sequence[EventOut]) -> list[Association]:
        """Return deterministic associations for one patient."""
        ...
