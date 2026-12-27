# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Basic 3D geometry: planes, lines and coordinate frames.

Everything here is plain numbers (mathutils.Vector / Matrix). Nothing
touches the Blender scene, so every function can be tested with pytest.

Conventions
- Units are whatever the input is in (Blender units = mm for our models).
- Angles are returned in degrees.
- Objects are "frozen": a Plane or Line never changes after it is made.
  If a landmark moves, build a new Plane from the new positions.
"""
import math
from dataclasses import dataclass

from mathutils import Matrix, Vector

# Two points closer than this are treated as the same point,
# and a direction shorter than this is treated as "no direction".
TOLERANCE = 1e-9


def _unit(v, what):
    """v normalized, or a ValueError naming `what` if v has no length."""
    v = Vector(v)
    if v.length < TOLERANCE:
        raise ValueError(f"{what} has zero length.")
    return v.normalized()


def angle_between(v1, v2):
    """Angle between two directions, 0..180 degrees."""
    d1 = _unit(v1, "First direction")
    d2 = _unit(v2, "Second direction")
    dot = max(-1.0, min(1.0, d1.dot(d2)))
    return math.degrees(math.acos(dot))


def signed_angle_about(v1, v2, axis):
    """Angle that turns v1 onto v2, -180..180 degrees, seen around `axis`.

    Both vectors are first flattened onto the plane perpendicular to
    `axis`. Positive = counter-clockwise when looking from the tip of
    `axis` back toward its base (right-hand rule).
    """
    n = _unit(axis, "Axis")
    a = Vector(v1) - Vector(v1).dot(n) * n
    b = Vector(v2) - Vector(v2).dot(n) * n
    a = _unit(a, "First direction (flattened onto the plane)")
    b = _unit(b, "Second direction (flattened onto the plane)")
    return math.degrees(math.atan2(a.cross(b).dot(n), a.dot(b)))


@dataclass(frozen=True)
class Line:
    """An infinite line: a point on it and a unit direction."""
    point: Vector
    direction: Vector

    def __post_init__(self):
        object.__setattr__(self, "point", Vector(self.point).freeze())
        object.__setattr__(self, "direction", _unit(self.direction, "Line direction").freeze())

    @classmethod
    def from_points(cls, p1, p2):
        """Line through p1 and p2, pointing from p1 to p2."""
        p1 = Vector(p1)
        if (Vector(p2) - p1).length < TOLERANCE:
            raise ValueError("The two points are the same; they don't define a line.")
        return cls(p1, Vector(p2) - p1)

    def project(self, p):
        """The point on the line closest to p."""
        p = Vector(p)
        return self.point + (p - self.point).dot(self.direction) * self.direction

    def distance(self, p):
        """Shortest distance from p to the line (always >= 0)."""
        return (Vector(p) - self.project(p)).length


@dataclass(frozen=True)
class Plane:
    """An infinite plane: a point on it and a unit normal.

    The normal has a direction, which gives the plane a "positive side".
    signed_distance() is positive on that side.
    """
    point: Vector
    normal: Vector

    def __post_init__(self):
        object.__setattr__(self, "point", Vector(self.point).freeze())
        object.__setattr__(self, "normal", _unit(self.normal, "Plane normal").freeze())

    @classmethod
    def from_three_points(cls, a, b, c):
        """Plane through a, b and c. The normal is (b - a) x (c - a),
        so it depends on the order of the points (right-hand rule)."""
        a, b, c = Vector(a), Vector(b), Vector(c)
        n = (b - a).cross(c - a)
        if n.length < TOLERANCE:
            raise ValueError("The three points are on one line; they don't define a plane.")
        return cls(a, n)

    @classmethod
    def through_points_perpendicular_to(cls, p1, p2, other):
        """Plane containing p1 and p2 and standing at right angles to
        `other`. Normal = (p2 - p1) x other.normal; point = midpoint."""
        p1, p2 = Vector(p1), Vector(p2)
        n = (p2 - p1).cross(other.normal)
        if n.length < TOLERANCE:
            raise ValueError("The two points are the same, or their line is "
                             "perpendicular to the other plane.")
        return cls((p1 + p2) / 2, n)

    def flipped(self):
        """The same plane with the normal pointing the other way."""
        return Plane(self.point, -self.normal)

    def signed_distance(self, p):
        """Distance from p to the plane; positive on the normal's side."""
        return (Vector(p) - self.point).dot(self.normal)

    def distance(self, p):
        """Distance from p to the plane, always >= 0."""
        return abs(self.signed_distance(p))

    def project(self, p):
        """The foot of the perpendicular from p onto the plane."""
        p = Vector(p)
        return p - self.signed_distance(p) * self.normal

    def project_direction(self, v):
        """Vector v flattened onto the plane (its in-plane part)."""
        v = Vector(v)
        return v - v.dot(self.normal) * self.normal

    def intersect_line(self, line):
        """Point where `line` crosses the plane, or None if parallel."""
        denom = self.normal.dot(line.direction)
        if abs(denom) < TOLERANCE:
            return None
        t = self.normal.dot(self.point - line.point) / denom
        return line.point + t * line.direction

    def intersect_plane(self, other):
        """Line where two planes meet, or None if they are parallel.
        Direction = self.normal x other.normal."""
        d = self.normal.cross(other.normal)
        if d.length < TOLERANCE:
            return None
        # Point on both planes, closest to the origin (standard formula).
        h1 = self.normal.dot(self.point)
        h2 = other.normal.dot(other.point)
        p = (h1 * other.normal.cross(d) + h2 * d.cross(self.normal)) / d.length_squared
        return Line(p, d)

    def angle_with_line(self, line):
        """Angle between a line and this plane, 0..90 degrees
        (0 = lies in the plane, 90 = perpendicular)."""
        return 90.0 - min(angle_between(line.direction, self.normal),
                          angle_between(-line.direction, self.normal))

    def angle_with_plane(self, other):
        """Angle between two planes, 0..90 degrees."""
        a = angle_between(self.normal, other.normal)
        return min(a, 180.0 - a)


