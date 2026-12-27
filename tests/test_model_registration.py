# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
import math

import numpy as np
import pytest
from mathutils import Matrix, Vector

from core.model.geometry import rigid_fit, rotation_angle
from core.model.registration import icp_point_to_plane

# Blender's mathutils and the current PyPI wheel (5.1.0) have kdtree; old
# wheels (3.3.0) don't.
pytest.importorskip("mathutils.kdtree")


def palate(x, y):
    """Synthetic palate: a vault with rugae-like ridges toward the front."""
    return 8 - 0.02 * x ** 2 + 0.6 * np.sin(y * 0.9 + 0.3 * x) * np.exp(-((x / 9) ** 2))


def palate_normals(x, y, h=1e-4):
    fx = (palate(x + h, y) - palate(x - h, y)) / (2 * h)
    fy = (palate(x, y + h) - palate(x, y - h)) / (2 * h)
    return np.c_[-fx, -fy, np.ones_like(x)]


def scans(true_move, noise=0.02, seed=0):
    """Fixed scan (T0) and a differently sampled, moved, noisy scan (T1)."""
    rng = np.random.default_rng(seed)
    xy0 = rng.uniform([-12, 5], [12, 25], size=(4000, 2))
    xy1 = rng.uniform([-12, 5], [12, 25], size=(3000, 2))
    fixed = np.c_[xy0, palate(*xy0.T)]
    normals = palate_normals(*xy0.T)
    t = np.array(true_move)
    moving = np.c_[xy1, palate(*xy1.T)] @ t[:3, :3].T + t[:3, 3]
    moving += rng.normal(0, noise, moving.shape)
    return fixed, normals, moving


TRUE = (Matrix.Translation((1.2, -0.8, 0.5))
        @ Matrix.Rotation(math.radians(4), 4, Vector((0.3, 0.2, 1)).normalized()))


def test_recovers_a_known_move():
    fixed, normals, moving = scans(TRUE)
    res = icp_point_to_plane(fixed, normals, moving)
    error = res.matrix @ TRUE          # should be identity
    assert rotation_angle(error) < 0.05
    assert error.translation.length < 0.05
    assert res.rms < 0.05              # about the noise level
    assert res.converged


def test_never_mirrors():
    fixed, normals, moving = scans(TRUE)
    res = icp_point_to_plane(fixed, normals, moving)
    assert res.matrix.to_3x3().determinant() == pytest.approx(1, abs=1e-5)


def test_rough_start_from_picked_pairs():
    """Far-off start (25 degrees): fails alone, works after a rough
    3-point alignment, as in CloudCompare."""
    far = Matrix.Translation((4, 6, -2)) @ Matrix.Rotation(math.radians(25), 4, "Z")
    fixed, normals, moving = scans(far)
    picked = [Vector((-8, 10, 0)), Vector((8, 10, 0)), Vector((0, 22, 0))]
    picked = [Vector((p.x, p.y, float(palate(p.x, p.y)))) for p in picked]
    # The user clicks roughly the same spots on both scans (0.3 mm off).
    on_moving = [far @ p + Vector((0.3, -0.2, 0.1)) for p in picked]
    rough = rigid_fit(on_moving, picked)
    res = icp_point_to_plane(fixed, normals, moving, initial=rough)
    error = res.matrix @ far
    assert rotation_angle(error) < 0.05
    assert error.translation.length < 0.05


def test_bad_input():
    with pytest.raises(ValueError):
        icp_point_to_plane([(0, 0, 0)] * 3, [(0, 0, 1)] * 3, [(0, 0, 0)] * 10)
    with pytest.raises(ValueError):
        icp_point_to_plane([(0, 0, 0)] * 10, [(0, 0, 0)] * 10, [(0, 0, 0)] * 10)
