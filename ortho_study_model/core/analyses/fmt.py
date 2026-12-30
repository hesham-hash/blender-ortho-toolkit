# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Number formatting for the PDF report: str(round(x, n)). So 43.0 stays
"43.0" and an integer typed into the YAML by hand (0) stays "0". No bpy."""


def one(x):
    return str(round(x, 1))


def two(x):
    return str(round(x, 2))


def signed_one(x):
    """Rounded to 1 decimal with a "+" in front of positive numbers."""
    x = round(x, 1)
    return f"+{x}" if x > 0 else str(x)


def fixed_two(x):
    """Always 2 decimals: 17.5 -> "17.50", never "-0.00". The report's
    values have 2 decimals, so available - required = difference adds up
    exactly when printed like this (with 1 decimal, 17.46 - 17.44 showed as
    17.5 - 17.4 = 0.0). Used for tooth widths, arch perimeter and Lundstrom."""
    x = round(x, 2)
    return f"{x + 0.0:.2f}" if x != 0 else "0.00"


def signed_two(x):
    """fixed_two with a "+" in front of positive numbers."""
    text = fixed_two(x)
    return "+" + text if round(x, 2) > 0 else text
