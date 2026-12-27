# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/overlay_image.py (v0.12.1): drawing the measurement
overlay onto a rendered image. Run from the repo root:  python -m pytest tests
"""
import numpy as np

from core.overlay_image import draw_dot, draw_rectangle, draw_segment, sizes_for_height

RED = (1.0, 0.0, 0.0, 1.0)


def blank(width=40, height=30):
    image = np.zeros((height, width, 4), dtype=np.float32)
    image[..., 3] = 1.0
    return image


def test_horizontal_line_covers_its_row_only():
    image = blank()
    draw_segment(image, (5, 10.5), (30, 10.5), RED, 1.0)     # row 10 (pixel centres at .5)
    assert np.allclose(image[10, 5:30, 0], 1.0)
    assert np.allclose(image[10, 5:30, 1:3], 0.0)
    assert image[10, 0, 0] == 0 and image[10, 39, 0] == 0    # not past the ends (+ soft edge)
    assert image[15, 15, 0] == 0 and image[5, 15, 0] == 0
    assert np.allclose(image[..., 3], 1.0)                   # opaque image stays opaque


def test_line_is_drawn_over_with_its_alpha_and_clipped_to_the_image():
    image = blank()
    image[..., :3] = 0.5
    draw_segment(image, (-10, 5.5), (100, 5.5), (1.0, 1.0, 1.0, 0.5), 1.0)
    assert np.allclose(image[5, :, :3], 0.75)               # half white over grey
    draw_segment(image, (-50, -50), (-40, -40), RED, 3.0)    # outside: nothing, no error


def test_dot_and_rectangle():
    image = blank()
    draw_dot(image, (20, 15), 3.0, RED)
    assert image[15, 20, 0] == 1.0 and image[15, 25, 0] == 0.0
    draw_rectangle(image, 2, 2, 6, 4, (0, 0, 1.0, 1.0))
    assert np.allclose(image[2:4, 2:6, 2], 1.0)
    assert image[4, 2, 2] == 0 and image[2, 6, 2] == 0


def test_transparent_background_gets_the_line_alpha():
    image = np.zeros((10, 10, 4), dtype=np.float32)
    draw_segment(image, (0, 5.5), (10, 5.5), (1.0, 1.0, 0.0, 0.8), 1.0)
    assert np.allclose(image[5, 2:8, 3], 0.8)


def test_sizes_grow_with_the_image():
    small, large = sizes_for_height(400), sizes_for_height(3000)
    assert small["measured"] == 2.5 and large["measured"] == 9.0
    assert large["text"] == 66 and small["text"] == 10
