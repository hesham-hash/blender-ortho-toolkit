# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: batch render (v0.7.0).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_batch_render.py
(renders a few 16 x 16 px images with Cycles on the CPU)
"""
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402

from blender_harness import REPO, empty_scene, load_new, run_tests  # noqa: E402
from blender_scenes import add_camera, add_cube, add_light  # noqa: E402

load_new()

SCRIPT = os.path.join(REPO, "scripts", "batch_render.py")


def save_case(path, ticked, photos=False):
    empty_scene()
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 1
    scene.cycles.device = 'CPU'
    scene.render.resolution_x = scene.render.resolution_y = 16
    add_cube("UpperBase", 20, (0, 0, 10))
    add_cube("LowerBase", 20, (0, 0, -10))
    add_camera("Camera_Frontal", (0, 120, 0), (1.5708, 0, 3.1416))
    add_camera("Camera_Lower", (0, 0, 120))
    for view in ("Frontal", "Lower"):
        for kind in ("key", "fill", "back"):
            add_light(f"Light_{view}_{kind}", 500.0)
    scene.dental_output_dir = "//renders"           # relative to the .blend
    scene.dental_render_measurements = photos
    for view in ticked:
        setattr(scene, f"dental_view_{view}_png", True)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)


def run_batch(folder, *extra):
    if bpy.app.binary_path and "blender" in os.path.basename(bpy.app.binary_path).lower():
        command = [bpy.app.binary_path, "-b", "--factory-startup", "--python", SCRIPT]
    else:                                   # bpy module from PyPI
        command = [sys.executable, SCRIPT]
    result = subprocess.run(command + ["--", folder, *extra], capture_output=True, text=True)
    print(result.stdout[-1500:], result.stderr[-800:])
    return result


def test_ticked_views_go_to_each_files_own_folder():
    folder = tempfile.mkdtemp(prefix="brender_")
    save_case(os.path.join(folder, "a", "case1.blend"), ["frontal"])
    save_case(os.path.join(folder, "b", "case2.blend"), [])          # nothing ticked
    before = open(os.path.join(folder, "a", "case1.blend"), "rb").read()
    result = run_batch(folder, "--recursive", "--views", "ticked")
    assert result.returncode == 1                                     # case2 failed
    assert os.listdir(os.path.join(folder, "a", "renders")) == ["frontal.png"]
    b_renders = os.path.join(folder, "b", "renders")    # the Render operator creates
    assert not os.path.exists(b_renders) or os.listdir(b_renders) == []   # the folder first
    assert "b/case2.blend: FAILED (Error: No views selected." in result.stdout
    assert open(os.path.join(folder, "a", "case1.blend"), "rb").read() == before


def test_views_list_out_folder_and_board():
    folder = tempfile.mkdtemp(prefix="brender_")
    out = tempfile.mkdtemp(prefix="brender_out_")
    save_case(os.path.join(folder, "case1.blend"), [])
    save_case(os.path.join(folder, "sub", "case2.blend"), [], photos=True)
    result = run_batch(folder, "--recursive", "--views", "frontal,lower", "--out", out, "--board")
    assert result.returncode == 0
    assert sorted(os.listdir(os.path.join(out, "case1"))) == ["board.png", "frontal.png", "lower.png"]
    # the second file has "Also Save Analysis Photos" ticked, but no landmarks
    # and no upper camera: only the lower symmetry photo can be made
    case2 = os.path.join(out, "sub", "case2")
    assert sorted(os.listdir(case2)) == ["board.png", "frontal.png", "lower.png", "measurements"]
    assert os.listdir(os.path.join(case2, "measurements")) == ["arch_symmetry_lower.png"]


def test_unknown_view_stops_before_rendering():
    folder = tempfile.mkdtemp(prefix="brender_")
    save_case(os.path.join(folder, "case1.blend"), ["frontal"])
    result = run_batch(folder, "--views", "front")
    assert result.returncode == 1 and "Unknown view 'front.png'" in result.stdout
    renders = os.path.join(folder, "renders")
    assert not os.path.exists(renders) or os.listdir(renders) == []


def test_all_views_is_the_default():
    # v0.8.0 (question 7): without --views, all main views are rendered, so a
    # file with only two cameras fails on the missing ones, before rendering.
    folder = tempfile.mkdtemp(prefix="brender_")
    save_case(os.path.join(folder, "case1.blend"), [])               # nothing ticked
    result = run_batch(folder)
    assert result.returncode == 1 and "Camera not found: Camera_Left" in result.stdout
    renders = os.path.join(folder, "renders")
    assert not os.path.exists(renders) or os.listdir(renders) == []


run_tests(globals())
