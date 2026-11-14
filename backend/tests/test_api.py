from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from conftest import OTHER_KEY
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.clinical import Alert, ClinicalEvent, now
from app.seed import seed

OTHER = {"Authorization": "Bearer " + OTHER_KEY}
WAV = b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00" + bytes(24)
MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isomiso2"


def test_patients(client, data, patient_id):
    result = client.get("/api/patients", params={"q": "fictício", "monitoring": True, "limit": 1})
    assert result.json()["total"] == 1
    assert result.json()["items"][0]["id"] == patient_id
    assert client.get("/api/patients/" + patient_id).json()["patient"]["name"] == data["name"]
    assert (
        client.patch("/api/patients/" + patient_id, json={"monitoring": False, "sex": None}).json()[
            "monitoring"
        ]
        is False
    )
    assert client.get("/api/patients/" + patient_id, headers=OTHER).status_code == 404
    assert client.post("/api/patients", json=data).status_code == 409


@pytest.mark.parametrize(
    "change",
    [
        {"name": " "},
        {"birth_date": "2999-01-01"},
        {"record_code": "../x"},
        {"sex": "x"},
        {"owner": "other"},
    ],
)
def test_invalid_patients(client, data, change):
    error = client.post("/api/patients", json={**data, **change})
    assert error.status_code == 422
    assert error.json()["error"]["fields"]


@pytest.mark.parametrize(
    ("modality", "name", "mime", "body"),
    [
        ("audio", "../sample.wav", "audio/wav", WAV),
        ("video", "sample.mp4", "video/mp4", MP4),
    ],
)
def test_upload(client, patient_id, modality, name, mime, body, tmp_path):
    result = client.post(
        "/api/uploads/" + modality,
        data={"patient_id": patient_id},
        files={"file": (name, body, mime)},
    )
    assert result.status_code == 201, result.text
    file, analysis = result.json()["file"], result.json()["analysis"]
    assert file["filename"] == name.split("/")[-1]
    assert "storage_key" not in file
    assert (tmp_path / "private" / file["id"]).read_bytes() == body
    assert analysis["status"] == "pending" and analysis["file_id"] == file["id"]
    assert client.get("/api/analyses", params={"modality": modality}).json()["total"] == 1
    assert client.get("/api/analyses/" + analysis["id"]).status_code == 200
    assert client.get("/api/analyses/" + analysis["id"], headers=OTHER).status_code == 404
    path = "/api/uploads/" + file["id"]
    assert client.get(path).json()["mime"] == mime
    assert client.get(path + "/download").content == body
    assert client.get(path, headers=OTHER).status_code == 404
    assert client.get(path + "/download", headers=OTHER).status_code == 404
    assert client.get("/api/dashboard/summary").json()["completed_analyses"] == 0


