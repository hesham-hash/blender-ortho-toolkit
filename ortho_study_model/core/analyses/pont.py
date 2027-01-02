# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Pont's analysis: arch widths predicted from the sum of the upper
incisors (SI). No bpy.

CPV = SI x 100 / 80 (calculated premolar value)
CMV = SI x 100 / 64 (calculated molar value)
MPV and MMV are measured (MMV = the posterior arch width landmarks)."""
from ..measuring import distance_3d
from . import shared
from .fmt import TIMES, mm, one
from .parts import CYAN, ORANGE, Compare, Line, Measurement, Photo, Point, Value

NAME = "pont"
LABEL = "Pont"
TITLE = "Pont's analysis"
SUMMARY_NAME = "Pont"
SOURCE = "Pont 1909"  # docs/methods.md

POINTS = shared.contacts("upper", (1, 2)) + (          # also used by Linder-Harth
    Point("ur4.mpv", "upper", "Distal pit of UR4 (Pont's MPV)",
          lambda arch: arch.on_tooth("UR4", 0.7, inward=1.0), "Pont"),
    Point("ul4.mpv", "upper", "Distal pit of UL4 (Pont's MPV)",
          lambda arch: arch.on_tooth("UL4", 0.7, inward=1.0), "Pont"),
) + shared.POSTERIOR_ARCH_WIDTH_POINTS

MEASUREMENTS = (                                       # also used by Linder-Harth
    Measurement("upper", "MPV", distance_3d, ("ur4.mpv", "ul4.mpv")),
    # NOTE (kept on purpose): same landmarks as "Posterior arch width" (Korkhaus).
    Measurement("upper", "MMV", distance_3d,
                ("posteriorarchwidth.right", "posteriorarchwidth.left")),
)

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


VALUES = (
    shared.SI_VALUE,
    Value("Pont_calculated_premolar_width", "upper", "mm", ("CPV",)),
    Value("Pont_calculated_molar_width", "upper", "mm", ("CMV",)),
)


# The next functions are also used by Linder-Harth: same layout, other indices.
def expansion_section(r, premolar_index, molar_index):
    bullets = []
    for key in ("premolar", "molar"):
        text = r[key]
        if r[key + "_amount"] is not None:       # on a second line
            text += (f"\nAmount of expansion needed in {key} region = "
                     f"{mm(one(r[key + '_amount']))}")
        bullets.append(text)
    return [
        ("label", "Measurements"),
        ("lines", [f"SI = {mm(one(r['SI']))}    (Sum of incisors)",
                   f"MPV = {mm(one(r['MPV']))}    (Measured premolar value)",
                   f"MMV = {mm(one(r['MMV']))}    (Measured molar value)"]),
        ("label", "Calculations"),
        ("lines", [f"CPV = SI {TIMES} 100 / {premolar_index} = {one(r['SI'])} {TIMES} 100 / "
                   f"{premolar_index} = {mm(one(r['CPV']))}    (Calculated premolar value)",
                   f"CMV = SI {TIMES} 100 / {molar_index} = {one(r['SI'])} {TIMES} 100 / "
                   f"{molar_index} = {mm(one(r['CMV']))}    (Calculated molar value)"]),
        ("label", "Inference"),
        ("bullets", bullets),
    ]


def expansion_rows(r):
    rows = []
    for key, measured, calculated in (("premolar", "MPV", "CPV"), ("molar", "MMV", "CMV")):
        text = r[key]
        if r[key + "_amount"] is not None:
            text += f"\nExpansion needed = {mm(one(r[key + '_amount']))}"
        rows.append((f"{measured} = {mm(one(r[measured]))}, {calculated} = {mm(one(r[calculated]))}",
                     text))
    return rows


def expansion_photo(name):
    return Photo(f"{name}_upper.png", name, "upper",
                 (Line("upper MMV", "mmv", "MMV", "in"), Line("upper MPV", "mpv", "MPV", "in"))
                 + shared.width_lines("upper", (1, 2)))


def section(r, values):
    return expansion_section(r, PREMOLAR_INDEX, MOLAR_INDEX)


def summary(r):
    return [(f"SI = {mm(one(r['SI']))}", "")] + expansion_rows(r)


LINE_KINDS = {
    **shared.WIDTH_KIND,
    "mpv": ("MPV, measured premolar value", CYAN, 1),
    "mmv": ("MMV, measured molar value", ORANGE, 1),
}

PHOTOS = (expansion_photo(NAME),)

COMPARE = Compare("value")
