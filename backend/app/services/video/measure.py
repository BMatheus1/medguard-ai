from collections.abc import Callable

import numpy as np

from app.schemas.video import Exercise, Interval, Reference, Sample, Side, UnilateralReference

JOINTS = {
    "lateral_arm_raise": ((23, 11, 13), (24, 12, 14)),
    "knee_flexion_extension": ((23, 25, 27), (24, 26, 28)),
}
Point = tuple[float, float, float, float]


def angle(a: Point, b: Point, c: Point) -> float | None:
    first = np.asarray(a[:3]) - np.asarray(b[:3])
    second = np.asarray(c[:3]) - np.asarray(b[:3])
    norm = float(np.linalg.norm(first) * np.linalg.norm(second))
    if not np.isfinite(norm) or norm < 1e-8:
        return None
    return float(np.degrees(np.arccos(np.clip(np.dot(first, second) / norm, -1, 1))))


def measure(
    time: float,
    exercise: Exercise,
    reference: Reference | UnilateralReference,
    world: list[Point],
    image: list[Point],
    active_side: Side | None = None,
) -> Sample:
    values: list[float | None] = []
    qualities: list[float] = []
    for side, ids in zip(("left", "right"), JOINTS[exercise], strict=True):
        quality = (
            min(min(world[i][3], image[i][3]) for i in ids)
            if world and image and active_side in (None, side)
            else 0
        )
        value = angle(*(world[i] for i in ids)) if quality >= reference.min_visibility else None
        if value is not None and exercise == "knee_flexion_extension":
            value = 180 - value
        values.append(round(value, 1) if value is not None else None)
        qualities.append(round(quality, 3) if value is not None else 0)
    return Sample(
        time=time,
        left=values[0],
        right=values[1],
        left_quality=qualities[0],
        right_quality=qualities[1],
        skeleton={
            i: (round(x, 4), round(y, 4))
            for i, (x, y, _, q) in enumerate(image)
            if q >= reference.min_visibility and 0 <= x <= 1 and 0 <= y <= 1 and i >= 11
        },
    )


def runs(samples: list[Sample], matches: Callable[[Sample], bool], step: float):
    group: list[Sample] = []
    for sample in samples:
        if group and (not matches(sample) or sample.time - group[-1].time > 2 * step):
            yield group
            group = []
        if matches(sample):
            group.append(sample)
    if group:
        yield group


def summarize(samples: list[Sample], reference: Reference, hz: float, duration: float):
    step = 1 / hz
    coverage: dict[str, float] = {}
    rom: dict[str, float | None] = {}
    intervals: list[Interval] = []

    def bounds(group: list[Sample]):
        start = group[0].time
        return start, round(min(duration, group[-1].time + step), 3)

    for side in ("left", "right"):
        valid = [row for row in samples if getattr(row, side) is not None]
        coverage[side] = round(len(valid) / max(1, len(samples)), 3)
        rom[side] = None
        if valid and coverage[side] >= reference.min_coverage:
            start, end = bounds(valid)
            if end - start >= reference.min_observation_seconds:
                values = [float(getattr(row, side)) for row in valid]
                amplitude = round(max(values) - min(values), 1)
                rom[side] = amplitude
                if amplitude < reference.minimum_rom:
                    intervals.append(
                        Interval(
                            kind="reduced_rom",
                            side=side,
                            start=start,
                            end=end,
                            measured=amplitude,
                            reference=reference.minimum_rom,
                            quality=min(getattr(row, side + "_quality") for row in valid),
                            alert=reference.minimum_rom - amplitude >= reference.alert_rom_deficit,
                        )
                    )

    for group in runs(samples, lambda row: row.left is None or row.right is None, step):
        start, end = bounds(group)
        intervals.append(
            Interval(
                kind="low_confidence",
                side="bilateral",
                start=start,
                end=end,
                measured=min(min(row.left_quality, row.right_quality) for row in group),
                reference=reference.min_visibility,
                quality=0,
            )
        )

    def gap(row: Sample) -> float:
        return abs(row.left - row.right) if row.left is not None and row.right is not None else 0

    for group in runs(samples, lambda row: gap(row) > reference.max_asymmetry, step):
        start, end = bounds(group)
        if end - start >= reference.asymmetry_seconds:
            intervals.append(
                Interval(
                    kind="asymmetry",
                    side="bilateral",
                    start=start,
                    end=end,
                    measured=round(max(map(gap, group)), 1),
                    reference=reference.max_asymmetry,
                    quality=min(min(row.left_quality, row.right_quality) for row in group),
                    alert=end - start >= reference.alert_seconds,
                )
            )
    return coverage, rom, sorted(intervals, key=lambda row: (row.start, row.kind, row.side))
