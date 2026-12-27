# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Align to Occlusal Plane.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_align.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402  (bpy first: with the PyPI bpy module, bmesh/mathutils need it)

from mathutils import Euler, Vector

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import add_cube, add_landmarks

NAMES = ("occlusalplane.anterior", "occlusalplane.right.posterior",
         "occlusalplane.left.posterior", "occlusalplane.superior")
TOL = 1e-4

load_new()


def tilted_scene():
    empty_scene()
    rot = Euler((0.4, -0.3, 1.1)).to_matrix()
    shift = Vector((12, -7, 30))
    base = {NAMES[0]: (0, 25, 0), NAMES[1]: (22, -5, 0), NAMES[2]: (-22, -5, 0), NAMES[3]: (0, 5, 20)}
    add_landmarks({n: tuple(rot @ Vector(c) + shift) for n, c in base.items()})
    cast = add_cube("UpperCast", 20)
    cast.matrix_world = (rot.to_4x4() @ cast.matrix_world)
    cast.location += shift
    bpy.context.view_layer.update()
    for obj in bpy.data.objects:
        obj.select_set(obj.name == "UpperCast")
    return cast


def world(name):
    return bpy.data.objects[name].matrix_world.translation


def test_landmarks_end_up_in_the_occlusal_frame():
    tilted_scene()
    assert bpy.ops.object.align_to_occlusal_plane() == {'FINISHED'}
    a, r, l, s = (world(n) for n in NAMES)
    for p in (a, r, l):
        assert abs(p.z) < TOL, f"occlusal landmark not on z=0: {p}"
    assert abs(a.x) < TOL and a.y > 0, f"anterior not on +Y: {a}"
    assert r.x > 0 > l.x
    assert s.z > 0 and abs(s.x) < TOL


def test_cast_keeps_its_shape():
    cast = tilted_scene()
    before = [cast.matrix_world @ v.co for v in cast.data.vertices]
    d_before = (before[0] - before[7]).length
    bpy.ops.object.align_to_occlusal_plane()
    after = [cast.matrix_world @ v.co for v in cast.data.vertices]
    assert abs((after[0] - after[7]).length - d_before) < TOL


def test_running_twice_changes_nothing():
    tilted_scene()
    bpy.ops.object.align_to_occlusal_plane()
    first = [world(n).copy() for n in NAMES]
    bpy.ops.object.align_to_occlusal_plane()
    second = [world(n) for n in NAMES]
    assert all((p - q).length < TOL for p, q in zip(first, second))


def test_missing_landmark_is_an_error():
    tilted_scene()
    bpy.data.objects.remove(bpy.data.objects[NAMES[3]])
    try:
        bpy.ops.object.align_to_occlusal_plane()
    except RuntimeError as e:
        assert "occlusalplane.superior" in str(e)
    else:
        raise AssertionError("expected an error")


run_tests(globals())
