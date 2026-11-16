import hashlib
import math
import os
import time
from collections.abc import Callable
from pathlib import Path

import av
import cv2
import mediapipe as mp

from app.core.config import MAX_UPLOAD_BYTES
from app.schemas.video import Exercise, Reference, Sample, Side, UnilateralReference, VideoReport
from app.services.contracts import MediaInput, ProcessingError
from app.services.uploads import media_header
from app.services.video.measure import Point, measure, summarize
from app.services.video.unilateral import summarize_unilateral

MAX_DURATION = 120
MAX_DIMENSION = 1920
MAX_PIXELS = 1920 * 1080
MAX_FRAMES = MAX_DURATION * 60
SAMPLE_HZ = 8
FORMATS = {"video/mp4": (".mp4", "mov"), "video/webm": (".webm", "matroska")}


class MediaPipeVideo:
    def __init__(
        self,
        model: Path,
        unilateral: dict[tuple[Exercise, Side], UnilateralReference] | None = None,
    ):
        self.model_bytes = model.read_bytes()
        self.unilateral = unilateral or {}
        self.version = (
            f"pose-v1/mp{mp.__version__}/{hashlib.sha256(self.model_bytes).hexdigest()[:12]}"
        )

    def analyze(
        self,
        media: MediaInput,
        exercise: Exercise,
        reference: Reference,
        progress: Callable[[int], None],
    ) -> VideoReport:
        side = media.active_side
        protocol = self.unilateral.get((exercise, side), UnilateralReference()) if side else None
        samples: list[Sample] = []
        deadline = time.monotonic() + 180
        try:
            suffix, demuxer = FORMATS[media.mime]
            with media.path.open("rb") as source:
                if os.fstat(source.fileno()).st_size > MAX_UPLOAD_BYTES or not media_header(
                    suffix, source.read(4096)
                ):
                    raise ProcessingError("invalid_input", False)
                source.seek(0)
                with av.open(
                    source,
                    format=demuxer,
                    options={
                        "protocol_whitelist": "file",
                        "enable_drefs": "0",
                        "err_detect": "explode",
                    },
                ) as container:
                    if len(container.streams.video) != 1 or container.duration is None:
                        raise ProcessingError("invalid_input", False)
                    stream = container.streams.video[0]
                    stream.codec_context.thread_count = 2
                    duration = container.duration / av.time_base
                    width, height = stream.width, stream.height
                    if not 0 < duration <= MAX_DURATION or not valid_size(width, height):
                        raise ProcessingError("invalid_input", False)
                    vision = mp.tasks.vision
                    options = vision.PoseLandmarkerOptions(
                        base_options=mp.tasks.BaseOptions(model_asset_buffer=self.model_bytes),
                        running_mode=vision.RunningMode.VIDEO,
                        num_poses=1,
                    )
                    next_sample = 0.0
                    origin: float | None = None
                    previous = -1.0
                    first = 0.0
                    last_ms = -1
                    with vision.PoseLandmarker.create_from_options(options) as detector:
                        for index, frame in enumerate(container.decode(stream)):
                            if time.monotonic() > deadline:
                                raise ProcessingError("processing_failed", True)
                            if (
                                index >= MAX_FRAMES
                                or frame.is_corrupt
                                or not valid_size(frame.width, frame.height)
                            ):
                                raise ProcessingError("invalid_input", False)
                            if frame.time is None or not math.isfinite(frame.time):
                                raise ProcessingError("invalid_input", False)
                            if origin is None:
                                origin = frame.time
                                first = frame.time
                            elapsed = frame.time - origin
                            if (
                                elapsed < previous
                                or elapsed > MAX_DURATION
                                or elapsed > duration + 0.25
                            ):
                                raise ProcessingError("invalid_input", False)
                            previous = elapsed
                            if elapsed + 0.0001 < next_sample:
                                continue
                            next_sample = (
                                math.floor((elapsed + 0.0001) * SAMPLE_HZ) + 1
                            ) / SAMPLE_HZ
                            bgr = frame.to_ndarray(format="bgr24")
                            if frame.rotation:
                                rotation = {
                                    90: cv2.ROTATE_90_COUNTERCLOCKWISE,
                                    180: cv2.ROTATE_180,
                                    -90: cv2.ROTATE_90_CLOCKWISE,
                                    270: cv2.ROTATE_90_CLOCKWISE,
                                }
                                if frame.rotation in rotation:
                                    bgr = cv2.rotate(bgr, rotation[frame.rotation])
                            height, width = bgr.shape[:2]
                            scale = min(1.0, 768 / max(width, height))
                            if scale < 1:
                                bgr = cv2.resize(
                                    bgr,
                                    (int(width * scale), int(height * scale)),
                                    interpolation=cv2.INTER_AREA,
                                )
                            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                            ms = max(last_ms + 1, round(elapsed * 1000))
                            last_ms = ms
                            detection = detector.detect_for_video(
                                mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ms
                            )
                            world = points(detection.pose_world_landmarks)
                            image = points(detection.pose_landmarks)
                            samples.append(
                                measure(
                                    round(frame.time - first, 3),
                                    exercise,
                                    protocol or reference,
                                    world,
                                    image,
                                    side,
                                )
                            )
                            progress(min(95, int(5 + 90 * elapsed / duration)))
                    video_duration = (
                        float(stream.duration * stream.time_base)
                        if stream.duration and stream.time_base
                        else duration
                    )
                    tolerance = max(0.25, 2 / float(stream.average_rate or 8))
                    if not samples or video_duration - previous > tolerance:
                        raise ProcessingError("invalid_input", False)
        except (av.error.FFmpegError, FileNotFoundError, KeyError, OverflowError) as exc:
            raise ProcessingError("invalid_input", False) from exc

        report = VideoReport(
            exercise=exercise,
            algorithm_version=self.version,
            reference=reference,
            width=width,
            height=height,
            duration=duration,
            sample_hz=SAMPLE_HZ,
            coverage={},
            rom={},
            intervals=[],
            samples=samples,
        )
        if side is None or protocol is None:
            report.coverage, report.rom, report.intervals = summarize(
                samples, reference, SAMPLE_HZ, duration
            )
            return report

        coverage, amplitude, intervals, repetitions, assessment = summarize_unilateral(
            samples, side, protocol, SAMPLE_HZ, duration
        )
        report.algorithm_version = self.version.replace("pose-v1/", "pose-v2-uni/", 1)
        report.reference = None
        report.active_side = side
        report.unilateral_reference = protocol
        report.coverage = {side: coverage}
        report.rom = {side: amplitude}
        report.intervals = intervals
        report.repetitions = repetitions
        report.assessment = assessment
        return report


def points(rows) -> list[Point]:
    if not rows or len(rows[0]) < 29:
        return []
    return [
        (
            float(row.x),
            float(row.y),
            float(row.z),
            min(float(row.visibility or 0), float(row.presence or 0)),
        )
        for row in rows[0]
    ]


def valid_size(width: int, height: int) -> bool:
    return (
        0 < width <= MAX_DIMENSION and 0 < height <= MAX_DIMENSION and width * height <= MAX_PIXELS
    )
