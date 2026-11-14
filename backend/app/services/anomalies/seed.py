"""Load two synthetic cases through the authenticated API."""

import argparse
from datetime import UTC, datetime, timedelta

import httpx

from app.services.anomalies.evaluation import movement_samples, vital_samples


def main():
    import os

    parser = argparse.ArgumentParser(description="Cria prontuários sintéticos de anomalias.")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    now = datetime.now(UTC)
    anchor = now.replace(hour=9, minute=0, second=0, microsecond=0) - timedelta(days=9)
    with httpx.Client(
        base_url=args.url,
        headers={"Authorization": "Bearer " + os.environ["MEDGUARD_OPERATOR_KEY"]},
    ) as client:

        def post(path, data):
            response = client.post(path, json=data)
            response.raise_for_status()
            return response.json()

        for case in ("normal", "anomaly"):
            code = f"ANOM-{case}"
            existing = client.get("/api/patients", params={"q": code}).raise_for_status().json()
            if any(row["record_code"] == code for row in existing["items"]):
                print(f"{code} já existe.")
                continue
            patient = post(
                "/api/patients",
                {
                    "name": f"Cenário sintético {case}",
                    "birth_date": "1990-01-01",
                    "record_code": code,
                    "monitoring": True,
                },
            )
            path = f"/api/patients/{patient['id']}"
            vitals = list(vital_samples("normal" if case == "normal" else "limit"))
            for row in vitals:
                values = row.model_dump(include={"heart_rate", "systolic", "diastolic", "spo2"})
                timestamp = anchor + (row.timestamp - vitals[0].timestamp)
                post(path + "/vitals", {**values, "timestamp": timestamp.isoformat()})
            prescription = {
                "medication": "Composto fictício",
                "dose": "10 mg",
                "frequency": "1x/dia",
                "start_date": anchor.date().isoformat(),
            }
            row = post(path + "/prescriptions", prescription)
            if case == "anomaly":
                client.put(
                    path + "/prescriptions/" + row["id"], json={**prescription, "dose": "20 mg"}
                ).raise_for_status()
            movement = list(movement_samples("normal" if case == "normal" else "gap"))
            for row in movement:
                timestamp = anchor + (row.timestamp - movement[0].timestamp)
                post(
                    path + "/movements",
                    {
                        "timestamp": timestamp.isoformat(),
                        "description": "Registro manual sintético",
                    },
                )
            print(f"{code}: {patient['id']}")


if __name__ == "__main__":
    main()
