# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Default landmarks for a new case.

"Add Measurement Points" (Analysis tab) adds the landmarks that the chosen
analyses read, at a suggested place, so the user only has to move each one
onto the model instead of creating them by hand. The "Next / Previous"
buttons then walk through them in the order below.

What each point marks and where it starts is in the file of its analysis
(POINTS and CURVES in core/analyses/<name>.py) or, for points of several
analyses, in core/analyses/shared.py. The standard arch they start on is
core/arch_form.py. This file collects them, and says in which collection
they go and in which order they are visited.

Nothing here changes a measurement, and an existing landmark is never moved.
No bpy; coordinates are plain (x, y, z) tuples in the ALIGNED frame.
"""
from .analyses import WITH_BOX, collect
from .analyses.lundstrom import contact_names
from .analyses.shared import CROWN_POINTS, OCCLUSAL_PLANE_POINTS, TOOTH_POINTS
from .arch_form import ArchForm


def _name(item):
    return item.name


# Every landmark: the occlusal plane, the tooth points, then those of the analyses.
POINTS = list({point.name: point for point in (*OCCLUSAL_PLANE_POINTS, *TOOTH_POINTS.values(),
                                               *collect("POINTS", _name))}.values())
CURVES = collect("CURVES", _name)
_LATER = [point for point in POINTS if point.between]         # the Lundström contact points

ALIGN_LANDMARKS = tuple((p.name, p.jaw, p.text) for p in OCCLUSAL_PLANE_POINTS)


# ----------------------------------------------------------------- suggested places
def default_landmarks(anterior=None, right_posterior=None, left_posterior=None):
    """Every landmark of the measurements with its default position, except
    the contact points (contact_points below).

    Returns a list of (name, jaw, description, (x, y, z)).
    jaw = "upper" / "lower" = which cast it goes on.
    The occlusal plane landmarks themselves are included (at the given
    positions, or defaults); curves are listed separately (default_curves).
    """
    arch = ArchForm(anterior, right_posterior, left_posterior)
    return [(p.name, p.jaw, p.text, p.place(arch)) for p in POINTS if not p.between]


def default_curves(anterior=None, right_posterior=None, left_posterior=None):
    """The curves (arch perimeter): (name, jaw, description, [points])."""
    arch = ArchForm(anterior, right_posterior, left_posterior)
    return [(c.name, c.jaw, c.text, c.place(arch)) for c in CURVES]


# ----------------------------------------------------------------- Lundström contact points
# Added in a LAST step, from the tooth points the user has placed.
def contact_point_specs():
    """(name, jaw, description, [tooth point names it starts between]) for
    the 14 contact points, upper arch first."""
    return [(p.name, p.jaw, p.text, list(p.between)) for p in _LATER]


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
MODELS_COLLECTION = "Models"
# (collection, parent collection or None = top level), in the order they are
# made. The collection of a new analysis comes after these, in Upper or Lower.
COLLECTIONS = (
    ("Occlusal Plane", None),
    ("Upper Teeth", "Upper"), ("Korkhaus Upper", "Upper"), ("Ashley Howe", "Upper"),
    ("Pont", "Upper"), ("Upper", None),
    ("Lower Teeth", "Lower"), ("curveofspee", "Lower"), ("Korkhaus Lower", "Lower"),
    ("Lower", None),
    ("overjet", None),
    ("Lundstrom Upper", "Upper"), ("Lundstrom Lower", "Lower"),
)


def _groups():
    """(collection, parent, [names]) for every collection."""
    groups = {name: (name, parent, []) for name, parent in COLLECTIONS}
    for item in POINTS + CURVES:
        jaw = item.jaw.capitalize()
        name = item.collection or f"{_label_of(item)} {jaw}"
        groups.setdefault(name, (name, jaw, []))[2].append(item.name)
    return tuple(groups.values())


def _label_of(item):
    """The label of the first analysis that uses the point or curve."""
    return next(module.LABEL for module in WITH_BOX
                if item in (*module.POINTS, *module.CURVES))


GROUPS = _groups()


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


def _with_crown_points(names):
    """The points of CROWN_POINTS added at their tooth, after its first contact
    point: from there to the other one."""
    out = []
    for name in names:
        out.append(name)
        tooth, _, end = name.partition("_")
        first = "distal" if tooth[1:2] == "R" else "mesial"
        if end == first:
            crown = [point for point in CROWN_POINTS if point.startswith(tooth + "_")]
            # the marginal ridges on either side of the others
            crown.sort(key=lambda point: 1 if "ridge" not in point else 0 if first in point else 2)
            out += crown
    return out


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
    return _with_crown_points(names)


MEASUREMENT_WALK = (
    _arch_walk("upper") + _arch_walk("lower")
    + ["curveofspee.right.3", "curveofspee.right.2", "curveofspee.right.1",
       "curveofspee.left.1", "curveofspee.left.2", "curveofspee.left.3",
       "overjet.upper", "overjet.lower", "overbite.lower"]
    # v0.12.1: the Lundström contact points are added last, so they come last
    + contact_names("upper") + contact_names("lower")
)
# The points of a new analysis come after all of these, in the order of its file.
MEASUREMENT_WALK += [item.name for item in POINTS + CURVES
                     if item.name not in ALIGN_WALK + MEASUREMENT_WALK]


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
