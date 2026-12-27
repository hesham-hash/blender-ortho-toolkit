# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Create Occlusal Plane.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_plane.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402  (bpy first: with the PyPI bpy module, bmesh/mathutils need it)

from mathutils import Vector

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import add_landmarks

load_new()
POINTS = {"occlusalplane.anterior": (1, 30, 2), "occlusalplane.right.posterior": (22, -3, -1),
          "occlusalplane.left.posterior": (-20, -4, 4)}


def test_disc_goes_through_the_three_points():
    empty_scene()
    add_landmarks(POINTS)
    bpy.ops.object.create_demo_plane()
    disc = bpy.data.objects["Occlusal_Plane"]
    a, b, c = (Vector(p) for p in POINTS.values())
    normal = (b - a).cross(c - a).normalized()
    centre = (a + b + c) / 3
    assert (disc.matrix_world.translation - centre).length < 1e-4
    for v in disc.data.vertices:
        assert abs((disc.matrix_world @ v.co - a).dot(normal)) < 1e-3


def test_radius_setting():
    # Fix 10 (v0.5.0)
    empty_scene()
    add_landmarks(POINTS)
    bpy.context.scene.occlusal_plane_settings.radius = 25.0
    bpy.ops.object.create_demo_plane()
    disc = bpy.data.objects["Occlusal_Plane"]
    centre = disc.matrix_world.translation
    far = max((disc.matrix_world @ v.co - centre).length for v in disc.data.vertices)
    assert abs(far - 25.0) < 1e-3, far


def test_material_is_red_and_half_transparent():
    empty_scene()
    add_landmarks(POINTS)
    bpy.ops.object.create_demo_plane()
    mat = bpy.data.objects["Occlusal_Plane"].data.materials[0]
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    assert tuple(bsdf.inputs["Base Color"].default_value) == (1, 0, 0, 1)
    assert abs(bsdf.inputs["Alpha"].default_value - 0.5) < 1e-6


def test_missing_landmark_is_an_error():
    # Fix 12 (v0.5.0): an error message, not only a console print.
    empty_scene()
    add_landmarks(dict(list(POINTS.items())[:2]))
    try:
        ret = bpy.ops.object.create_demo_plane()
    except RuntimeError as e:          # background mode turns an ERROR report into this
        ret = str(e)
    assert "occlusalplane.left.posterior" in str(ret)
    assert "Occlusal_Plane" not in bpy.data.objects


run_tests(globals())
