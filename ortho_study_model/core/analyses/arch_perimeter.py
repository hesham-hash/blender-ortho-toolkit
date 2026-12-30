# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Arch perimeter analysis: space available (arch perimeter curve) minus
space required (sum of the widths from second premolar to second premolar).
No bpy.

Source: Nance 1947, Carey 1949 (docs/methods.md)."""
from . import shared

NAME = "arch_perimeter"


def _inference(discrepancy, arch):
    if discrepancy > 0:
        return f"Spacing in the {arch} arch"
    if discrepancy < -5:
        return f"Severe discrepancy in the {arch} arch"
    if discrepancy < -2.5:
        return f"Moderate discrepancy in the {arch} arch"
    return f"Minimal discrepancy in the {arch} arch"


def calculate(v):
    upper_available = v.value("upper", "Space available")
    lower_available = v.value("lower", "Space available")
    upper_required = shared.sum_md(v, shared.UPPER_10)
    lower_required = shared.sum_md(v, shared.LOWER_10)
    upper_discrepancy = upper_available - upper_required
    lower_discrepancy = lower_available - lower_required
    return {
        "upper_available": upper_available, "lower_available": lower_available,
        "upper_required": upper_required, "lower_required": lower_required,
        "upper_discrepancy": upper_discrepancy, "lower_discrepancy": lower_discrepancy,
        "upper_inference": _inference(upper_discrepancy, "upper"),
        "lower_inference": _inference(lower_discrepancy, "lower"),
    }
