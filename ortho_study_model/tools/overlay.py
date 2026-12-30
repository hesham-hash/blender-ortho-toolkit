# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Measurements drawn in the 3D viewport (v0.7.0).

A "Viewport Overlay" sub-panel under Measurements with one button that
turns the overlay on and off. When on, every measurement that can be made
with the landmarks in the scene is drawn as a line with its value in mm.
It is drawn on screen only: no objects are added and nothing is saved in
the file. (The Render panel saves pictures with the lines of each analysis:
tools/photos.py.) Which line is drawn for which measurement, and why, is in
core/overlay.py; the numbers are the report's numbers
(same functions), rounded to 2 decimals like the YAML.

The overlay follows the landmarks: move one and the line and value update.

Groups (v0.9.0): the measurements are in groups (core/overlay.py GROUPS),
each with a checkbox in the panel, plus All / None buttons, so a few can be
looked at alone. The checkboxes belong to the Blender session (window
manager), not to the .blend file: ticking them never changes the file. The
last one is a millimetre grid with the midline, to judge the symmetry.

Arch perimeter line (the curve is hard to see while editing): while an
arch perimeter curve is selected or in Edit Mode, a thick line is drawn along
it, whether the overlay is on or off. The curve itself must stay thin: a
curve with a thickness (bevel) becomes a tube, and Space available would be
measured along the tube's edges.
In Edit Mode the curve's control points are drawn too, as large round dots
in another colour than the line.

