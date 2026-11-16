import math
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from app.models.clinical import Analysis
from app.schemas.video import Sample, UnilateralReference, VideoReport
from app.services.video import worker
from app.services.video.config import references, unilateral_references
from app.services.video.measure import measure
from app.services.video.unilateral import summarize_unilateral
from tests.conftest import OTHER_KEY

EXERCISE = "lateral_arm_raise"
DEFAULT = UnilateralReference()
WAVE = [5, 5, 10, 20, 40, 65, 80, 65, 40, 22, 12, 5]


def samples(side, angles):
    return [
        Sample(
            time=i / 8,
            left=value if side == "left" else None,
            right=value if side == "right" else None,
            left_quality=0.9 if side == "left" and value is not None else 0,
            right_quality=0.9 if side == "right" and value is not None else 0,
            skeleton={},
        )
        for i, value in enumerate(angles)
    ]


@pytest.mark.parametrize("side", ["left", "right"])
def test_active_limb_geometry_and_repeated_cycles(side):
    points = [(0.0, 0.0, 0.0, 1.0)] * 33
    for hip, elbow, degrees in ((23, 13, 50), (24, 14, 85)):
        radians = math.radians(degrees)
        points[hip] = (0, 1, 0, 1)
        points[elbow] = (math.sin(radians), math.cos(radians), 0, 1)
    frame = measure(0, EXERCISE, DEFAULT, points, points, side)
    assert frame.left == (50 if side == "left" else None)
    assert frame.right == (85 if side == "right" else None)
    coverage, rom, intervals, repetitions, assessment = summarize_unilateral(
        samples(side, WAVE * 2), side, DEFAULT, 8, 3
    )
    assert (coverage, rom, assessment) == (1, 75, "measured")
    assert not intervals
    assert [rep.rom for rep in repetitions] == [75, 75]
    assert [rep.peak for rep in repetitions] == [0.75, 2.25]
    assert all(rep.below_reference is None for rep in repetitions)


def test_active_limb_reference_produces_only_amplitude_interval(monkeypatch):
    monkeypatch.setenv(
        "VIDEO_UNILATERAL_REFERENCES",
        '{"lateral_arm_raise":{"right":{"minimum_rom":90,"source":"Protocolo de teste"}}}',
    )
    protocols = unilateral_references()
    assert protocols[EXERCISE, "left"].minimum_rom is None
    _, _, intervals, reps, _ = summarize_unilateral(
        samples("right", [5] * 8 + WAVE), "right", protocols[EXERCISE, "right"], 8, 2.5
    )
    assert reps[0].below_reference is True
    assert [(item.kind, item.side, item.alert) for item in intervals] == [
        ("reduced_rom", "right", True)
    ]


@pytest.mark.parametrize(
    ("angles", "expected"),
    [
        ([None] * 24, "insufficient_quality"),
        ([None] * 12 + WAVE, "insufficient_quality"),
        ([5] * 12 + [15, 30, 50, 75, 85, None, 75, 50, 30, 15, 5, 5], "no_complete_cycle"),
        ([5] * 16 + [10, 20, 40, 65, 80, 85, 85, 85], "no_complete_cycle"),
    ],
)
def test_inconclusive_cycles(angles, expected):
    series = samples("right", angles)
    coverage, rom, intervals, reps, status = summarize_unilateral(series, "right", DEFAULT, 8, 3)
    assert status == expected
    assert not reps
    assert (rom is None) == (status == "insufficient_quality")
    assert all(item.kind == "low_confidence" and item.side == "right" for item in intervals)
    assert coverage == round(sum(angle is not None for angle in angles) / len(angles), 3)


def test_unilateral_requeue_persistence_and_operator_isolation(
    client, database, patient_id, monkeypatch
):
    from app.services import uploads

    monkeypatch.setattr(worker, "UPLOAD_DIR", uploads.UPLOAD_DIR)
    video = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 16
    fields = {"patient_id": patient_id, "exercise": EXERCISE, "mode": "unilateral"}

    def upload(data):
        return client.post(
            "/api/uploads/video", data=data, files={"file": ("clip.mp4", video, "video/mp4")}
        )

    assert upload(fields).status_code == 422
    assert upload({**fields, "mode": "bilateral", "active_side": "left"}).status_code == 422
    response = upload({**fields, "active_side": "left"})
    assert response.status_code == 201, response.text
    analysis = response.json()["analysis"]
    assert analysis["active_side"] == "left"
    path = f"/api/analyses/{analysis['id']}"
    with Session(database) as db:
        row = db.get(Analysis, UUID(analysis["id"]))
        assert row is not None
        row.status = "failed"
        db.commit()

    assert client.post(path + "/requeue", json={}).json()["active_side"] == "left"

    class Detector:
        def analyze(self, media, exercise, reference, progress):
            assert media.active_side == "left"
            series = samples("left", WAVE * 2)
            coverage, rom, intervals, repetitions, status = summarize_unilateral(
                series, "left", DEFAULT, 8, 3
            )
            return VideoReport(
                exercise=exercise, algorithm_version="test", active_side="left",
                unilateral_reference=DEFAULT, assessment=status, repetitions=repetitions,
                width=100, height=100, duration=3, sample_hz=8, samples=series,
                coverage={"left": coverage}, rom={"left": rom}, intervals=intervals,
            )

    assert worker.process_one(database, Detector(), references())
    assert not worker.process_one(database, Detector(), references())
    report = client.get(path + "/video-report").json()
    assert report["active_side"] == "left"
    assert report["rom"] == {"left": 75}
    assert len(report["repetitions"]) == 2
    assert client.post(path + "/requeue", json={}).status_code == 409
    assert client.get(path + "/video-report", headers={
        "Authorization": f"Bearer {OTHER_KEY}"
    }).status_code == 404


def test_historical_bilateral_report_accepts_original_json():
    report = VideoReport.model_validate({
        "exercise": EXERCISE, "algorithm_version": "pose-v1", "width": 100, "height": 100,
        "duration": 3, "sample_hz": 8, "reference": references()[EXERCISE].model_dump(),
        "coverage": {"left": 1, "right": 1}, "rom": {"left": 90, "right": 90},
        "intervals": [], "samples": [],
    })
    assert report.active_side is None
    assert report.repetitions == []
