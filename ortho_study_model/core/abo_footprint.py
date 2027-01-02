# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""ABO base: 2D outline (footprint) and polygon helpers. No bpy here.

Moved unchanged from the old abo_base.py. These functions use numpy
and mathutils.Vector exactly like the old plugin (numpy was already used
there; nothing was converted between the two).

Coordinates (as produced by align), 1 unit = 1 mm:
  z = 0 occlusal plane, +Z superior, +Y anterior, +X patient's right,
  x = 0 midline. All trimming walls are vertical; their angles are
  measured in the XY (top) view.
"""
import math

import numpy as np
from mathutils import Vector

ARC_SEGMENTS = 20      # mandibular front


# ---------------------------------------------------------------- footprint (2D)
def make_footprint(points, both, y_back, p, mandible):
    """Symmetric outline around `points` (N x 2 array), counter-clockwise.

    `both` holds the points of both casts: it sets the buccal and heel walls,
    so these coincide between the arches. The front is fitted to `points`.

    `p` is any object with the attributes buccal_angle, front_angle,
    heel_angle (radians), side_margin, front_margin, heel_length (mm);
    in Blender it is the ABO settings of the scene.

    Returns (outline, heel_cut_depth), where heel_cut_depth is how far (mm) the
    scan sticks out past the heel walls (0 = the heels remove nothing).
    """
    x = np.abs(points[:, 0])           # mirroring makes the outline symmetric
    y = points[:, 1] - y_back          # distance in front of the posterior wall

    b = p.buccal_angle                 # angle between buccal and posterior wall
    s = p.front_angle                  # angle between short cut and posterior wall
    h = math.pi - p.heel_angle         # heel_angle is the interior angle (130 deg)

    # Right buccal wall: x*sin(b) + y*cos(b) = c, just outside the widest point.
    c = float(np.max(np.abs(both[:, 0]) * math.sin(b)
                     + (both[:, 1] - y_back) * math.cos(b))) + p.side_margin
    # Front point on the midline: short cut is y = apex - x*tan(s).
    apex = float(np.max(y + x * math.tan(s))) + p.front_margin

    # Canine corner: short cut meets buccal wall.
    xc = (c - apex * math.cos(b)) / (math.sin(b) - math.tan(s) * math.cos(b))
    yc = apex - xc * math.tan(s)

    # Heel wall starts at (xh, 0), runs outward at angle h for heel_length and
    # must end on the buccal wall.
    L = p.heel_length
    xh = (c - L * math.sin(h) * math.cos(b)) / math.sin(b) - L * math.cos(h)
    heel_x, heel_y = xh + L * math.cos(h), L * math.sin(h)

    if not (xc > 0 and xh > 0 and yc > heel_y):
        raise ValueError("These angles/lengths give no valid outline for this cast.")

    if mandible:
        # Circular arc through both canine corners and the front point.
        depth = apex - yc
        radius = (xc ** 2 + depth ** 2) / (2 * depth)
        cy = apex - radius
        start = math.atan2(yc - cy, xc)
        angles = np.linspace(start, math.pi - start, ARC_SEGMENTS + 1)
        front = [(radius * math.cos(t), cy + radius * math.sin(t)) for t in angles]
    else:
        front = [(xc, yc), (0.0, apex), (-xc, yc)]

    outline = [(-xh, 0.0), (xh, 0.0), (heel_x, heel_y),
               *front,
               (-heel_x, heel_y)]
    outline = [(px, py + y_back) for px, py in outline]

    # Signed distance beyond the heel wall (positive = will be trimmed away).
    outside = (x - xh) * math.sin(h) - y * math.cos(h)
    return outline, max(0.0, float(outside.max()))


# ---------------------------------------------------------------- polygon helpers
def keep_inside(point, outline, gap=0.3):
    """Move a point at least `gap` mm inside the convex outline."""
    for i, a in enumerate(outline):
        a, b = Vector(a), Vector(outline[(i + 1) % len(outline)])
        normal = Vector((b.y - a.y, a.x - b.x)).normalized()
        distance = normal.dot(point - a)
        if distance > -gap:
            point = point - normal * (distance + gap)
    return point


def inside_ring(p, a, b):
    """Even-odd test of 2D point p against the edges a[i]-b[i]."""
    cross = (a[:, 1] > p[1]) != (b[:, 1] > p[1])
    a, b = a[cross], b[cross]
    x = a[:, 0] + (p[1] - a[:, 1]) / (b[:, 1] - a[:, 1]) * (b[:, 0] - a[:, 0])
    return int((x > p[0]).sum()) % 2 == 1


def subdivide(outline, spacing):
    """Points along the closed outline, no more than `spacing` mm apart
    (each corner is kept; returns mathutils Vectors)."""
    points = []
    for i, a in enumerate(outline):
        a, b = Vector(a), Vector(outline[(i + 1) % len(outline)])
        n = max(1, math.ceil((b - a).length / spacing))
        points += [a.lerp(b, k / n) for k in range(n)]
    return points


def is_simple(xy):
    """True if the closed 2D polygon neither crosses nor touches itself."""
    n = len(xy)
    a, b = xy, np.roll(xy, -1, axis=0)

    def side(p, q, r):
        return np.sign((q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1])
                       - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0]))

    for i in range(n):
        others = np.ones(n, bool)
        others[[i - 1, i, (i + 1) % n]] = False
        c, d = a[others], b[others]
        crossing = (side(a[i], b[i], c) * side(a[i], b[i], d) <= 0) & \
                   (side(c, d, a[i]) * side(c, d, b[i]) <= 0)
        if crossing.any() or (np.linalg.norm(c - a[i], axis=1) < 0.05).any():
            return False
    return True


def make_ring(border_co, outline, spacing=0.8):
    """Evenly spaced, smoothed copy of the ragged border, simple in top view.

    `border_co` is the list of border vertex coordinates (x, y, z), in
    walking order. (The old plugin took the bmesh vertices and read v.co
    itself; the numbers used are the same.)

    Returns (ring points M x 3, arc-length position 0..1 of each border vertex).
    """
    co = np.array(border_co)
    closed = np.vstack([co, co[:1]])
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))]
    m = max(60, int(length[-1] / spacing))
    at = np.arange(m) / m * length[-1]
    ring = np.column_stack([np.interp(at, length, closed[:, k]) for k in range(3)])
    positions = length[:-1] / length[-1]

    # Light smoothing of the whole ring (removes the scan's raggedness).
    for _ in range(5):
        ring = smooth_once(ring)
    for p in ring:
        p[:2] = keep_inside(Vector(p[:2]), outline)
    if is_simple(ring[:, :2]):
        return ring, positions

    # Where the ring still crosses or touches itself in top view (a fold, a
    # thin flap of scan, a cut along a vertical wall), smooth ONLY there, so
    # the rest of the ring stays on the border (v0.12.1: before, the whole
    # ring was smoothed until simple, which pulled it mm inside the border).
    m = len(ring)
    for round_ in range(1, MAX_LOCAL_ROUNDS + 1):
        bad = folded_segments(ring[:, :2])
        if not bad:
            return ring, positions
        reach = LOCAL_REACH + round_ // 20        # widen slowly if a fold persists
        near = sorted({(i + k) % m for i in bad for k in range(-reach, reach + 2)})
        for _ in range(5):
            ring[near] = smooth_once(ring)[near]
        for i in near:
            ring[i, :2] = keep_inside(Vector(ring[i, :2]), outline)
    raise ValueError("Could not make a clean ring from the scan border.")


LOCAL_REACH = 10          # ring points (about 8 mm) smoothed on each side of a fold
MAX_LOCAL_ROUNDS = 600


def smooth_once(ring):
    """One pass of the (1, 2, 1) / 4 smoothing used for the ring."""
    return (np.roll(ring, 1, axis=0) + 2 * ring + np.roll(ring, -1, axis=0)) / 4


def folded_segments(xy):
    """Indices i of the segments xy[i] -> xy[i+1] that cross or touch another
    segment of the closed 2D polygon (same test as is_simple)."""
    n = len(xy)
    a, b = xy, np.roll(xy, -1, axis=0)

    def side(p, q, r):
        return np.sign((q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1])
                       - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0]))

    bad = []
    for i in range(n):
        others = np.ones(n, bool)
        others[[i - 1, i, (i + 1) % n]] = False
        c, d = a[others], b[others]
        crossing = (side(a[i], b[i], c) * side(a[i], b[i], d) <= 0) & \
                   (side(c, d, a[i]) * side(c, d, b[i]) <= 0)
        if crossing.any() or (np.linalg.norm(c - a[i], axis=1) < 0.05).any():
            bad.append(i)
    return bad


def inset_polygon(points, distance):
    """Move each edge of a convex counter-clockwise polygon inwards.
    `points` are mathutils 2D Vectors."""
    normals = []                                   # outward edge normals
    for i, a in enumerate(points):
        edge = points[(i + 1) % len(points)] - a
        normals.append(Vector((edge.y, -edge.x)).normalized())
    # At a corner the offset is the mean normal scaled by 1 / cos(half the turn).
    return [points[i] - distance * (normals[i - 1] + normals[i]) / (1 + normals[i - 1].dot(normals[i]))
            for i in range(len(points))]
