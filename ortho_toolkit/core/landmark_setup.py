# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Default landmarks for a new case.

"Set Up Measurement Points" (Analysis tab) adds every landmark that
Export Dental Measurements reads, at a default place, so the user only has
to move each one onto the model instead of creating them by hand. The
"Next / Previous" buttons then walk through them in the order below.

Nothing here changes a measurement: it only decides WHERE a new landmark
starts. The formulas (core/measurements.py) are not touched, and an
existing landmark is never moved.

How the default places are found (no bpy here; coordinates are plain
(x, y, z) tuples in the ALIGNED frame: +X patient's right, +Y anterior,
+Z toward the upper model, occlusal plane = XY):

1. The three occlusal plane landmarks (placed by the user and used by Align)
   give the arch size: occlusalplane.anterior is at the incisors,
   occlusalplane.right/left.posterior at the first molars.
2. A parabola y = y_front - c * x**2 is fitted through them (one for each
   jaw; the lower one 2.5 mm behind the upper, for the overjet).
3. The contact points are put along it, one average tooth width apart
   (AVERAGE_WIDTHS, textbook means), from the midline backwards.
4. Other points (arch widths, palate, overjet...) are put near their tooth.
tools/landmark_setup.py then moves each point onto the nearest surface of
the upper or lower cast.
"""
import math

# Average mesiodistal crown widths in mm, central incisor to first molar
# (textbook means; only used to spread the default points along the arch).
AVERAGE_WIDTHS = {
    "upper": (8.6, 6.6, 7.6, 7.0, 6.5, 10.2),
    "lower": (5.4, 5.9, 6.9, 7.0, 7.1, 11.2),
}
TOOTH_NAMES = ("central incisor", "lateral incisor", "canine",
               "first premolar", "second premolar", "first molar")

OVERJET_MM = 2.5          # lower arch starts this far behind the upper one
CONTACT_HEIGHT_MM = 2.0   # contact points this far from the occlusal plane, into the crown
CONTACT_GAP_MM = 0.3      # mesial of one tooth / distal of the next: this far apart,
                          # so both empties can be clicked

# Used when the occlusal plane landmarks are missing (aligned scene assumed).
DEFAULT_ANTERIOR = (0.0, 20.0, 0.0)
DEFAULT_POSTERIOR_HALF_WIDTH = 25.0
DEFAULT_ARCH_DEPTH = 28.0

ALIGN_LANDMARKS = (
    ("occlusalplane.anterior", "upper",
     "Occlusal plane, anterior point (between the upper central incisors)"),
    ("occlusalplane.right.posterior", "upper",
     "Occlusal plane, right posterior point (upper right first molar)"),
    ("occlusalplane.left.posterior", "upper",
     "Occlusal plane, left posterior point (upper left first molar)"),
    ("occlusalplane.superior", "upper",
     "Mid-sagittal point toward the upper model (e.g. on the palatal raphe)"),
)

CURVES = (
    ("upperarchperimeter", "upper",
     "Upper arch perimeter curve (Space available): edit its points in Edit Mode"),
    ("lowerarchperimeter", "lower",
     "Lower arch perimeter curve (Space available): edit its points in Edit Mode"),
)


# ----------------------------------------------------------------- arch form
def fit_arch(anterior, right_posterior, left_posterior):
    """(y_front, c) of y = y_front - c * x**2 through the anterior point
    and the mean of the two posterior points (x = half their distance)."""
    half_width = abs(right_posterior[0] - left_posterior[0]) / 2
    depth = anterior[1] - (right_posterior[1] + left_posterior[1]) / 2
    if half_width < 1e-6 or depth <= 0:
        raise ValueError("Occlusal plane landmarks do not form an arch "
                         "(posterior points must be behind the anterior one, on both sides). "
                         "Run Align first.")
    return anterior[1], depth / half_width ** 2


def point_at_arc_length(y_front, c, length, side):
    """(x, y) on the parabola at `length` mm along it from the midline.
    side = +1 (patient's right, +X) or -1 (left)."""
    # Simple numeric walk (0.05 mm steps): readable and more than precise
    # enough for a starting position.
    x, walked, step = 0.0, 0.0, 0.05
    while walked < length:
        dx = min(step, length - walked)
        slope = 2 * c * x
        x += dx / math.sqrt(1 + slope * slope)
        walked += dx
    return side * x, y_front - c * x * x


def inward_normal(c, x):
    """Unit (x, y) normal of the parabola at x, pointing to the inside of the
    arch (lingual / palatal)."""
    # tangent (1, -2cx) -> normals (2cx, 1) or (-2cx, -1); inside = toward -Y
    nx, ny = -2 * c * x, -1.0
    length = math.hypot(nx, ny)
    return nx / length, ny / length


# ----------------------------------------------------------------- the landmarks
def _quadrant(jaw, side):
    return ("U" if jaw == "upper" else "L") + ("R" if side > 0 else "L")


def default_landmarks(anterior=None, right_posterior=None, left_posterior=None):
    """Every landmark of the measurements with its default position.

    Returns a list of (name, jaw, description, (x, y, z)) in the order to
    walk through them. jaw = "upper" / "lower" = which cast it goes on.
    The occlusal plane landmarks themselves are included (at the given
    positions, or defaults); curves are listed separately (default_curves).
    """
    if anterior is None or right_posterior is None or left_posterior is None:
        anterior = DEFAULT_ANTERIOR
        right_posterior = (DEFAULT_POSTERIOR_HALF_WIDTH, DEFAULT_ANTERIOR[1] - DEFAULT_ARCH_DEPTH, 0.0)
        left_posterior = (-DEFAULT_POSTERIOR_HALF_WIDTH, DEFAULT_ANTERIOR[1] - DEFAULT_ARCH_DEPTH, 0.0)
    y_front, c = fit_arch(anterior, right_posterior, left_posterior)
    z0 = anterior[2]
    centre_y = (anterior[1] + (right_posterior[1] + left_posterior[1]) / 2) / 2

    out = []
    align_positions = {
        "occlusalplane.anterior": tuple(anterior),
        "occlusalplane.right.posterior": tuple(right_posterior),
        "occlusalplane.left.posterior": tuple(left_posterior),
        "occlusalplane.superior": (0.0, centre_y, z0 + 15.0),
    }
    for name, jaw, text in ALIGN_LANDMARKS:
        out.append((name, jaw, text, align_positions[name]))

    teeth = {}     # (jaw, side, n) -> dict of positions on the arch
    for jaw in ("upper", "lower"):
        front = y_front if jaw == "upper" else y_front - OVERJET_MM
        z = z0 + CONTACT_HEIGHT_MM if jaw == "upper" else z0 - CONTACT_HEIGHT_MM
        for side in (+1, -1):
            start = 0.0
            for n, width in enumerate(AVERAGE_WIDTHS[jaw], start=1):
                mx, my = point_at_arc_length(front, c, start + CONTACT_GAP_MM / 2, side)
                dx, dy = point_at_arc_length(front, c, start + width - CONTACT_GAP_MM / 2, side)
                cx, cy = point_at_arc_length(front, c, start + width / 2, side)
                teeth[(jaw, side, n)] = {"mesial": (mx, my, z), "distal": (dx, dy, z),
                                         "centre": (cx, cy, z), "front": front,
                                         "start": start, "width": width}
                start += width

    def tooth_points(jaw):
        for side in (+1, -1):
            for n in range(1, 7):
                q = _quadrant(jaw, side)
                t = teeth[(jaw, side, n)]
                where = f"{jaw} {'right' if side > 0 else 'left'} {TOOTH_NAMES[n - 1]}"
                out.append((f"{q}{n}_mesial", jaw, f"{q}{n}: {where}, mesial contact point", t["mesial"]))
                out.append((f"{q}{n}_distal", jaw, f"{q}{n}: {where}, distal contact point", t["distal"]))
                if jaw == "lower" and n in (1, 2):
                    cx, cy, cz = t["centre"]
                    nx, ny = inward_normal(c, cx)
                    out.append((f"{q}{n}_facial", jaw, f"{q}{n}: {where}, facial point",
                                (cx - 3 * nx, cy - 3 * ny, cz - 4.0)))
                    out.append((f"{q}{n}_lingual", jaw, f"{q}{n}: {where}, lingual point",
                                (cx + 3 * nx, cy + 3 * ny, cz - 4.0)))

    def centre(jaw, side, n, inward=0.0, dz=0.0):
        cx, cy, cz = teeth[(jaw, side, n)]["centre"]
        nx, ny = inward_normal(c, cx)
        return (cx + inward * nx, cy + inward * ny, cz + dz)

    def on_tooth(jaw, side, n, fraction, inward=0.0, dz=0.0):
        """Point `fraction` of the way from the tooth's mesial (0) to its
        distal (1) end along the arch, moved `inward` mm lingually."""
        t = teeth[(jaw, side, n)]
        x, y = point_at_arc_length(t["front"], c, t["start"] + fraction * t["width"], side)
        nx, ny = inward_normal(c, x)
        return (x + inward * nx, y + inward * ny, t["centre"][2] + dz)

    def midpoint(p, q):
        return tuple((a + b) / 2 for a, b in zip(p, q))

    # ---- upper
    tooth_points("upper")
    # Descriptions: the clinical definitions; default places follow them.
    upper_named = [
        ("posteriorarchwidth.right", on_tooth("upper", +1, 6, 0.3, inward=2.0),
         "Mesial pit of UR6 (posterior arch width, Pont's MMV, Korkhaus)"),
        ("posteriorarchwidth.left", on_tooth("upper", -1, 6, 0.3, inward=2.0),
         "Mesial pit of UL6 (posterior arch width, Pont's MMV, Korkhaus)"),
        ("ur4.pmd", centre("upper", +1, 4, inward=-2.0),
         "Buccal cusp tip of UR4 (Ashley Howe PMD)"),
        ("ul4.pmd", centre("upper", -1, 4, inward=-2.0),
         "Buccal cusp tip of UL4 (Ashley Howe PMD)"),
        ("ur4.mpv", on_tooth("upper", +1, 4, 0.7, inward=1.0),
         "Distal pit of UR4 (Pont's MPV)"),
        ("ul4.mpv", on_tooth("upper", -1, 4, 0.7, inward=1.0),
         "Distal pit of UL4 (Pont's MPV)"),
        ("pmbawr", centre("upper", +1, 4, inward=-5.0, dz=8.0),
         "PMBAW (right): canine fossa (Ashley Howe)"),
        ("pmbawl", centre("upper", -1, 4, inward=-5.0, dz=8.0),
         "PMBAW (left): canine fossa (Ashley Howe)"),
        ("palatalvault", midpoint(centre("upper", +1, 6), centre("upper", -1, 6))[:2] + (z0 + 15.0,),
         "Deepest point in the palate (palatal height, Korkhaus)"),
        ("upper.anteriorarchlength.anterior",
         midpoint(teeth[("upper", +1, 1)]["mesial"], teeth[("upper", -1, 1)]["mesial"]),
         "Most anterior point of the upper arch, seen from the side (Korkhaus)"),
        ("upper.anteriorarchlength.right", centre("upper", +1, 4),
         "Middle of UR4 (upper anterior arch length, Korkhaus)"),
        ("upper.anteriorarchlength.left", centre("upper", -1, 4),
         "Middle of UL4 (upper anterior arch length, Korkhaus)"),
    ]
    out += [(name, "upper", text, pos) for name, pos, text in upper_named]

    # ---- lower
    tooth_points("lower")
    lr1 = teeth[("lower", +1, 1)]["centre"]
    upper_edge_z = z0 - 1.0          # upper incisal edge, a little below the plane
    lower_named = [
        ("overjet.upper", (lr1[0], y_front + 1.0, upper_edge_z),
         "Tip of the upper incisor, on its labial surface (overjet)"),
        ("overjet.lower", (lr1[0], lr1[1] + 0.5, upper_edge_z),
         "Labial surface of the lower incisor, at the height of overjet.upper "
         "(overjet and overbite)"),
        ("overbite.lower", (lr1[0], lr1[1], z0 + 1.0),
         "Incisal tip of the lower incisor, above overjet.lower (overbite)"),
        ("LR1_incisal_tip", (lr1[0], lr1[1], z0 + 1.0),
         "LR1: lower right central incisor, incisal tip (lower incisor height)"),
        ("lower.anteriorarchlength.anterior",
         midpoint(teeth[("lower", +1, 1)]["mesial"], teeth[("lower", -1, 1)]["mesial"]),
         "Most anterior point of the lower arch, seen from the side (Korkhaus)"),
        ("lower.anteriorarchlength.right", teeth[("lower", +1, 4)]["distal"],
         "Distal of LR4 (lower anterior arch length, Korkhaus)"),
        ("lower.anteriorarchlength.left", teeth[("lower", -1, 4)]["distal"],
         "Distal of LL4 (lower anterior arch length, Korkhaus)"),
    ]
    for side, word in ((+1, "right"), (-1, "left")):
        for i, n in enumerate((4, 5, 6), start=1):
            lower_named.append((f"curveofspee.{word}.{i}", centre("lower", side, n, dz=CONTACT_HEIGHT_MM),
                                f"Curve of Spee, {word} point {i} (usually the "
                                f"{TOOTH_NAMES[n - 1]} buccal cusp tip)"))
    # overjet.upper is on the upper incisor: it goes on the upper cast
    out += [(name, "upper" if name == "overjet.upper" else "lower", text, pos)
            for name, pos, text in lower_named]
    return out


def default_curves(anterior=None, right_posterior=None, left_posterior=None):
    """The two arch perimeter curves: (name, jaw, description, [5 points]).

    v0.12.1: five control points, as in hand-drawn curves: right first
    molar's mesial contact, right canine, midline between the central
    incisors, left canine, left first molar's mesial contact. The perimeter
    is still the length of the curve Blender evaluates through them."""
    points = {name: pos for name, _, _, pos in
              default_landmarks(anterior, right_posterior, left_posterior)}

    def middle(p, q):
        return tuple((a + b) / 2 for a, b in zip(p, q))

    out = []
    for (name, jaw, text), u in zip(CURVES, ("U", "L")):
        five = [
            points[f"{u}R6_mesial"],
            middle(points[f"{u}R3_mesial"], points[f"{u}R3_distal"]),
            middle(points[f"{u}R1_mesial"], points[f"{u}L1_mesial"]),
            middle(points[f"{u}L3_mesial"], points[f"{u}L3_distal"]),
            points[f"{u}L6_mesial"],
        ]
        out.append((name, jaw, text, five))
    return out


# ----------------------------------------------------------------- Lundström contact points
# v0.12.1 (segmental arch length analysis,
# Lundström: 7 contact points per arch bound the 6 straight two-tooth
# segments S1 (R6+R5) ... S6 (L5+L6). They are added in
# a LAST step, after the user has placed the tooth points, at the middle of
# the two tooth points that meet there; the user then moves them where they would
# put the divider (crowded or blocked-out teeth).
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

# Segment -> (its two teeth, without U/L), right first molar round to the left one.
# Segment k runs from contact k-1 to contact k (CONTACTS order).
SEGMENTS = (
    ("S1", ("R6", "R5")),
    ("S2", ("R4", "R3")),
    ("S3", ("R2", "R1")),
    ("S4", ("L1", "L2")),
    ("S5", ("L3", "L4")),
    ("S6", ("L5", "L6")),
)


def contact_name(jaw, key):
    """contact_name("upper", "r5r4") -> "upper.contact.r5r4"."""
    return f"{jaw}.contact.{key}"


def contact_names(jaw):
    """The 7 contact point names of one arch, right molar to left molar."""
    return [contact_name(jaw, key) for key, _, _ in CONTACTS]


def segment_ends(jaw):
    """[(segment, (start contact, end contact)), ...] for one arch."""
    names = contact_names(jaw)
    return [(seg, (names[i], names[i + 1])) for i, (seg, _) in enumerate(SEGMENTS)]


def contact_point_specs():
    """(name, jaw, description, [tooth point names it starts between]) for
    the 14 contact points, upper arch first."""
    out = []
    for jaw in ("upper", "lower"):
        u = "U" if jaw == "upper" else "L"
        for key, between, where in CONTACTS:
            text = f"Lundström segments: {jaw} {where}"
            out.append((contact_name(jaw, key), jaw, text, [u + b for b in between]))
    return out


def contact_points(locations):
    """Starting places of the contact points from the tooth points already
    placed: the middle of the two tooth points (or the one tooth point, at
    the first molars). `locations` maps a point name to (x, y, z).

    Returns (items, missing): items = [(name, jaw, description, (x, y, z))]
    for every contact point whose tooth points exist; missing = the tooth
    point names that are not in `locations` (sorted)."""
    items, missing = [], set()
    for name, jaw, text, between in contact_point_specs():
        absent = [b for b in between if b not in locations]
        if absent:
            missing.update(absent)
            continue
        points = [locations[b] for b in between]
        pos = tuple(sum(p[i] for p in points) / len(points) for i in range(3))
        items.append((name, jaw, text, pos))
    return items, sorted(missing)


# ----------------------------------------------------------------- collections
# v0.12.1: the same collections as in earlier case files, so new points land
# next to the old ones:
#   Occlusal Plane            the 4 align points
#   Upper                     upperarchperimeter (the curve itself)
#     Upper Teeth, Korkhaus Upper, Ashley Howe, Pont
#   Lower                     lowerarchperimeter
#     Lower Teeth, curveofspee, Korkhaus Lower
#   ("Korkhaus Upper" / "Korkhaus Lower"; older files had
#   "Korkhaus" / "Kokhaus" because Blender needs two different names)
#   overjet
#   Models                    the original scans (Import Models)
# (Previous / Next follow the anatomy instead: ALIGN_WALK, MEASUREMENT_WALK.)
JAW_COLLECTIONS = {"upper": "Upper", "lower": "Lower"}
MODELS_COLLECTION = "Models"
ALIGNMENT_COLLECTION = "Occlusal Plane"


def _teeth(prefixes, points):
    return [f"{q}{n}_{p}" for q in prefixes for n in range(1, 7) for p in points]


GROUPS = (
    # (collection, parent collection or None = top level, landmark / curve names)
    (ALIGNMENT_COLLECTION, None, [name for name, _, _ in ALIGN_LANDMARKS]),
    ("Upper Teeth", "Upper", _teeth(("UR", "UL"), ("mesial", "distal"))),
    ("Korkhaus Upper", "Upper", ["palatalvault", "posteriorarchwidth.right", "posteriorarchwidth.left",
                           "upper.anteriorarchlength.anterior", "upper.anteriorarchlength.right",
                           "upper.anteriorarchlength.left"]),
    ("Ashley Howe", "Upper", ["pmbawr", "pmbawl", "ur4.pmd", "ul4.pmd"]),
    ("Pont", "Upper", ["ur4.mpv", "ul4.mpv"]),
    ("Upper", None, ["upperarchperimeter"]),
    ("Lower Teeth", "Lower", _teeth(("LR", "LL"), ("mesial", "distal"))
     + [f"{q}{n}_{p}" for q in ("LR", "LL") for n in (1, 2) for p in ("facial", "lingual")]
     + ["LR1_incisal_tip"]),
    ("curveofspee", "Lower", [f"curveofspee.{s}.{i}" for s in ("right", "left") for i in (1, 2, 3)]),
    ("Korkhaus Lower", "Lower", ["lower.anteriorarchlength.anterior", "lower.anteriorarchlength.right",
                          "lower.anteriorarchlength.left"]),
    ("Lower", None, ["lowerarchperimeter"]),
    ("overjet", None, ["overjet.upper", "overjet.lower", "overbite.lower"]),
    # v0.12.1: Lundström segment ends, added last (Add Contact Points)
    ("Lundstrom Upper", "Upper", contact_names("upper")),
    ("Lundstrom Lower", "Lower", contact_names("lower")),
)


# v0.12.1: Previous / Next follow the anatomy, not the
# collections. Setup: the 4 alignment points. Measurements: each arch from the
# right first molar's distal contact round to the left one's, with every
# point at its tooth; curve of Spee and overjet / overbite points last.
ALIGN_WALK = ["occlusalplane.right.posterior", "occlusalplane.anterior",
              "occlusalplane.left.posterior", "occlusalplane.superior"]

# points that sit at one tooth, visited between its distal and mesial contacts
_AT_TOOTH = {
    "UR6": ["posteriorarchwidth.right"], "UL6": ["posteriorarchwidth.left"],
    "LR2": ["LR2_facial", "LR2_lingual"], "LL2": ["LL2_facial", "LL2_lingual"],
    "LR1": ["LR1_facial", "LR1_lingual", "LR1_incisal_tip"], "LL1": ["LL1_facial", "LL1_lingual"],
}


# The points around the upper first premolars. The right list is the mirror
# image of the left one, because Next goes from the molar to the incisor
# there. To change the order, edit these two lists.
_UPPER_FIRST_PREMOLAR = {
    "UL4": ["pmbawl", "UL4_mesial", "upper.anteriorarchlength.left",
            "ul4.mpv", "UL4_distal", "ul4.pmd"],
    "UR4": ["ur4.pmd", "UR4_distal", "ur4.mpv",
            "upper.anteriorarchlength.right", "UR4_mesial", "pmbawr"],
}


def _arch_walk(jaw):
    u = "U" if jaw == "upper" else "L"
    names = []
    for n in range(6, 0, -1):                       # right side, molar -> incisor
        tooth = f"{u}R{n}"
        if tooth in _UPPER_FIRST_PREMOLAR:
            names += _UPPER_FIRST_PREMOLAR[tooth]
            continue
        if n == 3 and jaw == "lower":               # between 4 and 3
            names.append("lower.anteriorarchlength.right")
        names += [f"{tooth}_distal"] + _AT_TOOTH.get(tooth, []) + [f"{tooth}_mesial"]
    names.append(f"{jaw}.anteriorarchlength.anterior")
    for n in range(1, 7):                           # left side, incisor -> molar
        tooth = f"{u}L{n}"
        if tooth in _UPPER_FIRST_PREMOLAR:
            names += _UPPER_FIRST_PREMOLAR[tooth]
            continue
        names += [f"{tooth}_mesial"] + _AT_TOOTH.get(tooth, []) + [f"{tooth}_distal"]
        if n == 3 and jaw == "lower":
            names.append("lower.anteriorarchlength.left")
    if jaw == "upper":
        names.append("palatalvault")
    names.append(f"{jaw}archperimeter")
    return names


MEASUREMENT_WALK = (
    _arch_walk("upper") + _arch_walk("lower")
    + ["curveofspee.right.3", "curveofspee.right.2", "curveofspee.right.1",
       "curveofspee.left.1", "curveofspee.left.2", "curveofspee.left.3",
       "overjet.upper", "overjet.lower", "overbite.lower"]
    # v0.12.1: the Lundström contact points are added last, so they come last
    + contact_names("upper") + contact_names("lower")
)


def walk_names(walk="MEASURE"):
    """The names Previous / Next visit, in order: walk = "ALIGN" (the 4
    alignment points, Setup) or "MEASURE" (all the others)."""
    return list(ALIGN_WALK if walk == "ALIGN" else MEASUREMENT_WALK)


def collection_of(name):
    """(collection, parent or None) a landmark or curve goes in."""
    for collection, parent, names in GROUPS:
        if name in names:
            return collection, parent
    raise KeyError(f"No collection for landmark '{name}'")
