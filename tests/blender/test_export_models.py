# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Export Dental Models.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_export_models.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402  (bpy first: with the PyPI bpy module, bmesh/mathutils need it)

import struct
import tempfile

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import add_cube

load_new()


def models():
    empty_scene()
    add_cube("UpperBase", 10, (0, 0, 10))
    add_cube("LowerBase", 10, (0, 0, -10))
    out = tempfile.mkdtemp()
    bpy.context.scene.dental_dir = out
    return out


def test_stl_export():
    out = models()
    bpy.context.scene.dental_format = 'stl'
    assert bpy.ops.dental.export_models() == {'FINISHED'}
    assert sorted(os.listdir(out)) == ["lower.stl", "upper.stl"]
    with open(os.path.join(out, "upper.stl"), "rb") as f:
        f.read(80)
        assert struct.unpack("<I", f.read(4))[0] == 12      # a cube = 12 triangles


def test_ply_export():
    out = models()
    bpy.context.scene.dental_format = 'ply'
    bpy.ops.dental.export_models()
    assert sorted(os.listdir(out)) == ["lower.ply", "upper.ply"]


def test_missing_model_is_an_error():
    out = models()
    bpy.data.objects.remove(bpy.data.objects["LowerBase"])
    try:
        bpy.ops.dental.export_models()
    except RuntimeError as e:
        assert "LowerBase" in str(e)
    else:
        raise AssertionError("expected an error")
    assert os.listdir(out) == []


run_tests(globals())
