# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: points the plugin suggested are not placed until the user
moves or confirms them (blender/placed_points.py).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_placed_points.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
from mathutils import Matrix  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests  # noqa: E402
from blender_scenes import add_cube, add_empty  # noqa: E402

load_new()

from ortho_study_model.blender.placed_points import (  # noqa: E402
    MARK, confirm, is_placed, mark_again, mark_suggested, not_placed)

MOVE = Matrix.Translation((30, -12, 7)) @ Matrix.Rotation(0.7, 4, 'X') @ Matrix.Rotation(1.9, 4, 'Z')


def update():
    bpy.context.view_layer.update()


def add_curve(name="upperarchperimeter"):
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '3D'
    spline = data.splines.new('BEZIER')
    spline.bezier_points.add(2)
    for p, co in zip(spline.bezier_points, ((20, 0, 1), (0, 25, 2), (-20, 0, 1))):
        p.co = co
        p.handle_left_type = p.handle_right_type = 'AUTO'
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def suggested_scene():
    """A cast somewhere in space, with a suggested point and a suggested curve."""
    empty_scene()
    cast = add_cube("UpperBase", 40, (3, 4, 5))
    cast.rotation_euler = (0.2, 0.1, 0.4)
    point, curve = add_empty("UR1_mesial", (10.0, 20.0, 3.0)), add_curve()
    for obj in (point, curve):
        mark_suggested(obj, cast)
    update()
    return cast, point, curve


def select(*objects):
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


# ----------------------------------------------------------------- counts as placed
def test_no_mark_is_placed():
    empty_scene()
    assert is_placed(add_empty("UR1_mesial", (1, 2, 3)))
    assert is_placed(add_curve())
    assert not_placed() == []


def test_moving_places_it():
    _, point, curve = suggested_scene()
    assert set(not_placed()) == {point, curve}
    point.location.x += 0.05
    update()
    assert is_placed(point) and not is_placed(curve)
    curve.location.z += 0.05                               # the whole curve
    update()
    assert is_placed(curve)


def test_editing_the_curve_places_it():
    for change in ("co", "handle", "point"):
        _, _, curve = suggested_scene()
        spline = curve.data.splines[0]
        if change == "co":
            spline.bezier_points[1].co.y += 0.05
        elif change == "handle":                           # what dragging a handle does
            spline.bezier_points[1].handle_left_type = 'ALIGNED'
        else:
            spline.bezier_points.add(1)
        update()
        assert is_placed(curve), change


def test_editing_the_curve_in_edit_mode_places_it():
    _, _, curve = suggested_scene()
    select(curve)
    bpy.ops.object.mode_set(mode='EDIT')
    assert not is_placed(curve)                            # only looking
    curve.data.splines[0].bezier_points[0].co.x += 1
    assert is_placed(curve)
    bpy.ops.object.mode_set(mode='OBJECT')
    assert is_placed(curve)


def test_confirm_places_it():
    for obj in suggested_scene()[1:]:
        confirm(obj)
        assert is_placed(obj)
        confirm(obj)                                       # twice does no harm


def test_undoing_the_move_makes_it_not_placed_again():
    _, point, _ = suggested_scene()
    place = point.location.copy()
    point.location.y -= 3
    update()
    assert is_placed(point)
    point.location = place
    update()
    assert not is_placed(point)


# ----------------------------------------------------------------- must not count as moving
def still_suggested(*objects):
    update()
    return not any(is_placed(obj) for obj in objects)


def test_moving_the_cast_does_not_count():
    # not parented: the points stay behind; parented: they go with it
    for parented in (False, True):
        cast, point, curve = suggested_scene()
        if parented:
            select(cast, point, curve)
            bpy.ops.object.parent_set(type='OBJECT')
            assert point.parent is cast and still_suggested(point, curve)
        cast.matrix_world = MOVE @ cast.matrix_world
        assert still_suggested(point, curve), parented


def test_moving_everything_together_does_not_count():
    cast, point, curve = suggested_scene()
    for obj in (cast, point, curve):
        obj.matrix_world = MOVE @ obj.matrix_world
    assert still_suggested(point, curve)


def test_parenting_and_applying_do_not_count():
    cast, point, curve = suggested_scene()
    select(cast, point, curve)
    bpy.ops.object.parent_set(type='OBJECT')
    cast.matrix_world = MOVE @ cast.matrix_world
    update()
    select(point, curve)
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    assert still_suggested(point, curve)
    select(cast)
    bpy.ops.object.transform_apply()                       # of the cast
    cast, point, curve = suggested_scene()
    select(curve)
    bpy.ops.object.transform_apply()                       # of the curve
    assert still_suggested(curve)
    select(cast)
    bpy.ops.object.transform_apply()
    assert still_suggested(point, curve)


def test_mark_again_after_a_tool_moved_things():
    cast, point, _ = suggested_scene()
    cast.matrix_world = MOVE @ cast.matrix_world           # the point was not selected
    mark_again(point)
    for obj in (cast, point):                              # now both are
        obj.matrix_world = MOVE @ obj.matrix_world
    assert still_suggested(point)


def test_a_deleted_or_renamed_cast_does_no_harm():
    cast, point, curve = suggested_scene()
    cast.name = "Scan"
    assert still_suggested(point, curve)
    bpy.data.objects.remove(cast)
    assert still_suggested(point, curve)
    assert bpy.data.objects.get("Scan") is None
    point.location.x += 1
    update()
    assert is_placed(point)


# ----------------------------------------------------------------- undo, files
def test_undo_and_redo():
    _, point, _ = suggested_scene()
    bpy.ops.ed.undo_push(message="suggested")
    point.location.x += 2
    bpy.ops.ed.undo_push(message="moved")
    confirm(bpy.data.objects["upperarchperimeter"])
    bpy.ops.ed.undo_push(message="confirmed")
    placed = lambda: [is_placed(bpy.data.objects[n]) for n in ("UR1_mesial", "upperarchperimeter")]
    assert placed() == [True, True]
    bpy.ops.ed.undo()
    assert placed() == [True, False]
    bpy.ops.ed.undo()
    assert placed() == [False, False]
    bpy.ops.ed.redo()
    assert placed() == [True, False]
    bpy.ops.ed.redo()
    assert placed() == [True, True]


def test_save_reopen_and_link():
    cast, point, curve = suggested_scene()
    moved = add_empty("UR2_mesial", (5, 5, 5))
    mark_suggested(moved, cast)
    moved.location.x += 1
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "T0.blend")
        bpy.ops.wm.save_as_mainfile(filepath=path)
        bpy.ops.wm.open_mainfile(filepath=path)
        update()
        names = {"UR1_mesial": False, "UR2_mesial": True, "upperarchperimeter": False}
        assert {n: is_placed(bpy.data.objects[n]) for n in names} == names

        # linked into a case file that has an UpperBase of its own somewhere else
        bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
        add_cube("UpperBase", 10, (90, 0, 0))
        with bpy.data.libraries.load(path, link=True) as (src, dst):
            dst.objects = list(src.objects)
        for obj in dst.objects:
            bpy.context.scene.collection.objects.link(obj)
        update()
        assert {o.name: is_placed(o) for o in dst.objects if o.name in names} == names
        assert not_placed() == []                          # only this file's own objects
        bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)


def test_the_mark_is_one_property():
    _, point, curve = suggested_scene()
    assert list(point.keys()) == [MARK] and list(curve.keys()) == [MARK]


if __name__ == "__main__":
    run_tests(globals())
