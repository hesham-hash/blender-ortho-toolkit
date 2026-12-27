# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/montage.py: the board image of the views.

Run from the repo root (Linux):  python -m pytest tests
"""
import numpy as np
import pytest

from core import montage
from core.analysis_photos import PHOTOS
from core.render_views import CAMERAS


def solid(h, w, value):
    img = np.zeros((h, w, 4), dtype=np.uint8)
    img[:, :] = (value, value, value, 255)
    return img


def test_parse_layout():
    rows = montage.parse_layout("a b.png, - / c")
    assert rows == [["a.png", "b.png", None], ["c.png"]]


def test_empty_layout_is_an_error():
    with pytest.raises(ValueError):
        montage.parse_layout(" / ")


def test_default_layout_uses_every_main_view_once_and_real_photos():
    names = montage.layout_names(montage.parse_layout(montage.DEFAULT_LAYOUT))
    assert len(set(names)) == len(names) == 9
    photos = [name for name in names if name not in CAMERAS]
    assert len(photos) == 9 - len(CAMERAS)
    assert set(photos) <= {photo.filename for photo in PHOTOS}


def test_board_size():
    rows = [["a.png", "b.png", "c.png"], ["d.png"]]
    # 3 columns of 100 + 4 gaps of 10; 2 rows of 50 + 3 gaps of 10
    assert montage.board_size(rows, 100, 50, 10) == (340, 130)


def test_images_go_in_their_cells_with_gaps():
    rows = [["a.png", "b.png"], [None, "c.png"]]
    images = {"a.png": solid(4, 6, 10), "b.png": solid(4, 6, 20), "c.png": solid(4, 6, 30)}
    board, missing = montage.compose(images, rows, gap=2, background=(255, 255, 255, 255))
    assert missing == []
    assert board.shape == (2 * 4 + 3 * 2, 2 * 6 + 3 * 2, 4)
    assert (board[2:6, 2:8, 0] == 10).all()            # a: top left
    assert (board[2:6, 10:16, 0] == 20).all()          # b: top right
    assert (board[8:12, 10:16, 0] == 30).all()         # c: bottom right
    assert (board[8:12, 2:8, 0] == 255).all()          # empty cell
    assert (board[0:2, :, 0] == 255).all()             # top border


def test_smaller_image_is_centred_not_scaled():
    rows = [["big.png", "small.png"]]
    images = {"big.png": solid(6, 6, 0), "small.png": solid(2, 4, 50)}
    board, _ = montage.compose(images, rows, gap=0, background=(255, 255, 255, 255))
    cell = board[:, 6:12, 0]
    assert (cell[2:4, 1:5] == 50).all()
    assert (cell == 50).sum() == 2 * 4


def test_missing_views_are_listed_and_left_empty():
    rows = [["a.png", "b.png"]]
    board, missing = montage.compose({"a.png": solid(2, 2, 0)}, rows, gap=1)
    assert missing == ["b.png"]
    assert (board[1:3, 4:6, 0] == 255).all()


def test_nothing_rendered_is_an_error():
    with pytest.raises(ValueError):
        montage.compose({}, [["a.png"]])
