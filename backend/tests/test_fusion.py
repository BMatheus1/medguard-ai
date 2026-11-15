from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session
from test_api import OTHER

from app.models.clinical import ClinicalEvent
from app.services.fusion.rules import RuleFusion, Settings
from app.services.fusion.scenarios import CASES, EXPECTED, samples
from app.services.fusion.worker import process_one

AT = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize("case", CASES)
def test_rule_cases(case):
    patient = uuid4()
    events = samples(patient, case, AT)
    foreign = samples(uuid4(), "coincident", AT)
    fused = RuleFusion(Settings()).fuse(patient, [*events, *events, *foreign])
    assert len(fused) == int(case in EXPECTED)
    if fused:
        assert fused[0].interpretation == ("inconclusive" if case == "insufficient" else "warning")
        assert set(fused[0].event_ids) == {event.id for event in events}


def test_intervals_offsets_and_distinct_modalities():
    patient = uuid4()
    audio, vital = samples(patient, "coincident", AT)
    audio.timestamp = AT.astimezone(timezone(timedelta(hours=-3)))
    audio.evidence.update(start=0, end=60)
    vital.timestamp = AT + timedelta(minutes=16)
    service = RuleFusion(Settings())
    found = service.fuse(patient, [audio, vital])
    assert len(found) == 1 and found[0].gap_seconds == 900
    assert found[0].start == AT and found[0].start.tzinfo == UTC
    assert not service.fuse(patient, [audio, audio.model_copy(update={"id": uuid4()})])


def test_late_event_timeline_and_preserved_review(client, database, patient_id):
    patient = UUID(patient_id)
    vital, audio = samples(patient, "late", AT)
    service = RuleFusion(Settings())
    requeue = f"/api/monitoring/patients/{patient_id}/reprocess"

    def publish(event):
        with Session(database) as session:
            session.add(ClinicalEvent(**event.model_dump()))
            session.commit()
        assert client.post(requeue).status_code == 202
        assert process_one(database, service)

    publish(vital)
    timeline = "/api/monitoring/timeline?modality=fusion"
    assert client.get(timeline).json()["total"] == 0
    publish(audio)
    rows = client.get(timeline).json()["items"]
    assert {row["kind"] for row in rows} == {"alert", "event"}
    occurrence = next(row["data"] for row in rows if row["kind"] == "event")
    url = "/api/monitoring/occurrences/" + occurrence["id"]
    detail = client.get(url).json()
    assert len(detail["sources"]) == 2
    assert client.get(url, headers=OTHER).status_code == 404
    assert client.post(requeue, headers=OTHER).status_code == 404
    assert client.get(timeline, headers=OTHER).json()["total"] == 0
    alert_id = detail["review"]["id"]
    endpoint = "/api/alerts/" + alert_id
    assert (
        client.patch(endpoint, json={"status": "in_review", "note": "Em análise"}).status_code
        == 200
    )
    assert (
        client.patch(endpoint, json={"status": "resolved", "note": "Preservar revisão"}).status_code
        == 200
    )
    assert client.post(requeue).status_code == 202
    assert process_one(database, service)
    review = client.get(url).json()["review"]
    assert review["id"] == alert_id and review["status"] == "resolved"
    assert len(review["notes"]) == 2
    entries = client.get(timeline + "&limit=2").json()
    assert entries["total"] == 4 and len(entries["items"]) == 2
    assert {entry["data"]["review_status"] for entry in entries["items"]} == {
        "in_review",
        "resolved",
    }
    summary = client.get("/api/dashboard/summary").json()
    assert summary["completed_analyses"] == 0
    assert any(row["modality"] == "fusion" for row in summary["recent_events"])


def test_structured_worker_enqueues_fusion(client, database, patient_id):
    from app.services.anomalies.rules import Rules
    from app.services.anomalies.worker import process_one as detect

    path = f"/api/patients/{patient_id}/vitals"
    with Session(database) as session:
        audio = samples(UUID(patient_id), "coincident", AT)[0]
        session.add(ClinicalEvent(**audio.model_dump()))
        session.commit()
    for minutes in (4, 5):
        assert (
            client.post(
                path,
                json={
                    "timestamp": (AT + timedelta(minutes=minutes)).isoformat(),
                    "heart_rate": 130,
                    "systolic": 120,
                    "diastolic": 80,
                    "spo2": 98,
                },
            ).status_code
            == 201
        )
    assert detect(database, Rules())
    assert detect(database, Rules())
    assert process_one(database, RuleFusion(Settings()))
    assert not process_one(database, RuleFusion(Settings()))
    assert client.get("/api/monitoring/timeline?modality=fusion").json()["total"] == 4
    assert client.get("/api/monitoring/timeline?start=2027-01-01T00:00:00Z").json()["total"] == 0
