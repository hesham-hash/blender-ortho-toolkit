# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the viewport overlay draws for each measurement (v0.7.0). No bpy.

For every measurement of the report, this gives the line(s) to draw (a list
of segments, each two 3D points) and the value. The VALUE is always the
result of the same function the report uses (core/measurements.py), so the
label on screen is exactly the number in the YAML. The LINE only shows what
was measured:

    distance_3d                 the two landmarks
    distance_2d (x, y)          the two landmarks, the second one moved to the
                                height (Z) of the first: the line seen from above
    distance_1d (one axis)      from the second landmark, along that axis, to the
                                level of the first (e.g. overjet: front-back only)
    perpendicular distance      from the point to the closest point of the line
    curve of Spee               from the deepest point to the occlusal plane
                                (perpendicular to the plane)
    arch perimeter              every edge of the arch curve, exactly the edges
    (Space available)           whose lengths are added up (v0.9.1)

GUIDES (v0.12.1): lines that are drawn to show WHAT a value is
measured from, but are not the measured length themselves. guide_lines()
gives them; they never change a value.

    perpendicular distance      the reference line (right to left landmark);
    (anterior arch length,      dashed from its end to the foot of the
     palatal height)            measured line if the foot falls outside it
    curve of Spee               the curve itself: a smooth curve through
                                occlusalplane.<side>.posterior, curveofspee
                                .<side>.3, .2, .1 and occlusalplane.anterior
                                (with a dot on each of the 5 points), and the
                                straight posterior-to-anterior occlusal plane
                                line. The depth is measured to the occlusal
                                PLANE, so in an oblique view the foot of the
                                depth line can sit a little off that line.
