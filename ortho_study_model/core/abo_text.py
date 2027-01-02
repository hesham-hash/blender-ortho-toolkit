# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""ABO base: where the back text goes on the posterior wall. No bpy here.

Seen from behind, the top edge of the posterior wall is not straight when
"Rim follows border" is on: it is low at the molars and rises under the
palate. The text must stay on the wall, i.e. between the wall's top edge
(over the width the text covers) and the base bottom. Before v0.10.1 the
text was centred below the LOWEST top point, so with a deep palatal vault
the letters hung in the air under the palate.

Coordinates as in core/abo_footprint.py: 1 unit = 1 mm, x = 0 midline.
`sign` is +1 for the maxilla (base above the cast), -1 for the mandible.
"""

WIDTH_FILL = 0.9      # text at most 90% of the wall width (as before)
HEIGHT_FILL = 0.7     # and at most 70% of the free wall height (as before)
SIDE_MARGIN = 1.0     # mm checked beyond each end of the text


def wall_top_under(top_edge, sign, half_width, margin=SIDE_MARGIN):
    """Highest point (towards the base bottom) of the wall's top edge
    for |x| <= half_width + margin.

    `top_edge` is a list of (x, z) points on the wall's top edge. If no
    point falls in that range (very narrow text), the nearest point to
    the midline is used.
    """
    near = [z for x, z in top_edge if abs(x) <= half_width + margin]
    if not near:
        near = [min(top_edge, key=lambda p: abs(p[0]))[1]]
    return sign * max(sign * z for z in near)


def fit_back_text(top_edge, sign, z_bottom, wall_width, text_width, text_height):
    """Scale and vertical centre for the back text.

    top_edge:    (x, z) points on the posterior wall's top edge
    z_bottom:    z of the base bottom (sign * base height)
    wall_width:  width of the posterior wall (mm)
    text_width, text_height: size of the text at full size (mm)

    Returns (scale, z_centre). scale is at most 1 (the text is never
    enlarged). The text is centred horizontally on x = 0 (as before).

    A smaller text covers less width, so the free wall height under it can
    grow; the scale is refined until it no longer has to shrink.
    """
    scale = min(1.0, WIDTH_FILL * wall_width / text_width)
    z_top = wall_top_under(top_edge, sign, text_width * scale / 2)
    for _ in range(20):
        fit = min(scale, HEIGHT_FILL * abs(z_bottom - z_top) / text_height)
        if fit >= scale:
            break
        scale = fit
        z_top = wall_top_under(top_edge, sign, text_width * scale / 2)
    # The loop ends only when the text at `scale` fits below z_top.
    return scale, (z_top + z_bottom) / 2
