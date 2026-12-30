# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Case (Stages) panel (v0.10.0): link two stage files,
superimpose them on the rugae, export tooth movement.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_case.py
"""
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
import yaml  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from blender_harness import load_new, run_tests  # noqa: E402
from blender_scenes import make_stage_file  # noqa: E402

TMP = tempfile.mkdtemp()
T0, T1 = os.path.join(TMP, "T0.blend"), os.path.join(TMP, "T1.blend")
SCANNER_SHIFT = (Matrix.Translation((1.5, -1.0, 0.7))
                 @ Matrix.Rotation(math.radians(3), 4, Vector((0.2, 0.1, 1)).normalized()))
make_stage_file(T0, Matrix.Identity(4), extras=True, n=150)
make_stage_file(T1, SCANNER_SHIFT, tooth_shift=(-1.0, 0, 0), grid_offset=0.37, n=150)  # UR6 1 mm toward midline

bpy.ops.wm.read_factory_settings(use_empty=True)
load_new()


def test_link_superimpose_export():
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(TMP, "case.blend"))
    assert bpy.ops.ortho.link_stage('EXEC_DEFAULT', filepath=T0, label="T0") == {'FINISHED'}
    assert bpy.ops.ortho.link_stage('EXEC_DEFAULT', filepath=T1) == {'FINISHED'}   # label from file
    s = bpy.context.scene.ortho_case
    s.fixed_stage, s.moving_stage = "T0", "T1"
    assert bpy.ops.ortho.superimpose_stages() == {'FINISHED'}
    t1 = bpy.data.objects["T1"]
    assert t1["ortho_superimposed_on"] == "T0"
    assert t1["ortho_superimposition_rms_mm"] < 0.05

    assert bpy.ops.ortho.export_movement() == {'FINISHED'}
    path = bpy.path.abspath("//case_movement.yaml")
    with open(path) as f:
        data = yaml.safe_load(f)
    ur6 = data["T0->T1"]["UR6"]
    assert abs(ur6["transverse"] + 1.0) < 0.05, ur6       # toward the midline = -1 (lingual)
    assert abs(ur6["anteroposterior"]) < 0.05, ur6
    assert abs(ur6["vertical"]) < 0.05, ur6
    assert data["meta"]["stages"]["T1"]["superimposed_on"] == "T0"


def test_same_stage_twice_refused():
    s = bpy.context.scene.ortho_case
    s.fixed_stage, s.moving_stage = "T0", "T0"
    try:
        result = bpy.ops.ortho.superimpose_stages()
    except RuntimeError:          # Blender raises for an operator ERROR report
        result = {'CANCELLED'}
    assert result == {'CANCELLED'}


def test_linking_same_label_again_refused():
    try:
        result = bpy.ops.ortho.link_stage('EXEC_DEFAULT', filepath=T0, label="T0")
    except RuntimeError:
        result = {'CANCELLED'}
    assert result == {'CANCELLED'}
    assert list(o.name for o in bpy.data.objects if o.library is None) == ["T0", "T1"]


def test_objects_sorted_into_groups_only_models_visible():
    from ortho_study_model.blender import case_stages
    models = case_stages.group_collection("T0", "models")
    landmarks = case_stages.group_collection("T0", "landmarks")
    other = case_stages.group_collection("T0", "other")
    assert sorted(o.name for o in models.objects) == ["UpperBase"]
    assert sorted(o.name for o in landmarks.objects) == [
        "UL6_lingual_groove", "UR6_distal", "UR6_facial", "UR6_lingual_groove", "UR6_mesial",
        "UR6_mesiobuccal_cusp", "rugae.third.left.lateral", "rugae.third.left.medial",
        "rugae.third.right.lateral", "rugae.third.right.medial"]
    assert sorted(o.name for o in other.objects) == ["Grid_Upper", "Occlusal_Plane"]
    assert not any(o.type == 'CAMERA' for o in bpy.data.objects)
    assert not models.hide_viewport and landmarks.hide_viewport and other.hide_viewport
    assert landmarks.hide_render and other.hide_render
    # What Blender shows: only the model of each stage.
    bpy.context.view_layer.update()
    shown = sorted(i.object.name for i in bpy.context.evaluated_depsgraph_get().object_instances
                   if i.is_instance)
    assert shown == ["UpperBase", "UpperBase"], shown
    case_stages.set_group_visible("T0", "landmarks", True)
    bpy.context.view_layer.update()
    shown = [i.object.name for i in bpy.context.evaluated_depsgraph_get().object_instances
             if i.is_instance]
    assert "UR6_mesial" in shown
    case_stages.set_group_visible("T0", "landmarks", False)


def test_relink_after_deleting_the_stage_by_hand():
    from ortho_study_model.blender import case_stages
    bpy.data.objects.remove(bpy.data.objects["T1"])          # user deletes the stage object
    assert bpy.ops.ortho.link_stage('EXEC_DEFAULT', filepath=T1) == {'FINISHED'}
    assert list(case_stages.stage_instances()) == ["T0", "T1"]
    assert len(bpy.data.libraries) == 2                      # no duplicate library


def test_remove_stage_button():
    from ortho_study_model.blender import case_stages
    assert bpy.ops.ortho.remove_stage(label="T1") == {'FINISHED'}
    assert list(case_stages.stage_instances()) == ["T0"]
    assert [c.name for c in bpy.data.collections if c.name.startswith("T1")] == []
    assert [l.name for l in bpy.data.libraries] == ["T0.blend"]
    assert bpy.ops.ortho.link_stage('EXEC_DEFAULT', filepath=T1) == {'FINISHED'}
    assert list(case_stages.stage_instances()) == ["T0", "T1"]


def test_make_rugae_areas_button_in_a_stage_file():
    bpy.ops.wm.open_mainfile(filepath=T0)
    base = bpy.data.objects["UpperBase"]
    for name in ("rugae_A", "rugae_B"):
        base.vertex_groups.remove(base.vertex_groups[name])
    bpy.context.view_layer.objects.active = base
    assert bpy.ops.ortho.make_rugae_areas() == {'FINISHED'}
    assert {"rugae_A", "rugae_B"} <= set(base.vertex_groups.keys())
    # without the molar grooves only area A is made
    bpy.data.objects.remove(bpy.data.objects["UL6_lingual_groove"])
    base.vertex_groups.remove(base.vertex_groups["rugae_B"])
    assert bpy.ops.ortho.make_rugae_areas() == {'FINISHED'}
    assert "rugae_A" in base.vertex_groups and "rugae_B" not in base.vertex_groups


run_tests(globals())
