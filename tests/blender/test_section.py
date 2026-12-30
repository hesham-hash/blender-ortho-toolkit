# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: blender/section.py, the cut copy of a model for the palatal
height photo.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_section.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402  (bpy first: with the PyPI bpy module, bmesh/mathutils need it)
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests  # noqa: E402
from blender_scenes import (ALIGNED_OCCLUSAL_LANDMARKS, add_cube, add_landmarks,  # noqa: E402
                            make_vault_cast)

load_new()
from ortho_study_model.blender.section import cut_model, remove_cut_model  # noqa: E402

BACK = Vector((0, -1, 0))


def model():
    """A 20 mm cube, moved and turned: the cut must be in world coordinates."""
    empty_scene()
    cube = add_cube("UpperBase", 20, (3, 5, 10))
    cube.rotation_euler = (0, 0, 3.14159265 / 2)
    bpy.context.view_layer.update()
    return cube


def names():
    return sorted(d.name for d in [*bpy.data.objects, *bpy.data.meshes, *bpy.data.materials])


def test_front_half_stays_and_the_cut_is_closed():
    cube = model()
    before, vertices = names(), [v.co.copy() for v in cube.data.vertices]
    copy, outline = cut_model(bpy.context, "UpperBase", Vector((0, 4, 0)), BACK)
    ys = [v.co.y for v in copy.data.vertices]
    assert abs(min(ys) - 4) < 1e-4 and abs(max(ys) - 15) < 1e-4      # cube from y = -5 to 15
    assert abs(sum((b - a).length for a, b in outline) - 80) < 1e-3   # 4 sides of 20 mm
    assert all(abs(p.y - 4) < 1e-4 for line in outline for p in line)
    filled = [p for p in copy.data.polygons if p.material_index == 1]
    assert abs(sum(p.area for p in filled) - 400) < 1e-2
    assert all(p.normal.y < -0.99 for p in filled)                    # faces the back camera
    assert copy.data.materials[1].name == "ortho_section"
    # the model itself is not changed, and nothing is left after removing the copy
    assert [v.co for v in cube.data.vertices] == vertices
    remove_cut_model(copy)
    assert names() == before


def test_hollow_model_is_filled_like_a_solid_one():
    cube = model()
    bm = bmesh.new()
    bm.from_mesh(cube.data)
    inner = bmesh.ops.create_cube(bm, size=10)["verts"]
    bmesh.ops.reverse_faces(bm, faces=list({f for v in inner for f in v.link_faces}))
    bm.to_mesh(cube.data)
    bm.free()
    copy, outline = cut_model(bpy.context, "UpperBase", Vector((0, 5, 0)), BACK)
    filled = sum(p.area for p in copy.data.polygons if p.material_index == 1)
    assert abs(filled - 400) < 1e-2, filled
    assert abs(sum((b - a).length for a, b in outline) - 80) < 1e-3     # only the outside
    remove_cut_model(copy)


def test_every_kind_of_abo_base_gives_the_same_cut():
    # the real Base tool on a small test cast, cut through the palate
    results = {}
    for infill in ("SOLID", "OPEN", "HOLLOW", "HONEYCOMB"):
        empty_scene()
        add_landmarks(ALIGNED_OCCLUSAL_LANDMARKS)
        cast = make_vault_cast("Upper", 12.0)
        p = bpy.context.scene.abo_settings
        p.jaw, p.maxilla, p.infill, p.height = 'MAX', cast, infill, 40.0
        assert bpy.ops.object.abo_base(apply=True) == {'FINISHED'}, p.status
        bpy.context.view_layer.update()
        copy, outline = cut_model(bpy.context, "UpperBase", Vector((0, 0.3, 0)), BACK)
        results[infill] = (sum(f.area for f in copy.data.polygons if f.material_index == len(copy.data.materials) - 1),
                           sum((b - a).length for a, b in outline))
        remove_cut_model(copy)
    print("     ", results)
    area, length = results["SOLID"]
    assert area > 500
    for infill, (a, l) in results.items():
        assert abs(a - area) < 0.005 * area and abs(l - length) < 0.005 * length, infill


def test_open_scan_is_cut_but_not_closed():
    cube = model()
    bm = bmesh.new()
    bm.from_mesh(cube.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z > 0.9], context='FACES')
    bm.to_mesh(cube.data)
    bm.free()
    copy, outline = cut_model(bpy.context, "UpperBase", Vector((0, 4, 0)), BACK)
    assert abs(sum((b - a).length for a, b in outline) - 60) < 1e-3   # 3 sides: the top is open
    assert not [p for p in copy.data.polygons if p.material_index == 1]
    remove_cut_model(copy)


def test_no_model_or_a_plane_beside_it_gives_nothing():
    model()
    before = names()
    assert cut_model(bpy.context, "LowerBase", Vector((0, 0, 0)), BACK) == (None, [])
    assert cut_model(bpy.context, "UpperBase", Vector((0, 90, 0)), BACK) == (None, [])
    assert cut_model(bpy.context, "UpperBase", Vector((0, -90, 0)), BACK) == (None, [])
    remove_cut_model(None)
    assert names() == before


run_tests(globals())
