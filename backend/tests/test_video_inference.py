import os
from pathlib import Path
from uuid import uuid4

import numpy as np
import pytest

from app.services.contracts import MediaInput, ProcessingError
from app.services.video.config import references

pytestmark = pytest.mark.inference
EXERCISE = "lateral_arm_raise"


def model():
    pytest.importorskip("mediapipe")
    path = os.getenv("POSE_MODEL_PATH")
    if not path or not Path(path).is_file():
        pytest.skip("Configure POSE_MODEL_PATH com o modelo local.")
    from app.services.video.pose import MediaPipeVideo

    return MediaPipeVideo(Path(path))


def write_clip(path, image):
    import av

    height, width = image.shape[:2]
    with av.open(str(path), "w", format="mp4") as container:
        stream = container.add_stream("mpeg4", rate=16)
        stream.width = width
        stream.height = height
        stream.pix_fmt = "yuv420p"
        for _ in range(48):
            container.mux(stream.encode(av.VideoFrame.from_ndarray(image, format="bgr24")))
        container.mux(stream.encode(None))


def test_invalid_video(tmp_path):
    detector = model()
    path = tmp_path / "corrupt.mp4"
    path.write_bytes(b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isomiso2")
    media = MediaInput(path=path, mime="video/mp4", patient_id=uuid4(), analysis_id=uuid4())
    with pytest.raises(ProcessingError, match="invalid_input"):
        detector.analyze(media, EXERCISE, references()[EXERCISE], lambda _: None)


def test_video_without_person(tmp_path):
    detector = model()
    path = tmp_path / "empty.mp4"
    write_clip(path, np.zeros((240, 320, 3), dtype=np.uint8))
    media = MediaInput(path=path, mime="video/mp4", patient_id=uuid4(), analysis_id=uuid4())
    result = detector.analyze(media, EXERCISE, references()[EXERCISE], lambda _: None)
    assert len(result.samples) == 24
    assert result.coverage == {"left": 0, "right": 0}
    assert len(result.intervals) == 1 and result.intervals[0].kind == "low_confidence"


def test_real_pose_to_postgresql_report(tmp_path, client, database, patient_id, monkeypatch):
    detector = model()
    sample = os.getenv("POSE_TEST_IMAGE")
    if not sample:
        pytest.skip("Configure POSE_TEST_IMAGE com a imagem pública de teste.")
    import cv2

    from app.services.video import worker

    image = cv2.imread(sample)
    assert image is not None
    h, w = image.shape[:2]
    image = image[: h - h % 2, : w - w % 2]
    path = tmp_path / "pose.mp4"
    write_clip(path, image)
    with path.open("rb") as clip:
        response = client.post(
            "/api/uploads/video",
            data={"patient_id": patient_id, "exercise": EXERCISE},
            files={"file": ("pose.mp4", clip, "video/mp4")},
        )
    assert response.status_code == 201, response.text
    analysis = response.json()["analysis"]
    monkeypatch.setattr(worker, "UPLOAD_DIR", tmp_path / "private")
    assert worker.process_one(database, detector, references())
    url = "/api/analyses/" + analysis["id"]
    done = client.get(url).json()
    assert done["status"] == "completed", done
    report = client.get(url + "/video-report").json()
    assert any(row["skeleton"] and row["left"] is not None for row in report["samples"]), report[
        "coverage"
    ]
    assert client.get("/api/dashboard/summary").json()["completed_analyses"] == 1
