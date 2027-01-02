# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Trim Models (v0.12.1).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_trim_models.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
import bmesh  # noqa: E402
import numpy as np  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import add_cube, make_arch_cast

load_new()

from ortho_study_model.tools.trim_models import OUTLINE_NAME, world_coords  # noqa: E402

EPS = 1e-4


def setup(upper=True):
    empty_scene()
    cast = make_arch_cast("Upper" if upper else "Lower", upper=upper)
    bpy.context.scene.ortho_trim.model = cast
    return cast


def test_loose_pieces_removed():
    cast = setup()
    n = len(cast.data.vertices)
    debris = add_cube("debris", size=2, location=(0, 0, 30))
    for o in bpy.data.objects:
        o.select_set(o in (cast, debris))
    bpy.context.view_layer.objects.active = cast
    bpy.ops.object.join()
    assert len(cast.data.vertices) == n + 8
    assert bpy.ops.ortho.trim_loose_pieces() == {'FINISHED'}
    assert len(cast.data.vertices) == n
    assert world_coords(cast)[:, 2].max() < 10      # the cube (z 29-31) is gone


def test_no_model_is_an_error():
    setup()
    bpy.context.scene.ortho_trim.model = None
    try:
        bpy.ops.ortho.trim_loose_pieces()
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected an error")


# ---------------------------------------------------------------- outline
def add_outline(points, direction=(0, 0, -1)):
    """The outline as Draw Outline leaves it (the clicking itself needs a window)."""
    from ortho_study_model.tools.trim_models import new_outline, set_outline_points
    outline = new_outline(bpy.context, direction)
    set_outline_points(outline, points)
    return outline


# a box around the middle of the arch (x -15..15, y 0..30), drawn at z = 3
BOX = [(-15, 0, 3), (15, 0, 3), (15, 30, 3), (-15, 30, 3)]


def expect_error(op):
    try:
        op()
    except RuntimeError:
        return
    raise AssertionError("expected an error")


def test_outline_beside_the_model_is_refused():
    # points must be on the model (Draw Outline ignores clicks beside it)
    cast = setup(upper=True)
    n = len(cast.data.vertices)
    add_outline(BOX)                                  # 3 mm above the scan's middle: not on it
    expect_error(bpy.ops.ortho.trim_keep_inside)
    expect_error(bpy.ops.ortho.trim_delete_inside)
    assert len(cast.data.vertices) == n


def surface_outline(p, n_along=48, n_across=11, first=2, last=8):
    """Outline clicked on the arch cast's surface: along column `first`
    (rows 0, 4, ... 44) and back along column `last`."""
    return ([tuple(p[i * n_across + first]) for i in range(0, n_along - 3, 4)]
            + [tuple(p[i * n_across + last]) for i in reversed(range(0, n_along - 3, 4))])


def test_outline_on_the_surface_in_a_tilted_view():
    # a user's first screenshot: points on the surface, Draw Outline pressed in
    # a tilted view. The scan is cut along the outline on its surface: exactly
    # columns 2..8 of rows 0..44 stay.
    cast = setup(upper=True)
    p = world_coords(cast)
    add_outline(surface_outline(p), direction=(0, math.sin(1.2), -math.cos(1.2)))   # 69 degrees
    assert bpy.ops.ortho.trim_keep_inside() == {'FINISHED'}
    expected = {tuple(np.round(p[i * 11 + k], 4)) for i in range(45) for k in range(2, 9)}
    assert {tuple(np.round(v, 4)) for v in world_coords(cast)} == expected


PROFILE = [(8, -12), (6, -6), (5.5, -3.5), (4.5, -1), (3, 0.5), (0, 0), (-3, 0.5),
           (-4, -1), (-4.5, -3.5), (-3.5, -8), (-3.2, -14)]


def make_wall_cast(n_along=60, steps=3):
    """Lower cast swept along the arch from a cross-section (buccal +): buccal
    flange, gingiva at -3.5, crown, lingual gingiva at -3.5, then a steep
    lingual wall that goes down UNDER the teeth (seen from above it lies
    inside an outline along the lingual gingiva). Returns the cast and an
    outline clicked along both gingival lines."""
    prof = []
    for (a, b), (c, d) in zip(PROFILE, PROFILE[1:]):
        prof += [(a + (c - a) * t / steps, b + (d - b) * t / steps) for t in range(steps)]
    prof.append(PROFILE[-1])
    verts = []
    for i in range(n_along):
        theta = -0.1 * math.pi + 1.2 * math.pi * i / (n_along - 1)
        cx, cy = 22 * math.cos(theta), -10 + 32 * math.sin(theta)
        nx, ny = 32 * math.cos(theta), 22 * math.sin(theta)
        length = math.hypot(nx, ny)
        verts += [(cx + nx / length * w, cy + ny / length * w, h) for w, h in prof]
    m = len(prof)
    faces = [(i * m + k, i * m + k + 1, (i + 1) * m + k + 1, (i + 1) * m + k)
             for i in range(n_along - 1) for k in range(m - 1)]
    from blender_scenes import add_mesh
    cast = add_mesh("Lower", verts, faces)
    buccal, lingual = PROFILE.index((5.5, -3.5)) * steps, PROFILE.index((-4.5, -3.5)) * steps
    outline = ([verts[i * m + buccal] for i in range(3, n_along - 3, 5)]
               + [verts[i * m + lingual] for i in reversed(range(3, n_along - 3, 5))])
    return cast, outline


