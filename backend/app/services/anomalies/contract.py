from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from app.schemas.clinical import PrescriptionOut, VitalOut
from app.services.contracts import DetectedEvent, MovementSample


class VitalAnomalyService(Protocol):
    def detect(self, patient_id: UUID, samples: Sequence[VitalOut]) -> list[DetectedEvent]:
        """Return events for the given patient or raise ProcessingError."""
        ...


class PrescriptionAnomalyService(Protocol):
    def detect(self, patient_id: UUID, samples: Sequence[PrescriptionOut]) -> list[DetectedEvent]:
        """Return events for the given patient or raise ProcessingError."""
        ...


class MovementAnomalyService(Protocol):
    def detect(self, patient_id: UUID, samples: Sequence[MovementSample]) -> list[DetectedEvent]:
        """Return events for the given patient or raise ProcessingError."""
        ...
