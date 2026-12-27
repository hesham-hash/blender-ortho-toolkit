# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
import pytest
from mathutils import Vector

from core.model.geometry import Frame
from core.model.rugae_area import (area_a_outline, area_b_stripe, area_outlines,
                                   inside, select_area)

WORLD = Frame.world()       # aligned: +x patient's right, +y anterior, +z up
POINTS = {
    "rugae.third.right.medial": Vector((2, 20, 10)),
    "rugae.third.right.lateral": Vector((14, 17, 9)),
    "rugae.third.left.medial": Vector((-2, 20, 10)),
    "rugae.third.left.lateral": Vector((-14, 17, 9)),
    "UR6_lingual_groove": Vector((18, 0, 4)),
    "UL6_lingual_groove": Vector((-18, 0, 4)),
}


def test_area_a_outline():
    o = area_a_outline(POINTS, WORLD)
    # medial 2/3 of the right ruga: from (2, 20) two thirds toward (14, 17)
    assert o[0] == pytest.approx((10, 18))
    assert o[1] == pytest.approx((2, 20)) and o[2] == pytest.approx((-2, 20))
    assert o[3] == pytest.approx((-10, 18))
    # back edge 5 mm behind
    assert o[4] == pytest.approx((-10, 13)) and o[7] == pytest.approx((10, 13))


def test_inside_area_a():
    o = area_a_outline(POINTS, WORLD)
    assert inside(o, 0, 17)          # behind the rugae, on the midline
    assert inside(o, 8, 15)
    assert not inside(o, 0, 21)      # in front of the rugae
    assert not inside(o, 0, 14.5)    # more than 5 mm behind (back edge at 15 on the midline)
    assert not inside(o, 12, 16)     # lateral third of the ruga


def test_area_b_stripe():
    s = area_b_stripe(POINTS, WORLD)
    assert s == [pytest.approx((-3, 20)), pytest.approx((3, 20)),
                 pytest.approx((3, 0)), pytest.approx((-3, 0))]
    outlines = area_outlines(POINTS, WORLD, "B")
    assert any(inside(o, 0, 5) for o in outlines)          # stripe
    assert not any(inside(o, 5, 5) for o in outlines)      # beside the stripe


def test_missing_landmark_named():
    pts = dict(POINTS)
    del pts["UL6_lingual_groove"]
    area_outlines(pts, WORLD, "A")                         # A doesn't need it
    with pytest.raises(KeyError, match="UL6_lingual_groove"):
        area_outlines(pts, WORLD, "B")


def test_select_area_keeps_only_palate_facing_down_near_rugae_height():
    outlines = area_outlines(POINTS, WORLD, "A")
    verts = [Vector((0, 17, 10)),    # palate inside the area     -> kept
             Vector((0, 17, 25)),    # back of the cast above it  -> too high
             Vector((0, 17, 10)),    # same spot, facing up        -> not palate
             Vector((0, 25, 10))]    # outside the area
    normals = [Vector((0, 0, -1)), Vector((0, 0, -1)), Vector((0, 0, 1)), Vector((0, 0, -1))]
    assert select_area(verts, normals, outlines, POINTS, WORLD) == [0]


def test_works_in_a_rotated_frame():
    import math
    from mathutils import Matrix
    move = Matrix.Translation((5, -3, 2)) @ Matrix.Rotation(math.radians(30), 4, "Z")
    frame = Frame(move @ Vector((0, 0, 0)), move.to_3x3() @ Vector((1, 0, 0)),
                  move.to_3x3() @ Vector((0, 1, 0)), move.to_3x3() @ Vector((0, 0, 1)))
    pts = {k: move @ v for k, v in POINTS.items()}
    assert area_a_outline(pts, frame)[0] == pytest.approx((10, 18), abs=1e-4)
