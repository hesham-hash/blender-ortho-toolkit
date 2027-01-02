# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Bolton analysis: overall ratio (12 teeth) and anterior ratio (6 teeth),
lower / upper x 100. No bpy.
Norms: overall 91.3 +- 1.91 %, anterior 77.2 +- 1.65 %."""
from . import shared
from .fmt import PLUS_MINUS, TIMES, mm, one
from .parts import CYAN, YELLOW, Compare, Photo, Value

NAME = "bolton"
LABEL = "Bolton"
TITLE = "Bolton analysis"
SUMMARY_NAME = "Bolton analysis"
SOURCE = "Bolton 1958, 1962"  # docs/methods.md

POINTS = (shared.contacts("upper", (1, 2, 3, 4, 5, 6))
          + shared.contacts("lower", (1, 2, 3, 4, 5, 6)))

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


VALUES = (
    Value("Bolton_overall_ratio", "", "%", ("overall_ratio",)),
    Value("Bolton_anterior_ratio", "", "%", ("anterior_ratio",)),
)


def _conclusion(excess, excess_mm):
    return excess if excess_mm is None else f"{excess} = {mm(excess_mm)}"


def section(r, values):
    blocks = []
    for kind, teeth, norm, sd in (("Overall", 12, "91.3", "1.9"), ("Anterior", 6, "77.2", "1.65")):
        key = kind.lower()
        lower_sum = r["lower_12"] if teeth == 12 else r["lower_6"]
        upper_sum = r["upper_12"] if teeth == 12 else r["upper_6"]
        blocks += [
            ("subheading", f"{kind} ratio"),
            ("label", "Measurements & calculations"),
            ("lines", [f"{kind} ratio = Sum of mand {teeth} / Sum of max {teeth} {TIMES} 100 "
                       f"= {one(lower_sum)} / {one(upper_sum)} {TIMES} 100 "
                       f"= {one(r[key + '_ratio'])} %    (N = {norm} % {PLUS_MINUS} {sd})"]),
            ("label", "Inference"),
            ("lines", [_conclusion(r[key + "_excess"], r[key + "_excess_mm"])]),
        ]
    return blocks


def summary(r):
    return [(f"O: {one(r['overall_ratio'])} %",
             _conclusion(r["overall_excess"], r["overall_excess_mm"])),
            (f"A: {one(r['anterior_ratio'])} %",
             _conclusion(r["anterior_excess"], r["anterior_excess_mm"]))]


LINE_KINDS = {
    "front_teeth": ("Width, anterior 6 teeth", YELLOW, 1),
    "back_teeth": ("Width, other 6 teeth", CYAN, 1),
}


def _photo(jaw):
    return Photo(f"bolton_{jaw}.png", NAME, jaw,
                 shared.width_lines(jaw, (1, 2, 3), "front_teeth")
                 + shared.width_lines(jaw, (4, 5, 6), "back_teeth"))


PHOTOS = (_photo("upper"), _photo("lower"))

COMPARE = Compare("value")
