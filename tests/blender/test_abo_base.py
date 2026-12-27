# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: ABO Study Model Base.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_abo_base.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402  (bpy first: with the PyPI bpy module, bmesh/mathutils need it)

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import ALIGNED_OCCLUSAL_LANDMARKS, add_landmarks, make_arch_cast, make_vault_cast

load_new()


def casts():
    empty_scene()
    add_landmarks(ALIGNED_OCCLUSAL_LANDMARKS)
    upper = make_arch_cast("Upper", True, color_domain='POINT')
    lower = make_arch_cast("Lower", False, color_domain='POINT', seed=1)
    p = bpy.context.scene.abo_settings
    p.maxilla, p.mandible = upper, lower
    return p, upper, lower


def test_new_bases_are_hollow_with_an_open_bottom():
    # The default; built with every other setting at its default too
    p, _, _ = casts()
    p.property_unset("infill")
    assert p.infill == 'OPEN'
    p.jaw, p.back_text = 'MAX', ""
    assert bpy.ops.object.abo_base(apply=True) == {'FINISHED'}, p.status
    assert "UpperBase" in bpy.data.objects


def test_preview_is_a_prism_of_base_height():
    p, _, _ = casts()
    p.jaw = 'MAX'
    bpy.ops.object.abo_base(apply=False)
    prev = bpy.data.objects["ABO_preview_MAX"]
    zs = sorted({round(v.co.z, 6) for v in prev.data.vertices})
    assert zs == [0.0, round(p.height, 6)]
    assert prev.display_type == 'WIRE' and prev.hide_render


def test_generate_solid_base():
    p, upper, _ = casts()
    p.jaw, p.infill, p.color_mode = 'MAX', 'SOLID', 'MATCH'
    assert bpy.ops.object.abo_base(apply=True) == {'FINISHED'}
    base = bpy.data.objects["UpperBase"]
    top = max(v.co.z for v in base.data.vertices)
    assert abs(top - p.height) < 1e-4
    assert upper.hide_get()
    assert p.status.startswith("Created UpperBase.")
    assert "abo_scan" in base.data.attributes


def test_generate_twice_replaces_the_base():
    # Fix 11 (v0.5.0): no UpperBase.001 and no ABO_base.001 after a second run.
    p, _, _ = casts()
    p.jaw, p.infill, p.color_mode = 'MAX', 'SOLID', 'CUSTOM'
    for _ in range(2):
        assert bpy.ops.object.abo_base(apply=True) == {'FINISHED'}
    assert [o.name for o in bpy.data.objects if o.name.startswith("UpperBase")] == ["UpperBase"]
    mats = [m.name for m in bpy.data.materials if m.name.startswith("ABO_")]
    assert mats == ["ABO_base", "ABO_scan"], mats


def build_twice(infill):
    meshes = []
    for _ in range(2):
        p, _, _ = casts()
        p.jaw, p.infill, p.color_mode, p.back_text = 'MAX', infill, 'MATCH', "AB"
        assert bpy.ops.object.abo_base(apply=True) == {'FINISHED'}
        m = bpy.data.objects["UpperBase"].data
        meshes.append(([tuple(v.co) for v in m.vertices], [tuple(f.vertices) for f in m.polygons]))
    return meshes


def test_generate_is_repeatable():
    # Fix 14 (v0.5.0): the same scene gives exactly the same mesh every time
    # (before: about 0.2 % more/fewer vertices from run to run).
    for infill in ('SOLID', 'HONEYCOMB'):
        first, second = build_twice(infill)
        assert first == second, infill


def test_corner_colours_match_scan_border():
    # Fix 14 (v0.5.0): this crashed with KeyError before.
    empty_scene()
    add_landmarks(ALIGNED_OCCLUSAL_LANDMARKS)
    upper = make_arch_cast("Upper", True, color_domain='CORNER')
    p = bpy.context.scene.abo_settings
    p.maxilla, p.mandible, p.jaw, p.infill, p.color_mode = upper, None, 'MAX', 'SOLID', 'MATCH'
    assert bpy.ops.object.abo_base(apply=True) == {'FINISHED'}
    assert "UpperBase" in bpy.data.objects


def test_lower_base_goes_down():
    p, _, lower = casts()
    p.jaw, p.infill = 'MAND', 'HONEYCOMB'
    bpy.ops.object.abo_base(apply=True)
    base = bpy.data.objects["LowerBase"]
    assert abs(min(v.co.z for v in base.data.vertices) + p.height) < 1e-4


def test_not_aligned_is_an_error():
    p, _, _ = casts()
    bpy.data.objects["occlusalplane.anterior"].location.z = 3.0
    try:
        bpy.ops.object.abo_base(apply=False)
    except RuntimeError:
        pass
    assert p.status == "Landmarks are not aligned. Run Align to Occlusal Plane first."


def test_repair_leaves_a_clean_mesh():
    p, _, _ = casts()
    p.jaw, p.infill, p.back_text = 'MAX', 'SOLID', "ABO 1"
    bpy.ops.object.abo_base(apply=True)
    for o in bpy.data.objects:
        o.select_set(o.name == "UpperBase")
    bpy.ops.object.abo_base_repair()
    assert p.status.startswith("UpperBase: clean"), p.status


