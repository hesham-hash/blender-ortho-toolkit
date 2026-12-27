# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Quantities that more than one analysis uses, defined once. No bpy.

Teeth are listed right side first, then left, each from the midline
backwards (UR1, UR2, ... UL1, UL2, ...), the order of the YAML report.
sum_md adds them in the order the report itself lists them, so a sum always
has exactly the same last digit.
"""


def teeth(arch, positions):
    """teeth("upper", (1, 2)) -> ["UR1", "UR2", "UL1", "UL2"]."""
    a = "U" if arch == "upper" else "L"
    return [f"{a}{side}{n}" for side in ("R", "L") for n in positions]


UPPER_INCISORS = teeth("upper", (1, 2))            # Pont, Linder-Harth, Korkhaus
LOWER_INCISORS = teeth("lower", (1, 2))            # Tanaka-Johnston
UPPER_6 = teeth("upper", (1, 2, 3))                # Bolton anterior
LOWER_6 = teeth("lower", (1, 2, 3))
UPPER_10 = teeth("upper", (1, 2, 3, 4, 5))         # arch perimeter (space required)
LOWER_10 = teeth("lower", (1, 2, 3, 4, 5))
UPPER_12 = teeth("upper", (1, 2, 3, 4, 5, 6))      # Ashley Howe (TTM), Bolton overall
LOWER_12 = teeth("lower", (1, 2, 3, 4, 5, 6))


def sum_md(v, names):
    """Sum of the mesiodistal widths of the named teeth."""
    total = 0
    for name in sorted(names, key=v.report_order):
        total += v.md(name)
    return total


def sum_upper_incisors(v):
    """SI: UR2 UR1 UL1 UL2."""
    return sum_md(v, UPPER_INCISORS)

