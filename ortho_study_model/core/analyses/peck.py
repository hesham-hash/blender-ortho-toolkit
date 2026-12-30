# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Peck and Peck ratio of the lower incisors: MD / FL x 100. No bpy.
Normal: central incisors 88-92 %, lateral incisors 90-95 %."""
from . import shared
from .fmt import IMPLIES, TIMES, one
from .parts import CYAN, Compare, Line, Photo, Value

NAME = "peck"
LABEL = "Peck and Peck"
TITLE = "Peck & Peck ratio"
SUMMARY_NAME = "Peck and Peck ratio"
SOURCE = "Peck and Peck 1972"  # docs/methods.md

POINTS = shared.tooth_points(*(
    f"{tooth}_{end}" for tooth in ("LR1", "LR2", "LL1", "LL2")
    for end in ("mesial", "distal", "facial", "lingual")))

# tooth -> (low, high) normal range in %
NORMS = {1: (88, 92), 2: (90, 95)}


def _inference(index, position):
    low, high = NORMS[position]
    if index > high:
        return "Increased ratio so stripping is possible"
    if index < low:
        return "Decreased ratio so stripping is NOT possible"
    return "Normal ratio"


def _tooth(v, name):
    md, fl = v.md(name), v.fl(name)
    index = md / fl * 100
    return {"md": md, "fl": fl, "index": index, "inference": _inference(index, int(name[2]))}


def calculate(v):
    return {name: _tooth(v, name) for name in ("LR2", "LR1", "LL1", "LL2")}


ORDER = ("LR2", "LR1", "LL1", "LL2")            # right to left

VALUES = tuple(Value("Peck_index", "lower", "%", (tooth, "index"),
                     side="right" if tooth[1] == "R" else "left", tooth=tooth) for tooth in ORDER)


def section(r, values):
    lines = []
    for tooth in ORDER:
        t = r[tooth]
        low, high = NORMS[int(tooth[2])]
        lines.append(f"{tooth} index = MD / FL {TIMES} 100 = {one(t['md'])} / {one(t['fl'])} "
                     f"{TIMES} 100 = {one(t['index'])}    (N = {low}-{high} %) "
                     f"{IMPLIES} {t['inference']}")
    return [("lines", lines)]


def summary(r):
    return [(f"{tooth}: {one(r[tooth]['index'])} %", r[tooth]["inference"]) for tooth in ORDER]


LINE_KINDS = {**shared.WIDTH_KIND, "thickness": ("Faciolingual width", CYAN, 1)}

PHOTOS = (
    Photo("peck_lower.png", NAME, "lower",
          shared.width_lines("lower", (1, 2))
          + tuple(Line(f"{tooth} fl", "thickness", side="in") for tooth in ORDER), close_up=36.0),
)

COMPARE = Compare("value")