def test_keep_inside_drops_the_wall_under_the_teeth():
    # a user's second screenshot: a thin wall kept along the lingual side.
    empty_scene()
    cast, outline = make_wall_cast()
    bpy.context.scene.ortho_trim.model = cast
    add_outline(outline, direction=(0, 0.6, -0.8))
    assert bpy.ops.ortho.trim_keep_inside() == {'FINISHED'}
    p = world_coords(cast)
    assert p[:, 2].min() >= -3.5 - EPS                      # wall and flange gone
    assert p[:, 2].max() > 0.4                              # crowns kept
    assert len(p) == 19 * 51                                # gingiva to gingiva, rows 3..53


def test_outline_needs_three_points():
    cast = setup(upper=True)
    n = len(cast.data.vertices)
    p = world_coords(cast)
    add_outline([tuple(p[100]), tuple(p[200])])
    expect_error(bpy.ops.ortho.trim_keep_inside)
    expect_error(bpy.ops.ortho.trim_delete_inside)
    assert len(cast.data.vertices) == n
    assert bpy.ops.ortho.trim_clear_outline() == {'FINISHED'}
    assert OUTLINE_NAME not in bpy.data.objects and OUTLINE_NAME not in bpy.data.meshes


def test_delete_inside_on_the_surface():
    cast = setup(upper=True)
    p = world_coords(cast)
    add_outline(surface_outline(p))
    assert bpy.ops.ortho.trim_delete_inside() == {'FINISHED'}
    left = {tuple(np.round(v, 4)) for v in world_coords(cast)}
    middle = {tuple(np.round(p[i * 11 + k], 4)) for i in range(1, 44) for k in range(3, 8)}
    assert not (left & middle)                         # the enclosed part is gone
    assert tuple(np.round(p[0], 4)) in left            # the rest stays


def test_outline_points_closed_loop():
    from ortho_study_model.tools.trim_models import outline_points
    setup()
    outline = add_outline(BOX)
    assert len(outline.data.edges) == 4
    assert outline_points(outline)[2] == (15, 30, 3)
    assert outline.display_type == 'WIRE' and outline.show_in_front


def test_outline_lines_run_over_the_surface():
    # the lines between the points snap on the surface of the model
    from ortho_study_model.tools.trim_models import Drape, set_outline_points
    cast = setup(upper=True)
    p = world_coords(cast)
    outline = add_outline([])
    points = [tuple(p[0 * 11 + 2]), tuple(p[20 * 11 + 2]), tuple(p[20 * 11 + 8])]
    set_outline_points(outline, points, Drape(cast), closed=False)
    shown = vertex_coords_of(outline)
    assert len(shown) > 3                               # many points: it follows the mesh
    scan = {tuple(np.round(v, 4)) for v in p}
    assert all(tuple(np.round(v, 4)) in scan for v in shown)   # every one on the scan
    set_outline_points(outline, points, Drape(cast), closed=True)
    assert len(vertex_coords_of(outline)) > len(shown)  # the closing line too


def vertex_coords_of(obj):
    return [tuple(v.co) for v in obj.data.vertices]


def test_clicks_find_the_surface_under_the_mouse():
    from mathutils import Vector
    from ortho_study_model.tools.trim_models import surface_point
    cast = setup(upper=True)
    cast.location = (2, 3, -1)
    bpy.context.view_layer.update()
    p = world_coords(cast)
    target = p[24 * 11 + 5]                  # a vertex in the middle of the shell, not on its border
    # looking down from above, and from an orthographic origin inside the model
    for start in (Vector((target[0], target[1], 50)), Vector((target[0], target[1], 4))):
        hit = surface_point(bpy.context, cast, start, Vector((0, 0, -1)))
        assert hit is not None
        assert abs(hit.x - target[0]) < 1e-4 and abs(hit.y - target[1]) < 1e-4
        assert abs(hit.z - target[2]) < 1e-3
    assert surface_point(bpy.context, cast, Vector((200, 200, 50)), Vector((0, 0, -1))) is None


