# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Trim Models: trim a scan right after importing it.

Panel in the Setup tab, under Import Models. Three tools, in any order,
all working on the scan in the panel's Model field. They change the scan
IN PLACE (by design: no untrimmed copy is kept; Ctrl+Z works, and
the scan can be imported again from its file).

1. Remove Loose Pieces: keeps only the largest connected part of the scan.
2. Outline (by design, replaces the lasso): click points ON the model
   (clicks beside it are ignored); the lines between them run over the
   surface. Keep Inside cuts along those lines, keeps what they enclose and
   deletes everything beyond (walls and flaps too); Delete Inside the
   reverse. The outline is a mesh object ("Trim Outline"), so it stays
   when the view turns.
3. Brush Trim: paint what to cut with a
   circle in Object Mode; Enter cuts. Through Model (default on) paints
   through the whole depth like X-ray; off, only the surface you see.
The cuts are left OPEN: the Base tool needs the scan's open border to join
the base to it.

Trimming only removes scan surface; no landmark or measurement changes.
Align puts its origin at the front-back middle of the casts' vertices, so
trim before aligning (Import > Trim > Align) to keep the origin where it
will stay.
"""
import bmesh
import bpy
import gpu
import numpy as np
from bpy_extras import view3d_utils
from gpu_extras.batch import batch_for_shader
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from ..core.trim import (
    OutlineError,
    brush_mask,
    edge_graph,
    largest_piece_mask,
    nearest_vertices,
    outline_faces_to_delete,
    outline_normal,
    path_vertices,
    project_to_region,
    shortest_path,
    stroke_centers,
)
from ..blender.ui import ORDER, TAB
from ..blender.log import logged, report

OUTLINE_NAME = "Trim Outline"
OUTLINE_COLOR = (1.0, 0.55, 0.0, 1.0)
OUTLINE_HELP = "Click on the model around the part to keep    Backspace: undo point    Enter / right-click: done"


# ------------------------------------------------------------------ helpers
def vertex_coords(mesh):
    co = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def world_coords(obj):
    m = np.array(obj.matrix_world)
    return vertex_coords(obj.data) @ m[:3, :3].T + m[:3, 3]


def get_model(operator, context):
    """The scan in the Model field, or None (with an error shown)."""
    obj = context.scene.ortho_trim.model
    if obj is None or obj.type != 'MESH':
        report(operator, {'ERROR'}, "Choose the model to trim first (Model field).")
        return None
    return obj


def to_object_mode(context, obj):
    if obj.mode != 'OBJECT':
        view_layer = context.view_layer
        view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode='OBJECT')


def remove_unused(bm):
    """Delete edges without faces and vertices without edges (left by a cut)."""
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context='EDGES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context='VERTS')


# ------------------------------------------------------------------ outline
# Definition: the points are clicked ON the model; the
# lines between them run over the model's surface; Keep Inside cuts along
# those lines, keeps what they enclose and deletes everything beyond.
# The outline object ("Trim Outline") stores the clicked points in its
# "trim_points" property and SHOWS the lines over the surface as its mesh.

def get_outline():
    return bpy.data.objects.get(OUTLINE_NAME)


def remove_outline():
    outline = get_outline()
    if outline is not None:
        mesh = outline.data
        bpy.data.objects.remove(outline)
        if mesh is not None and mesh.users == 0:
            bpy.data.meshes.remove(mesh)


def new_outline(context, direction):
    """Empty outline object. `direction` (the view direction when it was
    started) only decides which way its normal points (core/trim.outline_normal)."""
    remove_outline()
    outline = bpy.data.objects.new(OUTLINE_NAME, bpy.data.meshes.new(OUTLINE_NAME))
    context.scene.collection.objects.link(outline)
    outline.display_type = 'WIRE'
    outline.show_in_front = True
    outline.hide_select = True          # clicks while drawing must not select it
    outline["trim_direction"] = list(direction)
    outline["trim_points"] = []
    return outline


def outline_points(outline):
    """The clicked points (world coordinates), in clicking order."""
    flat = list(outline.get("trim_points", []))
    return [tuple(flat[i:i + 3]) for i in range(0, len(flat) - 2, 3)]


def outline_direction(outline):
    return Vector(outline["trim_direction"]).normalized()


class Drape:
    """The model's surface as a graph, to run the outline's lines over it
    (core/trim shortest paths along mesh edges, the same paths Keep Inside
    cuts along). Paths are remembered, so redrawing is quick."""

    def __init__(self, model):
        self.coords, self.edges = world_coords(model), mesh_edges(model)
        self.graph = edge_graph(self.coords, self.edges)
        self.paths = {}

    def vertex(self, point):
        return nearest_vertices(self.coords, [point])[0][0]

    def line(self, a, b):
        """World points of the line over the surface between two points."""
        va, vb = self.vertex(a), self.vertex(b)
        if (va, vb) not in self.paths:
            edge_ids = shortest_path(self.graph, self.coords, va, vb)
            self.paths[(va, vb)] = ([va, vb] if edge_ids is None
                                    else path_vertices(self.edges, va, edge_ids))
        return [tuple(self.coords[v]) for v in self.paths[(va, vb)]]


def set_outline_points(outline, points, drape=None, closed=True):
    """Store the points and rebuild what the outline shows: the lines over
    the model's surface (with `drape`), else straight lines; the last point
    joined back to the first if `closed` (and there are 3 or more)."""
    points = [tuple(float(c) for c in p) for p in points]
    outline["trim_points"] = [c for p in points for c in p]
    pairs = list(zip(points, points[1:]))
    if closed and len(points) > 2:
        pairs.append((points[-1], points[0]))
    verts, edges = [], []
    for a, b in pairs:
        line = drape.line(a, b) if drape is not None else [a, b]
        first = len(verts)
        verts += line
        edges += [(first + k, first + k + 1) for k in range(len(line) - 1)]
    if not pairs:
        verts = points[:]
    mesh = outline.data
    mesh.clear_geometry()
    mesh.from_pydata(verts, edges, [])
    mesh.update()


def mesh_edges(obj):
    edges = np.empty(len(obj.data.edges) * 2, dtype=np.int64)
    obj.data.edges.foreach_get("vertices", edges)
    return edges.reshape(-1, 2)


def mesh_arrays(obj):
    """World vertices, edges and face corners (vertex, face, edge of each
    corner) of a mesh object, as numpy arrays."""
    mesh = obj.data
    loop_vertex = np.empty(len(mesh.loops), dtype=np.int64)
    mesh.loops.foreach_get("vertex_index", loop_vertex)
    loop_edge = np.empty(len(mesh.loops), dtype=np.int64)
    mesh.loops.foreach_get("edge_index", loop_edge)
    totals = np.empty(len(mesh.polygons), dtype=np.int64)
    mesh.polygons.foreach_get("loop_total", totals)
    starts = np.empty(len(mesh.polygons), dtype=np.int64)
    mesh.polygons.foreach_get("loop_start", starts)
    within = np.arange(totals.sum()) - np.repeat(np.cumsum(totals) - totals, totals)
    loop_face = np.empty(len(mesh.loops), dtype=np.int64)
    loop_face[np.repeat(starts, totals) + within] = np.repeat(np.arange(len(starts)), totals)
    return world_coords(obj), mesh_edges(obj), loop_vertex, loop_face, loop_edge


def outline_delete_mask(obj, outline, keep_inside):
    """Faces of obj that Keep Inside / Delete Inside deletes
    (core/trim.outline_faces_to_delete). Raises OutlineError."""
    points = outline_points(outline)
    normal = outline_normal(points, tuple(outline_direction(outline)))
    coords, edges, loop_vertex, loop_face, loop_edge = mesh_arrays(obj)
    return outline_faces_to_delete(coords, edges, loop_vertex, loop_face, loop_edge,
                                   len(obj.data.polygons), points, tuple(normal), keep_inside)


def delete_faces(obj, mask):
    """Delete the faces of obj where mask is True, and the edges and
    vertices left without a face; the cut stays open."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.flatnonzero(mask)], context='FACES')
    remove_unused(bm)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


