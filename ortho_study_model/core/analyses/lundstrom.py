# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Lundström segmental arch length analysis. No bpy.

Each arch is divided into 6 straight segments of two teeth, first molars
included (12 teeth):

    S1 R6+R5   S2 R4+R3   S3 R2+R1   S4 L1+L2   S5 L3+L4   S6 L5+L6

    space required  = sum of the two mesiodistal widths
    space available = the segment measured on the cast (report value
                      <arch> Lundstrom S1..S6: straight distance between
                      its two contact points)
    difference      = available - required   (+ spacing, - crowding)
    total           = sum of the 6 differences

Each segment shows only its difference. The total is graded with the
thresholds of the arch perimeter analysis. It is NOT the arch perimeter
discrepancy: that one measures the arch curve from first molar mesial to
first molar mesial (10 teeth)."""
from ..measuring import distance_3d
from . import shared
from .arch_perimeter import _inference
from .fmt import fixed_two, mm, signed_two, teeth_row, widths_row
from .parts import CYAN, PINK, YELLOW, Compare, Line, Measurement, Photo, Point, Value

NAME = "lundstrom"
LABEL = "Lundström segments"
TITLE = "Segmental arch length analysis (Lundström)"
SUMMARY_NAME = "Segmental (Lundström)"
SOURCE = "Lundström 1949"  # docs/methods.md

# Segment -> its two teeth, right first molar round to the left one.
SEGMENTS = (
    ("S1", ("R6", "R5")),
    ("S2", ("R4", "R3")),
    ("S3", ("R2", "R1")),
    ("S4", ("L1", "L2")),
    ("S5", ("L3", "L4")),
    ("S6", ("L5", "L6")),
)


def _arch(v, arch):
    a = "U" if arch == "upper" else "L"
    segments = []
    for segment, teeth in SEGMENTS:
        names = [a + t for t in teeth]
        required = v.md(names[0]) + v.md(names[1])
        available = v.value(arch, "Lundstrom", segment)
        segments.append({"segment": segment, "teeth": names, "required": required,
                         "available": available, "difference": available - required})
    total = sum(s["difference"] for s in segments)
    return {"segments": segments, "total": total, "inference": _inference(total, arch)}


def calculate(v):
    return {"upper": _arch(v, "upper"), "lower": _arch(v, "lower")}


# ---------------------------------------------------------------- the contact points
# 7 contact points per arch bound the 6 segments. They are added in a LAST
# step (the button Add Contact Points), after the user has placed the tooth
# points, at the middle of the two tooth points that meet there; the user then
# moves them where they would put the divider (crowded or blocked-out teeth).
CONTACTS = (
    # (key, the tooth points it starts between (without U/L), where it is)
    ("r6distal", ("R6_distal",), "distal of the right first molar"),
    ("r5r4", ("R5_mesial", "R4_distal"), "contact of the right second and first premolars"),
    ("r3r2", ("R3_mesial", "R2_distal"), "contact of the right canine and lateral incisor"),
    ("midline", ("R1_mesial", "L1_mesial"), "contact of the central incisors (midline)"),
    ("l2l3", ("L2_distal", "L3_mesial"), "contact of the left lateral incisor and canine"),
    ("l4l5", ("L4_distal", "L5_mesial"), "contact of the left first and second premolars"),
    ("l6distal", ("L6_distal",), "distal of the left first molar"),
)


def contact_names(jaw):
    """The 7 contact point names of one arch, right molar to left molar:
    "upper.contact.r6distal", ..."""
    return [f"{jaw}.contact.{key}" for key, _, _ in CONTACTS]


def segment_ends(jaw):
    """[(segment, (start contact, end contact)), ...] for one arch: segment k
    runs from contact k-1 to contact k."""
    names = contact_names(jaw)
    return [(seg, (names[i], names[i + 1])) for i, (seg, _) in enumerate(SEGMENTS)]


def _contact_points(jaw):
    u = "U" if jaw == "upper" else "L"
    return tuple(Point(name, jaw, f"Lundström segments: {jaw} {where}",
                       collection=f"Lundstrom {jaw.capitalize()}",
                       between=tuple(u + b for b in between))
                 for name, (_, between, where) in zip(contact_names(jaw), CONTACTS))


POINTS = (shared.contacts("upper", (1, 2, 3, 4, 5, 6)) + shared.contacts("lower", (1, 2, 3, 4, 5, 6))
          + _contact_points("upper") + _contact_points("lower"))

# Straight 3D distance between the two contact points of a segment, as with a
# divider on the cast. In the YAML file: upper: Lundstrom: S1 ... S6.
MEASUREMENTS = tuple(
    Measurement(jaw, f"Lundstrom.{segment}", distance_3d, ends,
                label=f"{jaw} {segment}", group=f"{jaw}_segments")
    for jaw in ("upper", "lower") for segment, ends in segment_ends(jaw))


# ---------------------------------------------------------------- results
VALUES = tuple(
    value for jaw in ("upper", "lower") for value in (
        *(Value(f"Lundstrom_{segment}_difference", jaw, "mm", (jaw, "segments", i, "difference"),
                side="right" if i < 3 else "left") for i, (segment, _) in enumerate(SEGMENTS)),
        Value("Lundstrom_total", jaw, "mm", (jaw, "total"))))


def section(r, values):
    """Per arch: the teeth and their widths, then per segment its teeth, space
    required, space available and difference, and the discrepancy (their sum)."""
    blocks = []
    for arch, title in (("upper", "Maxillary arch"), ("lower", "Mandibular arch")):
        teeth = teeth_row(arch)
        segments = r[arch]["segments"]
        blocks += [
            ("label", title),
            ("table", {"rows": [teeth, widths_row(values, teeth)], "shaded": [0]}),
            ("table", {"rows": [
                ["Segment"] + [s["segment"] for s in segments],
                ["Teeth"] + ["+".join(s["teeth"]) for s in segments],
                ["Space required"] + [fixed_two(s["required"]) for s in segments],
                ["Space available"] + [fixed_two(s["available"]) for s in segments],
                ["Difference"] + [signed_two(s["difference"]) for s in segments],
            ], "shaded": [0]}),
            ("lines", [f"Discrepancy = sum of the differences = "
                       f"{mm(signed_two(r[arch]['total']))}"]),
        ]
    blocks += [("label", "Inference"),
               ("bullets", [r["upper"]["inference"], r["lower"]["inference"]])]
    return blocks


def summary(r):
    return [(f"U: {mm(signed_two(r['upper']['total']))}", r["upper"]["inference"]),
            (f"L: {mm(signed_two(r['lower']['total']))}", r["lower"]["inference"])]


LINE_KINDS = {
    "segment_odd": ("Segments S1, S3, S5", YELLOW, 2),
    "segment_even": ("Segments S2, S4, S6", CYAN, 2),
    "segment_width": ("Mesiodistal width", PINK, 1),
}


def _photos(jaw):
    """The segments alone, the teeth alone, and both together."""
    segments = tuple(Line(f"{jaw} S{n}", "segment_odd" if n % 2 else "segment_even", f"S{n}", "in")
                     for n in range(1, 7))
    widths = shared.width_lines(jaw, (1, 2, 3, 4, 5, 6), "segment_width")
    return (Photo(f"lundstrom_{jaw}_segments.png", NAME, jaw, segments),
            Photo(f"lundstrom_{jaw}_widths.png", NAME, jaw, widths),
            Photo(f"lundstrom_{jaw}.png", NAME, jaw, segments + widths))


PHOTOS = _photos("upper") + _photos("lower")

COMPARE = Compare("value")
