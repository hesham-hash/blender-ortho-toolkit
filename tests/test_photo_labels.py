# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""PYTEST (core, no Blender): core/photo_labels.py, where the values are
written on an analysis photo.

Run from the repo root (Linux):  python -m pytest tests/test_photo_labels.py
"""
import numpy as np

from core.photo_labels import corner_box, nearest_point, place_boxes


def empty(height=200, width=300):
    return np.zeros((height, width), dtype=bool)


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def test_value_goes_to_the_side_asked_for():
    box, = place_boxes([(150, 100)], [(1, 0)], [(30, 10)], empty())
    assert box[0] > 150 and box[1] < 100 < box[3]           # right of the anchor
    box, = place_boxes([(150, 100)], [(0, -1)], [(30, 10)], empty())
    assert box[3] < 100 and box[0] < 150 < box[2]           # below it


def test_value_keeps_off_a_line():
    covered = empty()
    covered[95:105, 150:] = True                            # a line to the right
    (x0, y0, x1, y1), = place_boxes([(150, 100)], [(1, 0)], [(30, 10)], covered)
    assert not covered[int(y0):int(y1) + 1, int(x0):int(x1) + 1].any()


def test_value_is_written_beside_a_line_that_runs_in_the_wanted_direction():
    # palatal height: a thin vertical line, and "outwards" is up along it
    covered = empty()
    covered[20:180, 149:152] = True
    (x0, y0, x1, y1), = place_boxes([(150, 100)], [(0, 1)], [(60, 20)], covered)
    assert not covered[int(y0):int(y1) + 1, int(x0):int(x1) + 1].any()


def test_values_do_not_cover_each_other_or_the_key():
    key = (160, 90, 200, 110)
    boxes = place_boxes([(150, 100)] * 6, [(1, 0)] * 6, [(30, 10)] * 6, empty(), [key])
    every = boxes + [key]
    assert not any(overlap(a, b) for i, a in enumerate(every) for b in every[:i])


def test_value_stays_inside_the_picture():
    for anchor in [(2, 2), (298, 198), (-50, 100), (150, 900)]:
        (x0, y0, x1, y1), = place_boxes([anchor], [(1, 1)], [(30, 10)], empty())
        assert 0 <= x0 and x1 <= 300 and 0 <= y0 and y1 <= 200, anchor


def test_colour_key_takes_a_free_corner():
    covered = empty()
    assert corner_box((50, 20), covered, 5) == (5, 175, 55, 195)        # top left
    covered[150:, :100] = True
    assert corner_box((50, 20), covered, 5) == (245, 175, 295, 195)     # top right


def test_leader_line_starts_at_the_edge_of_the_box():
    assert nearest_point((10, 10, 20, 20), (30, 15)) == (20, 15)
    assert nearest_point((10, 10, 20, 20), (0, 0)) == (10, 10)
