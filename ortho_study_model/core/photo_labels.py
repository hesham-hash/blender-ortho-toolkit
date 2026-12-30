# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Where the values are written on an analysis photo. numpy only, no bpy.

Positions are in pixels from the bottom-left corner of the picture. A
value is written close to its line, on the side asked for, and moved
further away when it would cover a line or another value.
"""
import math

import numpy as np

DIRECTIONS = 24         # directions tried around a line
DISTANCES = 10          # distances tried in each direction


def _covered_table(covered):
    """Summed-area table: how many covered pixels are in any box, at once."""
    table = np.zeros((covered.shape[0] + 1, covered.shape[1] + 1), dtype=np.int64)
    table[1:, 1:] = np.cumsum(np.cumsum(covered, axis=0, dtype=np.int64), axis=1)
    return table


def _covered_pixels(table, box):
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    return int(table[y1, x1] - table[y0, x1] - table[y1, x0] + table[y0, x0])


def _overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def place_boxes(anchors, directions, sizes, covered, taken=()):
    """Boxes (xmin, ymin, xmax, ymax), one per value.

    anchors     (x, y) each value belongs to (the middle of its line)
    directions  (dx, dy) in which each value should go, e.g. outwards
    sizes       (width, height) of each value's box
    covered     True where the picture already has a line (height, width)
    taken       boxes that must stay free, e.g. the colour key

    For each value the box with the lowest cost is chosen: covering a line
    costs most, then the distance, then the angle to the wanted direction.
    A box never covers another box unless there is no room at all."""
    height, width = covered.shape
    table = _covered_table(covered)
    taken = list(taken)
    boxes = []
    for (ax, ay), (dx, dy), (w, h) in zip(anchors, directions, sizes):
        wanted = math.atan2(dy, dx)
        best = None
        for i in range(DIRECTIONS):
            turn = 2 * math.pi * i / DIRECTIONS
            ux, uy = math.cos(wanted + turn), math.sin(wanted + turn)
            # first distance: the box just touches the anchor from outside
            touch = min(w / 2 / abs(ux) if abs(ux) > 1e-9 else math.inf,
                        h / 2 / abs(uy) if abs(uy) > 1e-9 else math.inf)
            angle = min(turn, 2 * math.pi - turn)
            for k in range(DISTANCES):
                distance = touch + h * (0.35 + 0.5 * k)
                x, y = ax + ux * distance - w / 2, ay + uy * distance - h / 2
                box = (x, y, x + w, y + h)
                if x < 0 or y < 0 or x + w > width or y + h > height:
                    continue
                cost = (1000 * any(_overlap(box, other) for other in taken)
                        + 80 * _covered_pixels(table, box) / (w * h)
                        + 0.5 * k + 1.2 * angle)
                if best is None or cost < best[0]:
                    best = (cost, box)
        # an anchor outside the picture: at the edge, as close as possible
        if best is None:
            x = min(max(ax - w / 2, 0), max(width - w, 0))
            y = min(max(ay - h / 2, 0), max(height - h, 0))
            best = (0, (x, y, x + w, y + h))
        boxes.append(best[1])
        taken.append(best[1])
    return boxes


def corner_box(size, covered, margin):
    """Box of the colour key, in the corner with the fewest lines under it
    (top left if all are equally free)."""
    height, width = covered.shape
    w, h = min(size[0], width - 2 * margin), min(size[1], height - 2 * margin)
    table = _covered_table(covered)
    corners = [(margin, height - margin - h), (width - margin - w, height - margin - h),
               (margin, margin), (width - margin - w, margin)]
    boxes = [(x, y, x + w, y + h) for x, y in corners]
    return min(boxes, key=lambda box: _covered_pixels(table, box))


def nearest_point(box, point):
    """The point of the box closest to `point` (where a leader line starts)."""
    return min(max(point[0], box[0]), box[2]), min(max(point[1], box[1]), box[3])
