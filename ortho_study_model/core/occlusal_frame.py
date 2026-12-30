# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Occlusal reference frame, built from four landmark positions.

Moved unchanged from the old align.py. Inputs are mathutils.Vector
world coordinates; nothing here touches the Blender scene.
"""
import mathutils
import numpy as np


def compute_occlusal_frame(a, r, l, s):
    """Returns (origin, x_axis, y_axis, z_axis).

    a : anterior landmark      r : right posterior landmark
    l : left posterior         s : superior (mid-sagittal) landmark

    z : occlusal plane normal, pointing toward s
    y : from s' (s projected onto the occlusal plane) toward a
        -> midsagittal plane = plane containing y and z, passing through s' and a
    x : y cross z
    origin : landmark-based origin, (a + a + r + l) / 4 dropped onto the
             sagittal line (a, s'), i.e. halfway between a and the r/l
             midpoint. Align then moves it to the middle of the casts with
             origin_at_middle() (fix 1, v0.5.0); this landmark origin is
             still used as a fallback and by the alignment check (which
             only looks at its height, the same either way).
    """
    # --- occlusal plane (z) ---
    n = (r - a).cross(l - a)
    if n.length < 1e-9:
        raise ValueError("Anterior, right and left posterior points are collinear.")
    z_axis = n.normalized()
    if (s - a).dot(z_axis) < 0:
        z_axis = -z_axis

    # --- midsagittal plane (y) ---
    s_proj = s - (s - a).dot(z_axis) * z_axis     # s on the occlusal plane
    y_axis = a - s_proj                            # a is already on the plane
    if y_axis.length < 1e-6:
        raise ValueError("Superior point is directly above the anterior point; "
                         "can't define the midsagittal plane.")
    y_axis.normalize()

    # --- coronal plane (origin along y) ---
    x_axis = y_axis.cross(z_axis).normalized()
    centroid = (a + a + r + l) / 4
    origin = a + y_axis * (centroid - a).dot(y_axis)

    return origin, x_axis, y_axis, z_axis


def origin_at_middle(origin, y_axis, points):
    """Move `origin` along `y_axis` to the front-back middle of `points`.

    points : (N, 3) numpy array of world coordinates (the casts' vertices).
    The result stays on the midline and on the occlusal plane; only its
    front-back position changes. Fix 1 (v0.5.0), by design:
    "middle of the casts, on the midline"."""
    o = np.array(origin, dtype=float)
    y = np.array(y_axis, dtype=float)
    along = (np.asarray(points, dtype=float) - o) @ y
    middle = (along.min() + along.max()) / 2
    return origin + y_axis * float(middle)


def build_alignment_matrix(origin, x_axis, y_axis, z_axis):
    """4x4 matrix that moves the frame onto the world axes:
    origin -> (0,0,0), x_axis -> +X, y_axis -> +Y, z_axis -> +Z."""
    rot = mathutils.Matrix((
        (x_axis.x, x_axis.y, x_axis.z, 0.0),
        (y_axis.x, y_axis.y, y_axis.z, 0.0),
        (z_axis.x, z_axis.y, z_axis.z, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    ))
    return rot @ mathutils.Matrix.Translation(-origin)


def check_sides(transform, r, l):
    """Raise ValueError if, after `transform`, the right posterior point is
    not on +X and the left posterior point is not on -X."""
    r = transform @ r
    l = transform @ l
    if not (r.x > 0 > l.x):
        raise ValueError(
            f"Right/left posterior are on the wrong sides after alignment "
            f"(r.x={r.x:.3f}, l.x={l.x:.3f}). Check landmark labels or mirroring."
        )
