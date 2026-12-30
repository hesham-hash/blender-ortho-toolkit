# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Suggested places for new points: a standard arch. No bpy.

Nothing here changes a measurement: it only decides WHERE a new landmark
starts. Coordinates are plain (x, y, z) tuples in the ALIGNED frame:
+X patient's right, +Y anterior, +Z toward the upper model, occlusal plane = XY.

1. The three occlusal plane landmarks (placed by the user and used by Align)
   give the arch size: occlusalplane.anterior is at the incisors,
   occlusalplane.right/left.posterior at the first molars.
2. A parabola y = y_front - c * x**2 is fitted through them (one for each
   jaw; the lower one 2.5 mm behind the upper, for the overjet).
3. The teeth are put along it, one average tooth width apart
   (AVERAGE_WIDTHS, textbook means), from the midline backwards.

An analysis file gives each of its points a place on this arch, for example
    place=lambda arch: arch.on_tooth("UR6", 0.3, inward=2.0)
tools/landmark_setup.py then moves the point onto the nearest surface of
the upper or lower cast.
"""
import math

# Average mesiodistal crown widths in mm, central incisor to first molar
# (textbook means; only used to spread the default points along the arch).
AVERAGE_WIDTHS = {
    "upper": (8.6, 6.6, 7.6, 7.0, 6.5, 10.2),
    "lower": (5.4, 5.9, 6.9, 7.0, 7.1, 11.2),
}

OVERJET_MM = 2.5          # lower arch starts this far behind the upper one
CONTACT_HEIGHT_MM = 2.0   # contact points this far from the occlusal plane, into the crown
CONTACT_GAP_MM = 0.3      # mesial of one tooth / distal of the next: this far apart,
                          # so both empties can be clicked

# Used when the occlusal plane landmarks are missing (aligned scene assumed).
DEFAULT_ANTERIOR = (0.0, 20.0, 0.0)
DEFAULT_POSTERIOR_HALF_WIDTH = 25.0
DEFAULT_ARCH_DEPTH = 28.0


def fit_arch(anterior, right_posterior, left_posterior):
    """(y_front, c) of y = y_front - c * x**2 through the anterior point
    and the mean of the two posterior points (x = half their distance)."""
    half_width = abs(right_posterior[0] - left_posterior[0]) / 2
    depth = anterior[1] - (right_posterior[1] + left_posterior[1]) / 2
    if half_width < 1e-6 or depth <= 0:
        raise ValueError("Occlusal plane landmarks do not form an arch "
                         "(posterior points must be behind the anterior one, on both sides). "
                         "Run Align first.")
    return anterior[1], depth / half_width ** 2


def point_at_arc_length(y_front, c, length, side):
    """(x, y) on the parabola at `length` mm along it from the midline.
    side = +1 (patient's right, +X) or -1 (left)."""
    # Simple numeric walk (0.05 mm steps): readable and more than precise
    # enough for a starting position.
    x, walked, step = 0.0, 0.0, 0.05
    while walked < length:
        dx = min(step, length - walked)
        slope = 2 * c * x
        x += dx / math.sqrt(1 + slope * slope)
        walked += dx
    return side * x, y_front - c * x * x


def inward_normal(c, x):
    """Unit (x, y) normal of the parabola at x, pointing to the inside of the
    arch (lingual / palatal)."""
    # tangent (1, -2cx) -> normals (2cx, 1) or (-2cx, -1); inside = toward -Y
    nx, ny = -2 * c * x, -1.0
    length = math.hypot(nx, ny)
    return nx / length, ny / length


def middle(p, q):
    """The point halfway between two points."""
    return tuple((a + b) / 2 for a, b in zip(p, q))


class ArchForm:
    """The standard arch, sized by the three occlusal plane points (or a
    default size without them). Teeth are named "UR1" ... "LL6".

    mesial, distal, centre, on_tooth give (x, y, z). `inward` moves a point
    that many mm to the lingual or palatal side (negative = outward), `up`
    that many mm toward the upper model (negative = down).
    Also: anterior, right_posterior, left_posterior (the three points),
    y_front (front of the upper arch), centre_y (middle of the arch, front to
    back), z0 (height of the occlusal plane)."""

    def __init__(self, anterior=None, right_posterior=None, left_posterior=None):
        if anterior is None or right_posterior is None or left_posterior is None:
            back = DEFAULT_ANTERIOR[1] - DEFAULT_ARCH_DEPTH
            anterior = DEFAULT_ANTERIOR
            right_posterior = (DEFAULT_POSTERIOR_HALF_WIDTH, back, 0.0)
            left_posterior = (-DEFAULT_POSTERIOR_HALF_WIDTH, back, 0.0)
        self.anterior = tuple(anterior)
        self.right_posterior = tuple(right_posterior)
        self.left_posterior = tuple(left_posterior)
        self.y_front, self._c = fit_arch(anterior, right_posterior, left_posterior)
        self.z0 = anterior[2]
        self.centre_y = (anterior[1] + (right_posterior[1] + left_posterior[1]) / 2) / 2

    @staticmethod
    def _space(tooth):
        """(start, width): how far along the arch the tooth's space starts,
        from the midline, and how wide it is."""
        widths = AVERAGE_WIDTHS["upper" if tooth[0] == "U" else "lower"]
        n = int(tooth[2])
        start = 0.0
        for width in widths[:n - 1]:        # not sum(): it rounds differently from Python 3.12 on
            start += width
        return start, widths[n - 1]

    def _at(self, tooth, length, inward=0.0, up=0.0):
        """The point `length` mm along the tooth's side of the arch from the midline."""
        front, z = self.y_front, self.z0 + CONTACT_HEIGHT_MM
        if tooth[0] == "L":
            front, z = self.y_front - OVERJET_MM, self.z0 - CONTACT_HEIGHT_MM
        x, y = point_at_arc_length(front, self._c, length, +1 if tooth[1] == "R" else -1)
        nx, ny = inward_normal(self._c, x)
        return (x + inward * nx, y + inward * ny, z + up)

    def mesial(self, tooth):
        """Mesial contact point."""
        start, _ = self._space(tooth)
        return self._at(tooth, start + CONTACT_GAP_MM / 2)

    def distal(self, tooth):
        """Distal contact point."""
        start, width = self._space(tooth)
        return self._at(tooth, start + width - CONTACT_GAP_MM / 2)

    def centre(self, tooth, inward=0.0, up=0.0):
        """Middle of the tooth."""
        start, width = self._space(tooth)
        return self._at(tooth, start + width / 2, inward, up)

    def on_tooth(self, tooth, fraction, inward=0.0, up=0.0):
        """`fraction` of the way from the tooth's mesial end (0) to its distal
        end (1)."""
        start, width = self._space(tooth)
        return self._at(tooth, start + fraction * width, inward, up)
