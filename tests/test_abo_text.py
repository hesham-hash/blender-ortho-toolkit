# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""PYTEST (core, no Blender): core/abo_text.py (where the back text goes).

Run from the repo root (Linux):  python -m pytest tests/test_abo_text.py
"""
import pytest

from core.abo_text import fit_back_text, wall_top_under


def flat_edge(z, half=30.0):
    return [(x / 2, z) for x in range(int(-2 * half), int(2 * half) + 1)]


def palate_edge(z_molar, z_mid, half=30.0):
    """Top edge seen from behind: low at the sides, high under the palate."""
    return [(x / 2, z_molar + (z_mid - z_molar) * (1 - (x / 2 / half) ** 2))
            for x in range(int(-2 * half), int(2 * half) + 1)]


def test_flat_edge_same_place_as_before():
    # Old rule: centre between the (only) top level and the base bottom.
    scale, z = fit_back_text(flat_edge(4.0), 1, 20.0, 60.0, 20.0, 6.0)
    assert scale == 1.0
    assert z == pytest.approx(12.0)


def test_flat_edge_mandible():
    scale, z = fit_back_text(flat_edge(-4.0), -1, -20.0, 60.0, 20.0, 6.0)
    assert scale == 1.0
    assert z == pytest.approx(-12.0)


def test_palate_text_stays_on_the_wall():
    edge = palate_edge(z_molar=2.0, z_mid=14.0)
    scale, z = fit_back_text(edge, 1, 20.0, 60.0, 20.0, 6.0)
    half_h = 6.0 * scale / 2
    top_under_text = wall_top_under(edge, 1, 20.0 * scale / 2)
    assert z - half_h >= top_under_text          # lowest letter point is on the wall
    assert z + half_h <= 20.0                    # and not past the base bottom
    assert z > (2.0 + 20.0) / 2                  # lower than the old, floating position


def test_palate_too_deep_shrinks_text():
    edge = palate_edge(z_molar=2.0, z_mid=17.0)
    scale, z = fit_back_text(edge, 1, 20.0, 60.0, 20.0, 6.0)
    assert scale < 1.0
    assert 6.0 * scale <= 0.7 * (20.0 - wall_top_under(edge, 1, 20.0 * scale / 2)) + 1e-9


def test_palate_mandible_mirror():
    up = fit_back_text(palate_edge(2.0, 14.0), 1, 20.0, 60.0, 20.0, 6.0)
    down = fit_back_text(palate_edge(-2.0, -14.0), -1, -20.0, 60.0, 20.0, 6.0)
    assert down[0] == pytest.approx(up[0])
    assert down[1] == pytest.approx(-up[1])


def test_wide_text_limited_by_wall_width():
    scale, _ = fit_back_text(flat_edge(0.0), 1, 30.0, 40.0, 72.0, 6.0)
    assert scale == pytest.approx(0.9 * 40.0 / 72.0)


def test_wall_top_under_only_looks_under_the_text():
    edge = [(-20.0, 2.0), (0.0, 10.0), (20.0, 2.0)]
    assert wall_top_under(edge, 1, 5.0) == 10.0
    assert wall_top_under([(-20.0, 2.0), (20.0, 3.0)], 1, 5.0) == 2.0   # nearest point
