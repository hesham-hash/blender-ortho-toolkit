# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tanaka-Johnston: estimated widths of the unerupted canine and premolars
from the sum of the lower incisors. No bpy.

Calculated by run_all(), but not shown in the PDF report yet.

Source: Tanaka and Johnston 1974 (docs/methods.md)."""
from . import shared

NAME = "tanaka_johnston"


def calculate(v):
    s = shared.sum_md(v, shared.LOWER_INCISORS)
    return {"sum_lower_incisors": s,
            "estimated_lower": s / 2 + 10.5,
            "estimated_upper": s / 2 + 11}
