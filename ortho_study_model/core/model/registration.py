# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Surface superimposition (registration), e.g. on the palatal rugae.

Same idea as CloudCompare's "fine registration (ICP)": repeatedly pair each
point of the moving surface with the closest point of the fixed surface and
move the moving surface to reduce the distances, until it stops improving.

We use the "point-to-plane" variant: the distance counted is the distance
from the moving point to the fixed surface's tangent plane at the paired
point. It converges much faster and more accurately than point-to-point on
smooth surfaces like the palate.

Sources: Besl and McKay 1992 (ICP), Chen and Medioni 1992
(point-to-plane); see docs/methods.md.

A rough start is needed (ICP only finds the nearest fit): either the stages
are already roughly aligned (Align tool), or use geometry.rigid_fit on 3+
picked point pairs first and pass it as `initial`.

Pure numpy + mathutils, no bpy. Units: mm.
"""
from dataclasses import dataclass

import numpy as np
from mathutils import Matrix, Vector

from .geometry import rigid_fit


@dataclass
class RegistrationResult:
    matrix: Matrix          # 4x4: moves the MOVING surface onto the FIXED one
    rms: float              # root mean square point-to-plane distance (mm), kept pairs
    iterations: int
    converged: bool
    pairs_used: int


def fit_points(fixed_points, moving_points):
    """Register `moving_points` onto `fixed_points` with landmarks only: the
    rigid move (no scaling) with the smallest squared distances. Points are
    matched by order; at least 3, not on one line. The RMS is of the distances
    that are left between the pairs, so it is not comparable with the RMS of
    icp_point_to_plane()."""
    matrix = rigid_fit(moving_points, fixed_points)
    left = [(matrix @ Vector(m) - Vector(f)).length_squared
            for f, m in zip(fixed_points, moving_points)]
    return RegistrationResult(matrix, float(np.sqrt(np.mean(left))), 0, True, len(left))


def _to_matrix(rot, trans):
    m = Matrix.Identity(4)
    for i in range(3):
        for j in range(3):
            m[i][j] = rot[i, j]
        m[i][3] = trans[i]
    return m


def _rotation_from_vector(w):
    """Rotation matrix (3x3 numpy) for a small rotation vector w (radians)."""
    angle = float(np.linalg.norm(w))
    if angle < 1e-15:
        return np.eye(3)
    return np.array(Matrix.Rotation(angle, 3, Vector(w / angle)))


def icp_point_to_plane(fixed_points, fixed_normals, moving_points, initial=None,
                       max_iterations=100, keep_fraction=0.9, max_pair_distance=None,
                       tolerance=1e-6, rms_tolerance=1e-5):
    """Register `moving_points` onto the fixed surface.

    fixed_points, fixed_normals  N x 3 (normals need not be unit length)
    moving_points                M x 3
    initial          4x4 starting move for the moving points (default: none)
    keep_fraction    use only this fraction of pairs with the smallest
                     distances in each round (ignores edges of the selected
                     area and points with no counterpart); 0.9 = drop worst 10%
    max_pair_distance  also ignore pairs farther apart than this (mm)
    tolerance        stop when one round moves less than this
    rms_tolerance    also stop when the RMS (mm) has changed less than this
                     over the last 5 rounds (the fit only jitters between
                     equally good positions)

    Returns a RegistrationResult. Raises ValueError for unusable input.
    """
    fixed = np.asarray([tuple(p) for p in fixed_points], dtype=float)
    normals = np.asarray([tuple(n) for n in fixed_normals], dtype=float)
    moving = np.asarray([tuple(p) for p in moving_points], dtype=float)
    if fixed.ndim != 2 or fixed.shape[1] != 3 or normals.shape != fixed.shape:
        raise ValueError("fixed_points and fixed_normals must be N x 3 and the same size.")
    if moving.ndim != 2 or moving.shape[1] != 3:
        raise ValueError("moving_points must be M x 3.")
    if len(fixed) < 6 or len(moving) < 6:
        raise ValueError("At least 6 points are needed on each surface.")
    lengths = np.linalg.norm(normals, axis=1)
    if np.any(lengths < 1e-12):
        raise ValueError("Some fixed normals have zero length.")
    normals = normals / lengths[:, None]

    # Imported here: some old PyPI mathutils wheels have no kdtree module
    # (Blender's own mathutils always has it).
    from mathutils.kdtree import KDTree

    tree = KDTree(len(fixed))
    for i, p in enumerate(fixed):
        tree.insert(p, i)
    tree.balance()

    start = Matrix(initial) if initial is not None else Matrix.Identity(4)
    rot = np.array(start.to_3x3())
    trans = np.array(start.translation)

    rms, kept, converged, iteration = float("nan"), 0, False, 0
    history = []
    for iteration in range(1, max_iterations + 1):
        p = moving @ rot.T + trans
        idx = np.fromiter((tree.find(q)[1] for q in p), dtype=int, count=len(p))
        q, n = fixed[idx], normals[idx]
        r = ((p - q) * n).sum(axis=1)                 # signed point-to-plane distance
        dist = np.linalg.norm(p - q, axis=1)
        keep = np.abs(r) <= np.quantile(np.abs(r), keep_fraction)
        if max_pair_distance is not None:
            keep &= dist <= max_pair_distance
        kept = int(keep.sum())
        if kept < 6:
            raise ValueError("Too few point pairs left; the surfaces may not overlap. "
                             "Give a better starting alignment.")
        rms = float(np.sqrt(np.mean(r[keep] ** 2)))
        history.append(rms)
        if len(history) > 5 and max(history[-6:]) - min(history[-6:]) < rms_tolerance:
            converged = True
            break
        # Linearised least squares for a small rotation w and translation t:
        # minimise sum ((p x n) . w + n . t + r)^2
        a = np.c_[np.cross(p[keep], n[keep]), n[keep]]
        x, *_ = np.linalg.lstsq(a, -r[keep], rcond=None)
        d_rot = _rotation_from_vector(x[:3])
        rot = d_rot @ rot
        trans = d_rot @ trans + x[3:]
        if np.linalg.norm(x) < tolerance:
            converged = True
            break

    # Final RMS at the final position.
    p = moving @ rot.T + trans
    idx = np.fromiter((tree.find(q)[1] for q in p), dtype=int, count=len(p))
    r = ((p - fixed[idx]) * normals[idx]).sum(axis=1)
    keep = np.abs(r) <= np.quantile(np.abs(r), keep_fraction)
    rms = float(np.sqrt(np.mean(r[keep] ** 2)))
    return RegistrationResult(_to_matrix(rot, trans), rms, iteration, converged, int(keep.sum()))