"""
import math

from .measurements import (
    get_curve_length,
    LOWER_LUNDSTROM,
    LOWER_MEASUREMENTS,
    UPPER_LUNDSTROM,
    UPPER_MEASUREMENTS,
    _occlusal_plane,
    curve_of_spee_left,
    curve_of_spee_right,
    distance_1d,
    distance_2d,
    distance_3d,
    get_axis_index,
    get_perpendicular_distance,
    lower_tooth_config,
    upper_tooth_config,
)

SPEE_POINTS = {
    curve_of_spee_right: ["curveofspee.right.1", "curveofspee.right.2", "curveofspee.right.3"],
    curve_of_spee_left: ["curveofspee.left.1", "curveofspee.left.2", "curveofspee.left.3"],
}

# The curve of Spee as drawn, from back to front (v0.12.1: .3 is the
# most posterior point (molar), .1 the most anterior (premolar); both sides
# end at the single occlusalplane.anterior).
SPEE_CURVE = {
    curve_of_spee_right: ["occlusalplane.right.posterior", "curveofspee.right.3",
                          "curveofspee.right.2", "curveofspee.right.1", "occlusalplane.anterior"],
    curve_of_spee_left: ["occlusalplane.left.posterior", "curveofspee.left.3",
                         "curveofspee.left.2", "curveofspee.left.1", "occlusalplane.anterior"],
}

# Guide styles (see guide_lines)
GUIDE_STYLES = ("curve", "reference", "dashed")
DASH_MM = 1.0           # dashed lines: 1 mm dash, 0.7 mm gap
GAP_MM = 0.7
CURVE_STEPS = 12        # straight pieces per curve section (between two points)


def _segments(source, fn, args):
    """List of (start, end) segments to draw for one measurement.
    Raises KeyError / ZeroDivisionError like the measurement."""
    if fn is get_curve_length:
        return list(source.curve_edges(args[0]))
    return [_line(source, fn, args)]


def _line(source, fn, args):
    """(start, end) of the line for a one-line measurement."""
    if fn is distance_3d:
        return source.location(args[0]), source.location(args[1])
    if fn is distance_2d:
        a, b = source.location(args[0]), source.location(args[1])
        b = b.copy()
        b.z = a.z
        return a, b
    if fn is distance_1d:
        a, b = source.location(args[0]), source.location(args[1])
        idx = get_axis_index(args[2])
        end = b.copy()
        end[idx] = a[idx]
        return b, end
    if fn is get_perpendicular_distance:
        a, b, c = (source.location(n) for n in args)
        direction = c - b
        foot = b + direction * ((a - b).dot(direction) / direction.dot(direction))
        return a, foot
    if fn in SPEE_POINTS:
        p1, up = _occlusal_plane(source)
        points = [source.location(n) for n in SPEE_POINTS[fn]]
        depths = [(p1 - p).dot(up) for p in points]
        deepest = points[depths.index(max(depths))]       # same choice as max() in the report
        return deepest, deepest + up * max(depths)
    raise ValueError(f"No drawing rule for {fn.__name__}")


# Groups of measurements that can be shown or hidden together in the
# viewport (v0.9.0: all lines at once are too busy).
# key -> label shown next to the checkbox.
GROUPS = {
    "upper_teeth": "Upper tooth widths",
    "lower_teeth": "Lower tooth widths",
    "upper_arch": "Upper arch",
    "upper_perimeter": "Upper arch perimeter",
    "lower_arch": "Lower arch",
    "lower_perimeter": "Lower arch perimeter",
    "occlusion": "Overjet / overbite",
    "spee_right": "Curve of Spee, right",
    "spee_left": "Curve of Spee, left",
    "upper_segments": "Upper Lundström segments",     # v0.12.1
    "lower_segments": "Lower Lundström segments",
    "symmetry": "Symmetry grid",      # no measurement: core/analysis_photos.symmetry_strokes
}

# Report labels of the lower table that are not "lower_arch".
LOWER_GROUP = {
    "Space available": "lower_perimeter",
    "Lower incisor height": "lower_teeth",
    "overjet": "occlusion",
    "overbite": "occlusion",
    "curveofspee.r": "spee_right",
    "curveofspee.l": "spee_left",
}


# Labels written on screen where the default "<jaw> <report name>" is not
# wanted (v0.9.2). Only the overlay text; report keys are unchanged.
OVERLAY_LABELS = {
    "overjet": "overjet",
    "overbite": "overbite",
    "curveofspee.r": "curve of Spee right",
    "curveofspee.l": "curve of Spee left",
}


def _entries():
    """(group, label, fn, args) for every measurement, in report order."""
    for jaw, prefix, configs in (("upper", "U", (upper_tooth_config("ur"), upper_tooth_config("ul"))),
                                 ("lower", "L", (lower_tooth_config("lr"), lower_tooth_config("ll")))):
        for side, config in zip("RL", configs):
            for tooth, measurements in config.items():
                for name, (fn, args) in measurements.items():
                    yield f"{jaw}_teeth", f"{prefix}{side}{tooth} {name}", fn, args
        if jaw == "upper":
            for name, (fn, args) in UPPER_MEASUREMENTS.items():
                group = "upper_perimeter" if name == "Space available" else "upper_arch"
                yield group, f"upper {name}", fn, args
        else:
            for name, (fn, args) in LOWER_MEASUREMENTS.items():
                label = OVERLAY_LABELS.get(name, f"lower {name}")
                yield LOWER_GROUP.get(name, "lower_arch"), label, fn, args
    # v0.12.1: Lundström segments (straight lines between the contact points),
    # labelled "upper S1" ... "lower S6"
    for jaw, table in (("upper", UPPER_LUNDSTROM), ("lower", LOWER_LUNDSTROM)):
        for name, (fn, args) in table.items():
            yield f"{jaw}_segments", f"{jaw} {name.split('.')[1]}", fn, args


# ----------------------------------------------------------------------------
# Guides (v0.12.1): what a value is measured from. Drawing only.
# ----------------------------------------------------------------------------
def dashes(start, end, dash=DASH_MM, gap=GAP_MM):
    """The line start-end cut into dashes: list of (start, end). Dash and
    gap are stretched a little so the line starts AND ends with a dash."""
    length = (end - start).length
    if length == 0:
        return []
    count = max(1, round((length + gap) / (dash + gap)))
    stretch = length / (count * dash + (count - 1) * gap)
    step = (end - start) / length * stretch
    return [(start + step * (i * (dash + gap)), start + step * (i * (dash + gap) + dash))
            for i in range(count)]


def _catmull_rom_section(p0, p1, p2, p3, steps):
    """Points from p1 to p2 on a centripetal Catmull-Rom curve (it passes
    exactly through every point and does not loop or overshoot when the
    points are unevenly spaced)."""
    t0 = 0.0
    t1 = t0 + math.sqrt((p1 - p0).length)
    t2 = t1 + math.sqrt((p2 - p1).length)
    t3 = t2 + math.sqrt((p3 - p2).length)
    points = []
    for i in range(steps + 1):
        t = t1 + (t2 - t1) * i / steps
        a1 = p0 * ((t1 - t) / (t1 - t0)) + p1 * ((t - t0) / (t1 - t0))
        a2 = p1 * ((t2 - t) / (t2 - t1)) + p2 * ((t - t1) / (t2 - t1))
        a3 = p2 * ((t3 - t) / (t3 - t2)) + p3 * ((t - t2) / (t3 - t2))
        b1 = a1 * ((t2 - t) / (t2 - t0)) + a2 * ((t - t0) / (t2 - t0))
        b2 = a2 * ((t3 - t) / (t3 - t1)) + a3 * ((t - t1) / (t3 - t1))
        points.append(b1 * ((t2 - t) / (t2 - t1)) + b2 * ((t - t1) / (t2 - t1)))
    return points


def smooth_curve(points, steps=CURVE_STEPS):
    """A smooth curve through all `points` (in order), as a list of short
    straight (start, end) pieces. Points on top of each other count once."""
    pts = [points[0]]
    for p in points[1:]:
        if (p - pts[-1]).length > 1e-9:
            pts.append(p)
    if len(pts) < 2:
        return []
    # one extra point at each end, in line with the end section
    padded = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    line = [pts[0]]
    for i in range(1, len(padded) - 2):
        line += _catmull_rom_section(padded[i - 1], padded[i], padded[i + 1], padded[i + 2], steps)[1:]
    return list(zip(line[:-1], line[1:]))


def _guides(source, fn, args):
    """{style: [(start, end), ...]} and dots [point, ...] for one
    measurement; ({}, []) if it has none. Raises KeyError like the
    measurement when a landmark is missing."""
    if fn is get_perpendicular_distance:
        a, b, c = (source.location(n) for n in args)
        direction = c - b
        t = (a - b).dot(direction) / direction.dot(direction)     # same foot as _line
        foot = b + direction * t
        guides = {"reference": [(b, c)]}
        if t < 0:
            guides["dashed"] = dashes(b, foot)
        elif t > 1:
            guides["dashed"] = dashes(c, foot)
        return guides, []
    if fn in SPEE_CURVE:
        points = [source.location(n) for n in SPEE_CURVE[fn]]
        return {"curve": smooth_curve(points),
                "reference": [(points[0], points[-1])]}, points
    return {}, []


def guide_lines(source, groups=None):
    """Everything drawn besides the measured lines, for the measurements of
    `groups` (None = all) whose landmarks are present:
    {"curve": [...], "reference": [...], "dashed": [...], "dots": [...]}
    (the first three are lists of (start, end); "dots" a list of points)."""
    result = {style: [] for style in GUIDE_STYLES}
    result["dots"] = []
    for group, label, fn, args in _entries():
        if groups is not None and group not in groups:
            continue
        try:
            guides, dots = _guides(source, fn, args)
        except (KeyError, ZeroDivisionError):
            continue
        for style, segments in guides.items():
            result[style] += segments
        result["dots"] += dots
    return result


# Values written BELOW the start of their line instead of at its middle
# (v0.12.1): the curve of Spee label would otherwise cover the curve. The
# depth line starts at the deepest Spee point.
LABELS_BELOW = {"curve of Spee right", "curve of Spee left"}


def label_anchor(segments, label=None):
    """Where the value is written: the middle of the middle segment, or the
    start of the first segment for LABELS_BELOW."""
    if label in LABELS_BELOW:
        return segments[0][0]
    start, end = segments[len(segments) // 2]
    return (start + end) / 2


def label_below(label):
    """True if the text goes under its anchor (LABELS_BELOW)."""
    return label in LABELS_BELOW


def overlay_lines(source, groups=None):
    """List of (label, segments, value) for every measurement that can be
    made with the landmarks present; segments = [(start, end), ...].
    Missing landmarks are skipped quietly.
    `groups`: the GROUPS keys to show (None = all)."""
    lines = []
    for group, label, fn, args in _entries():
        if groups is not None and group not in groups:
            continue
        try:
            segments = _segments(source, fn, args)
            value = fn(source, *args)
        except (KeyError, ZeroDivisionError):
            continue
        if segments:
            lines.append((label, segments, value))
    return lines
