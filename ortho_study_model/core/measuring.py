# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The ways to measure: distances, lengths and angles between landmarks. No bpy.

An analysis file (core/analyses/) uses these in its MEASUREMENTS:

    distance_3d                  between two points
    distance_2d                  the same, seen along one axis (from above: "x", "y")
    distance_1d                  along one axis only, with a sign
    get_perpendicular_distance   from a point to the line through two others
    get_curve_length             length of a curve
    depth_below_occlusal_plane   of the deepest of some points
    angle_at_point               angle at a corner, between two other points
    angle_between_lines          angle between two lines of two points each

Every one reads its landmarks through a `source` object that has two methods:

    source.location(name)     -> mathutils.Vector, raises KeyError if missing
    source.curve_edges(name)  -> list of (Vector, Vector) edge end points,
                                 raises KeyError if missing

In Blender the source reads the scene (tools/measurements.py). In the tests
it is a plain dict of coordinates. Results are not rounded. Lengths are in
Blender units (mm), angles in degrees.
"""
import math

import mathutils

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


def occlusal_plane(source):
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


def depth_below_occlusal_plane(source, *names):
    """Depth of the deepest of the named points below the occlusal plane, measured
    perpendicular to the plane. Positive = below the plane (toward the
    lower jaw), negative = above it.

    Fix 4 (v0.5.0): before, the cusp was picked by lowest world Z and
    the sign depended on the landmark layout."""
    p1, up = occlusal_plane(source)
    depths = [(p1 - source.location(n)).dot(up) for n in names]
    return max(depths)


def _angle(v1, v2):
    """Angle between two directions, 0 to 180 degrees."""
    if v1.length == 0 or v2.length == 0:
        raise ZeroDivisionError("two of the points are at the same place")
    return math.degrees(math.atan2(v1.cross(v2).length, v1.dot(v2)))


def angle_at_point(source, name1, corner, name2):
    """Angle at `corner` between the lines to name1 and to name2, in 3D:
    0 to 180 degrees."""
    c = source.location(corner)
    return _angle(source.location(name1) - c, source.location(name2) - c)


def angle_between_lines(source, start1, end1, start2, end2):
    """Angle between the direction start1 -> end1 and the direction
    start2 -> end2, in 3D: 0 to 180 degrees. The lines need not meet. Swapping
    the two points of one line gives 180 degrees minus the angle."""
    return _angle(source.location(end1) - source.location(start1),
                  source.location(end2) - source.location(start2))


# The functions above that give degrees. All the others give mm.
ANGLES = (angle_at_point, angle_between_lines)
