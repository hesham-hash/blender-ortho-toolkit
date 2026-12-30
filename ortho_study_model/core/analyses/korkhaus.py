# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Korkhaus: palatal height index and anterior arch length. No bpy."""
from ..arch_form import middle
from ..measuring import distance_3d, get_perpendicular_distance
from . import shared
from .fmt import TIMES, mm, one
from .parts import (GREEN, ORANGE, PALE_BLUE, YELLOW, Compare, Line, Measurement, Photo, Point,
                    Value)

NAME = "korkhaus"
LABEL = "Korkhaus"
TITLE = "Korkhaus"
SUMMARY_NAME = "Korkhaus"
SOURCE = "Korkhaus 1939"  # docs/methods.md

_VAULT = Point("palatalvault", "upper", "Deepest point in the palate (palatal height, Korkhaus)",
               lambda arch: middle(arch.centre("UR6"), arch.centre("UL6"))[:2] + (arch.z0 + 15.0,),
               "Korkhaus Upper")
_ARCH_LENGTH_POINTS = (
    Point("upper.anteriorarchlength.anterior", "upper",
          "Most anterior point of the upper arch, seen from the side (Korkhaus)",
          lambda arch: middle(arch.mesial("UR1"), arch.mesial("UL1")), "Korkhaus Upper"),
    Point("upper.anteriorarchlength.right", "upper",
          "Middle of UR4 (upper anterior arch length, Korkhaus)",
          lambda arch: arch.centre("UR4"), "Korkhaus Upper"),
    Point("upper.anteriorarchlength.left", "upper",
          "Middle of UL4 (upper anterior arch length, Korkhaus)",
          lambda arch: arch.centre("UL4"), "Korkhaus Upper"),
    Point("lower.anteriorarchlength.anterior", "lower",
          "Most anterior point of the lower arch, seen from the side (Korkhaus)",
          lambda arch: middle(arch.mesial("LR1"), arch.mesial("LL1")), "Korkhaus Lower"),
    Point("lower.anteriorarchlength.right", "lower",
          "Distal of LR4 (lower anterior arch length, Korkhaus)",
          lambda arch: arch.distal("LR4"), "Korkhaus Lower"),
    Point("lower.anteriorarchlength.left", "lower",
          "Distal of LL4 (lower anterior arch length, Korkhaus)",
          lambda arch: arch.distal("LL4"), "Korkhaus Lower"),
)
POINTS = (shared.contacts("upper", (1, 2)) + (_VAULT,) + shared.POSTERIOR_ARCH_WIDTH_POINTS
          + _ARCH_LENGTH_POINTS)

MEASUREMENTS = (
    Measurement("upper", "Posterior arch width", distance_3d,
                ("posteriorarchwidth.right", "posteriorarchwidth.left")),
    Measurement("upper", "Available anterior arch length", get_perpendicular_distance,
                ("upper.anteriorarchlength.anterior", "upper.anteriorarchlength.right",
                 "upper.anteriorarchlength.left")),
    Measurement("upper", "Palatal height", get_perpendicular_distance,
                ("palatalvault", "posteriorarchwidth.right", "posteriorarchwidth.left")),
    Measurement("lower", "Available anterior arch length", get_perpendicular_distance,
                ("lower.anteriorarchlength.anterior", "lower.anteriorarchlength.right",
                 "lower.anteriorarchlength.left")),
)

PALATAL_HEIGHT_INDEX_NORM = 42      # %


def _length_inference(available, standard, arch):
    if available > standard:
        return f"Increased {arch} anterior arch length"
    if available < standard:
        return f"Decreased {arch} anterior arch length"
    return f"Standard {arch} anterior arch length"


