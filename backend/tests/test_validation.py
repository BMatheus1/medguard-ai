import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from time import perf_counter

import httpx
import pytest
from sqlalchemy.orm import Session
from test_api import OTHER
from test_audio import LANGUAGE, SPEECH, provider, recording
from test_video_inference import EXERCISE, model, write_clip

from app.services.anomalies import worker as anomalies
from app.services.anomalies.rules import Rules
from app.services.audio import worker as audio
from app.services.audio.azure import AzureAudio
from app.services.audio.config import AudioError, endpoint
from app.services.fusion import worker as fusion
from app.services.fusion.rules import RuleFusion, Settings
from app.services.video import worker as video
from app.services.video.config import references


@pytest.mark.inference
def test_integrated_demonstration(client, database, data, tmp_path, monkeypatch):
    detector = model()
    image_path = os.getenv("POSE_TEST_IMAGE")
    if not image_path:
        pytest.skip("Configure POSE_TEST_IMAGE.")
    import cv2

    monkeypatch.setattr(video, "UPLOAD_DIR", tmp_path / "private")
    monkeypatch.setattr(audio, "UPLOAD_DIR", tmp_path / "private")
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    timing = {}

    def timed(name, operation):
        started = perf_counter()
        result = operation()
        timing[name] = round((perf_counter() - started) * 1000, 2)
        return result

    assert client.get("/api/integrations/status", headers={"Authorization": ""}).status_code == 401
    assert client.get("/api/integrations/status").status_code == 200
    response = client.post("/api/patients", json=data)
    assert response.status_code == 201
    patient = response.json()["id"]

    def upload(modality, file, mime, **fields):
        with file.open("rb") as handle:
            response = client.post(
                f"/api/uploads/{modality}",
                data={"patient_id": patient, **fields},
                files={"file": ("../" + file.name, handle, mime)},
            )
        assert response.status_code == 201, response.text
        saved = response.json()
        assert saved["file"]["filename"] == file.name
        path = "/api/uploads/" + saved["file"]["id"] + "/download"
        assert client.get(path, headers=OTHER).status_code == 404
        assert client.get(path, headers={"Range": "bytes=0-3"}).status_code == 206
        return saved["analysis"]["id"]

    image = cv2.imread(image_path)
    assert image is not None
    height, width = image.shape[:2]
    clip = tmp_path / "pose.mp4"
    write_clip(clip, image[: height - height % 2, : width - width % 2])
    video_id = upload("video", clip, "video/mp4", exercise=EXERCISE)
    assert timed("video_worker", lambda: video.process_one(database, detector, references()))
    report = client.get(f"/api/analyses/{video_id}/video-report").json()
    assert any(row["skeleton"] and row["left"] is not None for row in report["samples"])
    assert client.get("/api/events", params={"modality": "video", "patient_id": patient}).json()[
        "total"
    ]

    wav = recording(tmp_path / "sample.wav")
    audio_id = upload("audio", wav, "audio/wav")
    with httpx.Client(transport=httpx.MockTransport(provider)) as controlled:
        assert timed(
            "audio_worker_controlled",
            lambda: audio.process_one(database, AzureAudio(controlled, SPEECH, LANGUAGE)),
        )
    audio_report = client.get(f"/api/analyses/{audio_id}/audio-report").json()
    assert audio_report["segments"][0]["end"] == 0.46
    assert audio_report["key_phrases"] and audio_report["sentiments"]

    base = f"/api/patients/{patient}"
    timestamp = client.get(f"/api/analyses/{audio_id}").json()["created_at"]
    assert (
        client.post(
            base + "/vitals",
            json={
                "timestamp": timestamp,
                "heart_rate": 135,
                "systolic": 120,
                "diastolic": 80,
                "spo2": 98,
            },
        ).status_code
        == 201
    )
    dose = {
        "medication": "Composto fictício",
        "dose": "10 mg",
        "frequency": "1x/dia",
        "start_date": timestamp[:10],
    }
    result = client.post(base + "/prescriptions", json=dose)
    assert result.status_code == 201
    response = client.put(
        base + "/prescriptions/" + result.json()["id"], json={**dose, "dose": "20 mg"}
    )
    assert response.json()["changes"][-1]["version"] == 2
    start = datetime.fromisoformat(timestamp)
    for offset in (0, 1, 2, 3, 4, 5, 54):
        response = client.post(
            base + "/movements",
            json={
                "timestamp": (start + timedelta(hours=offset)).isoformat(),
                "description": "Registro manual sintético",
            },
        )
        assert response.status_code == 201
    rules = Rules()
    for name, jobs in (("vitals", 1), ("prescription", 2), ("movement", 7)):

        def run_jobs(count=jobs):
            for _ in range(count):
                assert anomalies.process_one(database, rules)

        timed(name, run_jobs)
        assert client.get(base + "/anomalies/" + name).json()["report"]["detections"] >= 1

    service = RuleFusion(Settings())
    assert timed("fusion_worker", lambda: fusion.process_one(database, service))
    result = timed(
        "timeline_http",
        lambda: client.get(
            "/api/monitoring/timeline",
            params={"modality": "fusion", "severity": "warning", "limit": 100},
        ),
    )
    assert result.status_code == 200
    event = next(
        item["data"]
        for item in result.json()["items"]
        if item["kind"] == "event" and item["data"]["evidence"]["rule"] == "audio_vitals"
    )
    url = "/api/monitoring/occurrences/" + event["id"]
    detail = client.get(url).json()
    assert {row["modality"] for row in detail["sources"]} == {"audio", "vitals"}
    alert = "/api/alerts/" + detail["review"]["id"]
    assert (
        client.patch(alert, json={"status": "in_review", "note": "Revisão sintética"}).status_code
        == 200
    )
    assert client.patch(alert, json={"status": "resolved"}).status_code == 200
    assert client.post(f"/api/monitoring/patients/{patient}/reprocess").status_code == 202
    assert fusion.process_one(database, service)
    assert client.get(url).json()["review"]["notes"][0]["text"] == "Revisão sintética"
    assert client.get(url).json()["review"]["status"] == "resolved"
    assert client.get(url, headers=OTHER).status_code == 404
    print(
        "VALIDATION_MS",
        timing,
        "VIDEO_BYTES",
        clip.stat().st_size,
        "AUDIO_BYTES",
        wav.stat().st_size,
    )