# ---------------------------------------------------------------- Brush Trim
def top_view(width=200, height=100, mm_wide=100):
    """A fake orthographic top view (the parts of RegionView3D / region the
    tools read): mm_wide millimetres across, centred on the origin."""
    from types import SimpleNamespace
    from mathutils import Matrix, Quaternion
    view = Matrix.Translation((0, 0, -50))
    proj = Matrix.Diagonal((2 / mm_wide, 2 / (mm_wide * height / width), -0.01, 1))
    rv3d = SimpleNamespace(is_perspective=False, view_matrix=view, perspective_matrix=proj @ view,
                           view_rotation=Quaternion(), view_perspective='ORTHO')
    region = SimpleNamespace(x=0, y=0, width=width, height=height)
    return rv3d, region


def test_brush_projection_matches_blender():
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    from ortho_study_model.core.trim import project_to_region
    rv3d, region = top_view()
    pts = [(0, 0, 3), (12.5, -7, 9), (-30, 20, -4)]
    screen, front = project_to_region(pts, [list(r) for r in rv3d.perspective_matrix], 200, 100)
    for p, xy in zip(pts, screen):
        ref = location_3d_to_region_2d(region, rv3d, p)
        assert abs(ref.x - xy[0]) < 1e-4 and abs(ref.y - xy[1]) < 1e-4   # Blender uses 32-bit floats
    assert front.all()


def test_brush_paints_through_the_whole_depth_and_undoes():
    from ortho_study_model.tools.trim_models import BrushPainter
    cast = setup(upper=True)
    p = world_coords(cast)
    rv3d, region = top_view()                        # 2 px per mm
    m = [list(r) for r in rv3d.perspective_matrix]
    painter = BrushPainter(p)
    painter.begin_stroke()
    painter.dab(m, 200, 100, (100 + 2 * 22, 50 + 2 * -10), 2 * 6)   # 6 mm circle on the right arm
    under = np.hypot(p[:, 0] - 22, p[:, 1] + 10) <= 6
    assert painter.painted.tolist() == under.tolist()                # every depth, nothing else
    assert p[under][:, 2].max() - p[under][:, 2].min() > 5           # crest and borders alike
    painter.begin_stroke(paint=False)
    painter.dab(m, 200, 100, (100 + 2 * 22, 50 + 2 * -10), 2 * 2)   # erase the middle
    assert painter.painted.sum() == under.sum() - (np.hypot(p[:, 0] - 22, p[:, 1] + 10) <= 2).sum()
    assert painter.undo_stroke() and painter.painted.tolist() == under.tolist()
    assert painter.undo_stroke() and not painter.painted.any()


def brush_operator(cast):
    """Drive the Brush Trim operator's modal() without a window."""
    from types import SimpleNamespace
    from ortho_study_model.tools import trim_models as tm
    rv3d, region = top_view()

    class FakeOperator:
        bl_idname = tm.ORTHO_OT_TrimBrush.bl_idname

        def report(self, kind, message):
            pass

    op = FakeOperator()
    op.region, op.rv3d, op.model_name = region, rv3d, cast.name
    op.painter = tm.BrushPainter(world_coords(cast), tm.visibility_test(bpy.context, cast, rv3d))
    op.stroke, op.last = False, None
    for name in ("region_mouse", "dab_to", "set_radius", "end", "cut"):
        setattr(op, name, getattr(tm.ORTHO_OT_TrimBrush, name).__get__(op))
    ctx = SimpleNamespace(area=SimpleNamespace(tag_redraw=lambda: None),
                          workspace=SimpleNamespace(status_text_set=lambda t: None),
                          scene=bpy.context.scene)

    def send(kind, x=0, y=0, value='PRESS', ctrl=False, alt=False):
        event = SimpleNamespace(type=kind, value=value, mouse_x=x, mouse_y=y, ctrl=ctrl, alt=alt)
        return tm.ORTHO_OT_TrimBrush.modal(op, ctx, event)
    return op, send


def test_brush_stroke_then_enter_cuts():
    cast = setup(upper=True)
    p = world_coords(cast)
    bpy.context.scene.ortho_trim.brush_radius = 8           # 4 mm
    op, send = brush_operator(cast)
    assert send('LEFTMOUSE', 144, 30) == {'RUNNING_MODAL'}            # (22, -10) mm
    send('MOUSEMOVE', 144, 50, value='NOTHING')                      # drag to (22, 0)
    send('LEFTMOUSE', 144, 50, value='RELEASE')
    send('MOUSEMOVE', 160, 60, value='NOTHING')                      # moving without paint
    expected = op.painter.painted.copy()
    # every vertex within 3.85 mm of the dragged line (x = 22, y -10..0): circles half a
    # radius apart cover at least 0.97 of the radius on either side
    swept = np.hypot(p[:, 0] - 22, p[:, 1] - np.clip(p[:, 1], -10, 0)) <= 3.85
    assert expected[swept].all()                                    # no gaps along the stroke
    assert send('MIDDLEMOUSE') == {'PASS_THROUGH'}
    assert send('WHEELUPMOUSE') == {'PASS_THROUGH'}                  # zoom
    send('WHEELUPMOUSE', ctrl=True)                                  # bigger circle
    assert bpy.context.scene.ortho_trim.brush_radius == 9
    assert send('RET') == {'FINISHED'}
    left = {tuple(np.round(v, 4)) for v in world_coords(cast)}
    assert not left & {tuple(np.round(v, 4)) for v in p[expected]}   # every painted vertex cut
    assert len(left) >= len(p) - expected.sum() - 10                 # (+ a few left without a face)


