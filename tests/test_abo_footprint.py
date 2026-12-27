# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""PYTEST (core, no Blender): core/abo_footprint.py (ABO base outline maths).

Run from the repo root (Linux):  python -m pytest tests/test_abo_footprint.py
Needs numpy and mathutils (pip install numpy mathutils pytest).
"""
import math
from types import SimpleNamespace

import numpy as np
import pytest
from mathutils import Vector

from core.abo_footprint import (
    inset_polygon,
    inside_ring,
    is_simple,
    keep_inside,
    make_footprint,
    folded_segments,
    make_ring,
    subdivide,
)

DEFAULTS = SimpleNamespace(       # the panel defaults
    buccal_angle=math.radians(65), front_angle=math.radians(25), heel_angle=math.radians(130),
    side_margin=2.0, front_margin=2.0, heel_length=13.0)


def arch_points():
    """A U-shaped cloud of points around a dental arch (x right, y anterior)."""
    t = np.linspace(-0.1 * math.pi, 1.1 * math.pi, 60)
    return np.c_[22 * np.cos(t), -10 + 32 * np.sin(t)]


def polygon_area(outline):
    xy = np.array(outline)
    return 0.5 * float(np.sum(xy[:, 0] * np.roll(xy[:, 1], -1) - np.roll(xy[:, 0], -1) * xy[:, 1]))


def square(size=10.0):
    return [(0, 0), (size, 0), (size, size), (0, size)]


# ---------------------------------------------------------------- make_footprint
def test_maxillary_outline_shape():
    pts = arch_points()
    outline, heel_cut = make_footprint(pts, pts, -25.0, DEFAULTS, mandible=False)
    assert len(outline) == 7                                 # back, 2 heels, 2 canine corners, apex
    assert polygon_area(outline) > 0                         # counter-clockwise
    assert outline[0][1] == outline[1][1] == -25.0           # posterior wall at y_back
    assert heel_cut == 0.0


def test_outline_is_symmetric():
    pts = arch_points()
    outline, _ = make_footprint(pts, pts, -25.0, DEFAULTS, mandible=False)
    xs = sorted(round(x, 9) for x, _ in outline)
    assert xs == sorted(round(-x, 9) for x in xs)


def test_mandibular_front_is_an_arc():
    pts = arch_points()
    outline, _ = make_footprint(pts, pts, -25.0, DEFAULTS, mandible=True)
    assert len(outline) == 4 + 21                            # ARC_SEGMENTS + 1 arc points


def test_all_points_inside_the_outline():
    pts = arch_points()
    outline, _ = make_footprint(pts, pts, -25.0, DEFAULTS, mandible=False)
    a = np.array(outline)
    b = np.roll(a, -1, axis=0)
    assert all(inside_ring(p, a, b) for p in pts)


def test_impossible_settings_raise():
    pts = arch_points()
    bad = SimpleNamespace(**{**vars(DEFAULTS), "heel_length": 500.0})
    with pytest.raises(ValueError):
        make_footprint(pts, pts, -25.0, bad, mandible=False)


# ---------------------------------------------------------------- small helpers
def test_inside_ring_square():
    a = np.array(square())
    b = np.roll(a, -1, axis=0)
    assert inside_ring(np.array((5.0, 5.0)), a, b)
    assert not inside_ring(np.array((15.0, 5.0)), a, b)


def test_keep_inside_pushes_point_in_by_gap():
    p = keep_inside(Vector((12.0, 5.0)), square(), gap=0.3)
    assert abs(p.x - 9.7) < 1e-5 and abs(p.y - 5.0) < 1e-5


def test_subdivide_spacing():
    pts = subdivide(square(10.0), 1.2)
    assert len(pts) == 4 * 9                                 # ceil(10 / 1.2) = 9 per side
    gaps = [(pts[i] - pts[(i + 1) % len(pts)]).length for i in range(len(pts))]
    assert max(gaps) <= 1.2


def test_inset_square():
    pts = inset_polygon([Vector(p) for p in [(0, 0), (10, 0), (10, 10), (0, 10)]], 2.0)
    assert [tuple(round(c, 6) for c in p) for p in pts] == [(2, 2), (8, 2), (8, 8), (2, 8)]


def test_is_simple():
    assert is_simple(np.array(square(), dtype=float))
    bow_tie = np.array([(0, 0), (10, 10), (10, 0), (0, 10)], dtype=float)
    assert not is_simple(bow_tie)


def test_make_ring_of_a_circle_stays_inside_and_simple():
    t = np.linspace(0, 2 * math.pi, 80, endpoint=False)
    border = [(15 * math.cos(a), 15 * math.sin(a), 1.0) for a in t]
    outline = [(-20, -20), (20, -20), (20, 20), (-20, 20)]
    ring, positions = make_ring(border, outline)
    assert is_simple(ring[:, :2])
    assert len(positions) == len(border) and positions[0] == 0.0 and positions[-1] < 1.0
    assert np.allclose(ring[:, 2], 1.0)


def test_folded_segments():
    assert folded_segments(np.array(square(), dtype=float)) == []
    bow_tie = np.array([(0, 0), (10, 10), (10, 0), (0, 10)], dtype=float)
    assert folded_segments(bow_tie) != []


def circle_with_fold(radius=15.0, fold_at=0.0, fold_length=0.3):
    """A circular border that doubles back on itself once (like a cut along a
    vertical wall, or a thin flap of scan, seen from above)."""
    t = list(np.arange(fold_at, fold_at + fold_length, 0.02))
    t += t[-2::-1] + list(np.arange(fold_at + 0.02, fold_at + 2 * math.pi, 0.02))
    return [(radius * math.cos(a), radius * math.sin(a), 1.0) for a in t]


def distance_to_ring(point, ring):
    a, b = ring[:, :2], np.roll(ring[:, :2], -1, axis=0)
    seg = b - a
    t = np.clip(((point - a) * seg).sum(1) / ((seg * seg).sum(1) + 1e-12), 0, 1)
    return np.linalg.norm(a + t[:, None] * seg - point, axis=1).min()


def test_make_ring_smooths_only_around_a_fold():
    # v0.12.1: a single fold used to make the WHOLE ring shrink inwards
    # (a groove around the base). Now only the fold is smoothed away.
    border = circle_with_fold()
    outline = [(-20, -20), (20, -20), (20, 20), (-20, 20)]
    assert not is_simple(np.array(border)[:, :2])
    ring, positions = make_ring(border, outline)
    assert is_simple(ring[:, :2])
    assert len(positions) == len(border)
    far = [p for p in border if math.atan2(p[1], p[0]) % (2 * math.pi) > 1.0
           and math.atan2(p[1], p[0]) % (2 * math.pi) < 2 * math.pi - 0.7]
    gaps = [distance_to_ring(np.array(p[:2]), ring) for p in far]
    assert max(gaps) < 0.1, max(gaps)          # 5 light passes alone give ~0.06 here


def test_make_ring_of_a_clean_border_is_five_smoothing_passes():
    # Borders that are clean after the first 5 passes give the same ring as before.
    t = np.linspace(0, 2 * math.pi, 80, endpoint=False)
    border = [(15 * math.cos(a), 12 * math.sin(a), 0.1 * a) for a in t]
    outline = [(-20, -20), (20, -20), (20, 20), (-20, 20)]
    ring, _ = make_ring(border, outline, spacing=0.8)
    co = np.array(border)
    closed = np.vstack([co, co[:1]])
    length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))]
    m = max(60, int(length[-1] / 0.8))
    at = np.arange(m) / m * length[-1]
    expected = np.column_stack([np.interp(at, length, closed[:, k]) for k in range(3)])
    for _ in range(5):
        expected = (np.roll(expected, 1, axis=0) + 2 * expected + np.roll(expected, -1, axis=0)) / 4
    assert np.allclose(ring, expected)
