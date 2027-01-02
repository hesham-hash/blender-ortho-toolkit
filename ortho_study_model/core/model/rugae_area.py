# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Standardized palatal areas for superimposing upper models (v0.10.2).

Choice: both areas from Vasilakos et al. 2017
(Sci Rep 7:5838), chosen per case:

  Area A  the medial 2/3 of the third palatal rugae and a small area 5 mm
          dorsal to them (the most accurate of the five areas compared).
  Area B  area A plus a 6 mm stripe along the midpalatal suture, extending
          posteriorly to the line connecting the lingual grooves of the
          first permanent molars (similar accuracy).

The areas are built from landmarks, so they are the same every time:

  rugae.third.right.medial / .lateral   ends of the right third ruga
  rugae.third.left.medial  / .lateral   ends of the left third ruga
  UR6_lingual_groove, UL6_lingual_groove  (area B only)

Simplification: each ruga is taken as the straight line between its two
ends, so "medial 2/3" = from the medial end to 2/3 of the way to the
lateral end.

Everything is measured seen from occlusal, in the model's frame
(aligned scene: occlusal plane = XY, +Y anterior). No bpy.
"""
from mathutils import Vector

RUGAE_LANDMARKS = (
    "rugae.third.right.medial", "rugae.third.right.lateral",
    "rugae.third.left.medial", "rugae.third.left.lateral",
)
MOLAR_GROOVES = ("UR6_lingual_groove", "UL6_lingual_groove")

DORSAL_MM = 5.0             # area A depth behind the rugae
STRIPE_WIDTH_MM = 6.0       # area B midpalatal stripe
# Only vertices whose height is within this distance of the rugae points
# are kept (the palate, not the back of the cast above it).
HEIGHT_WINDOW_MM = 8.0


def _flat(frame, p):
    """Frame coordinates seen from occlusal: (x, y)."""
    local = frame.to_local(p)
    return (local.x, local.y)


def area_a_outline(points, frame):
    """Outline of area A seen from occlusal: list of (x, y) in frame
    coordinates. `points` maps the four RUGAE_LANDMARKS to positions."""
    r_med, r_lat, l_med, l_lat = (_flat(frame, points[n]) for n in RUGAE_LANDMARKS)

    def two_thirds(med, lat):
        return (med[0] + 2 / 3 * (lat[0] - med[0]), med[1] + 2 / 3 * (lat[1] - med[1]))

    front = [two_thirds(r_med, r_lat), r_med, l_med, two_thirds(l_med, l_lat)]
    back = [(x, y - DORSAL_MM) for x, y in reversed(front)]
    return front + back


def area_b_stripe(points, frame):
    """The midpalatal stripe of area B: (x, y) outline in frame coordinates,
    6 mm wide, centred on the midpoint of the two medial rugae ends, from the
    rugae line back to the line through the two molar lingual grooves."""
    r_med = _flat(frame, points["rugae.third.right.medial"])
    l_med = _flat(frame, points["rugae.third.left.medial"])
    ur6 = _flat(frame, points["UR6_lingual_groove"])
    ul6 = _flat(frame, points["UL6_lingual_groove"])
    cx = (r_med[0] + l_med[0]) / 2
    y_front = (r_med[1] + l_med[1]) / 2
    # where the molar line crosses x = cx
    if abs(ul6[0] - ur6[0]) < 1e-9:
        raise ValueError("The two molar lingual grooves are on one front-back line.")
    t = (cx - ur6[0]) / (ul6[0] - ur6[0])
    y_back = ur6[1] + t * (ul6[1] - ur6[1])
    if y_back >= y_front:
        raise ValueError("The molar lingual grooves are not behind the third rugae.")
    h = STRIPE_WIDTH_MM / 2
    return [(cx - h, y_front), (cx + h, y_front), (cx + h, y_back), (cx - h, y_back)]


def inside(outline, x, y):
    """Point-in-polygon test (even-odd rule)."""
    result = False
    n = len(outline)
    for i in range(n):
        x1, y1 = outline[i]
        x2, y2 = outline[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            if x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                result = not result
    return result


def select_area(vertices, normals, outlines, points, frame):
    """Indices of the vertices that belong to the area.

    vertices, normals  positions and normals of the upper model (world)
    outlines           list of outlines (area A, plus the stripe for B)
    points             the rugae landmark positions (to know the palate height)

    A vertex is kept if, seen from occlusal, it is inside one outline, its
    surface faces the occlusal plane (palate, not the back of the cast) and
    it is within HEIGHT_WINDOW_MM of the rugae points' height."""
    heights = [frame.to_local(points[n]).z for n in RUGAE_LANDMARKS]
    lo, hi = min(heights) - HEIGHT_WINDOW_MM, max(heights) + HEIGHT_WINDOW_MM
    down = -frame.z          # the palate of an upper model faces down, toward the teeth
    chosen = []
    for i, (p, n) in enumerate(zip(vertices, normals)):
        local = frame.to_local(p)
        if not lo <= local.z <= hi:
            continue
        if Vector(n).dot(down) <= 0.0:
            continue
        if any(inside(o, local.x, local.y) for o in outlines):
            chosen.append(i)
    return chosen


def area_outlines(points, frame, area):
    """Outlines for area 'A' or 'B'. Raises KeyError naming a missing landmark."""
    needed = RUGAE_LANDMARKS + (MOLAR_GROOVES if area == "B" else ())
    for name in needed:
        if name not in points:
            raise KeyError(f"Missing landmark: {name}")
    outlines = [area_a_outline(points, frame)]
    if area == "B":
        outlines.append(area_b_stripe(points, frame))
    elif area != "A":
        raise ValueError(f"Area must be 'A' or 'B', not {area!r}.")
    return outlines
