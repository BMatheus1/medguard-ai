import os
import re
from dataclasses import dataclass, field

from app.services.contracts import ProcessingError

DEFAULT_TERMS = (
    "estou com falta de ar",
    "sinto muito cansaço",
    "tenho dificuldade para falar",
    "estou sentindo tontura",
)
DEFAULT_REVIEW = ("estou com falta de ar", "tenho dificuldade para falar")


class AudioError(ProcessingError):
    def __init__(self, message: str, retryable: bool = False):
        super().__init__("processing_failed", retryable)
        self.message = message
        self.args = (message,)


@dataclass(frozen=True)
class Endpoint:
    url: str
    key: str = field(repr=False)


def endpoint(service: str) -> Endpoint | None:
    url = os.getenv(f"AZURE_{service}_ENDPOINT", "").strip().rstrip("/")
    key = os.getenv(f"AZURE_{service}_KEY", "").strip()
    if key and re.fullmatch(
        r"https://[a-zA-Z0-9-]+\.(?:cognitiveservices\.azure\.com|api\.cognitive\.microsoft\.com)",
        url,
    ):
        return Endpoint(url, key)
    return None


def configured() -> bool:
    return endpoint("SPEECH") is not None and endpoint("LANGUAGE") is not None


def phrases(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    value = os.getenv(name)
    if value is None:
        return default
    return tuple(dict.fromkeys(part.strip() for part in value.split("|") if part.strip()))[:50]
