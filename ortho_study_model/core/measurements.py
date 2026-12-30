# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Study-model measurements: formulas and the tables of what is measured.

Moved unchanged from the old measurements.py. Nothing here touches the
Blender scene. Every measurement reads its landmarks through a `source`
object that has two methods:

    source.location(name)     -> mathutils.Vector, raises KeyError if missing
    source.curve_edges(name)  -> list of (Vector, Vector) edge end points,
                                 raises KeyError if missing

In Blender the source reads the scene (tools/measurements.py).
In the tests it is a plain dict of coordinates.

Values are kept at full precision here and rounded to 2 decimals only
when the report is written (rounded() below; fix 7, v0.5.0).
Units: Blender units (mm).
"""
import datetime

import mathutils

from .landmark_setup import segment_ends


# ----------------------------
# Geometry helpers
# ----------------------------
AXIS_INDEX = {"x": 0, "y": 1, "z": 2}


def get_axis_index(axis):
    axis = axis.lower()
    if axis not in AXIS_INDEX:
        raise ValueError("Axis must be 'x', 'y', or 'z'.")
    return AXIS_INDEX[axis]


def distance_1d(source, name1, name2, axis):
    """SIGNED distance along one axis: name1 minus name2.

    Fix 3 (v0.5.0): before, abs() dropped the sign, so a reverse overjet
    or an open bite came out positive."""
    idx = get_axis_index(axis)
    p1 = source.location(name1)
    p2 = source.location(name2)
    return p1[idx] - p2[idx]


def distance_2d(source, name1, name2, axis1, axis2):
    """Distance in the plane of two axes (e.g. 'x', 'y' = seen from above)."""
    idx1 = get_axis_index(axis1)
    idx2 = get_axis_index(axis2)
    p1 = source.location(name1)
    p2 = source.location(name2)
    v1 = mathutils.Vector((p1[idx1], p1[idx2]))
    v2 = mathutils.Vector((p2[idx1], p2[idx2]))
    return (v1 - v2).length


def distance_3d(source, name1, name2):
    p1 = source.location(name1)
    p2 = source.location(name2)
    return (p1 - p2).length


def get_curve_length(source, curve_name):
    """Sum of the edge lengths of the curve's mesh (arc length)."""
    length = 0.0
    for v1, v2 in source.curve_edges(curve_name):
        length += (v2 - v1).length
    return length


def get_perpendicular_distance(source, point_name, line_a_name, line_b_name):
    """Perpendicular distance from `point` to the line through (line_a, line_b)."""
    a = source.location(point_name)
    b = source.location(line_a_name)
    c = source.location(line_b_name)

    line_vec = c - b
    point_vec = b - a
    cross = line_vec.cross(point_vec)
    return cross.length / line_vec.length


def _occlusal_plane(source):
    """(p1, up) of the occlusal plane, from the three occlusalplane.* landmarks.

    `up` is the unit normal pointing toward the upper model: toward the
    occlusalplane.superior landmark if it exists, otherwise toward world +Z
    (the aligned scene). Fix 4 (v0.5.0): before, the normal's direction
    depended on the landmark layout."""
    p1 = source.location("occlusalplane.right.posterior")
    p2 = source.location("occlusalplane.left.posterior")
    p3 = source.location("occlusalplane.anterior")

    v1 = p2 - p1
    v2 = p3 - p1
    up = v1.cross(v2).normalized()
    try:
        toward_upper = source.location("occlusalplane.superior") - p1
    except KeyError:
        toward_upper = mathutils.Vector((0.0, 0.0, 1.0))
    if up.dot(toward_upper) < 0:
        up = -up
    return p1, up


def _deepest_cusp_depth(source, candidate_names):
    """Depth of the deepest cusp below the occlusal plane, measured
    perpendicular to the plane. Positive = below the plane (toward the
    lower jaw), negative = above it.

    Fix 4 (v0.5.0): before, the cusp was picked by lowest world Z and
    the sign depended on the landmark layout."""
    p1, up = _occlusal_plane(source)
    depths = [(p1 - source.location(n)).dot(up) for n in candidate_names]
    return max(depths)


def curve_of_spee_right(source):
    return _deepest_cusp_depth(source, ["curveofspee.right.1", "curveofspee.right.2", "curveofspee.right.3"])


