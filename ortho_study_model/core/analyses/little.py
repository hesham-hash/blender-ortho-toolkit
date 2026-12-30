# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Little's irregularity index: sum of the five contact-point
displacements of the lower anterior teeth. No bpy."""
from ..measuring import distance_2d
from . import shared
from .fmt import IMPLIES, mm, two
from .parts import YELLOW, Compare, Line, Measurement, Photo, Value

NAME = "little"
LABEL = "Little"
TITLE = "Little's irregularity index (LII)"
SUMMARY_NAME = "Little's irregularity index"
SOURCE = "Little 1975"  # docs/methods.md

POINTS = shared.tooth_points(
    "LR3_mesial", "LR2_distal", "LR2_mesial", "LR1_distal", "LR1_mesial",
    "LL1_mesial", "LL1_distal", "LL2_mesial", "LL2_distal", "LL3_mesial")

# Contact point displacements, seen from above.
MEASUREMENTS = (
    Measurement("lower", "R2-R3", distance_2d, ("LR3_mesial", "LR2_distal", "x", "y")),
    Measurement("lower", "R1-R2", distance_2d, ("LR2_mesial", "LR1_distal", "x", "y")),
    Measurement("lower", "L1-R1", distance_2d, ("LR1_mesial", "LL1_mesial", "x", "y")),
    Measurement("lower", "L2-L1", distance_2d, ("LL2_mesial", "LL1_distal", "x", "y")),
    Measurement("lower", "L3-L2", distance_2d, ("LL3_mesial", "LL2_distal", "x", "y")),
)

# The names of the five displacements in the measurements report.
CONTACTS = ("L3-L2", "L2-L1", "L1-R1", "R1-R2", "R2-R3")


def _inference(index):
    if index < 1:
        return "Perfect alignment"
    if index <= 3.5:
        return "Minimal irregularity"
    if index <= 6.5:
        return "Moderate irregularity"
    if index <= 9.5:
        return "Severe irregularity"
    return "Very severe irregularity"


def calculate(v):
    contacts = {key: v.value("lower", key) for key in CONTACTS}
    index = 0
    for key in CONTACTS:
        index += contacts[key]
    return {"contacts": contacts, "index": index, "inference": _inference(index)}


VALUES = (Value("Little_index", "lower", "mm", ("index",)),)

# The columns of the table, right to left.
COLUMNS = (("LR3-LR2", "R2-R3"), ("LR2-LR1", "R1-R2"), ("LR1-LL1", "L1-R1"),
           ("LL1-LL2", "L2-L1"), ("LL2-LL3", "L3-L2"))


def section(r, values):
    return [
        ("label", "Measurements (mm)"),
        ("table", {"rows": [[label for label, _ in COLUMNS],
                            [two(r["contacts"][key]) for _, key in COLUMNS]],
                   "shaded": [0]}),
        ("label", "Calculations & inference"),
        ("lines", [f"Sum of measures = {two(r['index'])} {IMPLIES} {r['inference']}"]),
    ]


def summary(r):
    return [(mm(two(r["index"])), r["inference"])]


LINE_KINDS = {"displacement": ("Contact point displacement", YELLOW, 1)}

PHOTOS = (
    Photo("little_lower.png", NAME, "lower",
          tuple(Line(f"lower {name}", "displacement") for name in CONTACTS), close_up=45.0),
)

COMPARE = Compare("value")
