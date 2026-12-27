# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/grids.py.

Run from the repo root (Linux):  python -m pytest tests
"""
from core.grids import grid_lines


def test_default_thick_grid_line_count_and_extent():
    # 80 x 60 mm, 10 mm spacing -> 9 lines along Y + 7 lines along X.
    lines = grid_lines(10, 30.0, 80.0, 60.0)
    assert len(lines) == 16
    first, last = lines[0], lines[-1]
    assert first == ((-40.0, -30.0, 30.0), (-40.0, 30.0, 30.0))
    assert last == ((-40.0, 30.0, 30.0), (40.0, 30.0, 30.0))


def test_step_truncated_to_whole_number_minimum_one():
    assert grid_lines(2.7, 0, 10, 10) == grid_lines(2, 0, 10, 10)
    assert grid_lines(0, 0, 10, 10) == grid_lines(1, 0, 10, 10)


def test_fractional_size_kept_as_is():
    # Kept on purpose: last line at 80 - 40.25, not at the edge 40.25.
    lines = grid_lines(10, 0, 80.5, 60.0)
    along_y = [l for l in lines if l[0][0] == l[1][0]]
    assert along_y[-1][0][0] == 39.75


# --- v0.12.1: automatic grid colour ---------------------------------------------
TEETH = (0.93, 0.89, 0.80)
GINGIVA = (0.84, 0.50, 0.51)


def test_lab_of_white_and_black():
    from core.grids import srgb_to_lab
    L, a, b = srgb_to_lab((1, 1, 1))
    assert abs(L - 100) < 0.1 and abs(a) < 0.1 and abs(b) < 0.1
    assert srgb_to_lab((0, 0, 0)) == (0.0, 0.0, 0.0)


def test_coloured_scan_gets_blue():
    # ivory teeth and pink gingiva: blue differs most (red is weak on the gums)
    from core.grids import most_visible_color
    assert most_visible_color([TEETH] * 60 + [GINGIVA] * 40)[0] == "blue"


def test_blue_model_does_not_get_blue():
    from core.grids import most_visible_color
    name, _ = most_visible_color([(0.1, 0.2, 0.9)] * 50)
    assert name != "blue"


def test_a_few_odd_vertices_do_not_decide():
    from core.grids import most_visible_color
    colours = [TEETH] * 95 + [(0.0, 0.0, 1.0)] * 5      # 5 % blue specks
    assert most_visible_color(colours)[0] == "blue"


def test_no_colours_gives_the_fallback():
    from core.grids import FALLBACK_COLOR, most_visible_color
    assert most_visible_color([]) == FALLBACK_COLOR
