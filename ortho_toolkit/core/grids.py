# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The lines of the millimetre grid and its automatic colour. Plain Python
numbers, no bpy, no mathutils.
"""


def grid_lines(step, z_height, grid_size_x, grid_size_y):
    """Lines of a grid centred on (0, 0) at height z_height, spacing = step (mm).

    Returns a list of (start, end) pairs of (x, y, z) tuples: first the
    lines running along Y (one per x), then the lines running along X.

    NOTES (kept on purpose, see the plane/grids flags):
    - step is truncated to a whole number, minimum 1 (2.7 -> 2).
    - The NUMBER of lines uses the grid size truncated to a whole number,
      but the line ends use the exact size. With a width of 80.5 the last
      line sits at x = 80 - 40.25 = 39.75, not at the edge (40.25).
    """
    x_offset = grid_size_x / 2
    y_offset = grid_size_y / 2
    step = max(int(step), 1)

    lines = []
    for x in range(0, int(grid_size_x) + 1, step):
        lines.append(((x - x_offset, -y_offset, z_height),
                      (x - x_offset, grid_size_y - y_offset, z_height)))

    for y in range(0, int(grid_size_y) + 1, step):
        lines.append(((-x_offset, y - y_offset, z_height),
                      (grid_size_x - x_offset, y - y_offset, z_height)))

    return lines


# ----------------------------------------------------------------------------
# Automatic grid colour (v0.12.1, "Auto from the model's colors")
# ----------------------------------------------------------------------------
# Candidate line colours, sRGB 0-1. The first one wins a tie.
CANDIDATE_COLORS = (
    ("blue", (0.0, 0.0, 1.0)),
    ("green", (0.0, 0.69, 0.0)),
    ("magenta", (1.0, 0.0, 1.0)),
    ("cyan", (0.0, 0.78, 1.0)),
    ("yellow", (1.0, 0.86, 0.0)),
    ("red", (1.0, 0.0, 0.0)),
    ("black", (0.0, 0.0, 0.0)),
)
AUTO_PERCENTILE = 10     # score = the 10 % least different model colours
FALLBACK_COLOR = CANDIDATE_COLORS[0]     # used when the model has no colours


def srgb_to_lab(rgb):
    """CIELAB (L, a, b) of an sRGB colour with values 0-1 (D65 white)."""
    def linear(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (linear(c) for c in rgb[:3])
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    return (116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z)))


def colour_difference(lab1, lab2):
    """Delta E (CIE76): distance between two Lab colours. About 2.3 is the
    smallest difference the eye notices; above 50 = very different colours."""
    return sum((p - q) ** 2 for p, q in zip(lab1, lab2)) ** 0.5


def most_visible_color(model_colors):
    """(name, (r, g, b)) of the candidate that stands out most on the model.

    model_colors: sRGB colours (0-1) sampled from the scan. For each
    candidate, the colour difference to every model colour is taken and
    the score is the AUTO_PERCENTILE-th percentile (so the few least
    different areas count, not single odd vertices). Highest score wins.
    No colours -> FALLBACK_COLOR."""
    labs = [srgb_to_lab(c) for c in model_colors]
    if not labs:
        return FALLBACK_COLOR
    best, best_score = None, -1.0
    for name, rgb in CANDIDATE_COLORS:
        lab = srgb_to_lab(rgb)
        diffs = sorted(colour_difference(lab, m) for m in labs)
        score = diffs[min(len(diffs) - 1, len(diffs) * AUTO_PERCENTILE // 100)]
        if score > best_score:
            best, best_score = (name, rgb), score
    return best
