# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tooth position: how the chosen upper teeth moved between two timepoints that
are superimposed on the palate. No bpy.

The movement is the rigid move that fits a tooth's points on the first model to
the same points on the later one: Case.tooth_motion() in core/model/case.py.
"""
from ..model.case import Case
from . import shared
from .parts import Compare, Number, Option

NAME = "tooth_position"
LABEL = "Tooth position"
TITLE = "Tooth position"
SOURCE = "Defined for this toolkit"  # docs/methods.md

COMPARE = Compare("position", views=("upper", "upper_right", "upper_left"))

# Only upper teeth: the models are superimposed on the palate.
TEETH = shared.teeth("upper", (1, 2, 3, 4, 5, 6))
OPTIONS = (
    Option("teeth", "Teeth", tuple((tooth, tooth, shared.TOOTH_POINTS[f"{tooth}_mesial"].text
                                    .split(": ")[1].split(",")[0].capitalize()) for tooth in TEETH),
           many=True),
)


def _points(tooth):
    return [f"{tooth}_{end}" for end in ("mesial", "distal", shared.TIP_NAMES[int(tooth[2])][0], "facial")]


POINTS = tuple({**shared.TOOTH_POINTS, **shared.CROWN_POINTS}[name]
               for tooth in TEETH for name in _points(tooth))


def needed(choices):
    return [name for tooth in TEETH if tooth in choices["teeth"] for name in _points(tooth)]


def about(choices):
    return {"movement": {
        "definition": "The rigid movement that fits the points of the tooth on the first model to the "
                      "same points on the later one. Transverse: + = away from the midline. "
                      "Anteroposterior: + = forward. Vertical: + = extrusion. Rotation: + = mesial-in. "
                      "Tipping: + = crown tipped mesially",
        "source": SOURCE}}


# (name in the tables, unit, where it is in the result of tooth_motion)
RESULTS = (
    ("tooth_transverse_movement", "mm", lambda r: r["movement"]["transverse"]),
    ("tooth_anteroposterior_movement", "mm", lambda r: r["movement"]["anteroposterior"]),
    ("tooth_vertical_movement", "mm", lambda r: r["movement"]["vertical"]),
    ("tooth_rotation_change", "deg", lambda r: r["rotation_change"]),
    ("tooth_tipping_change", "deg", lambda r: r["tipping_change"]),
    ("tooth_total_rotation", "deg", lambda r: r["rotation"]),
    ("tooth_fit_residual", "mm", lambda r: r["residual"]),
)


def compare(first, later, choices):
    """([Number], [what could not be measured, and why])."""
    pair, problems, case = f"{first.label}->{later.label}", [], None
    if later.superimposed_on == first.label:
        case = Case(stages={first.label: first.model, later.label: later.model})
    else:
        problems.append(f"{pair}: {later.label} is not superimposed on {first.label}")
    numbers = []
    for tooth in (tooth for tooth in TEETH if tooth in choices["teeth"]):
        motion = None
        if case is not None:
            try:
                motion = case.tooth_motion(tooth, first.label, later.label)
            except (LookupError, ValueError) as e:
                problems.append(f"{pair} {tooth}: {str(e).strip(chr(39))}")
        for name, unit, of in RESULTS:
            value = None if motion is None else of(motion)
            if motion is not None and value is None:
                problems.append(f"{pair} {tooth}: {name} needs its mesial, distal, facial and tip points")
            numbers.append(Number(name, "upper", unit, value,
                                  "right" if tooth[1] == "R" else "left", tooth))
    return numbers, problems