Points not placed yet (blender/placed_points.py) are not measured, so they
have no line. A red ring is drawn around each one, whether the overlay is on
or off, until the user moves or confirms it.
"""
import logging
import math

import blf
import bpy
import gpu
from bpy_extras.view3d_utils import location_3d_to_region_2d
from gpu_extras.batch import batch_for_shader

from ..blender.log import log, logged, report
from ..blender.model_io import PERIMETER_CURVES
from ..blender.placed_points import is_placed, local_points, not_placed
from ..blender.scene import edges_of, get_curve_edges
from ..core.landmark_names import old_name
from ..core.analysis_photos import KINDS, symmetry_strokes
from ..core.overlay import (
    GROUPS,
    guide_lines,
    label_anchor,
    label_below,
    overlay_lines,
)

LINE_COLOR = (1.0, 0.8, 0.1, 0.9)      # yellow: the measured lines
TEXT_COLOR = (1.0, 1.0, 1.0, 1.0)
LINE_WIDTH = 2.0
TEXT_SIZE = 12.0

# v0.12.1: guides = what a value is measured from (core/overlay.py guide_lines)
GUIDE_COLORS = {
    "curve": (0.2, 0.9, 1.0, 0.9),       # cyan: the curve of Spee
    "reference": (0.6, 0.8, 1.0, 0.8),   # light blue: reference lines
    "dashed": (0.6, 0.8, 1.0, 0.8),      # light blue: reference line extended
}
GUIDE_WIDTHS = {"curve": 2.0, "reference": 1.5, "dashed": 1.5}
DOT_COLOR = GUIDE_COLORS["curve"]
DOT_SIZE = 7.0

# The thick line along the arch perimeter curve being edited. Half
# see-through, so the model stays visible under it.
ARCH_LINE_COLOR = (1.0, 0.1, 0.6, 0.55)      # pink: not a colour of the models or the overlay
ARCH_LINE_WIDTH = 7.0
# Its control points in Edit Mode. These dots cover Blender's own small ones,
# so they also show which points are selected.
ARCH_POINT_COLOR = (0.0, 0.35, 1.0, 1.0)            # blue: not selected
ARCH_POINT_SELECTED_COLOR = (1.0, 0.9, 0.0, 1.0)    # yellow: selected
ARCH_POINT_RIM_COLOR = (0.0, 0.0, 0.0, 1.0)         # black rim around both
ARCH_POINT_SIZE = 15.0                              # width of the coloured circle
ARCH_POINT_RIM = 2.5                                # width of the rim

# The ring around a point not placed yet; a curve gets one around every control
# point, and its line in the same red. See-through inside: the point stays visible.
WAITING_COLOR = (1.0, 0.1, 0.05, 1.0)
WAITING_FILL_COLOR = (1.0, 0.1, 0.05, 0.15)
WAITING_SIZE = 16.0
WAITING_RIM = 2.5
WAITING_LINE_WIDTH = 3.0

_handles = []          # draw handlers while the overlay is on
_always_handles = []   # draw handlers that are always on: arch perimeter, points not placed yet
_draw_error_logged = False


class DrawSource:
    """Landmark positions for drawing: world coordinates, like the report,
    but WITHOUT refreshing the scene (not allowed while Blender draws; the
    positions are already up to date at that moment). Old landmark names
    (ur6m) are found too, as in the report."""

    def location(self, name):
        obj = bpy.data.objects.get(name)
        if obj is None:
            old = old_name(name)
            obj = bpy.data.objects.get(old) if old else None
        if obj is None:
            raise KeyError(f"Missing object: '{name}'")
        if not is_placed(obj):
            raise KeyError(f"Not placed yet: '{name}'")
        return obj.matrix_world.translation.copy()

    def curve_edges(self, name):
        """The same edges as the report (world coordinates), v0.9.1.
        If Blender refuses to give a curve's mesh while drawing, only the
        perimeter is left out (and the reason logged once); the other
        measurements are still drawn."""
        try:
            return get_curve_edges(name, refresh_first=False)
        except KeyError:
            raise
        except Exception:
            _log_draw_error_once()
            raise KeyError(name)


def label_text(label, value):
    return f"{label}: {value:.2f}"


def group_prop(key):
    return f"ortho_overlay_{key}"


def shown_groups():
    """The GROUPS keys whose checkbox is ticked."""
    window_manager = bpy.context.window_manager
    return {key for key in GROUPS if getattr(window_manager, group_prop(key), True)}


def current_lines():
    return overlay_lines(DrawSource(), shown_groups())


def current_guides():
    return guide_lines(DrawSource(), shown_groups())


def _log_draw_error_once():
    global _draw_error_logged
    if not _draw_error_logged:
        _draw_error_logged = True
        import traceback
        log(logging.ERROR, "measurement overlay: drawing failed\n" + traceback.format_exc())


def _draw_segments(segments, color, width):
    coords = [p for segment in segments for p in segment]
    if not coords:
        return
    shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
    shader.uniform_float("lineWidth", width)
    shader.uniform_float("color", color)
    batch_for_shader(shader, 'LINES', {"pos": coords}).draw(shader)


def _draw_dots(points, color, size):
    if not points:
        return
    shader = gpu.shader.from_builtin('POINT_UNIFORM_COLOR')
    shader.uniform_float("color", color)
    gpu.state.point_size_set(size)
    batch_for_shader(shader, 'POINTS', {"pos": points}).draw(shader)
    gpu.state.point_size_set(1.0)


def circle_corners(center, radius, count=48):
    """`count` points (x, y, 0) around a circle, in pixels."""
    angles = [2 * math.pi * i / count for i in range(count)]
    return [(center[0] + radius * math.cos(a), center[1] + radius * math.sin(a), 0.0)
            for a in angles]


def _draw_circles(centers, color, size, rim_color, rim):
    """Filled circles, `size` wide, with a rim around them. For POST_PIXEL:
    centers and sizes in pixels. Drawn as triangles, because Blender's own
    points (_draw_dots) are squares. The rim is drawn as a line over the
    circle's edge, which also makes the edge smooth."""
    if not centers:
        return
    triangles, edges = [], []
    for x, y in centers:
        corners = circle_corners((x, y), size / 2 + rim / 2)     # to the middle of the rim
        for a, b in zip(corners, corners[1:] + corners[:1]):
            triangles += [(x, y, 0.0), a, b]
        edges += zip(corners, corners[2:] + corners[:2])     # overlap: no gaps in the rim
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    shader.uniform_float("color", color)
    batch_for_shader(shader, 'TRIS', {"pos": triangles}).draw(shader)
    _draw_segments(edges, rim_color, rim)


def draw_lines():
    """POST_VIEW callback: the lines, in 3D, on top of the models.
    Guides first, so the measured (yellow) lines are drawn over them."""
    try:
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('NONE')
        if "symmetry" in shown_groups():
            for kind, segments in symmetry_strokes():
                _draw_segments(segments, KINDS[kind][1], LINE_WIDTH * KINDS[kind][2])
        guides = current_guides()
        for style, color in GUIDE_COLORS.items():
            _draw_segments(guides[style], color, GUIDE_WIDTHS[style])
        _draw_segments([s for _, segments, _ in current_lines() for s in segments],
                       LINE_COLOR, LINE_WIDTH)
        _draw_dots(guides["dots"], DOT_COLOR, DOT_SIZE)
        gpu.state.blend_set('NONE')
    except Exception:
        gpu.state.blend_set('NONE')
        _log_draw_error_once()


