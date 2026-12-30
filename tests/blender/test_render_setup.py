# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Render > Cameras and Lights (v0.12.1).
Add Missing / Reset to Standard build standard cameras and lights
from core/render_setup.py.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_render_setup.py
"""
import os
import tempfile
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402  (bpy first: with the PyPI bpy module, bmesh/mathutils need it)

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import add_camera, add_cube, add_light
from ortho_study_model.core import render_setup

load_new()

TOL = 1e-5     # values are stored as 32-bit floats in Blender


def close(a, b):
    return all(abs(x - y) < TOL * max(1.0, abs(y)) for x, y in zip(a, b))


def check_standard(obj, location, rotation):
    assert close(obj.matrix_world.translation, location), (obj.name, tuple(obj.matrix_world.translation))
    assert close(obj.rotation_euler, rotation), obj.name
    assert obj.rotation_mode == 'XYZ' and tuple(obj.scale) == (1.0, 1.0, 1.0)


def check_all_standard():
    for name, loc, rot in render_setup.STANDARD_CAMERAS:
        obj = bpy.data.objects[name]
        assert obj.type == 'CAMERA'
        check_standard(obj, loc, rot)
        for key, value in render_setup.CAMERA_SETTINGS.items():
            assert abs(getattr(obj.data, key) - value) < TOL if isinstance(value, float) \
                else getattr(obj.data, key) == value, (name, key)
    for name, loc, rot, energy in render_setup.STANDARD_LIGHTS:
        obj = bpy.data.objects[name]
        assert obj.type == 'LIGHT' and obj.data.type == 'AREA'
        check_standard(obj, loc, rot)
        assert obj.data.energy == energy, name          # exact in float32
        assert obj.data.shape == 'SQUARE' and obj.data.size == 100.0
        assert abs(obj.data.size_y - 0.25) < TOL
        assert tuple(obj.data.color) == (1.0, 1.0, 1.0) and obj.data.use_shadow


def test_add_missing_builds_everything_in_its_collection():
    empty_scene()
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    assert bpy.ops.dental.add_cameras_lights() == {'FINISHED'}
    check_all_standard()
    assert sorted(o.name for o in bpy.data.collections["Cameras"].objects) == \
        sorted(c[0] for c in render_setup.STANDARD_CAMERAS)
    for view in ("Frontal", "Right", "Left", "Upper", "Lower", "Back"):
        assert sorted(o.name for o in bpy.data.collections[f"{view} light"].objects) == \
            [f"Light_{view}_back", f"Light_{view}_fill", f"Light_{view}_key"]
    # all seven collections inside "Cameras and Lights"
    parent = bpy.data.collections["Cameras and Lights"]
    assert parent.name in scene.collection.children
    assert [c.name for c in parent.children] == render_setup.standard_collections()
    assert not any(c.name in scene.collection.children for c in parent.children)
    assert scene.render.engine == 'BLENDER_EEVEE'
    assert (scene.render.resolution_x, scene.render.resolution_y,
            scene.render.resolution_percentage) == (1700, 1500, 100)
    assert scene.camera.name == "Camera_Frontal"


def test_add_missing_leaves_existing_ones_alone():
    empty_scene()
    scene = bpy.context.scene
    mine = add_camera("Camera_Upper", (1, 2, 3), (0.1, 0.2, 0.3))
    light = add_light("Light_Left_key", 500.0, 'POINT', location=(5, 6, 7))
    add_cube("Light_Right_key", 5)                       # a mesh with a light's name
    scene.camera = mine
    scene.render.resolution_x = 640
    bpy.ops.dental.add_cameras_lights()
    assert tuple(mine.location) == (1, 2, 3) and mine.data.type == 'PERSP'
    assert light.data.type == 'POINT' and light.data.energy == 500.0
    assert bpy.data.objects["Light_Right_key"].type == 'MESH'
    assert scene.camera == mine                          # active camera kept
    assert scene.render.resolution_x == 1700             # something was added
    assert len([o for o in bpy.data.objects if o.type in {'CAMERA', 'LIGHT'}]) == 23

    # nothing missing: second press changes nothing, not even the resolution
    scene.render.resolution_x = 640
    bpy.ops.dental.add_cameras_lights()
    assert scene.render.resolution_x == 640


def test_existing_collections_are_moved_inside_cameras_and_lights():
    # a file made before v0.12.1 (or by hand): "Cameras" and "Upper light" at
    # the top level, nothing missing -> only the collections move
    empty_scene()
    scene = bpy.context.scene
    bpy.ops.dental.add_cameras_lights()
    parent = bpy.data.collections["Cameras and Lights"]
    for name in ("Cameras", "Upper light"):
        coll = bpy.data.collections[name]
        parent.children.unlink(coll)
        scene.collection.children.link(coll)
    holder = bpy.data.collections.new("Other")
    scene.collection.children.link(holder)
    coll = bpy.data.collections["Left light"]
    parent.children.unlink(coll)
    holder.children.link(coll)
    cam = bpy.data.objects["Camera_Upper"]
    cam.location = (1, 2, 3)
    bpy.ops.dental.add_cameras_lights()
    assert set(c.name for c in parent.children) == set(render_setup.standard_collections())
    assert "Cameras" not in scene.collection.children and "Left light" not in holder.children
    assert tuple(cam.location) == (1, 2, 3)        # objects not changed
    assert len(bpy.data.collections["Cameras"].objects) == 6


def test_reset_puts_existing_ones_back():
    empty_scene()
    bpy.ops.dental.add_cameras_lights()
    cam = bpy.data.objects["Camera_Right"]
    cam.location = (3, 3, 3)
    cam.rotation_mode = 'QUATERNION'
    cam.scale = (2, 2, 2)
    cam.data.type = 'PERSP'
    cam.data.ortho_scale = 40.0
    light = bpy.data.objects["Light_Upper_fill"]
    light.data.energy = 1.0
    light.data.type = 'POINT'                            # even a changed light type
    bpy.data.objects.remove(bpy.data.objects["Light_Frontal_back"])
    assert bpy.ops.dental.reset_cameras_lights('EXEC_DEFAULT') == {'FINISHED'}
    check_all_standard()


def test_reset_with_a_parent_puts_it_at_the_standard_world_place():
    empty_scene()
    bpy.ops.dental.add_cameras_lights()
    holder = bpy.data.objects.new("Holder", None)
    bpy.context.scene.collection.objects.link(holder)
    holder.location = (10, 20, 30)
    cam = bpy.data.objects["Camera_Left"]
    cam.parent = holder
    bpy.context.view_layer.update()
    bpy.ops.dental.reset_cameras_lights('EXEC_DEFAULT')
    bpy.context.view_layer.update()
    loc = dict((c[0], c[1]) for c in render_setup.STANDARD_CAMERAS)["Camera_Left"]
    assert close(cam.matrix_world.translation, loc)
    assert cam.parent == holder


def test_render_finds_the_standard_cameras():
    # the cameras the Render views ask for are exactly the ones made here
    empty_scene()
    bpy.ops.dental.add_cameras_lights()
    from ortho_study_model.core.analysis_photos import VIEWS
    from ortho_study_model.core.render_views import CAMERAS
    for config in [*CAMERAS.values(), *VIEWS.values()]:
        assert bpy.data.objects.get(config["camera"]) is not None
        for name in config["visible_objects"]:
            if name.startswith("Light_"):
                assert bpy.data.objects[name].type == 'LIGHT'


def test_missing_camera_message_points_to_the_button():
    empty_scene()
    scene = bpy.context.scene
    scene.dental_output_dir = tempfile.mkdtemp()     # an unsaved file needs a real folder
    scene.dental_view_frontal_png = True
    try:
        bpy.ops.dental.render_selected_views()
    except RuntimeError as e:
        assert "Camera not found: Camera_Frontal" in str(e)
        assert "Add Missing Cameras and Lights" in str(e)
    else:
        raise AssertionError("expected an error")


def test_unsaved_file_with_relative_folder_asks_to_save_first():
    empty_scene()
    scene = bpy.context.scene
    scene.dental_output_dir = ""                     # -> the "//" default
    scene.dental_view_frontal_png = True
    try:
        bpy.ops.dental.render_selected_views()
    except RuntimeError as e:
        assert "Save the .blend file first" in str(e)
    else:
        raise AssertionError("expected an error")


if __name__ == "__main__":
    run_tests(globals())