def test_brush_escape_and_nothing_painted_change_nothing():
    cast = setup(upper=True)
    n = len(cast.data.vertices)
    op, send = brush_operator(cast)
    send('LEFTMOUSE', 144, 30)
    send('LEFTMOUSE', 144, 30, value='RELEASE')
    assert send('ESC') == {'CANCELLED'}
    op, send = brush_operator(cast)
    assert send('RET') == {'CANCELLED'}
    assert len(cast.data.vertices) == n


def make_two_layers():
    """Two flat sheets in one mesh, 20 x 20 mm, at z = 0 (on top) and z = -5."""
    from blender_scenes import add_mesh
    verts, faces = [], []
    for z in (0.0, -5.0):
        first = len(verts)
        verts += [(x - 10.0, y - 10.0, z) for y in range(21) for x in range(21)]
        faces += [(first + j * 21 + i, first + j * 21 + i + 1, first + (j + 1) * 21 + i + 1,
                   first + (j + 1) * 21 + i) for j in range(20) for i in range(20)]
    cast = add_mesh("Layers", verts, faces)
    bpy.context.scene.ortho_trim.model = cast
    return cast


def test_brush_through_or_visible_only():
    # Through the model (like X-ray) or only what you see
    empty_scene()
    cast = make_two_layers()
    p = world_coords(cast)
    under = np.hypot(p[:, 0], p[:, 1]) <= 3
    for through, expected in ((True, under), (False, under & (p[:, 2] == 0))):
        bpy.context.scene.ortho_trim.brush_through = through
        bpy.context.scene.ortho_trim.brush_radius = 6           # 3 mm in the 2 px / mm top view
        op, send = brush_operator(cast)
        send('LEFTMOUSE', 100, 50)                              # over the origin
        send('LEFTMOUSE', 100, 50, value='RELEASE')
        assert op.painter.painted.tolist() == expected.tolist(), through
        send('ESC')
    assert bpy.context.scene.ortho_trim.brush_through is False
    op, send = brush_operator(cast)
    send('X')                                                   # X switches back to through
    assert bpy.context.scene.ortho_trim.brush_through is True


def test_visibility_from_a_perspective_eye():
    from types import SimpleNamespace
    from mathutils import Matrix
    from ortho_study_model.tools.trim_models import visibility_test
    empty_scene()
    cast = make_two_layers()
    cast.location = (1, 2, 0)                    # works in the model's own coordinates
    bpy.context.view_layer.update()
    eye = SimpleNamespace(is_perspective=True, view_matrix=Matrix.Translation((-1, -2, -50)))
    seen = visibility_test(bpy.context, cast, eye)(np.arange(len(cast.data.vertices)))
    z = np.array([v.co.z for v in cast.data.vertices])
    assert seen[z == 0].all() and not seen[z == -5].any()


def test_brush_visible_only_cuts_just_the_top():
    empty_scene()
    cast = make_two_layers()
    bpy.context.scene.ortho_trim.brush_through = False
    bpy.context.scene.ortho_trim.brush_radius = 6
    op, send = brush_operator(cast)
    send('LEFTMOUSE', 100, 50)
    send('LEFTMOUSE', 100, 50, value='RELEASE')
    assert send('RET') == {'FINISHED'}
    p = world_coords(cast)
    assert len(p[p[:, 2] == -5]) == 441                         # the lower sheet is whole
    assert not (np.hypot(p[:, 0], p[:, 1])[p[:, 2] == 0] <= 2).any()


def test_import_fills_model():
    from ortho_study_model.tools.import_models import fill_in_casts
    cast = setup()
    bpy.context.scene.ortho_trim.model = None
    fill_in_casts(bpy.context.scene, "upper", cast)
    assert bpy.context.scene.ortho_trim.model == cast
    other = make_arch_cast("Lower", upper=False)
    fill_in_casts(bpy.context.scene, "lower", other)
    assert bpy.context.scene.ortho_trim.model == cast        # first one stays


run_tests(globals())