def curve_of_spee_left(source):
    return _deepest_cusp_depth(source, ["curveofspee.left.1", "curveofspee.left.2", "curveofspee.left.3"])


# ----------------------------
# Tables: what is measured
# Tooth tables: tooth_number -> {measurement_name: (fn, args)}
# ----------------------------
def upper_tooth_config(side_prefix):
    # side_prefix e.g. "ur" or "ul"; landmark names in the new style (fix 15)
    q = side_prefix.upper()
    return {
        n: {"md": (distance_3d, (f"{q}{n}_distal", f"{q}{n}_mesial"))}
        for n in range(1, 7)
    }


def lower_tooth_config(side_prefix):
    q = side_prefix.upper()
    cfg = {}
    for n in range(1, 7):
        measurements = {"md": (distance_3d, (f"{q}{n}_distal", f"{q}{n}_mesial"))}
        if n in (1, 2):
            measurements["fl"] = (distance_3d, (f"{q}{n}_facial", f"{q}{n}_lingual"))
        cfg[n] = measurements
    return cfg


# Named single-value measurements: label -> (fn, args)
UPPER_MEASUREMENTS = {
    "Space available": (get_curve_length, ("upperarchperimeter",)),
    "Posterior arch width": (distance_3d, ("posteriorarchwidth.right", "posteriorarchwidth.left")),
    "PMD": (distance_3d, ("ur4.pmd", "ul4.pmd")),
    "MPV": (distance_3d, ("ur4.mpv", "ul4.mpv")),
    "PMBAW": (distance_3d, ("pmbawr", "pmbawl")),
    # NOTE (kept on purpose): same landmarks as "Posterior arch width".
    "MMV": (distance_3d, ("posteriorarchwidth.right", "posteriorarchwidth.left")),
    "Available anterior arch length": (
        get_perpendicular_distance,
        ("upper.anteriorarchlength.anterior", "upper.anteriorarchlength.right", "upper.anteriorarchlength.left"),
    ),
    "Palatal height": (
        get_perpendicular_distance,
        ("palatalvault", "posteriorarchwidth.right", "posteriorarchwidth.left"),
    ),
}

LOWER_MEASUREMENTS = {
    "Space available": (get_curve_length, ("lowerarchperimeter",)),
    "R2-R3": (distance_2d, ("LR3_mesial", "LR2_distal", "x", "y")),
    "R1-R2": (distance_2d, ("LR2_mesial", "LR1_distal", "x", "y")),
    "L1-R1": (distance_2d, ("LR1_mesial", "LL1_mesial", "x", "y")),
    "L2-L1": (distance_2d, ("LL2_mesial", "LL1_distal", "x", "y")),
    "L3-L2": (distance_2d, ("LL3_mesial", "LL2_distal", "x", "y")),
    # Signed (fix 3). In the aligned scene +Y is anterior and +Z is up.
    # overjet  = upper incisor point - lower incisor point, front-back:
    #            positive = normal, negative = reverse overjet.
    # overbite = lower incisal edge (overbite.lower) - point on the lower incisor
    #            level with the upper incisal edge (overjet.lower), vertical:
    #            positive = overlap, negative = open bite. (Landmark meaning
    #            confirmed.)
    "overjet": (distance_1d, ("overjet.upper", "overjet.lower", "y")),
    "overbite": (distance_1d, ("overbite.lower", "overjet.lower", "z")),
    "Lower incisor height": (distance_3d, ("LR1_incisal_tip", "LR1_facial")),
    "Available anterior arch length": (
        get_perpendicular_distance,
        ("lower.anteriorarchlength.anterior", "lower.anteriorarchlength.right", "lower.anteriorarchlength.left"),
    ),
    # Dotted label -> nested output: lower["curveofspee"]["r"] / ["l"]
    "curveofspee.r": (curve_of_spee_right, ()),
    "curveofspee.l": (curve_of_spee_left, ()),
}




def lundstrom_measurements(jaw):
    """v0.12.1, Lundström segmental analysis:
    space available in each of the 6 two-tooth segments = straight 3D
    distance between its two contact points, as with a divider on the cast.
    Nested output: upper["Lundstrom"]["S1"] ... ["S6"]."""
    return {f"Lundstrom.{seg}": (distance_3d, ends) for seg, ends in segment_ends(jaw)}


