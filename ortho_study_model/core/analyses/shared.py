# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Points and quantities that more than one analysis uses, defined once.
No bpy.

Teeth are listed right side first, then left, each from the midline
backwards (UR1, UR2, ... UL1, UL2, ...), the order of the YAML report.
sum_md adds them in the order the report itself lists them, so a sum always
has exactly the same last digit.
"""
from ..arch_form import middle
from .parts import YELLOW, Line, Point, Value


# ---------------------------------------------------------------- teeth and sums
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


SI_VALUE = Value("sum_upper_incisors", "upper", "mm", ("SI",))      # Pont, Linder-Harth, Korkhaus


# ---------------------------------------------------------------- tooth points
# Their widths (md, fl) are always measured: core/measurements.py.
TOOTH_NAMES = ("central incisor", "lateral incisor", "canine",
               "first premolar", "second premolar", "first molar")


def _points_of(jaw, tooth, where):
    """The points of one tooth."""
    def point(end, marks, place):
        return Point(f"{tooth}_{end}", jaw, f"{tooth}: {where}, {marks}", place,
                     "Upper Teeth" if jaw == "upper" else "Lower Teeth")

    points = [point("mesial", "mesial contact point", lambda arch: arch.mesial(tooth)),
              point("distal", "distal contact point", lambda arch: arch.distal(tooth))]
    if jaw == "lower" and tooth[2] in "12":
        points += [point("facial", "facial point",
                         lambda arch: arch.centre(tooth, inward=-3, up=-4.0)),
                   point("lingual", "lingual point",
                         lambda arch: arch.centre(tooth, inward=3, up=-4.0))]
    return points


TOOTH_POINTS = {
    point.name: point
    for jaw, u in (("upper", "U"), ("lower", "L"))
    for side, word in (("R", "right"), ("L", "left"))
    for n, name in enumerate(TOOTH_NAMES, start=1)
    for point in _points_of(jaw, f"{u}{side}{n}", f"{jaw} {word} {name}")
}


def tooth_points(*names):
    """tooth_points("LR3_mesial", "LR2_distal") -> those Points."""
    return tuple(TOOTH_POINTS[name] for name in names)


def contacts(jaw, positions):
    """Mesial and distal contact points of the teeth:
    contacts("upper", (1, 2)) -> UR1_mesial, UR1_distal, UR2_..., UL1_..."""
    return tooth_points(*(f"{tooth}_{end}" for tooth in teeth(jaw, positions)
                          for end in ("mesial", "distal")))


# ---------------------------------------------------------------- points on the crown
# For the movement of the canines and first molars between timepoints. No width uses them.
def _on_crown(tooth, end, marks, x, y, z, beside=None):
    """A point x mm toward the cheek, y mm in front and z mm above the middle of the
    two contact points of an upper tooth, or above the one named in `beside`."""
    right = 1 if tooth[1] == "R" else -1
    where = TOOTH_POINTS[f"{tooth}_mesial"].text.rsplit(",", 1)[0]

    def place(arch):
        m = arch.mesial(tooth) if beside == "mesial" else middle(arch.mesial(tooth), arch.distal(tooth))
        return m[0] + right * x, m[1] + y, m[2] + z
    return Point(f"{tooth}_{end}", "upper", f"{where}, {marks}", place, "Upper Teeth")


CROWN_POINTS = {point.name: point for side in "RL" for point in (
    _on_crown(f"U{side}3", "cusp_tip", "cusp tip", 0, 0, -4),
    _on_crown(f"U{side}3", "cervical_midpoint", "middle of the facial cervical margin", 2, 1, 6),
    _on_crown(f"U{side}6", "mesiolingual_cusp", "mesiopalatal cusp tip", -3, -3, -3, "mesial"),
    _on_crown(f"U{side}6", "distobuccal_cusp", "distobuccal cusp tip", 3, -7, -3, "mesial"))}


# ---------------------------------------------------------------- points of the palate
# Placed in the case file, on the model of a timepoint: to superimpose, and as the
# reference that does not move.
def _palate(name, text, x, beside, y, z):
    """A point x mm to the patient's right of the midline, y mm in front of the
    contact point `beside`, z mm above the contact points."""
    tooth, end = beside.split("_")

    def place(arch):
        contact = arch.mesial(tooth) if end == "mesial" else arch.distal(tooth)
        return x, contact[1] + y, contact[2] + z
    return Point(name, "upper", text, place)


def _groove(tooth, words):
    right = 1 if tooth[1] == "R" else -1

    def place(arch):
        x, y, z = middle(arch.mesial(tooth), arch.distal(tooth))
        return x - right * 5, y, z + 3
    return Point(f"{tooth}_lingual_groove", "upper",
                 f"Lingual groove, upper {words} first molar", place)


PALATE_POINTS = {point.name: point for point in (
    _palate("rugae.third.right.medial", "3rd ruga right, medial end", 2, "UR4_distal", 0, 12),
    _palate("rugae.third.left.medial", "3rd ruga left, medial end", -2, "UR4_distal", 0, 12),
    _palate("rugae.third.right.lateral", "3rd ruga right, lateral end", 10, "UR4_distal", -2, 9),
    _palate("rugae.third.left.lateral", "3rd ruga left, lateral end", -10, "UR4_distal", -2, 9),
    _palate("rugae.first.right.medial", "1st ruga right, medial end", 2, "UR3_distal", 2, 9),
    _palate("rugae.first.left.medial", "1st ruga left, medial end", -2, "UR3_distal", 2, 9),
    _palate("incisive_papilla", "Incisive papilla", 0, "UR1_mesial", -7, 5),
    _groove("UR6", "right"),
    _groove("UL6", "left"),
    _palate("raphe.anterior", "Mid-palatal raphe, front point", 0, "UR4_distal", 0, 12),
    _palate("raphe.posterior", "Mid-palatal raphe, back point", 0, "UR6_distal", 0, 14),
)}


# ---------------------------------------------------------------- other shared points
# Placed in Setup, before Align. The curve of Spee also reads the first three.
OCCLUSAL_PLANE_POINTS = (
    Point("occlusalplane.anterior", "upper",
          "Occlusal plane, anterior point (between the upper central incisors)",
          lambda arch: arch.anterior, "Occlusal Plane"),
    Point("occlusalplane.right.posterior", "upper",
          "Occlusal plane, right posterior point (upper right first molar)",
          lambda arch: arch.right_posterior, "Occlusal Plane"),
    Point("occlusalplane.left.posterior", "upper",
          "Occlusal plane, left posterior point (upper left first molar)",
          lambda arch: arch.left_posterior, "Occlusal Plane"),
    Point("occlusalplane.superior", "upper",
          "Mid-sagittal point toward the upper model (e.g. on the palatal raphe)",
          lambda arch: (0.0, arch.centre_y, arch.z0 + 15.0), "Occlusal Plane"),
)

POSTERIOR_ARCH_WIDTH_POINTS = (                    # Pont, Linder-Harth, Korkhaus
    Point("posteriorarchwidth.right", "upper",
          "Mesial pit of UR6 (posterior arch width, Pont's MMV, Korkhaus)",
          lambda arch: arch.on_tooth("UR6", 0.3, inward=2.0), "Korkhaus Upper"),
    Point("posteriorarchwidth.left", "upper",
          "Mesial pit of UL6 (posterior arch width, Pont's MMV, Korkhaus)",
          lambda arch: arch.on_tooth("UL6", 0.3, inward=2.0), "Korkhaus Upper"),
)


# ---------------------------------------------------------------- tooth widths on the photos
WIDTH_KIND = {"width": ("Mesiodistal width", YELLOW, 1)}


def width_lines(jaw, positions, kind="width"):
    """The mesiodistal widths, from the right side to the left."""
    u = "U" if jaw == "upper" else "L"
    names = [f"R{n}" for n in reversed(positions)] + [f"L{n}" for n in positions]
    return tuple(Line(f"{u}{name} md", kind) for name in names)
