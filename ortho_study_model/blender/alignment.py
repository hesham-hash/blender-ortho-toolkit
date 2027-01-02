# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Is the scene aligned to the occlusal plane?

In an aligned scene the occlusal frame (built from the four landmarks set
in the Align panel) equals the world axes: occlusal plane at Z = 0,
+Z toward the upper model, +Y anterior.

Same test as the one abo_base has always used (tolerances: 0.1 mm for the
plane height, 0.999 for the axis directions). Shared since v0.5.0 (fix 8)
so measurements can warn too.
"""
from mathutils import Vector

from ..core.occlusal_frame import compute_occlusal_frame
from .scene import get_world_location

ALIGNED = "aligned"
NOT_ALIGNED = "not aligned"
UNKNOWN = "unknown"


def alignment_status(scene):
    """Returns ALIGNED, NOT_ALIGNED, or UNKNOWN (landmarks missing or
    collinear, so it can't be checked)."""
    s = getattr(scene, "occlusal_align_settings", None)
    if s is None:
        return UNKNOWN
    try:
        a, r, l, sup = [get_world_location(name) for name in (
            s.anterior_name, s.right_posterior_name,
            s.left_posterior_name, s.superior_name)]
        origin, _, y_axis, z_axis = compute_occlusal_frame(a, r, l, sup)
    except (KeyError, ValueError):
        return UNKNOWN
    if (abs(origin.z) > 0.1 or z_axis.dot(Vector((0, 0, 1))) < 0.999
            or y_axis.dot(Vector((0, 1, 0))) < 0.999):
        return NOT_ALIGNED
    return ALIGNED
