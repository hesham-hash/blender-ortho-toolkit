# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pont's analysis: arch widths predicted from the sum of the upper
incisors (SI). No bpy.

CPV = SI x 100 / 80 (calculated premolar value)
CMV = SI x 100 / 64 (calculated molar value)
MPV and MMV are measured (MMV = the posterior arch width landmarks).

Source: Pont 1909 (docs/methods.md)."""
from . import shared

NAME = "pont"

PREMOLAR_INDEX = 80
MOLAR_INDEX = 64


def expansion(mpv, cpv, mmv, cmv):
    """Conclusions and amounts of expansion. Also used by Linder-Harth.
    An amount is None when no expansion is indicated."""
    if mpv < cpv:
        premolar = "MPV < CPV: Expansion is indicated in premolar region"
        premolar_amount = cpv - mpv
    else:
        premolar = "MPV > CPV: Expansion is NOT indicated in premolar region"
        premolar_amount = None
    if mmv < cmv:
        molar = "MMV < CMV: Expansion is indicated in molar region"
        molar_amount = cmv - mmv
    else:
        molar = "MMV > CMV: Expansion is NOT indicated in molar region"
        molar_amount = None
    return {"premolar": premolar, "molar": molar,
            "premolar_amount": premolar_amount, "molar_amount": molar_amount}


def calculate(v):
    si = shared.sum_upper_incisors(v)
    mpv = v.value("upper", "MPV")
    mmv = v.value("upper", "MMV")
    cpv = si * 100 / PREMOLAR_INDEX
    cmv = si * 100 / MOLAR_INDEX
    return {"SI": si, "MPV": mpv, "MMV": mmv, "CPV": cpv, "CMV": cmv,
            **expansion(mpv, cpv, mmv, cmv)}
