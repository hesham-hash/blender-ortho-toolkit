# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bolton analysis: overall ratio (12 teeth) and anterior ratio (6 teeth),
lower / upper x 100. No bpy.
Norms: overall 91.3 +- 1.91 %, anterior 77.2 +- 1.65 %.

Source: Bolton 1958, 1962 (docs/methods.md)."""
from . import shared

NAME = "bolton"

OVERALL_NORM, OVERALL_SD = 91.3, 1.91
ANTERIOR_NORM, ANTERIOR_SD = 77.2, 1.65


def _ratio(lower, upper, norm, sd, kind):
    """Returns (ratio, excess text, excess in mm rounded to 1 decimal or
    None when the ratio is normal)."""
    ratio = (lower / upper) * 100
    if ratio > norm + sd:            # mandibular excess
        excess = round(lower - (upper * norm) / 100, 1)
        return ratio, "Mandibular excess", excess
    if ratio < norm - sd:            # maxillary excess
        excess = round(upper - (lower * 100) / norm, 1)
        return ratio, "Maxillary excess", excess
    return ratio, f"Normal {kind} ratio", None


def calculate(v):
    upper_12 = shared.sum_md(v, shared.UPPER_12)
    lower_12 = shared.sum_md(v, shared.LOWER_12)
    upper_6 = shared.sum_md(v, shared.UPPER_6)
    lower_6 = shared.sum_md(v, shared.LOWER_6)
    overall, overall_excess, overall_mm = _ratio(
        lower_12, upper_12, OVERALL_NORM, OVERALL_SD, "overall")
    anterior, anterior_excess, anterior_mm = _ratio(
        lower_6, upper_6, ANTERIOR_NORM, ANTERIOR_SD, "anterior")
    return {"upper_12": upper_12, "lower_12": lower_12, "upper_6": upper_6, "lower_6": lower_6,
            "overall_ratio": overall, "overall_excess": overall_excess,
            "overall_excess_mm": overall_mm,
            "anterior_ratio": anterior, "anterior_excess": anterior_excess,
            "anterior_excess_mm": anterior_mm}
