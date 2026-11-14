import json
import math
import re
import unicodedata
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import httpx
from pydantic import ValidationError

from app.services.audio.acoustics import decode
from app.services.audio.config import DEFAULT_REVIEW, DEFAULT_TERMS, AudioError, Endpoint, phrases
from app.services.audio.contract import AudioResult, Match, Segment, Sentiment
from app.services.contracts import MediaInput

SPEECH_VERSION = "2025-10-15"
LANGUAGE_VERSION = "2024-11-01"
VERSION = "audio-1/speech-2025-10-15"
INVALID_RESPONSE = "O Azure retornou uma resposta incompatível."


def normalized(text: str) -> str:
    return " ".join(
        re.findall(
            r"[^\W_]+",
            "".join(
                char
                for char in unicodedata.normalize("NFKD", text.casefold())
                if not unicodedata.combining(char)
            ),
        )
    )


def find_terms(
    segments: list[Segment], terms: tuple[str, ...], review: tuple[str, ...]
) -> list[Match]:
    reviews = {normalized(term) for term in review}
    matches = []
    for index, segment in enumerate(segments):
        speech = normalized(segment.text)
        for term in terms:
            pattern = normalized(term)
            if pattern and f" {pattern} " in f" {speech} ":
                matches.append(
                    Match(
                        term=term,
                        segment=index,
                        review=speech == pattern
                        and pattern in reviews
                        and segment.confidence is not None
                        and segment.confidence >= 0.8
                        and segment.end > segment.start,
                    )
                )
    return matches


class AzureAudio:
    def __init__(self, client: httpx.Client, speech: Endpoint, language: Endpoint):
        self.client = client
        self.speech = speech
        self.language = language
        self.terms = phrases("AUDIO_TERMS", DEFAULT_TERMS)
        self.review = phrases("AUDIO_REVIEW_PHRASES", DEFAULT_REVIEW)

    def post(self, endpoint: Endpoint, path: str, version: str, **kwargs) -> dict[str, Any]:
        try:
            response = self.client.post(
                endpoint.url + path,
                params={"api-version": version},
                headers={"Ocp-Apim-Subscription-Key": endpoint.key},
                **kwargs,
            )
        except httpx.RequestError as exc:
            raise AudioError("Conexão com Azure indisponível.", True) from exc
        if response.status_code in (401, 403):
            raise AudioError(
                "Azure rejeitou a autenticação. Confira chaves, recursos e permissões."
            )
        if response.status_code in (408, 429) or response.status_code >= 500:
            raise AudioError("Azure temporariamente indisponível ou com limite de chamadas.", True)
        if response.status_code != 200:
            raise AudioError(f"Azure rejeitou a requisição (HTTP {response.status_code}).")
        try:
            body = response.json()
        except ValueError as exc:
            raise AudioError(INVALID_RESPONSE) from exc
        if not isinstance(body, dict):
            raise AudioError(INVALID_RESPONSE)
        return body

    def transcribe(self, wav: Path, duration: float) -> list[Segment]:
        with wav.open("rb") as source:
            data = self.post(
                self.speech,
                "/speechtotext/transcriptions:transcribe",
                SPEECH_VERSION,
                files={"audio": ("audio.wav", source, "audio/wav")},
                data={
                    "definition": json.dumps({"locales": ["pt-BR"], "profanityFilterMode": "None"})
                },
            )
        try:
            rows = data["phrases"]
            if not isinstance(rows, list):
                raise TypeError
            segments = []
            for row in rows:
                start = row["offsetMilliseconds"] / 1000
                end = start + row["durationMilliseconds"] / 1000
                if not 0 <= start <= duration or not start <= end <= duration + 0.25:
                    raise ValueError
                text = row["text"].strip()
                if text:
                    segments.append(
                        Segment(
                            text=text,
                            start=start,
                            end=min(end, duration),
                            confidence=row.get("confidence"),
                        )
                    )
        except (KeyError, TypeError, AttributeError, ValueError, ValidationError) as exc:
            raise AudioError(INVALID_RESPONSE) from exc
        if not segments:
            raise AudioError("O Azure Speech não retornou fala reconhecível.")
        return sorted(segments, key=lambda row: row.start)

    def analyze_text(self, transcript: str, kind: str) -> tuple[list[dict], str]:
        chunks = [transcript[i : i + 4500] for i in range(0, len(transcript), 4500)]
        if len(chunks) > 5:
            raise AudioError("A transcrição excede o limite de texto da análise.")
        ids = [str(i) for i in range(len(chunks))]
        data = self.post(
            self.language,
            "/language/:analyze-text",
            LANGUAGE_VERSION,
            json={
                "kind": kind,
                "parameters": {"loggingOptOut": True},
                "analysisInput": {
                    "documents": [
                        {"id": identifier, "language": "pt", "text": chunk}
                        for identifier, chunk in zip(ids, chunks, strict=True)
                    ]
                },
            },
        )
        try:
            result = data["results"]
            rows = result["documents"]
            if (
                data["kind"] != kind + "Results"
                or result["errors"]
                or sorted(row["id"] for row in rows) != ids
            ):
                raise ValueError
            model = result["modelVersion"]
            if not isinstance(model, str) or not model:
                raise ValueError
            return sorted(rows, key=lambda row: row["id"]), model
        except (KeyError, TypeError, ValueError) as exc:
            raise AudioError(INVALID_RESPONSE) from exc

    def analyze(self, media: MediaInput, progress: Callable[[int], None]) -> AudioResult:
        with TemporaryDirectory(prefix="medguard-audio-") as temp:
            wav = Path(temp) / "audio.wav"
            features = decode(media, wav)
            progress(20)
            segments = self.transcribe(wav, features.duration)
        transcript = " ".join(row.text for row in segments)
        recognized = sum(len(normalized(row.text).split()) for row in segments)
        features.words_per_minute = round(recognized * 60 / features.duration, 1)
        progress(55)
        keywords, keyword_model = self.analyze_text(transcript, "KeyPhraseExtraction")
        progress(75)
        sentiment, sentiment_model = self.analyze_text(transcript, "SentimentAnalysis")
        try:
            key_phrases = []
            for row in keywords:
                items = row["keyPhrases"]
                if not isinstance(items, list) or not all(isinstance(item, str) for item in items):
                    raise TypeError
                key_phrases.extend(items)
            sentiments = []
            for row in sentiment:
                scores = row["confidenceScores"]
                if set(scores) != {"positive", "neutral", "negative"} or any(
                    not isinstance(score, (int, float))
                    or not math.isfinite(score)
                    or not 0 <= score <= 1
                    for score in scores.values()
                ):
                    raise ValueError
                sentiments.append(Sentiment(label=row["sentiment"], scores=scores))
        except (AttributeError, KeyError, TypeError, ValueError, ValidationError) as exc:
            raise AudioError(INVALID_RESPONSE) from exc
        return AudioResult(
            transcript=transcript,
            segments=segments,
            critical_terms=find_terms(segments, self.terms, self.review),
            key_phrases=list(dict.fromkeys(key_phrases)),
            sentiments=sentiments,
            acoustic_features=features,
            algorithm_version=VERSION,
            language_models={
                "api": LANGUAGE_VERSION,
                "key_phrases": keyword_model,
                "sentiment": sentiment_model,
            },
        )
