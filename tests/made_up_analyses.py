# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Two made-up analyses, each one file, and a copy of the package that has them.
For tests/test_new_analysis.py and tests/blender/test_new_analysis_in_blender.py."""
import os
import shutil

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MADE_UP = '''
from ..measuring import angle_at_point, distance_3d
from .parts import CYAN, YELLOW, Line, Measurement, Photo, Point, Value

NAME = "made_up"
LABEL = "Made up"
TITLE = "Made-up analysis"
SOURCE = "nobody, only a test"

POINTS = (
    Point("madeup.right", "upper", "Right point", lambda arch: arch.centre("UR3")),
    Point("madeup.left", "upper", "Left point", lambda arch: arch.centre("UL3", inward=2.0)),
    Point("madeup.back", "upper", "Back point", lambda arch: (0.0, arch.centre_y, arch.z0)),
)
MEASUREMENTS = (
    Measurement("upper", "Made-up width", distance_3d, ("madeup.right", "madeup.left")),
    Measurement("upper", "Made-up angle", angle_at_point,
                ("madeup.right", "madeup.back", "madeup.left")),
)


def calculate(v):
    width, angle = v.value("upper", "Made-up width"), v.value("upper", "Made-up angle")
    return {"width": width, "angle": angle, "half": width / 2,
            "inference": "Wide" if width > 30 else "Narrow"}


VALUES = (Value("Made_up_half", "upper", "mm", ("half",)),)


def section(r, values):
    return [("lines", [f"Half of {r['width']} mm = {r['half']} mm => {r['inference']}"])]


def summary(r):
    return [(f"{r['half']} mm", r["inference"])]


LINE_KINDS = {"made_up_width": ("Made-up width", YELLOW, 1),
              "made_up_angle": ("Made-up angle", CYAN, 1)}
PHOTOS = (Photo("made_up_upper.png", NAME, "upper",
                (Line("upper Made-up width", "made_up_width"),
                 Line("upper Made-up angle", "made_up_angle"))),)
'''

# Compares positions, with choices inside it: still only one file.
MADE_UP_POSITION = '''
from .parts import Compare, Number, Option, Point

NAME = "made_up_position"
LABEL = "Made-up position"
TITLE = "Made-up position"
SOURCE = "nobody, only a test"

OPTIONS = (
    Option("sides", "Sides", (("right", "Right", ""), ("left", "Left", "")), many=True),
    Option("axis", "Direction", (("x", "Sideways", ""), ("y", "Forward", "")),
           shown=lambda choices: bool(choices["sides"])),
)
POINTS = (
    Point("moving.right", "upper", "Right point", lambda arch: arch.centre("UR3")),
    Point("moving.left", "upper", "Left point", lambda arch: arch.centre("UL3")),
)
CASE_POINTS = (Point("fixed.back", "upper", "Fixed point", lambda arch: (0.0, arch.centre_y, arch.z0)),)
COMPARE = Compare("position")


def needed(choices):
    return [f"moving.{side}" for side in ("right", "left") if side in choices["sides"]]


def compare(first, later, choices):
    numbers, axis = [], "xy".index(choices["axis"])
    for name in needed(choices):
        a, b = (stage.point(name)[axis] - first.point("fixed.back")[axis] for stage in (first, later))
        side = name.split(".")[1]
        numbers += [Number("made_up_distance", "upper", "mm", a, side, at="first"),
                    Number("made_up_distance", "upper", "mm", b, side, at="later"),
                    Number("made_up_movement", "upper", "mm", b - a, side)]
    return numbers, []
'''


def copy_with(folder, files):
    """A copy of the package in `folder` with more analysis files: {name: text}."""
    package = os.path.join(folder, "ortho_study_model")
    shutil.copytree(os.path.join(REPO, "ortho_study_model"), package,
                    ignore=shutil.ignore_patterns("__pycache__"))
    for name, text in files.items():
        with open(os.path.join(package, "core", "analyses", name), "w", encoding="utf-8") as f:
            f.write(text)
    return package
