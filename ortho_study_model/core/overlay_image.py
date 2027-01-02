# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Drawing the measurement overlay onto a rendered image (v0.12.1).

No bpy. The image is a numpy array of shape (height, width, 4) with values
0-1 (RGBA), row 0 at the BOTTOM (the way Blender stores image pixels).
Positions are (x, y) in pixels from the bottom-left corner.

Lines are anti-aliased: a pixel is covered by how far its centre is from
the line, so edges are soft instead of jagged. Colours are painted over
the image ("alpha over").
"""
import math

import numpy as np


def _paint(pixels, x0, y0, coverage, color):
    """Paint `color` over the block of pixels starting at (x0, y0), each
    pixel by its `coverage` (0-1, same shape as the block)."""
    h, w = coverage.shape
    block = pixels[y0:y0 + h, x0:x0 + w]
    amount = (coverage * color[3])[..., None]
    block[..., :3] = block[..., :3] * (1 - amount) + np.asarray(color[:3]) * amount
    block[..., 3:] = block[..., 3:] + amount * (1 - block[..., 3:])


def _box(pixels, xmin, ymin, xmax, ymax):
    """Pixel block (x0, y0, x1, y1) covering the box, clipped to the image;
    None if it is outside the image."""
    height, width = pixels.shape[:2]
    x0, y0 = max(0, int(math.floor(xmin))), max(0, int(math.floor(ymin)))
    x1, y1 = min(width, int(math.ceil(xmax)) + 1), min(height, int(math.ceil(ymax)) + 1)
    if x0 >= x1 or y0 >= y1:
        return None
    return x0, y0, x1, y1


def draw_segment(pixels, start, end, color, width):
    """A straight line from `start` to `end`, `width` pixels wide."""
    reach = width / 2 + 1
    box = _box(pixels, min(start[0], end[0]) - reach, min(start[1], end[1]) - reach,
               max(start[0], end[0]) + reach, max(start[1], end[1]) + reach)
    if box is None:
        return
    x0, y0, x1, y1 = box
    ys, xs = np.mgrid[y0:y1, x0:x1] + 0.5            # pixel centres
    sx, sy = start
    dx, dy = end[0] - sx, end[1] - sy
    length2 = dx * dx + dy * dy
    if length2 == 0:
        t = np.zeros_like(xs)
    else:
        t = np.clip(((xs - sx) * dx + (ys - sy) * dy) / length2, 0, 1)
    distance = np.hypot(xs - (sx + t * dx), ys - (sy + t * dy))
    _paint(pixels, x0, y0, np.clip(width / 2 + 0.5 - distance, 0, 1), color)


def draw_dot(pixels, centre, radius, color):
    """A filled circle."""
    box = _box(pixels, centre[0] - radius - 1, centre[1] - radius - 1,
               centre[0] + radius + 1, centre[1] + radius + 1)
    if box is None:
        return
    x0, y0, x1, y1 = box
    ys, xs = np.mgrid[y0:y1, x0:x1] + 0.5
    distance = np.hypot(xs - centre[0], ys - centre[1])
    _paint(pixels, x0, y0, np.clip(radius + 0.5 - distance, 0, 1), color)


def draw_rectangle(pixels, xmin, ymin, xmax, ymax, color):
    """A filled rectangle (whole pixels), e.g. behind a label."""
    box = _box(pixels, xmin, ymin, xmax - 1, ymax - 1)
    if box is None:
        return
    x0, y0, x1, y1 = box
    _paint(pixels, x0, y0, np.ones((y1 - y0, x1 - x0)), color)


def sizes_for_height(height):
    """Line widths, dot radius and text size in pixels for an image
    `height` pixels high, so the overlay looks the same at any resolution
    (about 3 px wide lines on a 1000 px high image)."""
    scale = height / 1000
    return {                                        # never thinner than 1.5 px
        "measured": max(2.5, 3.0 * scale),
        "curve": max(2.0, 2.5 * scale),
        "reference": max(1.5, 1.8 * scale),
        "dashed": max(1.5, 1.8 * scale),
        "dot": max(2.5, 4.0 * scale),
        "text": max(10, round(22 * scale)),
        "padding": max(2, round(4 * scale)),
    }