def letters_and_wall_top(base, depth):
    """Lowest z of the engraved letter floors, and the highest point of the
    back wall's top edge over the x range of the letters."""
    verts = [v.co for v in base.data.vertices]
    y_back = min(co.y for co in verts)
    floor = [co for co in verts if abs(co.y - (y_back + depth)) < 1e-4]
    x0, x1 = min(co.x for co in floor), max(co.x for co in floor)
    wall = [co for co in verts if abs(co.y - y_back) < 1e-4 and x0 - 1 <= co.x <= x1 + 1]
    columns = {}                        # lowest wall point in each 2 mm column = its top edge
    for co in wall:
        key = int((co.x - x0 + 1) // 2)
        columns[key] = min(columns.get(key, co.z), co.z)
    return min(co.z for co in floor), max(columns.values())


def test_back_text_stays_on_the_wall_with_a_deep_vault():
    # v0.10.1: with a deep palatal vault the text hung in the air under the palate.
    for depth in (4.0, 20.0):
        empty_scene()
        add_landmarks(ALIGNED_OCCLUSAL_LANDMARKS)
        p = bpy.context.scene.abo_settings
        p.maxilla, p.mandible = make_vault_cast("Upper", depth), None
        p.jaw, p.infill, p.color_mode, p.back_text = 'MAX', 'SOLID', 'NONE', "ABO 12"
        assert bpy.ops.object.abo_base(apply=True) == {'FINISHED'}
        lowest_letter, wall_top = letters_and_wall_top(bpy.data.objects["UpperBase"], p.text_depth)
        assert lowest_letter > wall_top, (depth, lowest_letter, wall_top)


def test_back_text_shrinks_when_the_wall_is_short():
    empty_scene()
    add_landmarks(ALIGNED_OCCLUSAL_LANDMARKS)
    p = bpy.context.scene.abo_settings
    p.maxilla, p.mandible = make_vault_cast("Upper", 20.0), None
    p.jaw, p.infill, p.color_mode, p.back_text = 'MAX', 'SOLID', 'NONE', "ABO 12"
    p.text_size = 20.0
    assert bpy.ops.object.abo_base(apply=True) == {'FINISHED'}
    assert "Back text shrunk to" in p.status, p.status


# --- v0.12.1: always UpperBase / LowerBase, in "Models with Bases" -----------------
def test_bases_get_fixed_names_whatever_the_scan_is_called():
    p, upper, lower = casts()
    upper.name, lower.name = "patient_maxillary_scan", "patient_mandibular_scan"
    p.infill, p.back_text = 'SOLID', ""
    for jaw in ('MAX', 'MAND'):
        p.jaw = jaw
        assert bpy.ops.object.abo_base(apply=True) == {'FINISHED'}
    for name in ("UpperBase", "LowerBase"):
        base = bpy.data.objects[name]
        assert [c.name for c in base.users_collection] == ["Models with Bases"]
    assert "patient_maxillary_scanBase" not in bpy.data.objects


def test_a_cast_already_called_upperbase_is_refused():
    p, upper, _ = casts()
    upper.name = "UpperBase"
    p.jaw = 'MAX'
    try:
        bpy.ops.object.abo_base(apply=True)
    except RuntimeError:
        pass
    assert "rename it" in p.status
    assert bpy.data.objects["UpperBase"] is upper            # the scan is not deleted


def test_folded_border_does_not_pull_the_base_inwards():
    # v0.12.1: one fold in the scan border (seen from above) made the whole
    # border copy shrink inwards, leaving a groove under the scan border.
    import bmesh
    empty_scene()
    add_landmarks(ALIGNED_OCCLUSAL_LANDMARKS)
    lower = make_arch_cast("Lower", False, seed=1)
    n_across = 11
    # A fold on the right buccal border: the border runs back over itself
    # for 8 vertices (like a thin flap of scan seen from above).
    run = [lower.data.vertices[i * n_across] for i in range(8, 16)]
    xy = [v.co.xy.copy() for v in run]
    for v, new_xy in zip(run, reversed(xy)):
        v.co.xy = new_xy
    p = bpy.context.scene.abo_settings
    p.maxilla, p.mandible, p.jaw, p.infill, p.back_text = None, lower, 'MAND', 'SOLID', ""
    assert bpy.ops.object.abo_base(apply=True) == {'FINISHED'}

    def front_section(obj):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.transform(obj.matrix_world)
        cut = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                                     plane_co=(0, 0, 0), plane_no=(1, 0, 0))["geom_cut"]
        points = [v.co.copy() for v in cut if isinstance(v, bmesh.types.BMVert)]
        bm.free()
        return points

    scan_front = [co for co in front_section(lower) if co.y > 20]
    border = min(scan_front, key=lambda co: co.z)            # labial border at the midline
    base_front = [co for co in front_section(bpy.data.objects["LowerBase"]) if co.y > 15]
    for k in range(6):                  # 0.5 mm bands, down to 3 mm below the border
        top = border.z - 0.5 * k
        band = [co.y for co in base_front if top - 0.5 < co.z <= top]
        assert band, k
        # The outer surface never goes back inside the border (no groove).
        assert max(band) > border.y - 0.5, (k, border.y, max(band))


run_tests(globals())
