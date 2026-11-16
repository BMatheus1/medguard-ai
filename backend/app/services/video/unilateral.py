from collections.abc import Iterator
from typing import Literal

from app.schemas.video import Interval, Repetition, Sample, Side, UnilateralReference
from app.services.video.measure import runs

Assessment = Literal["measured", "insufficient_quality", "no_complete_cycle"]


def cycles(
    points: list[tuple[float, float]], reference: UnilateralReference
) -> Iterator[Repetition]:
    start, minimum = points[0]
    peak, maximum = start, minimum
    for time, angle in points[1:]:
        if maximum - minimum < reference.min_excursion and angle <= minimum:
            start, minimum = time, angle
            peak, maximum = time, angle
        elif angle >= maximum:
            peak, maximum = time, angle
        elif angle <= minimum + reference.return_tolerance:
            if (
                maximum - minimum >= reference.min_excursion
                and peak - start >= reference.min_phase_seconds
                and time - peak >= reference.min_phase_seconds
            ):
                floor = min(minimum, angle)
                amplitude = round(maximum - floor, 1)
                yield Repetition(
                    start=start,
                    peak=peak,
                    end=time,
                    minimum_angle=floor,
                    maximum_angle=maximum,
                    rom=amplitude,
                    below_reference=(
                        amplitude < reference.minimum_rom
                        if reference.minimum_rom is not None
                        else None
                    ),
                )
            start, minimum = time, angle
            peak, maximum = time, angle


def summarize_unilateral(
    samples: list[Sample], side: Side, reference: UnilateralReference, hz: float, duration: float
) -> tuple[float, float | None, list[Interval], list[Repetition], Assessment]:
    step = 1 / hz
    coverage = round(sum(getattr(row, side) is not None for row in samples) / len(samples), 3)
    intervals = [
        Interval(
            kind="low_confidence",
            side=side,
            start=group[0].time,
            end=round(min(duration, group[-1].time + step), 3),
            measured=0,
            reference=reference.min_visibility,
            quality=0,
        )
        for group in runs(samples, lambda row: getattr(row, side) is None, step)
    ]
    valid_runs = [
        group
        for group in runs(samples, lambda row: getattr(row, side) is not None, step)
        if min(duration, group[-1].time + step) - group[0].time
        >= reference.min_observation_seconds
    ]
    if coverage < reference.min_coverage or not valid_runs:
        return coverage, None, intervals, [], "insufficient_quality"

    repetitions = []
    amplitudes = []
    for group in valid_runs:
        points = [(row.time, float(getattr(row, side))) for row in group]
        angles = [angle for _, angle in points]
        amplitudes.append(max(angles) - min(angles))
        for rep in cycles(points, reference):
            repetitions.append(rep)
            if rep.below_reference and reference.minimum_rom is not None:
                intervals.append(
                    Interval(
                        kind="reduced_rom",
                        side=side,
                        start=rep.start,
                        end=rep.end,
                        measured=rep.rom,
                        reference=reference.minimum_rom,
                        quality=min(
                            getattr(row, side + "_quality")
                            for row in group
                            if rep.start <= row.time <= rep.end
                        ),
                        alert=True,
                    )
                )
    return (
        coverage,
        round(max(amplitudes), 1),
        sorted(intervals, key=lambda item: item.start),
        repetitions,
        "measured" if repetitions else "no_complete_cycle",
    )