_draw_state = {"handle": None, "mouse": None, "outline": None}


def draw_outline_preview():
    """POST_VIEW callback while drawing: the clicked points as dots, and
    straight guide lines from the last point to the mouse and on to the
    first point (the lines between clicked points run over the surface:
    they are the outline object itself)."""
    name = _draw_state["outline"]
    outline = bpy.data.objects.get(name) if name else None
    if outline is None:
        return
    try:
        points = outline_points(outline)
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('NONE')
        mouse = _draw_state["mouse"]
        if points and mouse is not None:
            line = [points[-1], tuple(mouse), tuple(mouse), points[0]]
            shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
            shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
            shader.uniform_float("lineWidth", 1.0)
            shader.uniform_float("color", (1.0, 0.55, 0.0, 0.6))
            batch_for_shader(shader, 'LINES', {"pos": line}).draw(shader)
        if points:
            shader = gpu.shader.from_builtin('POINT_UNIFORM_COLOR')
            shader.uniform_float("color", OUTLINE_COLOR)
            gpu.state.point_size_set(7.0)
            batch_for_shader(shader, 'POINTS', {"pos": points}).draw(shader)
            gpu.state.point_size_set(1.0)
        gpu.state.blend_set('NONE')
    except Exception:
        gpu.state.blend_set('NONE')


