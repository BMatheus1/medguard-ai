from datetime import timedelta

from test_api import OTHER

from app.services.anomalies.evaluation import (
    OWNER,
    START,
    movement_samples,
    prescription_samples,
    vital_samples,
)
from app.services.anomalies.rules import Movements, Prescriptions, Rules, Vitals
from app.services.anomalies.worker import process_one


def types(rows):
    return {row.evidence["rule"] for row in rows}


def test_vitals_limits_jumps_and_causal_baseline():
    detector = Vitals(Rules())
    assert not detector.detect(OWNER, list(vital_samples("normal")))
    assert {"abrupt_change", "outside_limits"} <= types(
        detector.detect(OWNER, list(vital_samples("limit")))
    )
    assert "multivariate" in types(detector.detect(OWNER, list(vital_samples("joint"))))
    rows = list(vital_samples("limit"))
    rows[-1].timestamp += timedelta(days=1)
    assert "abrupt_change" not in types(detector.detect(OWNER, rows))
    assert "multivariate" not in types(detector.detect(OWNER, rows[-2:]))


def test_prescriptions_and_movement():
    rx = Prescriptions(Rules(), START)
    assert not rx.detect(OWNER, list(prescription_samples("normal")))
    assert types(rx.detect(OWNER, list(prescription_samples("dose")))) == {"dose_jump"}
    assert types(rx.detect(OWNER, list(prescription_samples("duplicate")))) == {"duplicate"}
    movement = Movements(Rules())
    assert not movement.detect(OWNER, list(movement_samples("normal"))[:2])
    assert not movement.detect(OWNER, list(movement_samples("normal")))
    assert "unusual_record_gap" in types(movement.detect(OWNER, list(movement_samples("gap"))))
    assert "frequency_change" in types(movement.detect(OWNER, list(movement_samples("burst"))))


def test_anomaly_api(client, database, patient_id):
    base = f"/api/patients/{patient_id}"
    url = base + "/anomalies/vitals"
    values = {
        "timestamp": START.isoformat(),
        "heart_rate": 130,
        "systolic": 120,
        "diastolic": 80,
        "spo2": 98,
    }
    assert client.post(base + "/vitals", json={**values, "spo2": 101}).status_code == 422
    assert client.post(base + "/vitals", json=values).status_code == 201
    assert client.get(url).json()["job"]["status"] == "pending"
    assert process_one(database, Rules())
    report = client.get(url).json()["report"]
    assert report["detections"] == 1 and not report["available_checks"]["multivariate"]
    assert client.get(url + "/events", headers=OTHER).status_code == 404
    assert client.post(url, headers=OTHER).status_code == 404
    alerts = client.get("/api/alerts?modality=vitals").json()["items"]
    assert len(alerts) == 1
    alert_url = "/api/alerts/" + alerts[0]["id"]
    assert (
        client.patch(alert_url, json={"status": "resolved", "note": "Revisado"}).status_code == 200
    )
    assert client.post(url).status_code == 202
    assert process_one(database, Rules())
    assert client.get(url + "/events").json()["total"] == 1
    alert = client.get(alert_url).json()
    assert alert["status"] == "resolved" and alert["notes"][0]["text"] == "Revisado"


def test_prescription_versions(client, database, patient_id):
    url = f"/api/patients/{patient_id}/prescriptions"
    values = {
        "medication": "Composto fictício",
        "dose": "10 mg",
        "frequency": "1x/dia",
        "start_date": START.date().isoformat(),
    }
    created = client.post(url, json=values).json()
    item = url + "/" + created["id"]
    assert client.put(item, json=values).json()["changes"] == created["changes"]
    changed = client.put(item, json={**values, "dose": "20 mg", "suspended": True}).json()
    assert changed["changes"][1]["before"]["dose"] == "10 mg"
    assert changed["changes"][1]["after"]["dose"] == "20 mg"
    assert changed["changes"][1]["version"] == 2
    assert client.put(item, json=values, headers=OTHER).status_code == 404
    assert process_one(database, Rules())
    assert process_one(database, Rules())
    assert client.get("/api/alerts?modality=prescription").json()["total"] == 1


def test_manual_movement_baseline_and_alert(client, database, patient_id):
    path = f"/api/patients/{patient_id}"
    samples = list(movement_samples("gap"))[:7]
    samples.append(list(movement_samples("gap"))[-1])
    for sample in samples:
        response = client.post(
            path + "/movements",
            json={
                "timestamp": sample.timestamp.isoformat(),
                "description": "Registro manual de teste",
            },
        )
        assert response.status_code == 201
    while process_one(database, Rules()):
        pass
    url = path + "/anomalies/movement"
    result = client.get(url).json()["report"]
    assert result["available_checks"]["individual_gap"]
    assert any(day["count"] == 0 for day in result["activity"])
    found = client.get(url + "/events").json()["items"]
    assert any(item["evidence"]["rule"] == "unusual_record_gap" for item in found)
    assert client.get("/api/alerts?modality=movement").json()["total"] >= 1