def test_reject_uploads(client, patient_id, tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.uploads.MAX_UPLOAD_BYTES", len(WAV) - 1)
    path = "/api/uploads/audio"
    for name, body, mime, status in [
        ("file.txt", WAV, "audio/wav", 415),
        ("clip.wav", b"wrong", "audio/wav", 415),
        ("clip.wav", WAV, "text/plain", 415),
        ("clip.wav", WAV, "audio/wav", 413),
    ]:
        result = client.post(
            path, data={"patient_id": patient_id}, files={"file": (name, body, mime)}
        )
        assert result.status_code == status, result.text
    assert (
        client.post(
            path,
            headers=OTHER,
            data={"patient_id": patient_id},
            files={"file": ("clip.wav", WAV, "audio/wav")},
        ).status_code
        == 404
    )
    assert not list((tmp_path / "private").glob("*"))


def test_request_body_limit(client, patient_id, monkeypatch):
    monkeypatch.setattr("app.main.MAX_UPLOAD_BYTES", 100)
    result = client.post(
        "/api/uploads/audio",
        data={"patient_id": patient_id},
        files={"file": ("oversized.wav", WAV + bytes(70_000), "audio/wav")},
    )
    assert result.status_code == 413, result.text


def test_clinical_records(client, patient_id):
    path = "/api/patients/" + patient_id
    instant = datetime.now(UTC).isoformat()
    vital = {"timestamp": instant, "heart_rate": 76, "systolic": 124, "diastolic": 80, "spo2": 98}
    prescription = {
        "medication": "Composto fictício",
        "dose": "Amostra",
        "frequency": "Exemplo",
        "start_date": "2026-11-12",
    }
    assert client.post(path + "/vitals", json=vital).status_code == 201
    assert client.post(path + "/vitals", json={**vital, "spo2": 400}).status_code == 422
    assert client.get(path + "/vitals").json()["items"][0]["source"] == "demo"
    assert client.post(path + "/prescriptions", json=prescription).status_code == 201
    assert (
        client.post(
            path + "/prescriptions", json={**prescription, "end_date": "2020-01-01"}
        ).status_code
        == 422
    )
    assert (
        client.get(path + "/prescriptions").json()["items"][0]["medication"]
        == prescription["medication"]
    )
    result = client.post(
        path + "/movements", json={"timestamp": instant, "description": "Movimentação fictícia"}
    )
    assert result.status_code == 201
    items = client.get(
        "/api/events", params={"patient_id": patient_id, "modality": "movement"}
    ).json()["items"]
    assert items == [result.json()]
    assert result.json()["algorithm_version"] is None
    assert client.get("/api/alerts").json()["total"] == 0


def test_alerts_and_dashboard(client, database):
    with Session(database) as db:
        seed(db, "demo", now().date())
        seed(db, "demo", now().date())
    summary = client.get("/api/dashboard/summary").json()
    assert summary["total_patients"] == 12
    assert summary["monitored_patients"] == 8
    assert summary["active_alerts"] == 6
    assert len(summary["vitals"]) == 7
    assert summary["alert_distribution"] == {"critical": 2, "warning": 2, "info": 2}
    assert client.get("/api/dashboard/summary", headers=OTHER).json()["total_patients"] == 0
    items = client.get("/api/alerts?severity=critical").json()["items"]
    assert len(items) == 2 and all(row["event"]["source"] == "demo" for row in items)
    path = "/api/alerts/" + items[0]["id"]
    assert client.get(path).status_code == 200
    assert client.get(path, headers=OTHER).status_code == 404
    resolved = client.patch(path, json={"status": "resolved", "note": "Exemplo revisado"})
    assert resolved.status_code == 200, resolved.text
    assert (
        resolved.json()["resolved_at"] and resolved.json()["notes"][0]["text"] == "Exemplo revisado"
    )
    assert client.get("/api/dashboard/summary").json()["active_alerts"] == 5
    assert client.patch(path, json={"status": "in_review"}).json()["resolved_at"] is None


def test_referential_integrity(client, database, data, patient_id):
    another_id = client.post("/api/patients", json={**data, "record_code": "SECOND"}).json()["id"]
    with Session(database) as db:
        event = ClinicalEvent(
            patient_id=UUID(patient_id),
            modality="movement",
            event_type="demo",
            timestamp=now(),
            severity="info",
            evidence={},
            source="demo",
        )
        db.add(event)
        db.commit()
        db.add(
            Alert(
                patient_id=UUID(another_id), event_id=event.id, severity="info", description="demo"
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        db.add(
            ClinicalEvent(
                patient_id=uuid4(),
                modality="movement",
                event_type="demo",
                timestamp=now(),
                severity="info",
                evidence={},
                source="demo",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()


def test_errors(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/patients", headers={"Authorization": ""}).status_code == 401
    assert client.get("/api/patients?limit=0").status_code == 422
    assert (
        client.get("/api/patients/" + str(uuid4())).json()["error"]["message"]
        == "Registro não encontrado."
    )
    assert client.get("/openapi.json").status_code == 200