def stop_preview():
    if _draw_state["handle"] is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_draw_state["handle"], 'WINDOW')
    _draw_state.update(handle=None, mouse=None, outline=None)


def surface_point(context, obj, origin, ray):
    """First point where the ray (world origin + unit direction) meets the
    model's surface, in world coordinates, or None. The ray starts far
    behind the view, so it also works in an orthographic view, whose ray
    origin can lie inside the model."""
    start = origin - ray * RAY_BACK
    inverse = obj.matrix_world.inverted()
    local_start = inverse @ start
    local_dir = (inverse.to_3x3() @ ray).normalized()
    evaluated = obj.evaluated_get(context.evaluated_depsgraph_get())
    hit, location, _normal, _index = evaluated.ray_cast(local_start, local_dir)
    return obj.matrix_world @ location if hit else None


RAY_BACK = 10000.0       # mm

# Events that move the view while drawing (passed on to Blender).
NAVIGATION = {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE', 'TRACKPADPAN', 'TRACKPADZOOM',
              'MOUSEROTATE', 'MOUSESMARTZOOM'}
OFF_MODEL = "Click on the model: points beside it are ignored."


class ORTHO_OT_TrimDrawOutline(bpy.types.Operator):
    """Click points on the model around the part to keep; the lines between them run over the surface (Backspace undoes a point; Enter or right-click when done). The view can still be turned with the middle mouse button"""
    bl_idname = "ortho.trim_draw_outline"
    bl_label = "Draw Outline"
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        area = context.area
        if area is None or area.type != 'VIEW_3D':
            report(self, {'ERROR'}, "Use this button in the 3D Viewport's sidebar.")
            return {'CANCELLED'}
        obj = get_model(self, context)
        if obj is None:
            return {'CANCELLED'}
        if len(obj.data.polygons) == 0:
            report(self, {'ERROR'}, f"{obj.name} has no faces.")
            return {'CANCELLED'}
        to_object_mode(context, obj)
        self.region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        self.rv3d = area.spaces.active.region_3d
        if self.region is None or self.rv3d is None:
            report(self, {'ERROR'}, "No 3D view found.")
            return {'CANCELLED'}

        self.model_name = obj.name
        self.drape = Drape(obj)
        outline = get_outline()
        if outline is None:
            outline = new_outline(context, self.rv3d.view_rotation @ Vector((0.0, 0.0, -1.0)))
        self.outline_name = outline.name
        set_outline_points(outline, outline_points(outline), self.drape, closed=False)

        stop_preview()
        _draw_state["outline"] = outline.name
        _draw_state["handle"] = bpy.types.SpaceView3D.draw_handler_add(
            draw_outline_preview, (), 'WINDOW', 'POST_VIEW')
        context.workspace.status_text_set(OUTLINE_HELP)
        context.window_manager.modal_handler_add(self)
        area.tag_redraw()
        return {'RUNNING_MODAL'}

    def mouse_point(self, event, context):
        """(in_view, point): whether the mouse is in the 3D view, and the
        point on the model's surface under it (None beside the model)."""
        x, y = event.mouse_x - self.region.x, event.mouse_y - self.region.y
        if not (0 <= x < self.region.width and 0 <= y < self.region.height):
            return False, None
        model = bpy.data.objects.get(self.model_name)
        if model is None:
            return True, None
        origin = view3d_utils.region_2d_to_origin_3d(self.region, self.rv3d, (x, y))
        ray = view3d_utils.region_2d_to_vector_3d(self.region, self.rv3d, (x, y)).normalized()
        return True, surface_point(context, model, origin, ray)

    def finish(self, context):
        stop_preview()
        context.workspace.status_text_set(None)
        context.area.tag_redraw()
        outline = bpy.data.objects.get(self.outline_name)
        if outline is not None:
            points = outline_points(outline)
            set_outline_points(outline, points, self.drape, closed=True)
            if len(points) < 3:
                report(self, {'WARNING'}, "An outline needs at least 3 points.")
        return {'FINISHED'}

    def modal(self, context, event):
        context.area.tag_redraw()
        outline = bpy.data.objects.get(self.outline_name)
        if outline is None:
            return self.finish(context)
        if event.type in NAVIGATION or event.type.startswith('NDOF') or (
                event.type == 'LEFTMOUSE' and event.alt) or (
                event.type.startswith('NUMPAD_') and event.type != 'NUMPAD_ENTER'):
            return {'PASS_THROUGH'}
        if event.type == 'MOUSEMOVE':
            _draw_state["mouse"] = self.mouse_point(event, context)[1]
            return {'RUNNING_MODAL'}
        if event.value != 'PRESS':
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE':
            in_view, point = self.mouse_point(event, context)
            if not in_view:
                return self.finish(context)      # clicked outside the view: done
            if point is None:
                self.report({'WARNING'}, OFF_MODEL)
                return {'RUNNING_MODAL'}
            set_outline_points(outline, outline_points(outline) + [tuple(point)], self.drape, closed=False)
        elif event.type in {'BACK_SPACE', 'DEL'} or (event.type == 'Z' and event.ctrl):
            set_outline_points(outline, outline_points(outline)[:-1], self.drape, closed=False)
        elif event.type in {'RET', 'NUMPAD_ENTER', 'RIGHTMOUSE', 'ESC', 'SPACE'}:
            return self.finish(context)
        return {'RUNNING_MODAL'}