@dataclass(frozen=True)
class Frame:
    """A coordinate system: an origin and three perpendicular unit axes
    (right-handed: x cross y = z).

    For a dental model built by the Align tool: y = anterior,
    z = occlusal plane normal toward the superior landmark, x = y cross z.
    The Frame class itself does not assume this.
    """
    origin: Vector
    x: Vector
    y: Vector
    z: Vector

    def __post_init__(self):
        for name in ("origin", "x", "y", "z"):
            object.__setattr__(self, name, Vector(getattr(self, name)).freeze())
        for name in ("x", "y", "z"):
            if abs(getattr(self, name).length - 1.0) > 1e-6:
                raise ValueError(f"Frame axis {name} is not unit length.")
        if (abs(self.x.dot(self.y)) > 1e-6 or abs(self.y.dot(self.z)) > 1e-6
                or abs(self.z.dot(self.x)) > 1e-6):
            raise ValueError("Frame axes are not perpendicular.")
        if self.x.cross(self.y).dot(self.z) < 0:
            raise ValueError("Frame axes are left-handed (x cross y = -z); "
                             "this would mirror the model.")

    @classmethod
    def world(cls):
        """The Blender world axes, origin at (0, 0, 0)."""
        return cls((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))

    @classmethod
    def from_axes(cls, origin, x, y, z):
        """Same as Frame(...); matches the tuple returned by
        core.occlusal_frame.compute_occlusal_frame(a, r, l, s), so
        Frame.from_axes(*compute_occlusal_frame(a, r, l, s)) works."""
        return cls(origin, x, y, z)

    def matrix(self):
        """4x4 matrix taking frame coordinates to world coordinates."""
        m = Matrix.Identity(4)
        for col, axis in enumerate((self.x, self.y, self.z)):
            for row in range(3):
                m[row][col] = axis[row]
        m.translation = self.origin
        return m

    def to_local(self, p):
        """World point -> coordinates in this frame."""
        d = Vector(p) - self.origin
        return Vector((d.dot(self.x), d.dot(self.y), d.dot(self.z)))

    def to_world(self, p):
        """Coordinates in this frame -> world point."""
        p = Vector(p)
        return self.origin + p.x * self.x + p.y * self.y + p.z * self.z

    def direction_to_local(self, v):
        """World direction -> direction in this frame (no translation)."""
        v = Vector(v)
        return Vector((v.dot(self.x), v.dot(self.y), v.dot(self.z)))

    # The three planes of the frame, named as on a dental model aligned
    # with the Align tool. Each plane's normal is the frame axis.
    def plane_xy(self):
        """Plane through the origin with normal z (occlusal plane)."""
        return Plane(self.origin, self.z)

    def plane_yz(self):
        """Plane through the origin with normal x (midsagittal plane)."""
        return Plane(self.origin, self.x)

    def plane_xz(self):
        """Plane through the origin with normal y (coronal plane)."""
        return Plane(self.origin, self.y)


def rigid_fit(source_points, target_points):
    """Best rigid move (rotation + translation, no scaling or mirroring)
    taking source_points onto target_points, as a 4x4 Matrix.

    Least-squares fit (Kabsch method). Points are matched by order, so
    source_points[i] should be the same anatomical point as
    target_points[i]. Needs at least 3 points that are not on one line.
    Uses numpy (shipped with Blender).
    """
    import numpy as np

    src = np.array([tuple(p) for p in source_points], dtype=float)
    dst = np.array([tuple(p) for p in target_points], dtype=float)
    if src.shape != dst.shape or src.ndim != 2 or src.shape[1] != 3:
        raise ValueError("source and target must be lists of the same number of 3D points.")
    if len(src) < 3:
        raise ValueError("At least 3 matching points are needed for a rigid fit.")
    src_c, dst_c = src.mean(axis=0), dst.mean(axis=0)
    a, b = src - src_c, dst - dst_c
    if np.linalg.matrix_rank(a, tol=1e-6) < 2:
        raise ValueError("The points are on one line; the rotation is not defined.")
    u, _, vt = np.linalg.svd(a.T @ b)
    d = 1.0 if np.linalg.det(vt.T @ u.T) >= 0 else -1.0   # never mirror
    rot = vt.T @ np.diag([1.0, 1.0, d]) @ u.T
    trans = dst_c - rot @ src_c
    m = Matrix.Identity(4)
    for i in range(3):
        for j in range(3):
            m[i][j] = rot[i, j]
        m[i][3] = trans[i]
    return m


def rotation_angle(matrix):
    """Total rotation (degrees, 0..180) contained in a 4x4 or 3x3 matrix,
    whatever its axis."""
    return math.degrees(Matrix(matrix).to_3x3().to_quaternion().angle)
