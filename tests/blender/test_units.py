# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: "Set Scene Units to mm" (v0.8.0).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_units.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests  # noqa: E402
from blender_scenes import ALIGNED_OCCLUSAL_LANDMARKS, add_cube, add_landmarks  # noqa: E402

load_new()
from ortho_study_model.blender.units import units_warnings  # noqa: E402
from ortho_study_model.tools.measurements import gather_scene_measurements  # noqa: E402
from ortho_study_model.tools.units import scene_units_ok  # noqa: E402


def default_units(scene):
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = 'METERS'


def export_stl(tag):
    folder = tempfile.mkdtemp(prefix=tag)
    bpy.context.scene.dental_dir = folder
    bpy.context.scene.dental_format = 'stl'
    bpy.ops.dental.export_models()
    return {n: open(os.path.join(folder, n), "rb").read() for n in ("upper.stl", "lower.stl")}


def test_button_sets_mm_and_changes_nothing_else():
    empty_scene()
    scene = bpy.context.scene
    default_units(scene)
    add_landmarks(dict(ALIGNED_OCCLUSAL_LANDMARKS, UR1_distal=(0, 0, 0), UR1_mesial=(3, 4, 0)))
    add_cube("UpperBase", 20, (0, 0, 10))
    add_cube("LowerBase", 20, (0, 0, -10))
    assert not scene_units_ok(scene) and units_warnings(scene)
    positions = {o.name: tuple(o.matrix_world.translation) for o in bpy.data.objects}
    before = gather_scene_measurements()[0]
    stl_before = export_stl("a")

    assert bpy.ops.ortho.set_scene_units_mm() == {'FINISHED'}
    units = scene.unit_settings
    assert (units.system, units.length_unit) == ('METRIC', 'MILLIMETERS')
    assert abs(units.scale_length - 0.001) < 1e-9
    assert scene_units_ok(scene) and units_warnings(scene) == []

    assert {o.name: tuple(o.matrix_world.translation) for o in bpy.data.objects} == positions
    after = gather_scene_measurements()[0]
    for data in (before, after):
        data.pop("meta")
    assert after == before
    assert export_stl("b") == stl_before          # exported files byte-identical
    default_units(scene)


run_tests(globals())
