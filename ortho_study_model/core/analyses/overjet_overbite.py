# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Overjet and overbite. No bpy.
Overbite % = overbite / lower incisor height x 100; deep above one third.
Overjet: > 4 mm increased, < 0 reverse."""
from ..measuring import distance_1d, distance_3d
from . import shared
from .fmt import IMPLIES, TIMES, mm, two
from .parts import CYAN, GREEN, PINK, YELLOW, Compare, Line, Measurement, Photo, Point, Value

NAME = "overjet_overbite"
LABEL = "Overjet and overbite"
TITLE = "Overjet and overbite"
SUMMARY_NAME = "Overjet and overbite"
SOURCE = "limits set by the author"  # docs/methods.md


def _lr1(arch, y=0.0, z=0.0):
    """At the lower right central incisor: y mm in front of its middle, z mm
    above the occlusal plane."""
    x0, y0, _ = arch.centre("LR1")
    return (x0, y0 + y, arch.z0 + z)


# The upper incisal edge is a little (1 mm) below the occlusal plane.
POINTS = (
    Point("overjet.upper", "upper", "Tip of the upper incisor, on its labial surface (overjet)",
          lambda arch: (arch.centre("LR1")[0], arch.y_front + 1.0, arch.z0 - 1.0), "overjet"),
    Point("overjet.lower", "lower",
          "Labial surface of the lower incisor, at the height of overjet.upper "
          "(overjet and overbite)",
          lambda arch: _lr1(arch, y=0.5, z=-1.0), "overjet"),
    Point("overbite.lower", "lower",
          "Incisal tip of the lower incisor, above overjet.lower (overbite)",
          lambda arch: _lr1(arch, z=1.0), "overjet"),
    Point("LR1_incisal_tip", "lower",
          "LR1: lower right central incisor, incisal tip (lower incisor height)",
          lambda arch: _lr1(arch, z=1.0), "Lower Teeth"),
) + shared.tooth_points("LR1_facial")

# Signed (fix 3). In the aligned scene +Y is anterior and +Z is up.
# overjet  = upper incisor point - lower incisor point, front-back:
#            positive = normal, negative = reverse overjet.
# overbite = lower incisal edge (overbite.lower) - point on the lower incisor
#            level with the upper incisal edge (overjet.lower), vertical:
#            positive = overlap, negative = open bite. (Landmark meaning
#            confirmed.)
MEASUREMENTS = (
    Measurement("lower", "overjet", distance_1d, ("overjet.upper", "overjet.lower", "y"),
                label="overjet", group="occlusion"),
    Measurement("lower", "overbite", distance_1d, ("overbite.lower", "overjet.lower", "z"),
                label="overbite", group="occlusion"),
    Measurement("lower", "Lower incisor height", distance_3d, ("LR1_incisal_tip", "LR1_facial"),
                group="lower_teeth"),
)


def calculate(v):
    overjet = v.value("lower", "overjet")
    overbite = v.value("lower", "overbite")
    incisor_height = v.value("lower", "Lower incisor height")
    percent = overbite / incisor_height * 100
    if percent > (1 / 3 * 100):
        overbite_inference = "Deep bite"
    elif overbite >= 2:
        overbite_inference = "Normal bite"
    elif overbite < 0:
        overbite_inference = "Open bite"
    else:
        overbite_inference = "Shallow bite"

    if overjet > 4:
        overjet_inference = "Increased overjet"
    elif overjet < 0:
        overjet_inference = "Reverse overjet"
    else:
        overjet_inference = "Normal overjet"
    return {"overjet": overjet, "overbite": overbite, "incisor_height": incisor_height,
            "overbite_percent": percent,
            "overbite_inference": overbite_inference, "overjet_inference": overjet_inference}


VALUES = (Value("overbite_percent", "", "%", ("overbite_percent",)),)


def section(r, values):
    return [("lines", [
        f"Overjet = {mm(two(r['overjet']))} {IMPLIES} {r['overjet_inference']}",
        f"Overbite in mm = {mm(two(r['overbite']))}",
        f"Overbite percentage = {two(r['overbite'])} / {two(r['incisor_height'])} {TIMES} 100 "
        f"= {two(r['overbite_percent'])} % {IMPLIES} {r['overbite_inference']}",
    ])]


def summary(r):
    return [(f"Overjet: {mm(two(r['overjet']))}", r["overjet_inference"]),
            (f"Overbite: {mm(two(r['overbite']))}, {two(r['overbite_percent'])} %",
             r["overbite_inference"])]


LINE_KINDS = {
    "overjet": ("Overjet", YELLOW, 1),
    "overbite": ("Overbite", CYAN, 1),
    "upper_level": ("Level of overjet.upper", PINK, 0.8),
    "lower_level": ("Level of overbite.lower", GREEN, 0.8),
}

PHOTOS = (
    Photo("overjet_right.png", NAME, "right", (Line("overjet", "overjet"),), close_up=45.0),
    Photo("overbite_right.png", NAME, "right", (Line("overbite", "overbite"),), close_up=45.0,
          levels=(("overjet.upper", "upper_level"), ("overbite.lower", "lower_level"))),
)

COMPARE = Compare("value")
