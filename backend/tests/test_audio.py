import json
import wave
from pathlib import Path
from uuid import uuid4

import httpx
import numpy as np
import pytest
from test_api import OTHER

from app.services.audio import worker
from app.services.audio.acoustics import decode
from app.services.audio.azure import AzureAudio
from app.services.audio.config import AudioError, Endpoint
from app.services.contracts import MediaInput

SPEECH = Endpoint("https://speech.cognitiveservices.microsoft.com", "test")
LANGUAGE = Endpoint("https://language.cognitiveservices.microsoft.com", "test")


def recording(path, silent=False):
    sound = (np.sin(np.arange(8000) * 2 * np.pi * 440 / 16000) * 5000).astype("<i2")
    samples = np.zeros(16000, dtype="<i2")
    if not silent:
        samples[:8000] = sound
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(samples.tobytes())
    return path


def test_acoustics(tmp_path):
    path = recording(tmp_path / "audio.wav")
    media = MediaInput(path=path, mime="audio/wav", patient_id=uuid4(), analysis_id=uuid4())
    result = decode(media, tmp_path / "out.wav")
    assert result.duration == 1 and result.channels == 1 and result.sample_rate == 16000
    assert result.rms_dbfs == pytest.approx(-22.4, abs=0.1)
    assert result.silence[0].start == 0.5 and result.silence[0].end == 1
    recording(path, silent=True)
    with pytest.raises(AudioError, match="silenciosa"):
        decode(media, tmp_path / "out.wav")
    path.write_bytes(b"RIFF0000WAVE")
    with pytest.raises(AudioError, match="incompatível"):
        decode(media, tmp_path / "out.wav")
    media.mime = "audio/ogg"
    with pytest.raises(AudioError, match="incompatível"):
        decode(media, tmp_path / "out.wav")


@pytest.mark.parametrize(
    ("status", "retry"), [(401, False), (403, False), (429, True), (503, True), (200, False)]
)
def test_azure_failures(tmp_path, status, retry):
    path = recording(tmp_path / "audio.wav")
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(status, json={"unexpected": True}))
    ) as client:
        with pytest.raises(AudioError) as exc:
            AzureAudio(client, SPEECH, LANGUAGE).transcribe(path, 1)
    assert exc.value.retryable is retry
    if status in (401, 403):
        assert "autenticação" in exc.value.message


def test_without_azure(client, database, patient_id, tmp_path, monkeypatch):
    for key in ("AZURE_SPEECH_KEY", "AZURE_LANGUAGE_KEY"):
        monkeypatch.delenv(key, raising=False)
    path = recording(tmp_path / "audio.wav")
    response = client.post(
        "/api/uploads/audio",
        data={"patient_id": patient_id},
        files={"file": ("audio.wav", path.read_bytes(), "audio/wav")},
    )
    assert response.status_code == 201
    row = response.json()["analysis"]
    monkeypatch.setattr("sys.argv", ["worker", "--once"])
    worker.main()
    url = "/api/analyses/" + row["id"]
    assert client.get(url).json()["attempts"] == 0
    assert client.get(url + "/audio-report").status_code == 409
    assert client.get("/api/integrations/status").json()["azure_speech"] == "not_configured"


def provider(request):
    assert request.headers["Ocp-Apim-Subscription-Key"] == "test"
    if request.url.path.startswith("/speechtotext"):
        assert b"pt-BR" in request.read() and b"RIFF" in request.content
        return httpx.Response(
            200,
            json={
                "phrases": [
                    {
                        "text": "Estou com falta de ar.",
                        "offsetMilliseconds": 0,
                        "durationMilliseconds": 460,
                        "confidence": 0.94,
                    },
                    {
                        "text": "Não sinto muito cansaço.",
                        "offsetMilliseconds": 500,
                        "durationMilliseconds": 480,
                        "confidence": 0.9,
                    },
                ]
            },
        )
    data = json.loads(request.read())
    assert data["parameters"]["loggingOptOut"]
    kind = data["kind"]
    doc = (
        {"id": "0", "keyPhrases": ["falta de ar"]}
        if kind == "KeyPhraseExtraction"
        else {
            "id": "0",
            "sentiment": "neutral",
            "confidenceScores": {"neutral": 0.8, "positive": 0.1, "negative": 0.1},
        }
    )
    return httpx.Response(
        200,
        json={
            "kind": kind + "Results",
            "results": {"errors": [], "modelVersion": "test", "documents": [doc]},
        },
    )


def test_audio_flow(client, database, patient_id, tmp_path, monkeypatch):
    monkeypatch.setattr(worker, "UPLOAD_DIR", tmp_path / "private")
    monkeypatch.setenv("AZURE_SPEECH_KEY", SPEECH.key)
    monkeypatch.setenv("AZURE_SPEECH_ENDPOINT", SPEECH.url)
    monkeypatch.setenv("AZURE_LANGUAGE_KEY", LANGUAGE.key)
    monkeypatch.setenv("AZURE_LANGUAGE_ENDPOINT", LANGUAGE.url)
    path = recording(tmp_path / "audio.wav")
    response = client.post(
        "/api/uploads/audio",
        data={"patient_id": patient_id},
        files={"file": ("audio.wav", path.read_bytes(), "audio/wav")},
    )
    assert response.status_code == 201
    row = response.json()["analysis"]
    tmp = tmp_path / "normalized"
    tmp.mkdir()

    class LocalTemp:
        def __enter__(self):
            return str(tmp)

        def __exit__(self, *_):
            (Path(tmp) / "audio.wav").unlink(missing_ok=True)

    monkeypatch.setattr("app.services.audio.azure.TemporaryDirectory", lambda **_: LocalTemp())
    url = "/api/analyses/" + row["id"]
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(401))) as rejected:
        assert worker.process_one(database, AzureAudio(rejected, SPEECH, LANGUAGE))
    assert client.get(url).json()["status"] == "failed"
    assert client.post(url + "/requeue", json={}, headers=OTHER).status_code == 404
    assert client.post(url + "/requeue", json={}).status_code == 200
    with httpx.Client(transport=httpx.MockTransport(provider)) as mock:
        service = AzureAudio(mock, SPEECH, LANGUAGE)
        assert worker.process_one(database, service)
        assert not worker.process_one(database, service)
    report = client.get(url + "/audio-report").json()
    assert report["transcript"].startswith("Estou com falta de ar.")
    assert report["sentiments"][0]["label"] == "neutral"
    assert report["key_phrases"] == ["falta de ar"]
    assert [match["review"] for match in report["critical_terms"]] == [True, False]
    assert client.get(url + "/audio-report", headers=OTHER).status_code == 404
    assert (
        client.get("/api/uploads/" + row["file_id"] + "/download", headers=OTHER).status_code == 404
    )
    assert client.post(url + "/requeue", json={}).status_code == 409
    assert client.get("/api/dashboard/summary").json()["completed_analyses"] == 1
    assert client.get("/api/events?modality=audio").json()["total"] == 2
    assert client.get("/api/alerts").json()["total"] == 1
