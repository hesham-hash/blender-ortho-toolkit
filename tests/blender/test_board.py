# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: render board (v0.6.0).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_board.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402

import numpy as np  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests  # noqa: E402

load_new()
from ortho_study_model.tools.board import make_board, read_png, write_png  # noqa: E402


def solid(h, w, rgb):
    img = np.zeros((h, w, 4), dtype=np.uint8)
    img[:, :] = (*rgb, 255)
    return img


def views_folder():
    """Three fake rendered views with known colours (one smaller), with a
    marker pixel in the top-left corner to check that up stays up."""
    out = tempfile.mkdtemp(prefix="board_")
    frontal = solid(30, 40, (200, 10, 10))
    frontal[0, 0] = (0, 0, 0, 255)
    write_png(frontal, os.path.join(out, "frontal.png"))
    write_png(solid(30, 40, (10, 200, 10)), os.path.join(out, "upper.png"))
    write_png(solid(10, 20, (10, 10, 200)), os.path.join(out, "lower.png"))
    return out


def test_png_round_trip_is_exact():
    out = tempfile.mkdtemp()
    img = np.random.default_rng(1).integers(0, 256, (7, 5, 4), dtype=np.uint8)
    img[..., 3] = 255
    write_png(img, os.path.join(out, "x.png"))
    assert (read_png(os.path.join(out, "x.png")) == img).all()


def test_board_places_each_view_in_its_cell():
    out = views_folder()
    path, missing = make_board(out, "frontal upper / lower -", 5, (1.0, 1.0, 1.0))
    assert missing == [] and os.path.basename(path) == "board.png"
    board = read_png(path)
    # cells 40 x 30, gap 5: 2 columns, 2 rows
    assert board.shape == (2 * 30 + 3 * 5, 2 * 40 + 3 * 5, 4)
    assert tuple(board[5, 5][:3]) == (0, 0, 0)                 # marker: top left of frontal
    assert tuple(board[20, 20][:3]) == (200, 10, 10)            # frontal
    assert tuple(board[20, 60][:3]) == (10, 200, 10)            # upper
    assert tuple(board[35 + 15, 5 + 20][:3]) == (10, 10, 200)   # lower, centred in its cell
    assert tuple(board[35 + 2, 5 + 2][:3]) == (255, 255, 255)   # around the smaller image
    assert tuple(board[50, 70][:3]) == (255, 255, 255)          # empty cell
    # the views themselves are not changed
    assert tuple(read_png(os.path.join(out, "upper.png"))[0, 0][:3]) == (10, 200, 10)


def test_operator_warns_about_views_not_rendered():
    empty_scene()
    scene = bpy.context.scene
    scene.dental_output_dir = views_folder()
    assert scene.dental_board_layout.startswith("rightside frontal leftside")
    assert bpy.ops.dental.make_render_board() == {'FINISHED'}     # default layout, 3 of 9 there
    board = read_png(os.path.join(scene.dental_output_dir, "board.png"))
    assert board.shape == (3 * 30 + 4 * 20, 3 * 40 + 4 * 20, 4)


def test_nothing_rendered_is_an_error():
    empty_scene()
    scene = bpy.context.scene
    scene.dental_output_dir = tempfile.mkdtemp()
    try:
        result = bpy.ops.dental.make_render_board()
    except RuntimeError as e:
        assert "None of the views" in str(e)
    else:
        assert result == {'CANCELLED'}
    assert not os.path.exists(os.path.join(scene.dental_output_dir, "board.png"))


def test_board_of_real_renders():
    # Render two tiny views with the Render tool, then make the board.
    from blender_scenes import add_camera, add_cube, add_light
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
    out = tempfile.mkdtemp()
    scene.dental_output_dir = out
    scene.dental_view_frontal_png = True
    scene.dental_view_lower_png = True
    assert bpy.ops.dental.render_selected_views() == {'FINISHED'}
    scene.dental_board_layout = "frontal lower"
    scene.dental_board_gap = 2
    assert bpy.ops.dental.make_render_board() == {'FINISHED'}
    frontal = read_png(os.path.join(out, "frontal.png"))
    board = read_png(os.path.join(out, "board.png"))
    h, w = frontal.shape[:2]
    assert board.shape[:2] == (h + 4, 2 * w + 6)
    assert (board[2:2 + h, 2:2 + w] == frontal).all()


run_tests(globals())