def calculate(v):
    palatal_height = v.value("upper", "Palatal height")
    posterior_arch_width = v.value("upper", "Posterior arch width")
    index = palatal_height / posterior_arch_width * 100
    if index > PALATAL_HEIGHT_INDEX_NORM:
        palatal = "Increased palatal height index"
    elif index < PALATAL_HEIGHT_INDEX_NORM:
        palatal = "Decreased palatal height index"
    else:
        palatal = "Average palatal height index"

    available_upper = v.value("upper", "Available anterior arch length")
    available_lower = v.value("lower", "Available anterior arch length")
    si = shared.sum_upper_incisors(v)
    standard_upper = (si * 100) / 160
    standard_lower = standard_upper - 2

    return {
        "palatal_height": palatal_height, "posterior_arch_width": posterior_arch_width,
        "palatal_height_index": index, "palatal_inference": palatal,
        "SI": si,
        "available_upper": available_upper, "available_lower": available_lower,
        "standard_upper": standard_upper, "standard_lower": standard_lower,
        "upper_inference": _length_inference(available_upper, standard_upper, "upper"),
        "lower_inference": _length_inference(available_lower, standard_lower, "lower"),
    }


VALUES = (
    shared.SI_VALUE,
    Value("Korkhaus_standard_anterior_arch_length", "upper", "mm", ("standard_upper",)),
    Value("Korkhaus_standard_anterior_arch_length", "lower", "mm", ("standard_lower",)),
    Value("Korkhaus_palatal_height_index", "upper", "%", ("palatal_height_index",)),
)


def section(r, values):
    return [
        ("subheading", "Palatal height"),
        ("label", "Measurements"),
        ("bullets", [f"Palatal height = {mm(one(r['palatal_height']))}",
                     f"Posterior arch width = {mm(one(r['posterior_arch_width']))}"]),
        ("label", "Calculations"),
        ("lines", [f"Palatal height index = Palatal height / Posterior arch width {TIMES} 100 "
                   f"= {one(r['palatal_height'])} / {one(r['posterior_arch_width'])} {TIMES} 100 "
                   f"= {one(r['palatal_height_index'])} %    (N = {PALATAL_HEIGHT_INDEX_NORM} %)"]),
        ("label", "Inference"),
        ("lines", [r["palatal_inference"]]),
        ("subheading", "Anterior dental arch length"),
        ("label", "Measurements"),
        ("lines", [f"Available anterior arch length (upper arch) = {mm(one(r['available_upper']))}",
                   f"Available anterior arch length (lower arch) = {mm(one(r['available_lower']))}",
                   f"Sum of upper incisors = SIu = {mm(one(r['SI']))}"]),
        ("label", "Calculations"),
        ("lines", [f"Standard anterior arch length (upper arch) = Lu = SIu {TIMES} 100 / 160 "
                   f"= {one(r['SI'])} {TIMES} 100 / 160 = {mm(one(r['standard_upper']))}",
                   f"Standard anterior arch length (lower arch) = Ll = Lu - 2 "
                   f"= {one(r['standard_upper'])} - 2 = {mm(one(r['standard_lower']))}"]),
        ("label", "Inference"),
        ("bullets", [r["lower_inference"], r["upper_inference"]]),
    ]


def summary(r):
    return [(f"Palatal height index: {one(r['palatal_height_index'])} %", r["palatal_inference"]),
            ("Anterior arch length", r["lower_inference"]),
            ("", r["upper_inference"])]


LINE_KINDS = {
    "arch_length": ("Anterior arch length", YELLOW, 1),
    "arch_width": ("Posterior arch width", ORANGE, 1),
    "palatal_height": ("Palatal height", GREEN, 1),
    "premolar_line": ("Line between the premolars", PALE_BLUE, 0.6),
}

def _arch_length_photo(jaw):
    return Photo(f"korkhaus_{jaw}.png", NAME, jaw,
                 (Line(f"{jaw} Available anterior arch length", "arch_length", side="in",
                       guides=(("reference", "premolar_line"),)),))


PHOTOS = (
    _arch_length_photo("upper"),
    _arch_length_photo("lower"),
    # the palatal height is measured from the line of the posterior arch width
    Photo("korkhaus_back.png", NAME, "upper_back",
          (Line("upper Posterior arch width", "arch_width"),
           Line("upper Palatal height", "palatal_height")),
          section=("palatalvault", "posteriorarchwidth.right", "posteriorarchwidth.left")),
)

COMPARE = Compare("value")