# Measured after everything else, so on an older case file without the
# contact points their "missing" messages come after the others.
UPPER_LUNDSTROM = lundstrom_measurements("upper")
LOWER_LUNDSTROM = lundstrom_measurements("lower")


# ----------------------------
# Evaluating the tables
# ----------------------------
def build_teeth_section(source, tooth_config, errors, prefix):
    """Evaluate a {tooth_num: {measurement: (fn, args)}} table, collecting errors."""
    result = {}
    for tooth_num, measurements in tooth_config.items():
        entry = {}
        for label, (fn, args) in measurements.items():
            try:
                entry[label] = _measure(source, fn, args)
            except (KeyError, ZeroDivisionError) as e:
                errors.append(f"{prefix} tooth {tooth_num} [{label}]: {e}")
        if entry:
            result[tooth_num] = entry
    return result


def build_named_measurements(source, config, errors, prefix):
    """Evaluate a {label: (fn, args)} table. A label containing '.' nests the
    result, e.g. 'curveofspee.r' -> result['curveofspee']['r']."""
    result = {}
    for label, (fn, args) in config.items():
        try:
            value = _measure(source, fn, args)
        except (KeyError, ZeroDivisionError) as e:
            errors.append(f"{prefix} [{label}]: {e}")
            continue

        if "." in label:
            parent, child = label.split(".", 1)
            result.setdefault(parent, {})[child] = value
        else:
            result[label] = value
    return result


def rounded(data, decimals=2):
    """Copy of a measurements dict with every number rounded (for the report).
    Fix 7 (v0.5.0): before, each formula rounded its own result."""
    if isinstance(data, dict):
        return {key: rounded(value, decimals) for key, value in data.items()}
    if isinstance(data, float):
        return round(data, decimals)
    return data


class RecordingSource:
    """Wraps a source and remembers which landmarks and curves were used
    (for the report's meta.landmarks_used, v0.6.0).
    Returns exactly what the wrapped source returns.

    A name counts as used only if the measurement that read it succeeded
    (see _measure): a landmark read by a measurement that then failed
    because another landmark was missing is not listed."""

    def __init__(self, source):
        self.source = source
        self.used = set()
        self.pending = set()      # read by the measurement running now

    def location(self, name):
        value = self.source.location(name)
        self.pending.add(name)
        return value

    def curve_edges(self, name):
        value = self.source.curve_edges(name)
        self.pending.add(name)
        return value


def _measure(source, fn, args):
    """fn(source, *args); with a RecordingSource, the names it read are
    kept only if fn succeeded. The value itself is never changed."""
    if not isinstance(source, RecordingSource):
        return fn(source, *args)
    source.pending.clear()
    value = fn(source, *args)          # raises -> pending is dropped next time
    source.used.update(source.pending)
    return value


def gather_measurements(source, blend_file=None, provenance=None):
    """Build the full measurements dict, collecting non-fatal errors along the way.
    `blend_file` is the .blend file name written in the report (or None).
    `provenance` (A4, v0.6.0): extra meta fields, e.g. toolkit and Blender
    version; they are added AFTER the existing meta keys, which are unchanged.
    Returns (data, errors)."""
    errors = []
    recorder = RecordingSource(source)
    source = recorder

    upper = {
        "teeth": {
            "right": build_teeth_section(source, upper_tooth_config("ur"), errors, "upper right"),
            "left": build_teeth_section(source, upper_tooth_config("ul"), errors, "upper left"),
        }
    }
    upper.update(build_named_measurements(source, UPPER_MEASUREMENTS, errors, "upper"))

    lower = {
        "teeth": {
            "right": build_teeth_section(source, lower_tooth_config("lr"), errors, "lower right"),
            "left": build_teeth_section(source, lower_tooth_config("ll"), errors, "lower left"),
        }
    }
    lower.update(build_named_measurements(source, LOWER_MEASUREMENTS, errors, "lower"))
    upper.update(build_named_measurements(source, UPPER_LUNDSTROM, errors, "upper"))
    lower.update(build_named_measurements(source, LOWER_LUNDSTROM, errors, "lower"))

    meta = {
        "units": "mm",
        "exported": datetime.datetime.now().isoformat(timespec="seconds"),
        "blend_file": blend_file,
    }
    meta.update(provenance or {})
    meta["landmarks_used"] = sorted(recorder.used)

    data = {"meta": meta, "upper": upper, "lower": lower}
    return data, errors