@pytest.mark.parametrize("failure", [httpx.ConnectError, httpx.ReadTimeout])
def test_azure_transport_errors(tmp_path, failure):
    def respond(request):
        raise failure("controlled", request=request)

    path = recording(tmp_path / "test.wav")
    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        with pytest.raises(AudioError, match="indisponível") as error:
            AzureAudio(transport, SPEECH, LANGUAGE).transcribe(path, 1)
        assert error.value.retryable


def test_azure_endpoint_format(monkeypatch):
    monkeypatch.setenv("AZURE_SPEECH_KEY", "test")
    monkeypatch.setenv("AZURE_SPEECH_ENDPOINT", SPEECH.url + "/")
    assert endpoint("SPEECH") == SPEECH
    monkeypatch.setenv("AZURE_LANGUAGE_KEY", "test")
    monkeypatch.setenv("AZURE_LANGUAGE_ENDPOINT", LANGUAGE.url)
    assert endpoint("LANGUAGE") == LANGUAGE
    monkeypatch.setenv(
        "AZURE_SPEECH_ENDPOINT", SPEECH.url + ".invalid"
    )
    assert endpoint("SPEECH") is None


def test_concurrent_fusion_claim(client, database, patient_id):
    if database.dialect.name != "postgresql":
        pytest.skip("Requer bloqueios de linha do PostgreSQL.")
    assert client.post(f"/api/monitoring/patients/{patient_id}/reprocess").status_code == 202

    def claim():
        with Session(database) as session:
            return video.claim(session, "fusion")

    started = perf_counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: claim(), range(4)))
    assert sum(item is not None for item in results) == 1
    print("CONCURRENT_CLAIM_MS", round((perf_counter() - started) * 1000, 2))


def test_invalid_alert_status_is_rejected(client, database):
    from sqlalchemy import update
    from sqlalchemy.exc import IntegrityError

    from app.models.clinical import Alert
    from app.seed import seed

    with Session(database) as session:
        seed(session, "demo", datetime.now(UTC).date())
        with pytest.raises(IntegrityError):
            session.execute(update(Alert).values(status="invalid"))
