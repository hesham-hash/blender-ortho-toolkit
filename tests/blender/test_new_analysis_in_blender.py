# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: a new analysis = one new file, also for the panels, the points,
the case file, its report and its pictures. The package used here is a copy with
two made-up analyses in it (tests/made_up_analyses.py): one that compares values
and one that compares positions, with choices inside it.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_new_analysis_in_blender.py
"""
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
import yaml  # noqa: E402

from blender_harness import Layout, load_new, run_tests  # noqa: E402
from blender_scenes import make_stage_file  # noqa: E402
from made_up_analyses import MADE_UP, MADE_UP_POSITION, copy_with  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

TMP = tempfile.mkdtemp()
PLAIN = {label: os.path.join(TMP, "plain_" + label + ".blend") for label in ("T0", "T1")}
for path in PLAIN.values():
    make_stage_file(path, Matrix.Identity(4), n=60)
for name in [name for name in sys.modules if name.split(".")[0] == "ortho_study_model"]:
    del sys.modules[name]                               # from here on: the copy
sys.path.insert(0, os.path.dirname(copy_with(TMP, {
    "made_up.py": MADE_UP.replace("import CYAN,", "import Compare, CYAN,") + '\nCOMPARE = Compare("value")\n',
    "made_up_position.py": MADE_UP_POSITION})))
bpy.ops.wm.read_factory_settings(use_empty=True)
assert load_new().__file__.startswith(TMP)
from ortho_study_model.tools import case as case_tool, landmark_setup  # noqa: E402

# How far each point is moved in T1, after it was put in the same place as in T0.
MOVED = {"madeup.right": (2, 0, 0), "moving.left": (0, -3, 0)}


def panel(cls):
    shown = []
    cls.draw(SimpleNamespace(layout=Layout(shown)), bpy.context)
    return shown


def timepoint(label):
    """What the user does in a timepoint file. Returns its path."""
    bpy.ops.wm.open_mainfile(filepath=PLAIN[label])
    ticks = bpy.context.scene.ortho_analyses
    assert ticks.made_up and not ticks.made_up_position          # positions: only when asked for
    for name in ticks.bl_rna.properties.keys():
        if name not in ("rna_type", "name") and "__" not in name:
            setattr(ticks, name, name.startswith("made_up"))
    ticks.made_up_position__sides, ticks.made_up_position__axis = {"left"}, "y"
    panel(landmark_setup.VIEW3D_PT_LandmarkSetup)
    assert bpy.ops.ortho.add_landmarks() == {'FINISHED'}
    points = {o.name: o for o in bpy.data.objects if o.name.startswith(("madeup", "moving", "fixed"))}
    assert set(points) == {"madeup.right", "madeup.left", "madeup.back", "moving.left"}
    for i, name in enumerate(sorted(points)):
        points[name].parent = None
        points[name].location = Vector((3 * i, 5 * i * i, 2)) + Vector(MOVED.get(name, (0, 0, 0)) if label == "T1"
                                                                      else (0, 0, 0))
    path = os.path.join(TMP, label + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    return path


def test_the_whole_way():
    paths = {label: timepoint(label) for label in ("T0", "T1")}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(TMP, "case.blend"))
    for label, path in paths.items():
        assert bpy.ops.ortho.link_stage('EXEC_DEFAULT', filepath=path, label=label) == {'FINISHED'}
    scene = bpy.context.scene
    scene.ortho_comparisons.made_up = scene.ortho_comparisons.made_up_position = True
    shown = panel(case_tool.VIEW3D_PT_OrthoCase)
    assert "Sides: Left" in shown and "Direction: Forward" in shown
    assert "    Made-up position" in shown                      # it needs the superimposition
    assert "    Made up" not in shown                            # this one does not
    scene.ortho_case.rugae_area = 'B'
    assert bpy.ops.ortho.superimpose_stages() == {'FINISHED'}
    assert case_tool.steps_left(scene)[-1] == ("REFERENCE", "T0", ["fixed.back"])
    assert bpy.ops.ortho.add_case_points(label="T0", reference=True) == {'FINISHED'}
    assert bpy.ops.ortho.confirm_case_point(label="T0") == {'FINISHED'}

    assert bpy.ops.ortho.export_comparison() == {'FINISHED'}
    with open(os.path.join(TMP, "case_comparison.yaml")) as f:
        comparisons = yaml.safe_load(f)["comparisons"]
    assert list(comparisons) == ["made_up", "made_up_position"]
    values = comparisons["made_up"]["values"]
    width = values["upper Made-up_width"]
    assert abs(width["T1"] - width["T0"] - width["T0->T1"]) <= 0.011 and width["T0->T1"] != 0
    assert values["upper Made-up_angle"]["unit"] == "deg"
    moved = comparisons["made_up_position"]["values"]["upper left made_up_movement"]
    assert abs(moved["T0->T1"] + 3) < 0.02, moved
    with open(os.path.join(TMP, "case_comparison.csv"), encoding="utf-8-sig") as f:
        text = f.read()
    assert "Made_up_half" in text and "made_up_movement" in text

    bpy.ops.dental.add_cameras_lights()                          # sets EEVEE, which needs a graphics card
    scene.render.engine, scene.cycles.samples, scene.cycles.device = 'CYCLES', 1, 'CPU'
    scene.render.resolution_x, scene.render.resolution_y = 85, 75
    assert bpy.ops.ortho.save_comparison_views() == {'FINISHED'}
    assert sorted(os.listdir(os.path.join(TMP, "case_comparison_views"))) == [
        "T0_made_up_upper.png", "T1_made_up_upper.png", "made_up_position_upper.png"]


run_tests(globals())
