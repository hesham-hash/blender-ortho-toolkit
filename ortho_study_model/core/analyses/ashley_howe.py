# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ashley Howe's analysis. No bpy.

TTM (total tooth material) = sum of the upper widths from first molar to
first molar. PMD = first premolar to first premolar (buccal cusp tips).
PMBAW = premolar basal arch width (canine fossa to canine fossa)."""
from ..measuring import distance_3d
from . import shared
from .fmt import IMPLIES, TIMES, mm, one
from .parts import CYAN, ORANGE, Compare, Line, Measurement, Photo, Point, Value

NAME = "ashley_howe"
LABEL = "Ashley Howe"
TITLE = "Ashley Howe's analysis"
SUMMARY_NAME = "Ashley Howe"
SOURCE = "Howes 1947"  # docs/methods.md

POINTS = shared.contacts("upper", (1, 2, 3, 4, 5, 6)) + (
    Point("pmbawr", "upper", "PMBAW (right): canine fossa (Ashley Howe)",
          lambda arch: arch.centre("UR4", inward=-5.0, up=8.0), "Ashley Howe"),
    Point("pmbawl", "upper", "PMBAW (left): canine fossa (Ashley Howe)",
          lambda arch: arch.centre("UL4", inward=-5.0, up=8.0), "Ashley Howe"),
    Point("ur4.pmd", "upper", "Buccal cusp tip of UR4 (Ashley Howe PMD)",
          lambda arch: arch.centre("UR4", inward=-2.0), "Ashley Howe"),
    Point("ul4.pmd", "upper", "Buccal cusp tip of UL4 (Ashley Howe PMD)",
          lambda arch: arch.centre("UL4", inward=-2.0), "Ashley Howe"),
)

MEASUREMENTS = (
    Measurement("upper", "PMD", distance_3d, ("ur4.pmd", "ul4.pmd")),
    Measurement("upper", "PMBAW", distance_3d, ("pmbawr", "pmbawl")),
)


def calculate(v):
    ttm = shared.sum_md(v, shared.UPPER_12)
    pmbaw = v.value("upper", "PMBAW")
    pmd = v.value("upper", "PMD")

    if pmbaw > pmd:
        expansion_sign, expansion = ">", "Expansion is possible"
    else:
        expansion_sign, expansion = "<", "Expansion is not possible"

    pmbaw_percent = (pmbaw / ttm) * 100
    if pmbaw_percent <= 37:
        extraction_sign, extraction = "<37", "Extraction is indicated"
    elif pmbaw_percent >= 44:
        extraction_sign, extraction = ">44", "Non extraction if other factors are favorable"
    else:
        extraction_sign, extraction = ">37 & <44", "Borderline case"

    return {"TTM": ttm, "PMBAW": pmbaw, "PMD": pmd, "PMBAW_percent": pmbaw_percent,
            "expansion_sign": expansion_sign, "expansion": expansion,
            "extraction_sign": extraction_sign, "extraction": extraction}


VALUES = (Value("Howes_PMBAW_percent", "upper", "%", ("PMBAW_percent",)),)


def section(r, values):
    return [
        ("label", "Measurements"),
        ("bullets", [f"PMD = {mm(one(r['PMD']))}", f"PMBAW = {mm(one(r['PMBAW']))}"]),
        ("label", "Calculations"),
        ("lines", [f"PMBAW% = PMBAW {TIMES} 100 / TTM = {one(r['PMBAW'])} {TIMES} 100 / "
                   f"{one(r['TTM'])} = {one(r['PMBAW_percent'])} %"]),
        ("label", "Inference"),
        ("lines", [f"PMBAW {r['expansion_sign']} PMD {IMPLIES} {r['expansion']}",
                   f"PMBAW% = {one(r['PMBAW_percent'])} ({r['extraction_sign']}) "
                   f"{IMPLIES} {r['extraction']}"]),
    ]


def summary(r):
    return [(f"PMD = {mm(one(r['PMD']))}, PMBAW = {mm(one(r['PMBAW']))}",
             f"PMBAW {r['expansion_sign']} PMD {IMPLIES} {r['expansion']}"),
            (f"PMBAW% = {one(r['PMBAW_percent'])} %",
             f"{r['extraction_sign']} {IMPLIES} {r['extraction']}")]


LINE_KINDS = {
    **shared.WIDTH_KIND,
    "pmd": ("PMD, premolar diameter", CYAN, 1),
    "pmbaw": ("PMBAW, premolar basal arch width", ORANGE, 1),
}

PHOTOS = (
    Photo("ashley_howe_upper.png", NAME, "upper",
          (Line("upper PMD", "pmd", "PMD", "in"),)
          + shared.width_lines("upper", (1, 2, 3, 4, 5, 6))),
    Photo("ashley_howe_front.png", NAME, "upper_front", (Line("upper PMBAW", "pmbaw", "PMBAW"),)),
)

COMPARE = Compare("value")