def trim_with_outline(operator, context, keep_inside):
    """Keep Inside / Delete Inside: cut along the outline on the surface and
    delete the pieces beyond it / enclosed by it."""
    obj = get_model(operator, context)
    if obj is None:
        return {'CANCELLED'}
    outline = get_outline()
    if outline is None or len(outline_points(outline)) < 3:
        report(operator, {'ERROR'}, "Draw an outline of at least 3 points first.")
        return {'CANCELLED'}
    to_object_mode(context, obj)
    try:
        delete = outline_delete_mask(obj, outline, keep_inside)
    except OutlineError as error:
        report(operator, {'ERROR'}, str(error))
        return {'CANCELLED'}
    if not delete.any():
        report(operator, {'WARNING'}, f"Nothing to delete: {obj.name} not changed.")
        return {'CANCELLED'}
    if delete.all():
        report(operator, {'ERROR'}, f"This would delete the whole of {obj.name}. Check the outline.")
        return {'CANCELLED'}
    before = len(obj.data.vertices)
    delete_faces(obj, delete)
    remove_outline()
    report(operator, {'INFO'}, f"{obj.name}: trimmed ({before} -> {len(obj.data.vertices)} vertices).")
    return {'FINISHED'}


class ORTHO_OT_TrimKeepInside(bpy.types.Operator):
    """Cut along the outline on the model's surface: keep what it encloses, delete everything beyond it"""
    bl_idname = "ortho.trim_keep_inside"
    bl_label = "Keep Inside"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        return trim_with_outline(self, context, keep_inside=True)


class ORTHO_OT_TrimDeleteInside(bpy.types.Operator):
    """Cut along the outline on the model's surface: delete what it encloses, keep everything beyond it"""
    bl_idname = "ortho.trim_delete_inside"
    bl_label = "Delete Inside"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        return trim_with_outline(self, context, keep_inside=False)


class ORTHO_OT_TrimClearOutline(bpy.types.Operator):
    """Delete the outline without trimming"""
    bl_idname = "ortho.trim_clear_outline"
    bl_label = "Clear"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        remove_outline()
        return {'FINISHED'}


