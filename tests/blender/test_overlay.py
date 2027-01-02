# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: measurements in the viewport (v0.7.0).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_overlay.py

Blender can't draw in background mode, so this checks everything except the
drawing itself: switching on and off, what would be drawn, and that the
scene is not changed.
"""
import math
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
from mathutils import Matrix  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests  # noqa: E402
from blender_scenes import add_cube, add_landmarks  # noqa: E402

load_new()
from ortho_study_model.tools import overlay  # noqa: E402
from ortho_study_model.tools.measurements import gather_scene_measurements  # noqa: E402


def scene():
    empty_scene()
    add_landmarks({"UR1_distal": (0, 0, 0), "UR1_mesial": (3, 4, 0),
                   "overjet.upper": (0, 5.25, 1), "overjet.lower": (0, 2.0, -1),
                   "lr3m": (10, 0, 0), "lr2d": (7, 4, 9)})      # old names too


def test_lines_have_the_report_values():
    scene()
    data, _ = gather_scene_measurements()
    lines = {label: (segments, value) for label, segments, value in overlay.current_lines()}
    assert sorted(lines) == ["UR1 md", "lower R2-R3", "overjet"]
    assert lines["UR1 md"][1] == data["upper"]["teeth"]["right"][1]["md"] == 5.0
    assert lines["lower R2-R3"][1] == data["lower"]["R2-R3"] == 5.0
    assert lines["overjet"][1] == data["lower"]["overjet"]
    assert overlay.label_text("UR1 md", 5.0) == "UR1 md: 5.00"


def test_lines_follow_a_parented_landmark():
    scene()
    cast = add_cube("Cast", 10, (0, 0, 0))
    bpy.data.objects["UR1_mesial"].parent = cast
    cast.scale = (2, 2, 2)
    bpy.context.view_layer.update()          # Blender does this before drawing
    md = [v for label, _, v in overlay.current_lines() if label == "UR1 md"][0]
    assert md == gather_scene_measurements()[0]["upper"]["teeth"]["right"][1]["md"] == 10.0


def test_arch_line_follows_the_curve_being_edited():
    # A thick line along the arch perimeter curve while editing
    empty_scene()
    for name in ("upperarchperimeter", "other"):
        data = bpy.data.curves.new(name, 'CURVE')
        data.dimensions = '3D'
        spline = data.splines.new('BEZIER')
        spline.bezier_points.add(2)
        for point, co in zip(spline.bezier_points, [(-20, 0, 0), (0, 25, 0), (20, 0, 0)]):
            point.co = co
            point.handle_left_type = point.handle_right_type = 'AUTO'
        bpy.context.collection.objects.link(bpy.data.objects.new(name, data))
    curve, other = bpy.data.objects["upperarchperimeter"], bpy.data.objects["other"]

    def length(segments):
        return sum((b - a).length for a, b in segments)

    def select(obj):
        for o in (curve, other):
            o.select_set(o is obj)
        bpy.context.view_layer.objects.active = obj
        bpy.context.view_layer.update()

    select(other)
    assert overlay.arch_line_segments(bpy.context) == []            # only the arch curves
    select(curve)
    before = gather_scene_measurements()[0]["upper"]["Space available"]
    assert abs(length(overlay.arch_line_segments(bpy.context)) - before) < 0.006, before
    curve.select_set(False)
    assert overlay.arch_line_segments(bpy.context) == []            # not selected
    curve.select_set(True)

    bpy.ops.object.mode_set(mode='EDIT')
    curve.data.splines[0].bezier_points[1].co = (0, 35, 0)          # moved in Edit Mode
    bpy.context.view_layer.update()
    edited = length(overlay.arch_line_segments(bpy.context))
    assert edited > before + 5
    bpy.ops.object.mode_set(mode='OBJECT')
    assert abs(edited - gather_scene_measurements()[0]["upper"]["Space available"]) < 0.006
    assert curve.data.bevel_depth == 0.0                            # the curve stays thin


def test_arch_control_points_in_edit_mode():
    # large dots on the control points, selected ones in another colour
    empty_scene()
    data = bpy.data.curves.new("lowerarchperimeter", 'CURVE')
    data.dimensions = '3D'
    spline = data.splines.new('BEZIER')
    spline.bezier_points.add(2)
    for point, co in zip(spline.bezier_points, [(-20, 0, 0), (0, 25, 0), (20, 0, 0)]):
        point.co = co
        point.select_control_point = False
    curve = bpy.data.objects.new("lowerarchperimeter", data)
    curve.location = (0, 0, 5)                                      # world coordinates are drawn
    bpy.context.collection.objects.link(curve)
    curve.select_set(True)
    bpy.context.view_layer.objects.active = curve
    bpy.context.view_layer.update()
    assert overlay.arch_control_points(bpy.context) == ([], [])     # only in Edit Mode

    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.curve.select_all(action='DESELECT')
    points = curve.data.splines[0].bezier_points
    points[1].select_control_point = True
    points[1].co = (0, 30, 0)                                       # moved in Edit Mode
    plain, selected = overlay.arch_control_points(bpy.context)
    assert [tuple(p) for p in plain] == [(-20, 0, 5), (20, 0, 5)]
    assert [tuple(p) for p in selected] == [(0, 30, 5)]

    points[0].hide = True                                           # hidden with H
    assert [tuple(p) for p in overlay.arch_control_points(bpy.context)[0]] == [(20, 0, 5)]
    points[0].hide = False
    bpy.ops.object.mode_set(mode='OBJECT')
    colors = {overlay.ARCH_LINE_COLOR[:3], overlay.ARCH_POINT_COLOR[:3],
              overlay.ARCH_POINT_SELECTED_COLOR[:3]}
    assert len(colors) == 3                                         # told apart by colour


def test_circle_corners_lie_on_a_circle():
    corners = overlay.circle_corners((100, 50), 8.75)
    assert len(set(corners)) == 48
    assert all(abs(math.hypot(x - 100, y - 50) - 8.75) < 1e-9 and z == 0 for x, y, z in corners)


def test_arch_control_points_are_drawn_as_circles_on_screen():
    # A 200 x 100 pixel view from above, 1 pixel = 1 mm; what would be drawn is recorded.
    empty_scene()
    data = bpy.data.curves.new("upperarchperimeter", 'CURVE')
    data.dimensions = '3D'
    spline = data.splines.new('BEZIER')
    spline.bezier_points.add(1)
    spline.bezier_points[1].co = (20, 30, 5)
    spline.bezier_points[1].select_control_point = True
    curve = bpy.data.objects.new("upperarchperimeter", data)
    bpy.context.collection.objects.link(curve)
    bpy.context.view_layer.objects.active = curve
    bpy.ops.object.mode_set(mode='EDIT')
    drawn = []
    context = SimpleNamespace(
        active_object=curve, preferences=bpy.context.preferences,
        region=SimpleNamespace(width=200, height=100),
        region_data=SimpleNamespace(perspective_matrix=Matrix.Diagonal((2 / 200, 2 / 100, 0.001, 1))),
        space_data=SimpleNamespace(overlay=SimpleNamespace(show_overlays=True)))
    names = ("bpy", "gpu", "_draw_circles", "_log_draw_error_once")
    original = {name: getattr(overlay, name) for name in names}
    overlay.bpy = SimpleNamespace(context=context)
    overlay.gpu = SimpleNamespace(state=SimpleNamespace(blend_set=lambda mode: None))
    overlay._draw_circles = lambda centers, color, *sizes: drawn.append(
        (color, [tuple(round(c, 3) for c in xy) for xy in centers]))
    overlay._log_draw_error_once = lambda: drawn.append("error")
    try:
        overlay.draw_arch_points()
        assert drawn == [(overlay.ARCH_POINT_COLOR, [(100, 50)]),
                         (overlay.ARCH_POINT_SELECTED_COLOR, [(120, 80)])]
        drawn.clear()
        context.space_data.overlay.show_overlays = False      # Blender's overlays button
        overlay.draw_arch_points()
        assert drawn == []
    finally:
        for name in names:
            setattr(overlay, name, original[name])
        bpy.ops.object.mode_set(mode='OBJECT')


def test_toggle_adds_and_removes_draw_handlers_only():
    scene()
    objects_before = sorted(o.name for o in bpy.data.objects)
    assert not overlay.is_shown()
    assert bpy.ops.ortho.toggle_measurement_overlay() == {'FINISHED'}
    assert overlay.is_shown() and len(overlay._handles) == 2
    assert bpy.ops.ortho.toggle_measurement_overlay() == {'FINISHED'}
    assert not overlay.is_shown()
    assert sorted(o.name for o in bpy.data.objects) == objects_before    # nothing added


def test_unregister_removes_the_overlay():
    from blender_harness import unload_new
    overlay.show(True)
    unload_new()
    assert not overlay.is_shown()
    load_new()


def test_groups_can_be_shown_alone():
    # v0.9.0: tick only some groups; the file is not changed by the checkboxes.
    scene()
    wm = bpy.context.window_manager
    assert bpy.ops.ortho.overlay_groups_all(show=False) == {'FINISHED'}
    assert overlay.current_lines() == []
    wm.ortho_overlay_occlusion = True
    assert [label for label, *_ in overlay.current_lines()] == ["overjet"]
    wm.ortho_overlay_upper_teeth = True
    assert sorted(label for label, *_ in overlay.current_lines()) == ["UR1 md", "overjet"]
    assert bpy.ops.ortho.overlay_groups_all(show=True) == {'FINISHED'}
    assert len(overlay.current_lines()) == 3
    # window-manager settings, not scene settings: nothing stored in the .blend
    assert "ortho_overlay_occlusion" not in bpy.context.scene.bl_rna.properties


def test_symmetry_grid_is_only_shown_when_ticked():
    # it covers the whole model, so "All" does not tick it; "None" unticks it
    scene()
    wm = bpy.context.window_manager
    assert "symmetry" not in overlay.shown_groups()
    bpy.ops.ortho.overlay_groups_all(show=True)
    assert "symmetry" not in overlay.shown_groups()
    wm.ortho_overlay_symmetry = True
    assert "symmetry" in overlay.shown_groups()
    bpy.ops.ortho.overlay_groups_all(show=False)
    assert "symmetry" not in overlay.shown_groups()
    bpy.ops.ortho.overlay_groups_all(show=True)


def test_arch_perimeter_alone():
    # v0.9.1: a scaled, rotated arch curve is drawn with the report's value.
    scene()
    curve = bpy.data.curves.new("lowerarchperimeter", 'CURVE')
    curve.dimensions = '3D'
    spline = curve.splines.new('POLY')
    spline.points.add(2)
    for p, co in zip(spline.points, [(0, 0, 0, 1), (3, 4, 0, 1), (8, 4, 0, 1)]):
        p.co = co
    obj = bpy.data.objects.new("lowerarchperimeter", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.scale = (1.5, 1.5, 1.5)
    obj.rotation_euler = (0.3, 0.2, 1.0)
    bpy.context.view_layer.update()          # Blender does this before drawing
    wm = bpy.context.window_manager
    bpy.ops.ortho.overlay_groups_all(show=False)
    wm.ortho_overlay_lower_perimeter = True
    (label, segments, value), = overlay.current_lines()
    report = gather_scene_measurements()[0]["lower"]["Space available"]
    assert label == "lower Space available" and value == report
    assert abs(value - 15.0) < 1e-5 and len(segments) == 2
    assert abs(sum((b - a).length for a, b in segments) - value) < 1e-9
    bpy.ops.ortho.overlay_groups_all(show=True)


run_tests(globals())
