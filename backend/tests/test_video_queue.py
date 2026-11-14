from sqlalchemy.orm import Session
from test_api import MP4, OTHER

from app.models.clinical import Analysis
from app.schemas.video import Interval, VideoReport
from app.services.contracts import ProcessingError
from app.services.video import worker
from app.services.video.config import references


def send_video(client, patient_id, exercise=None):
    fields = {"patient_id": patient_id}
    if exercise:
        fields["exercise"] = exercise
    response = client.post(
        "/api/uploads/video", data=fields, files={"file": ("exercise.mp4", MP4, "video/mp4")}
    )
    assert response.status_code == 201, response.text
    return response.json()["analysis"]


class ReferenceResult:
    def analyze(self, media, exercise, reference, progress):
        assert media.path.is_file()
        progress(70)
        return VideoReport(
            exercise=exercise,
            algorithm_version="test",
            reference=reference,
            width=640,
            height=480,
            duration=4,
            sample_hz=8,
            rom={"left": 20, "right": 70},
            coverage={"left": 1, "right": 1},
            samples=[],
            intervals=[
                Interval(
                    kind="reduced_rom",
                    side="left",
                    start=0,
                    end=4,
                    measured=20,
                    reference=70,
                    quality=0.9,
                    alert=True,
                ),
                Interval(
                    kind="asymmetry",
                    side="bilateral",
                    start=1,
                    end=1.7,
                    measured=21,
                    reference=20,
                    quality=0.8,
                ),
            ],
        )


def test_queue_report_events_and_alerts(client, database, patient_id, monkeypatch, tmp_path):
    monkeypatch.setattr(worker, "UPLOAD_DIR", tmp_path / "private")
    row = send_video(client, patient_id)
    url = "/api/analyses/" + row["id"]
    assert not worker.process_one(database, ReferenceResult(), references())
    assert client.get(url + "/video-report").status_code == 409
    assert (
        client.post(
            url + "/requeue", json={"exercise": "lateral_arm_raise"}, headers=OTHER
        ).status_code
        == 404
    )
    assert client.post(url + "/requeue", json={"exercise": "lateral_arm_raise"}).status_code == 200
    assert worker.process_one(database, ReferenceResult(), references())
    assert not worker.process_one(database, ReferenceResult(), references())
    assert client.get(url).json()["progress"] == 100
    assert client.get(url + "/video-report").json()["rom"]["left"] == 20
    assert client.get(url + "/video-report", headers=OTHER).status_code == 404
    assert client.post(url + "/requeue", json={}).status_code == 409
    events = client.get("/api/events?modality=video").json()["items"]
    assert len(events) == 2 and all(event["source"] == "real" for event in events)
    active = client.get("/api/alerts").json()["items"]
    assert len(active) == 1 and active[0]["severity"] == "warning"
    assert (
        client.patch("/api/alerts/" + active[0]["id"], json={"status": "resolved"}).status_code
        == 200
    )
    assert client.get("/api/dashboard/summary").json()["completed_analyses"] == 1


def test_retry_and_lease_fencing(client, database, patient_id, tmp_path, monkeypatch):
    from datetime import timedelta

    from app.models.clinical import now

    monkeypatch.setattr(worker, "UPLOAD_DIR", tmp_path / "private")
    row = send_video(client, patient_id, "lateral_arm_raise")
    url = "/api/analyses/" + row["id"]

    class Failing:
        def analyze(self, *_args):
            raise ProcessingError("unavailable", True)

    with Session(database) as db:
        old = worker.claim(db)
        assert old
        db.get_one(Analysis, old.id).lease_until = now() - timedelta(seconds=1)
        db.commit()
        new = worker.claim(db)
        assert new and new.token != old.token
        worker.fail(db, old, ProcessingError("invalid_input", False))
        assert db.get_one(Analysis, old.id).status == "processing"
        worker.fail(db, new, ProcessingError("unavailable", True))
    assert worker.process_one(database, Failing(), references())
    assert client.get(url).json()["status"] == "failed"
    assert client.post(url + "/requeue", json={}).json()["attempts"] == 0
