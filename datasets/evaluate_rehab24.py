"""Reproduce the Arm Abduction evaluation from local, licensed REHAB24-6 files."""

import argparse
import csv
import json
import shutil
import time
import zipfile
from fractions import Fraction
from pathlib import Path
from uuid import uuid4

import av
from app.schemas.video import Reference, Side
from app.services.contracts import MediaInput
from app.services.video.pose import MediaPipeVideo

ORIGINAL = ("PM_012", "PM_023", "PM_032")
ADDITIONAL = ("PM_039", "PM_122", "PM_109")
EXERCISE = "lateral_arm_raise"


def cut(source: Path, clip: Path, first: int, last: int) -> None:
    count = 0
    with av.open(str(source)) as original, av.open(str(clip), "w") as output:
        stream = original.streams.video[0]
        if (stream.width, stream.height, stream.average_rate) != (1920, 1080, 30):
            raise ValueError("O experimento requer a gravação frontal original a 30 fps e 1080p.")
        encoder = output.add_stream("libx264", rate=30, options={"crf": "18", "preset": "veryfast"})
        encoder.width, encoder.height, encoder.pix_fmt = 1920, 1080, "yuv420p"
        for index, frame in enumerate(original.decode(stream)):
            if index > last:
                break
            if index < first:
                continue
            if frame.is_corrupt or frame.rotation:
                raise ValueError("Quadro inválido ou com rotação inesperada.")
            frame = frame.reformat(format="yuv420p")
            frame.pts, frame.time_base = count, Fraction(1, 30)
            for packet in encoder.encode(frame):
                output.mux(packet)
            count += 1
        for packet in encoder.encode():
            output.mux(packet)
    with av.open(str(clip)) as decoded:
        if last - first + 1 != count or sum(1 for _ in decoded.decode(video=0)) != count:
            raise ValueError("O recorte não cobre todos os quadros anotados.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="Pasta com videos.zip e Segmentation.csv")
    args = parser.parse_args()
    cache = Path(".cache/rehab24-validation/reproduction")
    cache.mkdir(parents=True, exist_ok=True)
    engine = MediaPipeVideo(Path("models/pose_landmarker_lite.task"))
    bilateral = Reference(minimum_rom=70, max_asymmetry=20)
    with (args.dataset / "Segmentation.csv").open(encoding="utf-8-sig", newline="") as annotations:
        rows = list(csv.DictReader(annotations, delimiter=";"))
    results = []
    with zipfile.ZipFile(args.dataset / "videos.zip") as archive:
        for video in ORIGINAL + ADDITIONAL:
            member = archive.getinfo(f"Ex1/{video}-Camera17-30fps.mp4")
            source = cache / f"{video}.mp4"
            with archive.open(member) as reader, source.open("wb") as writer:
                shutil.copyfileobj(reader, writer)
            chosen = [
                row for row in rows
                if row["video_id"] == video and row["exercise_id"] == "1"
                and row["exercise_subtype"] == "right arm" and row["cam17_orientation"] == "front"
                and row["extra_person_in_cam17"] == "0" and row["mocap_erroneous"] == "0"
            ]
            shifts = (0, -1) if video in ORIGINAL else (0,)
            sides: tuple[Side | None, ...] = (None, "right") if video in ORIGINAL else ("right",)
            for label in ("1", "0"):
                row = next(row for row in chosen if row["correctness"] == label)
                for shift in shifts:
                    clip = cache / f"{video}-{row['repetition_number']}-{shift}.mp4"
                    cut(source, clip, int(row["first_frame"]) + shift, int(row["last_frame"]) + shift)
                    for side in sides:
                        media = MediaInput(
                            analysis_id=uuid4(), patient_id=uuid4(), path=clip,
                            mime="video/mp4", active_side=side,
                        )
                        start = time.perf_counter()
                        report = engine.analyze(media, EXERCISE, bilateral, lambda _: None)
                        results.append({
                            "annotation": row,
                            "shift": shift,
                            "crc32": f"{member.CRC:08x}",
                            "elapsed_seconds": round(time.perf_counter() - start, 2),
                            **report.model_dump(exclude={"samples"}),
                            "angle_series": [
                                [sample.time, sample.left, sample.right,
                                 sample.left_quality, sample.right_quality]
                                for sample in report.samples
                            ],
                        })
            print(f"{video}: avaliação concluída.", flush=True)
    (cache / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
