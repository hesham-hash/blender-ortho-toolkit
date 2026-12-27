# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""PYTEST (core, no Blender): core/section_outline.py, the outline of a cut
model as if its base were solid.

Run from the repo root (Linux):  python -m pytest tests/test_section_outline.py
"""
from core.section_outline import closed_loops, inside, solid_loops


def around(first, count):
    """The edges of a closed loop of points first, first + 1, ..."""
    names = list(range(first, first + count))
    return list(zip(names, names[1:] + names[:1]))


def outline(polygons):
    """Corners of the solid outline of some polygons [(x, z), ...]."""
    points, pairs = {}, []
    for polygon in polygons:
        pairs += around(len(points), len(polygon))
        points.update({len(points) + i: p for i, p in enumerate(polygon)})
    return [sorted(points[i] for i in loop) for loop in solid_loops(closed_loops(pairs), points)]


# A model with a flat base at z = 20 and the teeth at z = 0
SOLID = [(-10, 20), (-10, 10), (-5, 0), (0, 12), (5, 0), (10, 10), (10, 20)]


def test_solid_base_stays_as_it_is():
    assert outline([SOLID]) == [sorted(SOLID)]


def test_empty_space_open_at_the_bottom_is_left_out():
    # the same model, 2 mm walls and a roof under the palate
    pocket = [(8, 20), (8, 16), (0, 15), (-8, 16), (-8, 20)]
    assert outline([SOLID + pocket]) == [sorted(SOLID)]
    assert outline([(SOLID + pocket)[::-1]]) == [sorted(SOLID)]       # the other way around


def test_honeycomb_pockets_are_left_out():
    pockets = [(8, 20), (8, 16), (4, 16), (4, 20), (2, 20), (2, 16), (-3, 16), (-3, 20)]
    assert outline([SOLID + pockets]) == [sorted(SOLID)]


def test_closed_empty_space_is_left_out():
    cavity = [(8, 18), (8, 16), (0, 15), (-8, 16), (-8, 18)]
    assert outline([SOLID, cavity]) == [sorted(SOLID)]


def test_base_plate_between_two_drain_holes_is_left_out():
    # cut through both drain holes: the piece between them is a loop of its own
    pocket = [(6, 20), (6, 18), (8, 18), (8, 16), (0, 15), (-8, 16), (-8, 18), (-6, 18), (-6, 20)]
    plate = [(-4, 20), (-4, 18), (4, 18), (4, 20)]
    assert outline([SOLID + pocket, plate]) == [sorted(SOLID)]


def test_separate_pieces_both_stay():
    other = [(30, 20), (30, 10), (40, 10), (40, 20)]
    assert outline([SOLID, other]) == [sorted(SOLID), sorted(other)]


def test_open_scan_has_no_loop():
    assert closed_loops([(1, 2), (2, 3), (3, 4)]) == []


def test_loop_with_a_loose_end_and_two_loops_that_touch():
    loop, = closed_loops(around(0, 4) + [(2, 10), (10, 11)])
    assert sorted(loop) == [0, 1, 2, 3]
    loops = closed_loops([(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (4, 2)])
    assert sorted(sorted(loop) for loop in loops) == [[0, 1, 2], [2, 3, 4]]


def test_inside():
    square = [(0, 0), (4, 0), (4, 4), (0, 4)]
    assert inside((1, 1), square) and not inside((5, 1), square) and not inside((1, -1), square)
