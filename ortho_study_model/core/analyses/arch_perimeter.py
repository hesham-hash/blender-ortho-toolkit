# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Arch perimeter analysis: space available (arch perimeter curve) minus
space required (sum of the widths from second premolar to second premolar).
No bpy."""
from ..measuring import get_curve_length
from ..arch_form import middle
from . import shared
from .fmt import fixed_two, mm, signed_two, teeth_row, widths_row
from .parts import PINK, Compare, Curve, Line, Measurement, Photo, Value

NAME = "arch_perimeter"
LABEL = "Arch perimeter"
TITLE = "Arch perimeter analysis"
SUMMARY_NAME = "Arch perimeter analysis"
SOURCE = "Nance 1947, Carey 1949"  # docs/methods.md


def _curve_place(u):
    """Five control points, as in hand-drawn curves: right first molar's
    mesial contact, right canine, midline between the central incisors, left
    canine, left first molar's mesial contact. The perimeter is the length of
    the curve Blender evaluates through them."""
    def place(arch):
        return [
            arch.mesial(f"{u}R6"),
            middle(arch.mesial(f"{u}R3"), arch.distal(f"{u}R3")),
            middle(arch.mesial(f"{u}R1"), arch.mesial(f"{u}L1")),
            middle(arch.mesial(f"{u}L3"), arch.distal(f"{u}L3")),
            arch.mesial(f"{u}L6"),
        ]
    return place


CURVES = (
    Curve("upperarchperimeter", "upper",
          "Upper arch perimeter curve (Space available): edit its points in Edit Mode",
          _curve_place("U"), "Upper"),
    Curve("lowerarchperimeter", "lower",
          "Lower arch perimeter curve (Space available): edit its points in Edit Mode",
          _curve_place("L"), "Lower"),
)
POINTS = shared.contacts("upper", (1, 2, 3, 4, 5)) + shared.contacts("lower", (1, 2, 3, 4, 5))

MEASUREMENTS = (
    Measurement("upper", "Space available", get_curve_length, ("upperarchperimeter",),
                group="upper_perimeter"),
    Measurement("lower", "Space available", get_curve_length, ("lowerarchperimeter",),
                group="lower_perimeter"),
)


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


VALUES = (
    Value("arch_perimeter_required", "upper", "mm", ("upper_required",)),
    Value("arch_perimeter_discrepancy", "upper", "mm", ("upper_discrepancy",)),
    Value("arch_perimeter_required", "lower", "mm", ("lower_required",)),
    Value("arch_perimeter_discrepancy", "lower", "mm", ("lower_discrepancy",)),
)


def section(r, values):
    upper, lower = teeth_row("upper"), teeth_row("lower")
    blocks = [
        ("label", "Measurements"),
        ("table", {"rows": [upper, widths_row(values, upper), lower, widths_row(values, lower)],
                   "shaded": [0, 2]}),
        ("lines", [f"Upper arch perimeter = Space available = {mm(fixed_two(r['upper_available']))}",
                   f"Lower arch perimeter = Space available = {mm(fixed_two(r['lower_available']))}"]),
        ("label", "Calculations"),
    ]
    for arch, available, required, discrepancy in (
            ("Upper", "upper_available", "upper_required", "upper_discrepancy"),
            ("Lower", "lower_available", "lower_required", "lower_discrepancy")):
        blocks.append(("lines", [
            f"{arch} arch:",
            f"    Space required = Total tooth material (TTM) = {mm(fixed_two(r[required]))}",
            f"    Discrepancy = Space available - Space required = {fixed_two(r[available])} - "
            f"{fixed_two(r[required])} = {mm(signed_two(r[discrepancy]))}",
        ]))
    blocks += [("label", "Inference"), ("bullets", [r["upper_inference"], r["lower_inference"]])]
    return blocks


def summary(r):
    return [(f"U: {mm(signed_two(r['upper_discrepancy']))}", r["upper_inference"]),
            (f"L: {mm(signed_two(r['lower_discrepancy']))}", r["lower_inference"])]


# Thickness 2 = twice as wide: the arch perimeter runs under the tooth
# widths, so it stays visible on both sides of them.
LINE_KINDS = {**shared.WIDTH_KIND, "perimeter": ("Arch perimeter", PINK, 2)}


def _photos(jaw):
    """The arch alone, the teeth alone, and both together."""
    arch = (Line(f"{jaw} Space available", "perimeter", "Arch perimeter", "in"),)
    widths = shared.width_lines(jaw, (1, 2, 3, 4, 5))
    return (Photo(f"arch_perimeter_{jaw}_arch.png", NAME, jaw, arch),
            Photo(f"arch_perimeter_{jaw}_widths.png", NAME, jaw, widths),
            Photo(f"arch_perimeter_{jaw}.png", NAME, jaw, arch + widths))


PHOTOS = _photos("upper") + _photos("lower")

COMPARE = Compare("value")
