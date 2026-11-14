import pytest

from app.schemas.video import Reference
from app.services.video.measure import angle, measure, summarize

REF = Reference(minimum_rom=60, max_asymmetry=20)


def test_joint_geometry():
    assert angle((1, 0, 0, 1), (0, 0, 0, 1), (0, 1, 0, 1)) == pytest.approx(90)
    assert angle((0, 0, 0, 1), (0, 0, 0, 1), (0, 1, 0, 1)) is None
    world = [(0.0, 0.0, 0.0, 1.0)] * 33
    world[23] = (0, 1, 0, 1)
    world[25] = (0, 0, 0, 1)
    world[27] = (0, -1, 0, 1)
    assert measure(0, "knee_flexion_extension", REF, world, world).left == 0
    world[27] = (1, 0, 0, 0.3)
    assert measure(0, "knee_flexion_extension", REF, world, world).left is None


def test_reference_sequences():
    import math

    def frames(left, right):
        for index in range(32):
            world = [(0.0, 0.0, 0.0, 1.0)] * 33
            for hip, elbow, degrees in ((23, 13, left(index)), (24, 14, right(index))):
                world[hip] = (0, 1, 0, 1)
                radians = math.radians(degrees)
                world[elbow] = (math.sin(radians), math.cos(radians), 0, 1)
            yield measure(index / 8, "lateral_arm_raise", REF, world, world)

    _, rom, intervals = summarize(list(frames(lambda i: i * 3, lambda i: i * 3)), REF, 8, 4)
    assert rom == {"left": 93, "right": 93}
    assert not intervals

    _, rom, intervals = summarize(list(frames(lambda i: i * 3, lambda i: i)), REF, 8, 4)
    assert rom["right"] == 31
    assert {(item.kind, item.alert) for item in intervals} == {
        ("reduced_rom", True),
        ("asymmetry", True),
    }

    coverage, rom, intervals = summarize(
        [measure(i / 8, "lateral_arm_raise", REF, [], []) for i in range(32)], REF, 8, 4
    )
    assert coverage == {"left": 0, "right": 0}
    assert rom == {"left": None, "right": None}
    assert [(item.kind, item.alert) for item in intervals] == [("low_confidence", False)]
