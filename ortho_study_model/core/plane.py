# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Occlusal plane disc, built from three landmark positions.

Moved unchanged from the old plane.py. Inputs are mathutils.Vector
coordinates; nothing here touches the Blender scene.
"""
import mathutils


def disc_from_three_points(a, b, c, radius=0.0):
    """Returns (center, radius, rotation) for a flat disc through a, b, c.

    a : anterior landmark   b : right posterior   c : left posterior

    center   : centroid (a + b + c) / 3
    radius   : `radius` if it is > 0 (setting added in v0.5.0, fix 10),
               otherwise the LONGEST side of the triangle (the old rule)
    rotation : mathutils.Euler that turns the disc's +Z onto the plane
               normal (b - a) x (c - a), or None when no rotation is applied.

    NOTES (kept on purpose, see the plane/grids flags):
    - The normal is not oriented toward the upper model; its direction
      depends on the landmark layout (same cross product as align, but
      align then flips it, this does not).
    - If the three points are collinear (or two are the same) there is no
      plane: ValueError (fix 12, v0.5.0; before, a flat disc in world XY
      was made without any message).
    - If the normal points exactly down (-Z) the rotation axis is zero,
      so no rotation is applied either (disc is still in the right plane).
    """
    center = (a + b + c) / 3
    d1 = (a - b).length
    d2 = (b - c).length
    d3 = (c - a).length
    if radius <= 0:
        radius = max(d1, d2, d3)

    v1 = b - a
    v2 = c - a
    if v1.cross(v2).length < 1e-9:
        raise ValueError("The three occlusal plane landmarks are on one line: no plane.")
    normal = v1.cross(v2).normalized()

    up = mathutils.Vector((0, 0, 1))
    rotation_axis = up.cross(normal)
    rotation = None
    if rotation_axis.length > 0:
        angle = up.angle(normal)
        rot_quat = mathutils.Quaternion(rotation_axis.normalized(), angle)
        rotation = rot_quat.to_euler()

    return center, radius, rotation
