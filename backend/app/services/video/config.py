import json
import os

from app.schemas.video import Exercise, Reference, Side, UnilateralReference

DEFAULTS: dict[Exercise, dict[str, float]] = {
    "lateral_arm_raise": {"minimum_rom": 70, "max_asymmetry": 20},
    "knee_flexion_extension": {"minimum_rom": 55, "max_asymmetry": 18},
}


def references() -> dict[Exercise, Reference]:
    overrides = json.loads(os.getenv("VIDEO_REFERENCES") or "{}")
    if not isinstance(overrides, dict) or overrides.keys() - DEFAULTS.keys():
        raise ValueError("VIDEO_REFERENCES deve conter apenas exercícios conhecidos.")
    return {
        exercise: Reference.model_validate({**values, **overrides.get(exercise, {})})
        for exercise, values in DEFAULTS.items()
    }


def unilateral_references() -> dict[tuple[Exercise, Side], UnilateralReference]:
    overrides = json.loads(os.getenv("VIDEO_UNILATERAL_REFERENCES") or "{}")
    if not isinstance(overrides, dict) or overrides.keys() - DEFAULTS.keys():
        raise ValueError("VIDEO_UNILATERAL_REFERENCES deve conter apenas exercícios conhecidos.")
    patterns = {}
    sides: tuple[Side, Side] = ("left", "right")
    for exercise in DEFAULTS:
        selected = overrides.get(exercise, {})
        if not isinstance(selected, dict) or selected.keys() - set(sides):
            raise ValueError("Referências unilaterais devem ser separadas por lado.")
        for side in sides:
            patterns[exercise, side] = UnilateralReference.model_validate(selected.get(side, {}))
    return patterns
