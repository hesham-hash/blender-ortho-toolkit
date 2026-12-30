# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Lundström segmental arch length analysis. No bpy.

Each arch is divided into 6 straight segments of two teeth, first molars
included (12 teeth):

    S1 R6+R5   S2 R4+R3   S3 R2+R1   S4 L1+L2   S5 L3+L4   S6 L5+L6

    space required  = sum of the two mesiodistal widths
    space available = the segment measured on the cast (report value
                      <arch> Lundstrom S1..S6: straight distance between
                      its two contact points)
    difference      = available - required   (+ spacing, - crowding)
    total           = sum of the 6 differences

Each segment shows only its difference. The total is graded with the
thresholds of the arch perimeter analysis. It is NOT the arch perimeter
discrepancy: that one measures the arch curve from first molar mesial to
first molar mesial (10 teeth).

Source: Lundström 1949 (docs/methods.md).
"""
from .arch_perimeter import _inference

NAME = "lundstrom"

# Same as core/landmark_setup.SEGMENTS (kept here too, so the analysis can
# be read on its own; a test checks they agree).
SEGMENTS = (
    ("S1", ("R6", "R5")),
    ("S2", ("R4", "R3")),
    ("S3", ("R2", "R1")),
    ("S4", ("L1", "L2")),
    ("S5", ("L3", "L4")),
    ("S6", ("L5", "L6")),
)


def _arch(v, arch):
    a = "U" if arch == "upper" else "L"
    segments = []
    for segment, teeth in SEGMENTS:
        names = [a + t for t in teeth]
        required = v.md(names[0]) + v.md(names[1])
        available = v.value(arch, "Lundstrom", segment)
        segments.append({"segment": segment, "teeth": names, "required": required,
                         "available": available, "difference": available - required})
    total = sum(s["difference"] for s in segments)
    return {"segments": segments, "total": total, "inference": _inference(total, arch)}


def calculate(v):
    return {"upper": _arch(v, "upper"), "lower": _arch(v, "lower")}
