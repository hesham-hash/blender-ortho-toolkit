# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
import math

import pytest
from mathutils import Matrix, Vector

from core.model.geometry import (Frame, Line, Plane, angle_between,
                                  signed_angle_about)


def close(a, b, tol=1e-9):
    return (Vector(a) - Vector(b)).length < tol


# --- angles -------------------------------------------------------------
def test_angle_between():
    assert angle_between((1, 0, 0), (0, 1, 0)) == pytest.approx(90)
    assert angle_between((1, 0, 0), (-1, 0, 0)) == pytest.approx(180)
    assert angle_between((1, 0, 0), (1, 1, 0)) == pytest.approx(45)


def test_angle_between_zero_vector_raises():
    with pytest.raises(ValueError):
        angle_between((0, 0, 0), (1, 0, 0))


def test_signed_angle_about_z():
    # x -> y is counter-clockwise seen from +z: +90
    assert signed_angle_about((1, 0, 0), (0, 1, 0), (0, 0, 1)) == pytest.approx(90)
    assert signed_angle_about((0, 1, 0), (1, 0, 0), (0, 0, 1)) == pytest.approx(-90)
    # out-of-plane parts are ignored
    assert signed_angle_about((1, 0, 5), (0, 1, -3), (0, 0, 1)) == pytest.approx(90)


# --- line -----------------------------------------------------------------
def test_line_project_and_distance():
    line = Line.from_points((0, 0, 0), (10, 0, 0))
    assert close(line.project((3, 4, 0)), (3, 0, 0))
    assert line.distance((3, 4, 0)) == pytest.approx(4)


def test_line_same_points_raises():
    with pytest.raises(ValueError):
        Line.from_points((1, 1, 1), (1, 1, 1))


# --- plane ------------------------------------------------------------------
def test_plane_from_three_points_normal_follows_order():
    p = Plane.from_three_points((0, 0, 0), (1, 0, 0), (0, 1, 0))
    assert close(p.normal, (0, 0, 1))
    q = Plane.from_three_points((0, 0, 0), (0, 1, 0), (1, 0, 0))
    assert close(q.normal, (0, 0, -1))


def test_plane_collinear_raises():
    with pytest.raises(ValueError):
        Plane.from_three_points((0, 0, 0), (1, 0, 0), (2, 0, 0))


def test_plane_signed_distance_and_project():
    p = Plane((0, 0, 2), (0, 0, 1))
    assert p.signed_distance((5, 5, 5)) == pytest.approx(3)
    assert p.signed_distance((5, 5, -1)) == pytest.approx(-3)
    assert p.distance((5, 5, -1)) == pytest.approx(3)
    assert close(p.project((5, 6, 7)), (5, 6, 2))
    assert p.flipped().signed_distance((5, 5, 5)) == pytest.approx(-3)


def test_plane_through_points_perpendicular_to():
    occlusal = Plane((0, 0, 0), (0, 0, 1))
    p = Plane.through_points_perpendicular_to((0, 0, 0), (0, 10, 0), occlusal)
    assert close(p.normal, (1, 0, 0))          # (0,1,0) x (0,0,1)
    assert close(p.point, (0, 5, 0))
    with pytest.raises(ValueError):            # line along the normal
        Plane.through_points_perpendicular_to((0, 0, 0), (0, 0, 5), occlusal)


def test_plane_intersect_line():
    p = Plane((0, 0, 2), (0, 0, 1))
    assert close(p.intersect_line(Line((1, 1, 0), (0, 0, 1))), (1, 1, 2))
    assert p.intersect_line(Line((0, 0, 0), (1, 0, 0))) is None


def test_plane_intersect_plane():
    a = Plane((0, 0, 3), (0, 0, 1))      # z = 3
    b = Plane((2, 0, 0), (1, 0, 0))      # x = 2
    line = a.intersect_plane(b)
    assert a.distance(line.point) < 1e-9 and b.distance(line.point) < 1e-9
    assert close(line.direction, (0, 1, 0))     # (0,0,1) x (1,0,0)
    assert a.intersect_plane(Plane((0, 0, 9), (0, 0, -1))) is None


def test_plane_angles():
    p = Plane((0, 0, 0), (0, 0, 1))
    assert p.angle_with_line(Line((0, 0, 0), (1, 0, 1))) == pytest.approx(45)
    assert p.angle_with_line(Line((0, 0, 0), (1, 0, -1))) == pytest.approx(45)
    assert p.angle_with_line(Line((0, 0, 0), (0, 0, 1))) == pytest.approx(90)
    assert p.angle_with_plane(Plane((0, 0, 0), (0, 1, 1))) == pytest.approx(45)
    assert p.angle_with_plane(Plane((0, 0, 0), (0, -1, 1))) == pytest.approx(45)


def test_plane_is_frozen():
    p = Plane((0, 0, 0), (0, 0, 1))
    with pytest.raises(Exception):
        p.point = Vector((1, 1, 1))
    with pytest.raises(Exception):
        p.normal.x = 5          # frozen vector: can't change in place


# --- frame ------------------------------------------------------------------
def test_frame_world_round_trip():
    f = Frame.world()
    assert close(f.to_local((1, 2, 3)), (1, 2, 3))


def test_frame_to_local_and_back():
    # rotated 90 degrees about z, moved to (10, 0, 0)
    f = Frame((10, 0, 0), (0, 1, 0), (-1, 0, 0), (0, 0, 1))
    p = Vector((10, 5, 1))
    local = f.to_local(p)
    assert close(local, (5, 0, 1))
    assert close(f.to_world(local), p)
    assert close(f.matrix() @ local, p)


def test_frame_rejects_left_handed_axes():
    with pytest.raises(ValueError):
        Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, -1))


def test_frame_rejects_non_perpendicular_axes():
    s = math.sqrt(0.5)
    with pytest.raises(ValueError):
        Frame((0, 0, 0), (1, 0, 0), (s, s, 0), (0, 0, 1))


def test_frame_planes():
    f = Frame((0, 0, 1), (1, 0, 0), (0, 1, 0), (0, 0, 1))
    assert f.plane_xy().signed_distance((0, 0, 4)) == pytest.approx(3)
    assert close(f.plane_yz().normal, (1, 0, 0))
    assert close(f.plane_xz().normal, (0, 1, 0))
