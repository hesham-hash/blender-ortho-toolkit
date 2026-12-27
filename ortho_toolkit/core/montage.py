# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Render montage: the rendered views put together on one board image
(v0.6.0). numpy only, no bpy.

The layout is plain text, so it can be changed in the Render panel:
rows are separated by "/", view names by spaces or commas, "-" is an
empty cell. The ".png" may be left out. Example (the default):

    rightside frontal leftside / upper arch_symmetry_upper curve_of_spee_right / lower arch_symmetry_lower curve_of_spee_left

Every cell has the size of the largest image; an image is centred in its
cell and never scaled. Images are arrays of shape (height, width, 4)
(RGBA), first row = TOP of the picture.
"""
import numpy as np

DEFAULT_LAYOUT = ("rightside frontal leftside / "
                  "upper arch_symmetry_upper curve_of_spee_right / "
                  "lower arch_symmetry_lower curve_of_spee_left")
DEFAULT_GAP_PX = 20
EMPTY = "-"


def parse_layout(text):
    """Layout text -> list of rows, each a list of file names ("frontal.png")
    or None for an empty cell. Raises ValueError for an empty layout."""
    rows = []
    for row_text in text.split("/"):
        names = row_text.replace(",", " ").split()
        if not names:
            continue
        rows.append([None if n == EMPTY else (n if n.lower().endswith(".png") else n + ".png")
                     for n in names])
    if not rows:
        raise ValueError("The board layout is empty.")
    return rows


def layout_names(rows):
    """Every file name used in the layout, in reading order."""
    return [name for row in rows for name in row if name is not None]


def board_size(rows, cell_width, cell_height, gap):
    """(width, height) of the board in pixels."""
    columns = max(len(row) for row in rows)
    return (columns * cell_width + (columns + 1) * gap,
            len(rows) * cell_height + (len(rows) + 1) * gap)


def compose(images, rows, gap=DEFAULT_GAP_PX, background=(255, 255, 255, 255)):
    """Put the images on one board.

    images      {file name: array (h, w, 4)}; all arrays of the same dtype
    rows        from parse_layout()
    gap         pixels between cells and around the border
    background  RGBA of the board, in the dtype of the images

    Returns (board array, list of layout names that had no image).
    A missing image leaves its cell empty."""
    present = [images[n] for n in layout_names(rows) if n in images]
    if not present:
        raise ValueError("None of the views in the layout has been rendered yet.")
    cell_h = max(img.shape[0] for img in present)
    cell_w = max(img.shape[1] for img in present)
    width, height = board_size(rows, cell_w, cell_h, gap)

    board = np.empty((height, width, 4), dtype=present[0].dtype)
    board[:, :] = background
    missing = []
    for r, row in enumerate(rows):
        for c, name in enumerate(row):
            if name is None:
                continue
            if name not in images:
                missing.append(name)
                continue
            img = images[name]
            h, w = img.shape[:2]
            top = gap + r * (cell_h + gap) + (cell_h - h) // 2
            left = gap + c * (cell_w + gap) + (cell_w - w) // 2
            board[top:top + h, left:left + w] = img
    return board, missing
