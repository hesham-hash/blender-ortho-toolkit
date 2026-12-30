# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: the photos of each analysis, saved by the Render tool in the
sub-folder "measurements".

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_render_measurements.py
(renders small images with Cycles on the CPU)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402  (bpy first: with the PyPI bpy module, bmesh/mathutils need it)

import random  # noqa: E402
import tempfile  # noqa: E402

import numpy as np  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Vector  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests  # noqa: E402
from blender_scenes import add_camera, add_cube, add_landmarks, add_light  # noqa: E402

load_new()
from ortho_study_model.core import analysis_photos  # noqa: E402
from ortho_study_model.tools import render  # noqa: E402

WIDTH, HEIGHT = 240, 160
LANDMARKS = {
    "occlusalplane.anterior": (0, 20, 0),
    "occlusalplane.right.posterior": (20, -20, 0),
    "occlusalplane.left.posterior": (-20, -20, 0),
    "curveofspee.right.1": (10, 0, -1),
    "curveofspee.right.2": (12, -5, -4),
    "curveofspee.right.3": (15, -10, -0.5),
}


def scene_with_right_view():
    empty_scene()
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 1
    scene.cycles.device = 'CPU'
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    scene.render.resolution_percentage = 100
    scene.dental_aspect_ratio = "SCENE"
    add_cube("LowerBase", 50, (0, 0, -30))
    cam = add_camera("Camera_Right", (120, 0, 0), (1.5708, 0, 1.5708))   # looks along -X
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 80
    add_camera("Camera_Frontal", (0, 120, 0), (1.5708, 0, 3.1416))
    for view in ("Right", "Frontal"):
        for kind in ("key", "fill", "back"):
            add_light(f"Light_{view}_{kind}", 500.0)
    add_landmarks(LANDMARKS)
    out = tempfile.mkdtemp()
    scene.dental_output_dir = out
    scene.dental_auto_frame = False
    choose("curve_of_spee")
    return scene, out


def choose(*names):
    """Tick only these analyses in the Measurements panel."""
    settings = bpy.context.scene.ortho_analyses
    for photo in analysis_photos.PHOTOS:
        if photo.analysis != analysis_photos.SYMMETRY:
            setattr(settings, photo.analysis, photo.analysis in names)


def photos_in(out):
    folder = os.path.join(out, "measurements")
    return sorted(os.listdir(folder)) if os.path.isdir(folder) else []


def read_pixels(path):
    image = bpy.data.images.load(path, check_existing=False)
    width, height = image.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    bpy.data.images.remove(image)
    return pixels.reshape(height, width, 4)


def near(pixels, point, test):
    """True if a pixel within 1 px of where the 3D point is in the right
    camera's picture passes test(r, g, b)."""
    scene = bpy.context.scene
    x, y, _ = world_to_camera_view(scene, bpy.data.objects["Camera_Right"], Vector(point))
    row, column = int(y * HEIGHT), int(x * WIDTH)
    return any(test(*pixels[row + dy, column + dx, :3])
               for dy in (-1, 0, 1) for dx in (-1, 0, 1))


def test_spee_photo_has_the_curve_and_the_depth_line():
    scene, out = scene_with_right_view()
    scene.dental_view_rightside_png = True
    assert scene.dental_render_measurements is True                     # on by default
    message = last_message_of_render()
    assert message.startswith("Rendering complete: 1 view(s), 1 analysis photo(s).")
    assert sorted(os.listdir(out)) == ["measurements", "rightside.png"]
    assert photos_in(out) == ["curve_of_spee_right.png"]
    plain = read_pixels(os.path.join(out, "rightside.png"))    # the same picture: there is no upper model
    drawn = read_pixels(os.path.join(out, "measurements", "curve_of_spee_right.png"))
    assert plain.shape == drawn.shape == (HEIGHT, WIDTH, 4)

    # Spee point .3 has a cyan dot; the middle of the depth line (from .2,
    # the deepest, up to the plane) is yellow
    def cyan(r, g, b):
        return b > 0.85 and g > 0.75 and r < 0.4

    def yellow(r, g, b):
        return r > 0.85 and g > 0.65 and b < 0.35

    assert near(drawn, LANDMARKS["curveofspee.right.3"], cyan)
    assert near(drawn, (12, -5, -2.0), yellow)
    assert not near(plain, (12, -5, -2.0), yellow)
    # far from every line nothing changed (lines are drawn on a copy of the render)
    assert np.array_equal(plain[:10, :10], drawn[:10, :10])
    changed = np.any(np.abs(plain - drawn) > 1e-6, axis=2).mean()
    assert 0.005 < changed < 0.3, changed
    # the colour key: white text inside a dark box somewhere
    assert np.any(np.all(drawn[..., :3] > 0.95, axis=2) & np.any(np.abs(plain - drawn) > 0.1, axis=2))


