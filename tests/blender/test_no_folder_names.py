# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: no output holds the folders of the .blend file, because a
folder name can identify a patient. Only the file name is written, unless
"Write the Full .blend Path in Reports" is on in the Preferences.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_no_folder_names.py

Puts a case in a folder called SMITH_FOLDER, runs every tool that writes
files, and searches the bytes of every file written for that name.
"""
import glob
import os
import re
import sys
import tempfile
import zlib
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
import yaml  # noqa: E402
from mathutils import Matrix  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests  # noqa: E402
from blender_scenes import (ALIGNED_OCCLUSAL_LANDMARKS, add_camera, add_cube,  # noqa: E402
                            add_landmarks, add_light, make_stage_file)

SECRET = "SMITH_FOLDER"
TMP = tempfile.mkdtemp()
os.makedirs(os.path.join(TMP, SECRET + "_T1"))
STAGE = os.path.join(TMP, SECRET + "_T1", "T1.blend")
make_stage_file(STAGE, Matrix.Identity(4), n=20)

bpy.ops.wm.read_factory_settings(use_empty=True)
load_new()
from ortho_study_model.blender import preferences  # noqa: E402

POINTS = {"UR1_distal": (0, 0, 0), "UR1_mesial": (3, 4, 0),
          "curveofspee.right.1": (10, 0, -1), "curveofspee.right.2": (12, -5, -4),
          "curveofspee.right.3": (15, -10, -0.5)}


def write_every_output():
    """Save a small case in a new SMITH_FOLDER and run every tool that
    writes files. Returns the folder."""
    folder = os.path.join(tempfile.mkdtemp(), SECRET)
    os.makedirs(folder)
    empty_scene()
    scene = bpy.context.scene
    add_landmarks({**ALIGNED_OCCLUSAL_LANDMARKS, **POINTS})
    add_cube("UpperBase", 20, (0, 0, 20))
    add_cube("LowerBase", 20, (0, 0, -20))
    camera = add_camera("Camera_Right", (120, 0, 0), (1.5708, 0, 1.5708))
    camera.data.type = 'ORTHO'
    for kind in ("key", "fill", "back"):
        add_light(f"Light_Right_{kind}", 500.0)
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 1
    scene.cycles.device = 'CPU'
    scene.render.resolution_x, scene.render.resolution_y = 48, 32
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, "T0.blend"))

    scene = bpy.context.scene
    bpy.ops.dental.select_no_views()
    scene.dental_view_rightside_png = True
    scene.dental_render_measurements = True
    for operator in (bpy.ops.object.export_dental_measurements, bpy.ops.dental.render_selected_views,
                     bpy.ops.dental.make_render_board, bpy.ops.dental.export_models):
        assert operator() == {'FINISHED'}, operator
    scene.dental_format = 'ply'
    assert bpy.ops.dental.export_models() == {'FINISHED'}

    for label in ("T1", "T2"):
        bpy.ops.ortho.link_stage('EXEC_DEFAULT', filepath=STAGE, label=label)
    assert bpy.ops.ortho.superimpose_stages() == {'FINISHED'}
    scene = bpy.context.scene
    scene.ortho_comparisons.every_tooth = True
    bpy.ops.dental.add_cameras_lights()                 # it sets EEVEE, which needs a graphics card
    scene.render.engine = 'CYCLES'
    scene.render.resolution_x, scene.render.resolution_y = 48, 32
    assert bpy.ops.ortho.export_comparison() == {'FINISHED'}
    assert bpy.ops.ortho.save_comparison_views() == {'FINISHED'}
    return folder


def file_bytes(path):
    """The bytes of a file, plus the unpacked text of a PDF."""
    with open(path, "rb") as f:
        data = f.read()
    if path.endswith(".pdf"):
        for stream in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
            try:
                data += zlib.decompress(stream)
            except zlib.error:
                pass
    return data


def files_with_the_folder_name(folder):
    return sorted(os.path.basename(p) for p in glob.glob(os.path.join(folder, "**", "*"), recursive=True)
                  if os.path.isfile(p) and not p.endswith((".blend", ".blend1"))
                  and SECRET.encode() in file_bytes(p))


def test_no_output_holds_a_folder_name():
    folder = write_every_output()
    names = sorted(os.listdir(folder))
    print("     ", names)
    for expected in ("T0_measurements.yaml", "T0_measurements.csv", "T0_comparison.yaml",
                     "T0_comparison.pdf", "T0_comparison.csv", "T0_comparison_views", "T0_report.pdf",
                     "rightside.png", "measurements", "upper.stl", "upper.ply"):
        assert expected in names, expected
    assert os.listdir(os.path.join(folder, "measurements")) == ["curve_of_spee_right.png"]
    assert "every_tooth_upper.png" in os.listdir(os.path.join(folder, "T0_comparison_views"))
    assert files_with_the_folder_name(folder) == []
    assert bpy.context.scene.render.use_stamp_filename is True     # put back after rendering
    # the file name itself is there, so a report can be traced to its .blend file
    for name in ("T0_measurements.yaml", "T0_comparison.yaml"):
        with open(os.path.join(folder, name)) as f:
            meta = yaml.safe_load(f)["meta"]
        assert meta["blend_file"] == "T0.blend" and meta["blend_path"] is None, name
    assert meta["stages"]["T1"]["file"] == "T1.blend"
    assert b"T0.blend" in file_bytes(os.path.join(folder, "T0_report.pdf"))


def test_full_path_with_the_preferences_option():
    prefs = SimpleNamespace(record_full_path=True, render_output_dir="//",
                            measurements_yaml_path="//", settings_file="")
    original = preferences.get_preferences
    preferences.get_preferences = lambda: prefs
    try:
        folder = write_every_output()
    finally:
        preferences.get_preferences = original
    found = files_with_the_folder_name(folder)
    print("     ", found)
    assert found == ["T0_comparison.pdf", "T0_comparison.yaml", "T0_measurements.yaml", "rightside.png"]
    with open(os.path.join(folder, "T0_measurements.yaml")) as f:
        path = yaml.safe_load(f)["meta"]["blend_path"]
    assert os.path.samefile(path, os.path.join(folder, "T0.blend"))


run_tests(globals())
