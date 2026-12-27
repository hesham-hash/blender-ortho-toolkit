# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Linder-Harth's analysis: Pont's method with other indices. No bpy.

CPV = SI x 100 / 85, CMV = SI x 100 / 65. The conclusions compare MPV and
MMV with these values (not with Pont's), in Pont's wording.

Source: Harth 1930, Linder 1931 (docs/methods.md)."""
from . import pont, shared

NAME = "linder_harth"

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