# ------------------------------------------------------------------ Brush Trim
# Paint what to cut with a circle, in Object Mode (the model looks normal, no
# black vertices). Through Model (default, like X-ray) or, off, only the
# surface the view sees.
# Left mouse paints, Ctrl+left erases, middle mouse / wheel move the view,
# Ctrl+wheel or [ ] change the circle, Backspace undoes a stroke, Enter
# deletes the painted part, Esc cancels.

BRUSH_COLOR = (1.0, 0.15, 0.1, 0.85)


def brush_help(through):
    depth = "through the model" if through else "visible surface only"
    return (f"Left: paint what to cut ({depth}; X: switch)    Ctrl+left: erase    "
            "Ctrl+wheel or [ ]: circle size    Backspace: undo stroke    Enter: cut    Esc: cancel")


BRUSH_MIN, BRUSH_MAX = 3, 400       # circle radius limits, pixels

_brush_state = {"handles": [], "points": None, "cursor": None, "radius": 40}


def draw_brush_paint():
    """POST_VIEW: the painted vertices as red dots, seen through the model."""
    points = _brush_state["points"]
    if points is None or len(points) == 0:
        return
    try:
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('NONE')
        shader = gpu.shader.from_builtin('POINT_UNIFORM_COLOR')
        shader.uniform_float("color", BRUSH_COLOR)
        gpu.state.point_size_set(4.0)
        try:
            batch = batch_for_shader(shader, 'POINTS', {"pos": points})
        except (TypeError, ValueError):       # if an array is not accepted: a plain list
            batch = batch_for_shader(shader, 'POINTS', {"pos": points.tolist()})
        batch.draw(shader)
        gpu.state.point_size_set(1.0)
        gpu.state.blend_set('NONE')
    except Exception:
        gpu.state.blend_set('NONE')


def draw_brush_circle():
    """POST_PIXEL: the brush circle around the mouse."""
    cursor = _brush_state["cursor"]
    if cursor is None:
        return
    try:
        import math
        r = _brush_state["radius"]
        ring = [(cursor[0] + r * math.cos(2 * math.pi * k / 48),
                 cursor[1] + r * math.sin(2 * math.pi * k / 48)) for k in range(49)]
        coords = [p for a, b in zip(ring, ring[1:]) for p in (a, b)]
        gpu.state.blend_set('ALPHA')
        shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
        shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
        shader.uniform_float("lineWidth", 1.5)
        shader.uniform_float("color", (1.0, 1.0, 1.0, 0.9))
        batch_for_shader(shader, 'LINES', {"pos": coords}).draw(shader)
        gpu.state.blend_set('NONE')
    except Exception:
        gpu.state.blend_set('NONE')


def stop_brush_preview():
    for handle, region_type in _brush_state["handles"]:
        bpy.types.SpaceView3D.draw_handler_remove(handle, region_type)
    _brush_state.update(handles=[], points=None, cursor=None)


