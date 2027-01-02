# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Linder-Harth's analysis: Pont's method with other indices. No bpy.

CPV = SI x 100 / 85, CMV = SI x 100 / 65. The conclusions compare MPV and
MMV with these values (not with Pont's), in Pont's wording."""
from . import pont, shared
from .parts import Compare, Value

NAME = "linder_harth"
LABEL = "Linder-Harth"
TITLE = "Linder Harth's analysis"
SUMMARY_NAME = "Linder Harth"
SOURCE = "Harth 1930, Linder 1931"  # docs/methods.md

POINTS = pont.POINTS
MEASUREMENTS = pont.MEASUREMENTS

PREMOLAR_INDEX = 85
MOLAR_INDEX = 65


def calculate(v):
    si = shared.sum_upper_incisors(v)
    mpv = v.value("upper", "MPV")
    mmv = v.value("upper", "MMV")
    cpv = si * 100 / PREMOLAR_INDEX
    cmv = si * 100 / MOLAR_INDEX
    return {"SI": si, "MPV": mpv, "MMV": mmv, "CPV": cpv, "CMV": cmv,
            **pont.expansion(mpv, cpv, mmv, cmv)}


VALUES = (
    shared.SI_VALUE,
    Value("Linder_Harth_calculated_premolar_width", "upper", "mm", ("CPV",)),
    Value("Linder_Harth_calculated_molar_width", "upper", "mm", ("CMV",)),
)


def section(r, values):
    return pont.expansion_section(r, PREMOLAR_INDEX, MOLAR_INDEX)


def summary(r):
    return pont.expansion_rows(r)


LINE_KINDS = pont.LINE_KINDS
PHOTOS = (pont.expansion_photo(NAME),)

COMPARE = Compare("value")
