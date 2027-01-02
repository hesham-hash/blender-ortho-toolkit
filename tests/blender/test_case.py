# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Case (Stages) panel (v0.10.0): link two stage files,
superimpose them on the rugae, export the movement of every tooth.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_case.py
"""
import math
import os
import shutil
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

    bpy.context.scene.ortho_comparisons.every_tooth = True
    assert bpy.ops.ortho.export_comparison() == {'FINISHED'}
    path = bpy.path.abspath("//case_comparison.yaml")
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


def messages():
    """What the toolkit reported since the last call (also written to its log)."""
    found, SEEN[:] = list(SEEN), []
    return " | ".join(found)


SEEN = []


def new_case_with_changed_t1():
    """A case with T0 and T1 linked and superimposed. Then T1's file is saved again
    with one point moved, one added, one deleted and a new camera, while the case is open.
    Returns the place of T1 in the case file before the update."""
    from ortho_study_model.tools import case as case_tool
    case_tool.report = lambda op, level, text: SEEN.append(text)
    t0, t1, changed = (os.path.join(TMP, "update", n) for n in ("T0.blend", "T1.blend", "new.blend"))
    os.makedirs(os.path.dirname(t0), exist_ok=True)
    shutil.copy(T0, t0)
    shutil.copy(T1, t1)
    bpy.ops.wm.open_mainfile(filepath=t1)
    bpy.data.objects["UR6_mesial"].location.x += 2
    bpy.data.objects.remove(bpy.data.objects["UR6_facial"])
    for name, data in (("raphe.anterior", None), ("My_Camera", bpy.data.cameras.new("c"))):
        obj = bpy.data.objects.new(name, data)
        obj.location = (1, 2, 3)
        bpy.context.scene.collection.objects.link(obj)
    bpy.ops.wm.save_as_mainfile(filepath=changed)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(TMP, "update", "case.blend"))
    for path in (t0, t1):
        assert bpy.ops.ortho.link_stage('EXEC_DEFAULT', filepath=path) == {'FINISHED'}
    s = bpy.context.scene.ortho_case
    s.fixed_stage, s.moving_stage = "T0", "T1"
    assert bpy.ops.ortho.superimpose_stages() == {'FINISHED'}
    bpy.ops.wm.save_mainfile()
    shutil.copy(changed, t1)
    messages()
    return bpy.data.objects["T1"].matrix_world.copy()


def check_updated(place, x_before):
    from ortho_study_model.blender import case_stages
    objects = {o.name: o for o in case_stages.stage_objects("T1")}
    assert "raphe.anterior" in objects and "UR6_facial" not in objects and "My_Camera" not in objects
    assert abs(objects["UR6_mesial"].location.x - x_before - 2) < 1e-5
    t1 = bpy.data.objects["T1"]
    assert t1.matrix_world == place and t1["ortho_superimposed_on"] == "T0"
    assert len(bpy.data.libraries) == 2
    assert case_stages.not_up_to_date("T1") == ([], [])


def test_update_stages_brings_in_new_moved_and_deleted_points():
    from ortho_study_model.blender import case_stages
    place = new_case_with_changed_t1()
    x = next(o for o in case_stages.stage_objects("T1") if o.name == "UR6_mesial").location.x
    bpy.context.scene.ortho_comparisons.every_tooth = True
    assert bpy.ops.ortho.export_comparison() == {'FINISHED'}
    assert "T1 is not up to date: raphe.anterior. Press Update Stages" in messages()
    assert bpy.ops.ortho.update_stages() == {'FINISHED'}
    text = messages()
    assert "T1: 1 new (raphe.anterior); T1: 1 removed (UR6_facial)" in text and "T0:" not in text
    check_updated(place, x)
    assert bpy.ops.ortho.update_stages() == {'FINISHED'}            # again: nothing left to do
    assert "No new objects" in messages()
    check_updated(place, x)
    bpy.ops.wm.save_mainfile()
    bpy.ops.wm.open_mainfile(filepath=bpy.data.filepath)            # and it is kept in the file
    check_updated(place, x)
    bpy.context.scene.ortho_comparisons.every_tooth = True
    assert bpy.ops.ortho.export_comparison() == {'FINISHED'}
    assert "not up to date" not in messages()


def test_update_stages_after_reopening_the_case_file():
    """Reopening updates moved points only; a deleted one is left behind at 0, 0, 0."""
    from ortho_study_model.blender import case_stages
    place = new_case_with_changed_t1()
    x = next(o for o in case_stages.stage_objects("T1") if o.name == "UR6_mesial").location.x
    bpy.ops.wm.open_mainfile(filepath=bpy.data.filepath)
    assert case_stages.not_up_to_date("T1") == (["raphe.anterior"], ["UR6_facial"])
    assert bpy.ops.ortho.update_stages() == {'FINISHED'}
    check_updated(place, x)


def test_update_stages_without_the_stage_file():
    from ortho_study_model.blender import case_stages
    new_case_with_changed_t1()
    os.remove(os.path.join(TMP, "update", "T1.blend"))
    before = sorted(o.name for o in case_stages.stage_objects("T1"))
    bpy.ops.ortho.update_stages()
    text = messages()
    assert "Stage T1: its file was not found (T1.blend)" in text and TMP not in text
    assert sorted(o.name for o in case_stages.stage_objects("T1")) == before


def test_copied_points_are_reported():
    """A later stage that began as a copy of the first one, then moved as a whole."""
    new_case_with_changed_t1()
    copy = os.path.join(TMP, "update", "T2.blend")
    bpy.ops.wm.open_mainfile(filepath=T0)
    bpy.data.objects["UpperBase"].matrix_world = SCANNER_SHIFT
    bpy.data.objects["UR6_mesial"].location.x += 0.3                # placed again: not a copy
    bpy.ops.wm.save_as_mainfile(filepath=copy)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(TMP, "copied.blend"))
    for path in (T0, copy):
        assert bpy.ops.ortho.link_stage('EXEC_DEFAULT', filepath=path) == {'FINISHED'}
    bpy.context.scene.ortho_comparisons.every_tooth = True
    assert bpy.ops.ortho.export_comparison() == {'FINISHED'}
    text = messages()
    assert "T2: 9 point(s) are exact copies of T0's" in text, text
    with open(bpy.path.abspath("//copied_comparison.yaml")) as f:
        stages = yaml.safe_load(f)["meta"]["stages"]
    assert "UR6_distal" in stages["T2"]["copied_points"]
    assert "UR6_mesial" not in stages["T2"]["copied_points"] and "copied_points" not in stages["T0"]


def test_stages_are_used_in_the_order_they_were_linked():
    """Not by name: "Post" comes before "Pre" in the alphabet, and T10 before T2."""
    from ortho_study_model.blender import case_stages
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(TMP, "order.blend"))
    for path, label in ((T0, "Pre"), (T1, "Post"), (T0, "A")):
        assert bpy.ops.ortho.link_stage('EXEC_DEFAULT', filepath=path, label=label) == {'FINISHED'}
    s = bpy.context.scene.ortho_case
    assert (s.fixed_stage, s.moving_stage) == ("Pre", "A")
    assert bpy.ops.ortho.remove_stage(label="A") == {'FINISHED'}
    s.fixed_stage, s.moving_stage = "Pre", "Post"
    assert bpy.ops.ortho.superimpose_stages() == {'FINISHED'}
    bpy.ops.wm.save_mainfile()
    bpy.ops.wm.open_mainfile(filepath=bpy.data.filepath)
    assert list(case_stages.stage_instances()) == ["Pre", "Post"]
    bpy.context.scene.ortho_comparisons.every_tooth = True
    assert bpy.ops.ortho.export_comparison() == {'FINISHED'}
    with open(bpy.path.abspath("//order_comparison.yaml")) as f:
        data = yaml.safe_load(f)
    assert "Post->Pre" not in data and list(data["meta"]["stages"]) == ["Pre", "Post"]
    assert abs(data["Pre->Post"]["UR6"]["transverse"] + 1.0) < 0.05        # as in T0->T1 above
    # A case file from before has no numbers: by name, and a new stage comes last.
    for obj in case_stages.stage_instances().values():
        del obj[case_stages.LINK_NUMBER]
    assert bpy.ops.ortho.link_stage('EXEC_DEFAULT', filepath=T0, label="A") == {'FINISHED'}
    assert list(case_stages.stage_instances()) == ["Post", "Pre", "A"]


run_tests(globals())