def draw_labels():
    """POST_PIXEL callback: the values, at the middle of each line."""
    try:
        region, rv3d = bpy.context.region, bpy.context.region_data
        if region is None or rv3d is None:
            return
        font = 0
        blf.size(font, TEXT_SIZE)
        blf.color(font, *TEXT_COLOR)
        blf.enable(font, blf.SHADOW)
        blf.shadow(font, 3, 0.0, 0.0, 0.0, 1.0)
        for label, segments, value in current_lines():
            xy = location_3d_to_region_2d(region, rv3d, label_anchor(segments, label))
            if xy is None:
                continue                      # behind the view
            y = xy.y - TEXT_SIZE - 10 if label_below(label) else xy.y + 4
            blf.position(font, xy.x + 4, y, 0)
            blf.draw(font, label_text(label, value))
        blf.disable(font, blf.SHADOW)
    except Exception:
        _log_draw_error_once()


# ----------------------------------------------------------------------------
# Thick line along the arch perimeter curve being edited
# ----------------------------------------------------------------------------
def arch_line_segments(context):
    """The edges (world coordinates) of the arch perimeter curve that is
    selected or in Edit Mode, or [] if none is: the edges the report measures."""
    obj = context.active_object
    if obj is None or obj.name not in PERIMETER_CURVES.values() or not obj.visible_get():
        return []
    if not (obj.select_get() or obj.mode == 'EDIT'):
        return []
    try:
        return edges_of(obj)              # also while the curve is not placed yet
    except Exception:
        _log_draw_error_once()
        return []


def arch_control_points(context):
    """(not selected, selected): the control points (world coordinates) of the
    arch perimeter curve in Edit Mode, or ([], []) if none is being edited."""
    obj = context.active_object
    if obj is None or obj.name not in PERIMETER_CURVES.values() or obj.mode != 'EDIT':
        return [], []
    plain, selected = [], []
    for spline in obj.data.splines:
        if spline.type == 'BEZIER':
            points = [(p.co, p.select_control_point, p.hide) for p in spline.bezier_points]
        else:
            points = [(p.co.to_3d(), p.select, p.hide) for p in spline.points]
        for co, is_selected, hidden in points:
            if not hidden:
                (selected if is_selected else plain).append(obj.matrix_world @ co)
    return plain, selected


def draw_arch_line():
    """POST_VIEW callback: on top of the models, on screen only."""
    try:
        context = bpy.context
        if not context.space_data.overlay.show_overlays:
            return
        segments = arch_line_segments(context)
        if not segments:
            return
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('NONE')
        _draw_segments(segments, ARCH_LINE_COLOR,
                       ARCH_LINE_WIDTH * context.preferences.system.ui_scale)
        gpu.state.blend_set('NONE')
    except Exception:
        gpu.state.blend_set('NONE')
        _log_draw_error_once()


def draw_arch_points():
    """POST_PIXEL callback (after the line, so on top of it): the control
    points in Edit Mode, as circles of the same size at every zoom."""
    try:
        context = bpy.context
        region, rv3d = context.region, context.region_data
        if region is None or rv3d is None or not context.space_data.overlay.show_overlays:
            return
        scale = context.preferences.system.ui_scale
        gpu.state.blend_set('ALPHA')
        colors = (ARCH_POINT_COLOR, ARCH_POINT_SELECTED_COLOR)
        for points, color in zip(arch_control_points(context), colors):
            on_screen = [location_3d_to_region_2d(region, rv3d, p) for p in points]
            _draw_circles([xy for xy in on_screen if xy is not None],     # None = behind the view
                          color, ARCH_POINT_SIZE * scale,
                          ARCH_POINT_RIM_COLOR, ARCH_POINT_RIM * scale)
        gpu.state.blend_set('NONE')
    except Exception:
        gpu.state.blend_set('NONE')
        _log_draw_error_once()


# ----------------------------------------------------------------------------
# Rings around the points not placed yet
# ----------------------------------------------------------------------------
def waiting_points():
    """(points, segments) in world coordinates: the visible points not placed
    yet, and the control points and edges of the visible curves not placed yet.
    A curve in Edit Mode is left out: it has its own line and dots."""
    points, segments = [], []
    for obj in not_placed():
        if not obj.visible_get() or obj.mode == 'EDIT':
            continue
        points += [obj.matrix_world @ p for p in local_points(obj)]
        if obj.type == 'CURVE':
            segments += edges_of(obj)
    return points, segments


def draw_waiting_lines():
    """POST_VIEW callback: the curves not placed yet."""
    try:
        context = bpy.context
        if not context.space_data.overlay.show_overlays:
            return
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('NONE')
        _draw_segments(waiting_points()[1], WAITING_COLOR,
                       WAITING_LINE_WIDTH * context.preferences.system.ui_scale)
        gpu.state.blend_set('NONE')
    except Exception:
        gpu.state.blend_set('NONE')
        _log_draw_error_once()


