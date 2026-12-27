# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/plane.py.

Run from the repo root (Linux):  python -m pytest tests
"""
import math

from mathutils import Vector

from core.plane import disc_from_three_points

TOL = 1e-4


def close(v, expected, tol=TOL):
    return all(abs(a - b) <= tol for a, b in zip(v, expected))


def test_flat_triangle_counter_clockwise_needs_no_rotation():
    # Seen from above a -> b -> c is counter-clockwise, so the normal is +Z.
    a, b, c = Vector((0, 10, 0)), Vector((-10, -10, 0)), Vector((10, -10, 0))
    center, radius, rotation = disc_from_three_points(a, b, c)
    assert close(center, (0, -10 / 3, 0))
    assert rotation is None


def test_radius_is_longest_side():
    # Sides 3, 4, 5 -> radius 5.
    a, b, c = Vector((0, 0, 0)), Vector((3, 0, 0)), Vector((0, 4, 0))
    _, radius, _ = disc_from_three_points(a, b, c)
    assert abs(radius - 5.0) <= TOL


def test_tilted_plane_rotation_turns_z_onto_normal():
    # Plane tilted 45 degrees around X.
    a = Vector((0, 0, 0))
    b = Vector((10, 0, 0))
    c = Vector((0, 10, 10))
    _, _, rotation = disc_from_three_points(a, b, c)
    normal = (b - a).cross(c - a).normalized()
    z_after = rotation.to_matrix() @ Vector((0, 0, 1))
    assert close(z_after, normal)
    assert abs(math.degrees(rotation.x) - 45) <= 1e-3


def test_collinear_points_are_an_error():
    # Fix 12 (v0.5.0): before, a flat disc and no error.
    import pytest
    a, b, c = Vector((0, 0, 0)), Vector((1, 1, 1)), Vector((2, 2, 2))
    with pytest.raises(ValueError):
        disc_from_three_points(a, b, c)


def test_radius_setting_overrides_longest_side():
    # Fix 10 (v0.5.0): radius > 0 is used as given; 0 keeps the old rule.
    from mathutils import Vector
    from core.plane import disc_from_three_points
    a, b, c = Vector((0, 0, 0)), Vector((3, 0, 0)), Vector((0, 4, 0))
    assert disc_from_three_points(a, b, c)[1] == 5.0
    assert disc_from_three_points(a, b, c, radius=0.0)[1] == 5.0
    assert disc_from_three_points(a, b, c, radius=30.0)[1] == 30.0