def test_skipped_photos_are_named_with_the_reason():
    scene, out = scene_with_right_view()
    message = last_message_of_render()                      # no main view ticked: photos only
    assert message == (
        "Rendering complete: 1 analysis photo(s). Skipped (camera missing, press Add Missing): "
        "arch_symmetry_upper.png, arch_symmetry_lower.png, curve_of_spee_left.png.")
    assert sorted(os.listdir(out)) == ["measurements"]
    bpy.ops.dental.add_cameras_lights()                     # also sets EEVEE and the resolution
    scene.render.engine = 'CYCLES'
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    choose("little")
    assert last_message_of_render() == (
        "Rendering complete: 2 analysis photo(s). Skipped (landmarks not placed): little_lower.png.")
    assert photos_in(out) == ["arch_symmetry_lower.png", "arch_symmetry_upper.png",
                              "curve_of_spee_right.png"]     # the last one is from the first press


def test_no_photos_when_off():
    scene, out = scene_with_right_view()
    scene.dental_view_rightside_png = scene.dental_view_frontal_png = True
    scene.dental_render_measurements = False
    assert last_message_of_render() == "Rendering complete: 2 view(s)."
    assert sorted(os.listdir(out)) == ["frontal.png", "rightside.png"]


class EveryPoint:
    """Every landmark exists, each at its own place."""

    def location(self, name):
        rng = random.Random(name)
        return Vector([rng.uniform(-20, 20) for _ in range(3)])

    def curve_edges(self, name):
        return [(Vector((-20, -10, 0)), Vector((0, 20, 0))), (Vector((0, 20, 0)), Vector((20, -10, 0)))]


def test_every_photo_is_made_and_a_view_is_rendered_only_once():
    scene, out = scene_with_right_view()
    add_cube("UpperBase", 50, (0, 0, 30))
    bpy.ops.dental.add_cameras_lights()
    scene.render.engine = 'CYCLES'
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    choose(*{photo.analysis for photo in analysis_photos.PHOTOS})
    scene.dental_view_upper_png = True
    bpy.context.view_layer.update()
    cameras = {o.name: (o.matrix_world.copy(), o.data.ortho_scale)
               for o in bpy.data.objects if o.type == 'CAMERA'}
    assert len(cameras) == 6
    original = render.SceneSource
    render.SceneSource = EveryPoint
    renders = []
    handler = lambda *_: renders.append(scene.camera.name)
    bpy.app.handlers.render_pre.append(handler)
    try:
        message = last_message_of_render()
    finally:
        bpy.app.handlers.render_pre.remove(handler)
        render.SceneSource = original
    assert message == "Rendering complete: 1 view(s), 21 analysis photo(s)."
    assert photos_in(out) == sorted(photo.filename for photo in analysis_photos.PHOTOS)
    # upper.png is used again; the four close-ups have a picture of their own
    assert sorted(renders) == ["Camera_Back", "Camera_Frontal", "Camera_Left", "Camera_Lower",
                               "Camera_Lower", "Camera_Lower", "Camera_Right", "Camera_Right",
                               "Camera_Right", "Camera_Upper"]
    # nothing is left of the cut model of the palatal height photo
    assert not [d.name for d in [*bpy.data.objects, *bpy.data.meshes, *bpy.data.materials]
                if d.name.startswith("ortho_section")]
    # every camera is back where it was, also after the close-ups
    bpy.context.view_layer.update()
    for name, (matrix, ortho_scale) in cameras.items():
        camera = bpy.data.objects[name]
        assert camera.data.ortho_scale == ortho_scale, name
        assert all(abs(a - b) < 1e-4 for row, old in zip(camera.matrix_world, matrix)
                   for a, b in zip(row, old)), name


def test_close_up_shows_all_points_with_the_teeth_around_them():
    scene, out = scene_with_right_view()
    add_cube("UpperBase", 50, (0, 0, 30))
    camera = bpy.data.objects["Camera_Right"]
    bpy.context.view_layer.update()
    points = [Vector((0, 5, 1)), Vector((0, 9, -2))]
    render.frame_close_up(bpy.context, camera, points, 40.0, ["UpperBase", "LowerBase"])
    bpy.context.view_layer.update()
    assert abs(camera.data.ortho_scale - 40.0) < 1e-3       # at least 40 mm wide
    for point in points:
        x, y, _ = world_to_camera_view(scene, camera, point)
        assert 0.3 < x < 0.7 and 0.3 < y < 0.7
    assert camera.matrix_world.translation.x > 25           # still in front of the models


def last_message_of_render():
    """Render the ticked views; the message Blender shows at the end."""
    messages = []
    original = render.report
    render.report = lambda operator, kind, text: messages.append(text)
    try:
        assert bpy.ops.dental.render_selected_views() == {'FINISHED'}
    finally:
        render.report = original
    return messages[-1]


def test_scene_is_not_changed():
    scene, out = scene_with_right_view()
    scene.dental_view_rightside_png = True
    objects = sorted(o.name for o in bpy.data.objects)
    images = len([i for i in bpy.data.images if i.type != "RENDER_RESULT"])
    bpy.ops.dental.render_selected_views()
    assert sorted(o.name for o in bpy.data.objects) == objects
    assert len([i for i in bpy.data.images if i.type != "RENDER_RESULT"]) == images


run_tests(globals())
