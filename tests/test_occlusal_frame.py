# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/occlusal_frame.py.

Run from the repo root (Linux):  python -m pytest tests
Needs the PyPI wheels:           pip install mathutils pytest
"""
import pytest
from mathutils import Vector

from core.occlusal_frame import (
    build_alignment_matrix,
    check_sides,
    compute_occlusal_frame,
)

TOL = 1e-4


def close(v, expected, tol=TOL):
    return all(abs(a - b) <= tol for a, b in zip(v, expected))


# --- Landmarks that are already aligned -> identity -------------------------
# a on +Y, r on +X, l on -X, all at z=0; s straight above the origin.
# With r=(10,-10,0), l=(-10,-10,0), a=(0,10,0):
#   centroid = (a+a+r+l)/4 = (0, 0, 0)  -> origin at (0,0,0)
ALIGNED = dict(
    a=Vector((0.0, 10.0, 0.0)),
    r=Vector((10.0, -10.0, 0.0)),
    l=Vector((-10.0, -10.0, 0.0)),
    s=Vector((0.0, 0.0, 10.0)),
)


def test_aligned_landmarks_give_world_axes():
    origin, x, y, z = compute_occlusal_frame(**ALIGNED)
    assert close(origin, (0, 0, 0))
    assert close(x, (1, 0, 0))
    assert close(y, (0, 1, 0))
    assert close(z, (0, 0, 1))


def test_aligned_landmarks_give_identity_matrix():
    m = build_alignment_matrix(*compute_occlusal_frame(**ALIGNED))
    for i in range(4):
        for j in range(4):
            assert abs(m[i][j] - (1.0 if i == j else 0.0)) <= TOL


# --- Errors ------------------------------------------------------------------
def test_collinear_points_raise():
    with pytest.raises(ValueError, match="collinear"):
        compute_occlusal_frame(
            a=Vector((0, 0, 0)), r=Vector((1, 1, 1)),
            l=Vector((2, 2, 2)), s=Vector((0, 0, 5)),
        )


def test_superior_above_anterior_raises():
    with pytest.raises(ValueError, match="directly above"):
        compute_occlusal_frame(
            a=Vector((0, 10, 0)), r=Vector((10, -10, 0)),
            l=Vector((-10, -10, 0)), s=Vector((0, 10, 5)),
        )


def test_swapped_sides_raise():
    a, r, l, s = ALIGNED["a"], ALIGNED["r"], ALIGNED["l"], ALIGNED["s"]
    m = build_alignment_matrix(*compute_occlusal_frame(a, l, r, s))  # r/l swapped
    with pytest.raises(ValueError, match="wrong sides"):
        check_sides(m, l, r)


# --- Landmark origin (fallback when no mesh is selected): (a + a + r + l) / 4 ---
def test_origin_uses_anterior_twice():
    # a=(0,20,0), r/l midpoint=(0,-20,0).
    # Landmark rule: centroid y = (20+20-20-20)/4 = 0  -> origin (0, 0, 0)
    # A plain r/l midpoint rule would give (0, -20, 0); this test guards
    # against that changing silently.
    origin, *_ = compute_occlusal_frame(
        a=Vector((0, 20, 0)), r=Vector((10, -20, 0)),
        l=Vector((-10, -20, 0)), s=Vector((0, 0, 10)),
    )
    assert close(origin, (0, 0, 0))


def test_z_axis_points_toward_superior():
    # Same landmarks but s below the plane -> z flips, x flips with it.
    kw = dict(ALIGNED, s=Vector((0.0, 0.0, -10.0)))
    _, x, y, z = compute_occlusal_frame(**kw)
    assert close(z, (0, 0, -1))
    assert close(y, (0, 1, 0))
    assert close(x, (-1, 0, 0))


# --- synthetic case (made-up points, no patient) --------------------------
# Points first placed in an ideal aligned position (anterior (0, 25, 0),
# right posterior (22, -18, 0), left posterior (-23, -17.5, 0), superior
# (0, -8, 18), base origins (0.5, -4, -9)), then moved by a known rotation
# (37 degrees about (0.3, 0.8, 0.5)) and shift (12.5, -40, 7.25) and rounded
# to 4 decimals: that is BEFORE. Aligning must undo the rotation: AFTER has
# the ideal x and z exactly, and every point moves by the same y shift
# (-3.625, set by where the toolkit puts the origin).
BEFORE = {
    "occlusalplane.anterior":        (6.1338, -16.7465, 13.8642),
    "occlusalplane.right.posterior": (35.0605, -48.9704, -7.5336),
    "occlusalplane.left.posterior":  (-1.8376, -64.4028, 13.097),
    "occlusalplane.superior":        (23.8461, -49.2445, 20.4335),
    "UpperBase":                     (9.2727, -42.6422, -1.6861),
    "LowerBase":                     (9.2727, -42.6422, -1.6861),
}
AFTER = {
    "occlusalplane.anterior":        (0.0, 21.375, 0.0),
    "occlusalplane.right.posterior": (22.0, -21.625, 0.0),
    "occlusalplane.left.posterior":  (-23.0, -21.125, 0.0),
    "occlusalplane.superior":        (0.0, -11.625, 18.0),
    "UpperBase":                     (0.5, -7.625, -9.0),
    "LowerBase":                     (0.5, -7.625, -9.0),
}


@pytest.mark.parametrize("name", list(BEFORE))
def test_synthetic_case(name):
    a = Vector(BEFORE["occlusalplane.anterior"])
    r = Vector(BEFORE["occlusalplane.right.posterior"])
    l = Vector(BEFORE["occlusalplane.left.posterior"])
    s = Vector(BEFORE["occlusalplane.superior"])
    m = build_alignment_matrix(*compute_occlusal_frame(a, r, l, s))
    check_sides(m, r, l)
    # Inputs are rounded to 4 decimals, so allow 1e-3 mm.
    assert close(m @ Vector(BEFORE[name]), AFTER[name], tol=1e-3)


# --- Fix 1 (v0.5.0): origin in the middle of the casts --------------------------
def test_origin_at_middle_moves_only_along_y():
    import numpy as np
    from core.occlusal_frame import origin_at_middle
    origin = Vector((0.0, 5.0, 0.0))
    y_axis = Vector((0.0, 1.0, 0.0))
    casts = np.array([[10.0, -30.0, -8.0], [-12.0, 22.0, 9.0], [0.0, 0.0, 0.0]])
    new = origin_at_middle(origin, y_axis, casts)
    assert tuple(new) == pytest.approx((0.0, -4.0, 0.0))     # middle of -30 .. 22


def test_origin_at_middle_follows_a_tilted_axis():
    import numpy as np
    from core.occlusal_frame import origin_at_middle
    y_axis = Vector((1.0, 1.0, 0.0)).normalized()
    casts = np.array([[0.0, 0.0, 0.0], [10.0, 10.0, 0.0]])
    new = origin_at_middle(Vector((0.0, 0.0, 0.0)), y_axis, casts)
    assert tuple(new) == pytest.approx((5.0, 5.0, 0.0))
