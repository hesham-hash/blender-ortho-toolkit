# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Render Dental Views.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_render.py
(renders two 16 x 16 px images with Cycles on the CPU)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402  (bpy first: with the PyPI bpy module, bmesh/mathutils need it)

import tempfile

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import add_camera, add_cube, add_light

load_new()


def scene_with_views():
    empty_scene()
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 1
    scene.cycles.device = 'CPU'
    scene.render.resolution_x = scene.render.resolution_y = 16
    add_cube("UpperBase", 20, (0, 0, 10))
    add_cube("LowerBase", 20, (0, 0, -10))
    add_cube("Hidden", 2).hide_render = True
    add_camera("Camera_Frontal", (0, 120, 0), (1.5708, 0, 3.1416))
    add_camera("Camera_Lower", (0, 0, 120))
    for view in ("Frontal", "Lower"):
        for kind in ("key", "fill", "back"):
            add_light(f"Light_{view}_{kind}", 500.0)
    out = tempfile.mkdtemp()
    scene.dental_output_dir = out
    scene.dental_render_measurements = False        # tested in test_render_measurements.py
    return scene, out


def test_selected_views_are_written_and_visibility_restored():
    scene, out = scene_with_views()
    scene.dental_view_frontal_png = True
    scene.dental_view_lower_png = True
    before = {o.name: o.hide_render for o in bpy.data.objects}
    scene.camera = bpy.data.objects["Camera_Lower"]
    scene.render.filepath = "/tmp/my_own_path_"
    assert bpy.ops.dental.render_selected_views() == {'FINISHED'}
    assert sorted(os.listdir(out)) == ["frontal.png", "lower.png"]
    assert {o.name: o.hide_render for o in bpy.data.objects} == before
    # fix 12 (v0.5.0): camera and output path put back
    assert scene.camera.name == "Camera_Lower"
    assert scene.render.filepath == "/tmp/my_own_path_"


def test_nothing_selected_is_an_error():
    scene, out = scene_with_views()
    bpy.ops.dental.select_no_views()
    try:
        bpy.ops.dental.render_selected_views()
    except RuntimeError as e:
        assert "No views selected" in str(e)
    else:
        raise AssertionError("expected an error")


def test_select_all():
    scene, _ = scene_with_views()
    bpy.ops.dental.select_all_views()
    assert scene.dental_view_leftside_png and scene.dental_view_lower_png


def corners_in_view(scene, cam, names):
    """Smallest and largest camera-view coordinate of the objects' box corners
    (0..1 = inside the picture)."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    xs, ys = [], []
    for name in names:
        obj = bpy.data.objects[name]
        for c in obj.bound_box:
            p = world_to_camera_view(scene, cam, obj.matrix_world @ Vector(c))
            xs.append(p.x)
            ys.append(p.y)
    return min(xs), max(xs), min(ys), max(ys)


def test_fit_camera_frames_all_listed_objects():
    # Fix 12 (v0.5.0): a lower model plus a wide plate, camera far off to one
    # side. After fitting, every corner is inside the picture, with a margin.
    from ortho_study_model.tools.render import frame_camera
    for cam_type in ('ORTHO', 'PERSP'):
        scene, _ = scene_with_views()
        scene.render.resolution_x, scene.render.resolution_y = 300, 200
        add_cube("WidePlate", 2, (0, 0, 30)).scale = (40, 30, 0.01)
        cam = bpy.data.objects["Camera_Lower"]
        cam.data.type = cam_type
        cam.location = (200, -50, 120)
        bpy.context.view_layer.update()
        names = ["LowerBase", "WidePlate"]
        assert frame_camera(bpy.context, cam, names, 5.0)
        bpy.context.view_layer.update()
        x0, x1, y0, y1 = corners_in_view(scene, cam, names)
        assert 0.0 < x0 and x1 < 1.0 and 0.0 < y0 and y1 < 1.0, (cam_type, x0, x1, y0, y1)
        assert x0 < 0.1 or y0 < 0.1, "fills the picture"


def test_render_with_fit_and_shape_puts_everything_back():
    scene, out = scene_with_views()
    scene.render.resolution_x, scene.render.resolution_y = 30, 16
    scene.dental_view_lower_png = True
    scene.dental_aspect_ratio = "1:1"
    cam = bpy.data.objects["Camera_Lower"]
    cam.data.type = 'ORTHO'
    before = (cam.location.copy(), cam.data.ortho_scale)
    sizes = []
    handler = lambda sc, *_: sizes.append((sc.render.resolution_x, sc.render.resolution_y,
                                           cam.data.ortho_scale))
    bpy.app.handlers.render_pre.append(handler)
    try:
        assert bpy.ops.dental.render_selected_views() == {'FINISHED'}
    finally:
        bpy.app.handlers.render_pre.remove(handler)
    assert sizes[0][:2] == (30, 30)                      # square while rendering
    assert abs(sizes[0][2] - 21.0) < 1e-3, sizes          # 20 mm cube, 5 % bigger
    assert (scene.render.resolution_x, scene.render.resolution_y) == (30, 16)
    assert cam.location == before[0] and cam.data.ortho_scale == before[1]



def test_custom_aspect_ratio():
    # v0.12.1: "Aspect Ratio" = Custom, width : height typed by hand
    scene, out = scene_with_views()
    scene.render.resolution_x, scene.render.resolution_y = 30, 16
    scene.dental_view_lower_png = True
    scene.dental_aspect_ratio = "CUSTOM"
    scene.dental_aspect_custom_width, scene.dental_aspect_custom_height = 5.0, 4.0
    sizes = []
    handler = lambda sc, *_: sizes.append((sc.render.resolution_x, sc.render.resolution_y))
    bpy.app.handlers.render_pre.append(handler)
    try:
        assert bpy.ops.dental.render_selected_views() == {'FINISHED'}
    finally:
        bpy.app.handlers.render_pre.remove(handler)
    assert sizes[0] == (30, 24)
    assert (scene.render.resolution_x, scene.render.resolution_y) == (30, 16)


run_tests(globals())