def delete_vertices(obj, mask):
    """Delete the vertices of obj where mask is True (and the faces using
    them); the cut stays open."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.flatnonzero(mask)], context='VERTS')
    remove_unused(bm)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


class BrushPainter:
    """The painted vertices of one model, kept apart from Blender so it can
    be tested without a window: paint(view, center) with the view's
    perspective matrix and size; strokes can be undone."""

    def __init__(self, coords, is_visible=None):
        """coords: the model's world vertices. is_visible(ids) -> bool array:
        which of those vertices the view sees (not hidden behind the model),
        used when painting only the visible surface."""
        self.coords = np.asarray(coords, dtype=float)
        self.painted = np.zeros(len(self.coords), dtype=bool)
        self.strokes = []           # (changed vertex ids, painted=True / erased=False)
        self.is_visible = is_visible
        self._view = None
        self._screen = None
        self._seen = None           # per vertex for the current view: -1 not checked, 0 hidden, 1 seen
        self._coords32 = None

    def project(self, matrix, width, height):
        key = (tuple(np.asarray(matrix, dtype=float).ravel()), width, height)
        if key != self._view:
            self._view = key
            self._screen = project_to_region(self.coords, matrix, width, height)
            self._seen = np.full(len(self.coords), -1, dtype=np.int8)
        return self._screen

    def visible(self, ids):
        """Which of the vertex ids the current view sees (checked once per view)."""
        unknown = ids[self._seen[ids] < 0]
        if len(unknown):
            self._seen[unknown] = np.asarray(self.is_visible(unknown), dtype=np.int8)
        return self._seen[ids] == 1

    def begin_stroke(self, paint=True):
        self.strokes.append((set(), paint))

    def dab(self, matrix, width, height, center, radius, through=True):
        """One brush position: paint (or erase) the vertices under the circle,
        all of them (through=True) or only those the view sees."""
        if not self.strokes:
            self.begin_stroke()
        changed, paint = self.strokes[-1]
        screen, in_front = self.project(matrix, width, height)
        hit = brush_mask(screen, in_front, center, radius)
        new = np.flatnonzero(hit & (self.painted != paint))
        if not through and self.is_visible is not None and len(new):
            new = new[self.visible(new)]
        self.painted[new] = paint
        changed.update(new.tolist())

    def undo_stroke(self):
        while self.strokes:
            changed, paint = self.strokes.pop()
            if changed:
                self.painted[list(changed)] = not paint
                return True
        return False

    def painted_points(self):
        """The painted vertices for drawing: a float32 array (gpu batches
        take it directly, faster than a list for many points)."""
        if self._coords32 is None:
            self._coords32 = np.ascontiguousarray(self.coords, dtype=np.float32)
        return self._coords32[self.painted]


def visibility_test(context, obj, rv3d):
    """is_visible(ids) for BrushPainter: a vertex is seen when a ray from the
    view to it meets no part of the model before it (BVH tree of the
    model, in its own coordinates). Perspective views look from the eye;
    orthographic ones along the view direction."""
    tree = BVHTree.FromObject(obj, context.evaluated_depsgraph_get())
    local = vertex_coords(obj.data)
    inverse = obj.matrix_world.inverted()
    view_inverse = rv3d.view_matrix.inverted()
    eye = inverse @ view_inverse.translation
    look = (inverse.to_3x3() @ (view_inverse.to_3x3() @ Vector((0.0, 0.0, -1.0)))).normalized()
    size = float(np.linalg.norm(local.max(axis=0) - local.min(axis=0))) if len(local) else 1.0
    perspective = bool(rv3d.is_perspective)

    def is_visible(ids):
        seen = np.zeros(len(ids), dtype=bool)
        for k, i in enumerate(ids.tolist()):
            v = Vector(local[i])
            origin = eye if perspective else v - look * (2.0 * size + 1.0)
            ray = v - origin
            distance = ray.length
            if distance < 1e-9:
                seen[k] = True
                continue
            gap = max(1e-4 * distance, 0.01)       # stop just short of the vertex itself
            seen[k] = tree.ray_cast(origin, ray / distance, distance - gap)[0] is None
        return seen
    return is_visible


class ORTHO_OT_TrimBrush(bpy.types.Operator):
    """Paint what to cut with a circle (left mouse; Ctrl+left erases), through the whole depth of the model. Middle mouse turns the view, the wheel zooms, Ctrl+wheel or [ ] change the circle. Enter cuts, Esc cancels"""
    bl_idname = "ortho.trim_brush"
    bl_label = "Brush Trim"
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        area = context.area
        if area is None or area.type != 'VIEW_3D':
            report(self, {'ERROR'}, "Use this button in the 3D Viewport's sidebar.")
            return {'CANCELLED'}
        obj = get_model(self, context)
        if obj is None:
            return {'CANCELLED'}
        if len(obj.data.vertices) == 0:
            report(self, {'ERROR'}, f"{obj.name} has no vertices.")
            return {'CANCELLED'}
        to_object_mode(context, obj)
        self.region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        self.rv3d = area.spaces.active.region_3d
        if self.region is None or self.rv3d is None:
            report(self, {'ERROR'}, "No 3D view found.")
            return {'CANCELLED'}
        self.model_name = obj.name
        self.painter = BrushPainter(world_coords(obj), visibility_test(context, obj, self.rv3d))
        self.stroke = False
        self.last = None

        stop_brush_preview()
        _brush_state["radius"] = context.scene.ortho_trim.brush_radius
        _brush_state["points"] = []
        _brush_state["handles"] = [
            (bpy.types.SpaceView3D.draw_handler_add(draw_brush_paint, (), 'WINDOW', 'POST_VIEW'), 'WINDOW'),
            (bpy.types.SpaceView3D.draw_handler_add(draw_brush_circle, (), 'WINDOW', 'POST_PIXEL'), 'WINDOW'),
        ]
        context.workspace.status_text_set(brush_help(context.scene.ortho_trim.brush_through))
        context.window_manager.modal_handler_add(self)
        area.tag_redraw()
        return {'RUNNING_MODAL'}

    def region_mouse(self, event):
        """Mouse position in the 3D view (pixels), or None outside it."""
        x, y = event.mouse_x - self.region.x, event.mouse_y - self.region.y
        if 0 <= x < self.region.width and 0 <= y < self.region.height:
            return (x, y)
        return None

    def dab_to(self, context, mouse):
        radius = context.scene.ortho_trim.brush_radius
        matrix = [list(row) for row in self.rv3d.perspective_matrix]
        centers = stroke_centers(self.last, mouse, radius) if self.last is not None else [mouse]
        for center in centers:
            self.painter.dab(matrix, self.region.width, self.region.height, center, radius,
                             through=context.scene.ortho_trim.brush_through)
        self.last = mouse
        _brush_state["points"] = self.painter.painted_points()

    def set_radius(self, context, factor):
        s = context.scene.ortho_trim
        s.brush_radius = int(min(BRUSH_MAX, max(BRUSH_MIN, round(s.brush_radius * factor))))
        _brush_state["radius"] = s.brush_radius

    def end(self, context):
        stop_brush_preview()
        context.workspace.status_text_set(None)
        context.area.tag_redraw()

    def modal(self, context, event):
        context.area.tag_redraw()
        model = bpy.data.objects.get(self.model_name)
        if model is None:
            self.end(context)
            return {'CANCELLED'}
        mouse = self.region_mouse(event)
        _brush_state["cursor"] = mouse

        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and event.ctrl:
            self.set_radius(context, 1.15 if event.type == 'WHEELUPMOUSE' else 1 / 1.15)
            return {'RUNNING_MODAL'}
        if event.type in NAVIGATION or event.type.startswith('NDOF') or (
                event.type == 'LEFTMOUSE' and event.alt) or (
                event.type.startswith('NUMPAD_') and event.type != 'NUMPAD_ENTER'):
            return {'PASS_THROUGH'}
        if event.type == 'MOUSEMOVE':
            if self.stroke and mouse is not None:
                self.dab_to(context, mouse)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE':
            if event.value == 'PRESS' and mouse is not None:
                self.stroke = True
                self.last = None
                self.painter.begin_stroke(paint=not event.ctrl)
                self.dab_to(context, mouse)
            elif event.value == 'RELEASE':
                self.stroke = False
                self.last = None
            return {'RUNNING_MODAL'}
        if event.value != 'PRESS':
            return {'RUNNING_MODAL'}
        if event.type == 'X':
            s = context.scene.ortho_trim
            s.brush_through = not s.brush_through
            context.workspace.status_text_set(brush_help(s.brush_through))
        elif event.type == 'RIGHT_BRACKET':
            self.set_radius(context, 1.15)
        elif event.type == 'LEFT_BRACKET':
            self.set_radius(context, 1 / 1.15)
        elif event.type in {'BACK_SPACE', 'DEL'} or (event.type == 'Z' and event.ctrl):
            self.painter.undo_stroke()
            _brush_state["points"] = self.painter.painted_points()
        elif event.type in {'RET', 'NUMPAD_ENTER'}:
            self.end(context)
            return self.cut(model)
        elif event.type == 'ESC':
            self.end(context)
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}

    def cut(self, model):
        painted = self.painter.painted
        if not painted.any():
            report(self, {'WARNING'}, f"Nothing painted: {model.name} not changed.")
            return {'CANCELLED'}
        if painted.all():
            report(self, {'ERROR'}, f"The whole of {model.name} is painted; nothing was cut.")
            return {'CANCELLED'}
        before = len(model.data.vertices)
        delete_vertices(model, painted)
        report(self, {'INFO'}, f"{model.name}: trimmed ({before} -> {len(model.data.vertices)} vertices).")
        return {'FINISHED'}


class ORTHO_OT_TrimLoosePieces(bpy.types.Operator):
    """Keep only the largest connected part of the model: scanner debris and floating bits are deleted"""
    bl_idname = "ortho.trim_loose_pieces"
    bl_label = "Remove Loose Pieces"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        obj = get_model(self, context)
        if obj is None:
            return {'CANCELLED'}
        to_object_mode(context, obj)
        mesh = obj.data
        edges = np.empty(len(mesh.edges) * 2, dtype=np.int64)
        mesh.edges.foreach_get("vertices", edges)
        keep = largest_piece_mask(len(mesh.vertices), edges.reshape(-1, 2))
        drop = np.flatnonzero(~keep)
        if len(drop) == 0:
            report(self, {'INFO'}, f"{obj.name}: no loose pieces.")
            return {'FINISHED'}
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in drop], context='VERTS')
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        report(self, {'INFO'}, f"{obj.name}: removed {len(drop)} vertices of loose pieces.")
        return {'FINISHED'}


# ------------------------------------------------------------------ settings + panel
def _is_mesh(self, obj):
    return obj.type == 'MESH' and obj.name != OUTLINE_NAME


class OrthoTrimSettings(bpy.types.PropertyGroup):
    model: bpy.props.PointerProperty(
        name="Model", type=bpy.types.Object, poll=_is_mesh,
        description="The scan to trim (filled in by Import Models)",
    )
    brush_through: bpy.props.BoolProperty(
        name="Through Model", default=True,
        description="Paint everything under the circle, front and back, like X-ray. "
                    "Off: only the surface you see (X switches while painting)",
    )
    brush_radius: bpy.props.IntProperty(
        name="Circle Size", default=40, min=3, max=400, subtype='PIXEL',
        description="Radius of the Brush Trim circle on the screen (Ctrl+wheel or [ ] while painting)",
    )



class VIEW3D_PT_TrimModels(bpy.types.Panel):
    bl_label = "Trim Models"
    bl_idname = "VIEW3D_PT_trim_models"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = TAB["trim_models"]
    bl_order = ORDER["trim_models"]

    def draw(self, context):
        layout = self.layout
        s = context.scene.ortho_trim
        layout.prop(s, "model")
        if s.model is None:
            layout.label(text="Choose the model to trim.", icon='INFO')

        layout.operator("ortho.trim_loose_pieces", icon='STICKY_UVS_DISABLE')

        box = layout.box()
        box.label(text="Outline", icon='GREASEPENCIL')
        outline = get_outline()
        drawing = _draw_state["handle"] is not None
        if drawing:
            box.label(text="Click on the model, around it")
            box.label(text="Backspace: undo point")
            box.label(text="Enter / right-click: done")
        elif outline is None:
            box.operator("ortho.trim_draw_outline", icon='GREASEPENCIL')
            box.label(text="Tip: look from the occlusal side")
        else:
            box.label(text=f"{len(outline_points(outline))} points")
            box.operator("ortho.trim_draw_outline", text="Add Points", icon='GREASEPENCIL')
            row = box.row(align=True)
            row.operator("ortho.trim_keep_inside", icon='SELECT_INTERSECT')
            row.operator("ortho.trim_delete_inside", icon='SELECT_DIFFERENCE')
            box.operator("ortho.trim_clear_outline", icon='X')

        box = layout.box()
        box.label(text="Brush", icon='BRUSH_DATA')
        if _brush_state["handles"]:
            box.label(text="Left: paint what to cut")
            box.label(text="Ctrl+left: erase   Backspace: undo")
            box.label(text="Ctrl+wheel or [ ]: circle size")
            box.label(text="X: through / visible only")
            box.label(text="Enter: cut   Esc: cancel")
        else:
            box.operator("ortho.trim_brush", icon='BRUSH_DATA')
            box.prop(s, "brush_through")
            box.prop(s, "brush_radius")


classes = (
    OrthoTrimSettings,
    ORTHO_OT_TrimLoosePieces,
    ORTHO_OT_TrimDrawOutline,
    ORTHO_OT_TrimKeepInside,
    ORTHO_OT_TrimDeleteInside,
    ORTHO_OT_TrimClearOutline,
    ORTHO_OT_TrimBrush,
    VIEW3D_PT_TrimModels,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ortho_trim = bpy.props.PointerProperty(type=OrthoTrimSettings)


def unregister():
    stop_preview()
    stop_brush_preview()
    del bpy.types.Scene.ortho_trim
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
