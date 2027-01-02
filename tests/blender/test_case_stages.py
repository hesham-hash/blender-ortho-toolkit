# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: blender/case_stages.py. Two stage files linked into a case
file, superimposed on the rugae, tooth movement measured.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_case_stages.py
"""
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from blender_harness import run_tests  # noqa: E402
from blender_scenes import make_stage_file as make_stage  # noqa: E402
from ortho_study_model.blender import case_stages as blender_case  # noqa: E402
from ortho_study_model.core.model import rotation_angle  # noqa: E402


def check(cond, what):
    assert cond, what


def test_link_superimpose_and_measure():
    tmp = tempfile.mkdtemp()
    t0, t1 = os.path.join(tmp, "T0.blend"), os.path.join(tmp, "T1.blend")
    scanner_shift = (Matrix.Translation((1.5, -1.0, 0.7))
                     @ Matrix.Rotation(math.radians(3), 4, Vector((0.2, 0.1, 1)).normalized()))
    make_stage(t0, Matrix.Identity(4), (0, 0, 0), 0.0)
    make_stage(t1, scanner_shift, (0, 1.0, 0), 0.37)   # UR6 really moved 1 mm anterior

    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_case.link_stage(t0, "T0")
    blender_case.link_stage(t1, "T1")
    check(list(blender_case.stage_instances()) == ["T0", "T1"], "two stages linked")
    names = sorted(o.name for o in bpy.data.objects if o.library)
    check(names.count("UR6_mesial") == 2 and not any(".001" in n for n in names),
          "same landmark names in both stages, no .001 renaming")

    case, _ = blender_case.read_case()
    before = case.tooth_motion("UR6", "T0", "T1")
    check(before["rotation"] > 2.5, "before superimposition the scanner shift shows as tooth 'movement'")

    result = blender_case.superimpose("T0", "T1")
    print(f"     ICP: {result.iterations} iterations, RMS {result.rms:.4f} mm")
    inst = bpy.data.objects["T1"]
    error = inst.matrix_world @ scanner_shift
    check(rotation_angle(error) < 0.05 and error.translation.length < 0.05,
          f"superimposition undoes the scanner shift ({rotation_angle(error):.4f} deg, "
          f"{error.translation.length:.4f} mm left)")
    check(result.rms < 0.05, "RMS on the rugae close to 0 (different sampling only)")
    check(inst["ortho_superimposed_on"] == "T0", "superimposition recorded on the stage empty")

    case, _ = blender_case.read_case()
    after = case.tooth_motion("UR6", "T0", "T1")
    mv = after["movement"]
    check(abs(mv["anteroposterior"] - 1.0) < 0.05 and abs(mv["transverse"]) < 0.05
          and abs(mv["vertical"]) < 0.05, f"UR6 moved 1 mm anterior relative to the rugae ({mv})")
    check(after["rotation"] < 0.1, "no tooth rotation after superimposition")

    # Saving and reopening the case file keeps the stages and the superimposition.
    case_path = os.path.join(tmp, "case.blend")
    bpy.ops.wm.save_as_mainfile(filepath=case_path)
    bpy.ops.wm.open_mainfile(filepath=case_path)
    case, _ = blender_case.read_case()
    again = case.tooth_motion("UR6", "T0", "T1")["movement"]["anteroposterior"]
    check(abs(again - 1.0) < 0.05, "same result after saving and reopening the case file")


def test_standard_areas_a_and_b():
    """Both standard areas are built in the stage files and both
    superimpositions undo the scanner shift."""
    tmp = tempfile.mkdtemp()
    t0, t1 = os.path.join(tmp, "T0.blend"), os.path.join(tmp, "T1.blend")
    scanner_shift = (Matrix.Translation((1.0, 0.5, -0.4))
                     @ Matrix.Rotation(math.radians(2), 4, Vector((0.1, 0.3, 1)).normalized()))
    # n=150: about 0.2 mm between vertices, like a scan. (At 0.5 mm the
    # mesh's own faceting moved the small area A fit by 0.15 degrees.)
    make_stage(t0, Matrix.Identity(4), (0, 0, 0), 0.0, n=150)
    make_stage(t1, scanner_shift, (0, 0, 0), 0.37, n=150)
    bpy.ops.wm.open_mainfile(filepath=t0)
    base = bpy.data.objects["UpperBase"]
    sizes = {g.name: sum(1 for v in base.data.vertices for x in v.groups if x.group == g.index)
             for g in base.vertex_groups}
    check(0 < sizes["rugae_A"] < sizes["rugae_B"], f"area B is larger than A ({sizes})")
    for area in ("A", "B"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        blender_case.link_stage(t0, "T0")
        blender_case.link_stage(t1, "T1")
        result = blender_case.superimpose("T0", "T1", area=area)
        error = bpy.data.objects["T1"].matrix_world @ scanner_shift
        check(rotation_angle(error) < 0.1 and error.translation.length < 0.05,
              f"area {area}: shift undone ({rotation_angle(error):.4f} deg, "
              f"{error.translation.length:.4f} mm), RMS {result.rms:.4f}")
        check(bpy.data.objects["T1"]["ortho_superimposition_area"] == area, "area recorded")


def test_missing_rugae_group_message():
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "T0.blend")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    e = bpy.data.objects.new("UR6_mesial", None)
    bpy.context.scene.collection.objects.link(e)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    blender_case.link_stage(path, "T0")
    try:
        blender_case.area_of_stage("T0", "MANUAL")
        check(False, "missing rugae group raises")
    except ValueError as e:
        check("Ctrl+G" in str(e), "missing rugae group explains how to make one")


run_tests(globals())