def draw_waiting_rings():
    """POST_PIXEL callback: a ring of the same size at every zoom."""
    try:
        context = bpy.context
        region, rv3d = context.region, context.region_data
        if region is None or rv3d is None or not context.space_data.overlay.show_overlays:
            return
        scale = context.preferences.system.ui_scale
        on_screen = [location_3d_to_region_2d(region, rv3d, p) for p in waiting_points()[0]]
        gpu.state.blend_set('ALPHA')
        _draw_circles([xy for xy in on_screen if xy is not None], WAITING_FILL_COLOR,
                      WAITING_SIZE * scale, WAITING_COLOR, WAITING_RIM * scale)
        gpu.state.blend_set('NONE')
    except Exception:
        gpu.state.blend_set('NONE')
        _log_draw_error_once()


def is_shown():
    return bool(_handles)


def show(on):
    global _draw_error_logged
    if on and not _handles:
        _draw_error_logged = False
        _handles.append(bpy.types.SpaceView3D.draw_handler_add(draw_lines, (), 'WINDOW', 'POST_VIEW'))
        _handles.append(bpy.types.SpaceView3D.draw_handler_add(draw_labels, (), 'WINDOW', 'POST_PIXEL'))
    elif not on:
        while _handles:
            bpy.types.SpaceView3D.draw_handler_remove(_handles.pop(), 'WINDOW')
    redraw_viewports()


def redraw_viewports():
    window_manager = bpy.context.window_manager
    for window in (window_manager.windows if window_manager else []):
        for area in (window.screen.areas if window.screen else []):
            if area.type == 'VIEW_3D':
                area.tag_redraw()


class ORTHO_OT_ToggleMeasurementOverlay(bpy.types.Operator):
    """Show or hide the measurements (lines and values in mm) in the 3D viewport. \
Drawn on screen only: nothing is added to the scene"""
    bl_idname = "ortho.toggle_measurement_overlay"
    bl_label = "Show Measurements in Viewport"

    @logged
    def execute(self, context):
        show(not is_shown())
        if is_shown():
            count = len(current_lines())
            report(self, {'INFO'}, f"Showing {count} measurement(s) in the viewport.")
        return {'FINISHED'}


class ORTHO_OT_OverlayGroupsAll(bpy.types.Operator):
    """Tick every measurement group of the viewport overlay, or untick everything"""
    bl_idname = "ortho.overlay_groups_all"
    bl_label = "All"

    show: bpy.props.BoolProperty(default=True)

    @logged
    def execute(self, context):
        for key in GROUPS:
            if key != "symmetry" or not self.show:      # the grid would cover the lines
                setattr(context.window_manager, group_prop(key), self.show)
        return {'FINISHED'}


class VIEW3D_PT_MeasurementOverlay(bpy.types.Panel):
    bl_label = "Viewport Overlay"
    bl_idname = "VIEW3D_PT_measurement_overlay"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_parent_id = "VIEW3D_PT_dental_tools"

    def draw(self, context):
        shown = is_shown()
        self.layout.operator(
            "ortho.toggle_measurement_overlay",
            text="Hide Measurements" if shown else "Show Measurements in Viewport",
            icon='HIDE_OFF' if shown else 'HIDE_ON',
            depress=shown,
        )
        column = self.layout.column(align=True)
        for key in GROUPS:
            column.prop(context.window_manager, group_prop(key))
        row = self.layout.row(align=True)
        row.operator("ortho.overlay_groups_all", text="All").show = True
        row.operator("ortho.overlay_groups_all", text="None").show = False


classes = (
    ORTHO_OT_ToggleMeasurementOverlay,
    ORTHO_OT_OverlayGroupsAll,
    VIEW3D_PT_MeasurementOverlay,
)


def _redraw(_self, _context):
    redraw_viewports()


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    for draw, when in ((draw_waiting_lines, 'POST_VIEW'), (draw_arch_line, 'POST_VIEW'),
                       (draw_waiting_rings, 'POST_PIXEL'), (draw_arch_points, 'POST_PIXEL')):
        _always_handles.append(bpy.types.SpaceView3D.draw_handler_add(draw, (), 'WINDOW', when))
    for key, label in GROUPS.items():
        setattr(bpy.types.WindowManager, group_prop(key), bpy.props.BoolProperty(
            # the symmetry grid covers the whole model, so it starts unticked
            name=label, default=key != "symmetry", update=_redraw,
            description=f"Show the {label.lower()} in the viewport overlay"))


def unregister():
    show(False)
    while _always_handles:
        bpy.types.SpaceView3D.draw_handler_remove(_always_handles.pop(), 'WINDOW')
    for key in GROUPS:
        delattr(bpy.types.WindowManager, group_prop(key))
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
