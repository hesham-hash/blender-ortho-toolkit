# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: blender/model_io.py (reading the dental object model).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_model_io.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from blender_harness import run_tests  # noqa: E402
from ortho_study_model.blender import model_io as blender_io  # noqa: E402


def check(cond, what):
    assert cond, what


def close(a, b, tol=1e-5):
    return (Vector(a) - Vector(b)).length < tol


def empty(name, location, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    if parent is not None:
        obj.parent = parent
    return obj


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def snapshot_scene():
    bpy.context.view_layer.update()
    return sorted((o.name, tuple(round(c, 6) for c in o.matrix_world.translation))
                  for o in bpy.data.objects)


def test_reads_world_positions_and_reports():
    reset()
    mesh = bpy.data.meshes.new("UpperBase")
    base = bpy.data.objects.new("UpperBase", mesh)
    bpy.context.scene.collection.objects.link(base)
    base.location = (10, 0, 0)
    base.rotation_euler = (0, 0, math.radians(90))

    empty("UR6_mesial", (1, 2, 3))
    empty("UR6_distal", (1, 0, 0), parent=base)       # world = (10, 1, 0)
    empty("LL3_cusp_tip", (0, 0, -5))
    empty("UR1_cusp_tip", (0, 0, 0))                   # incisor: unknown landmark
    empty("UR6_mesial.001", (9, 9, 9))                 # Blender duplicate
    empty("Empty", (0, 0, 0))                          # not a landmark
    empty("occlusalplane.anterior", (0, 30, 0))

    before = snapshot_scene()
    model, report = blender_io.read_study_model(
        name="case1", upper_mesh="UpperBase",
        point_names=("occlusalplane.anterior", "occlusalplane.right"))
    after = snapshot_scene()

    check(before == after, "scene unchanged by reading (no objects created or moved)")
    check(model.name == "case1" and model.upper.mesh_name == "UpperBase", "name and mesh label")
    check(close(model.landmark("UR6_mesial"), (1, 2, 3)), "unparented landmark")
    check(close(model.landmark("UR6_distal"), (10, 1, 0)), "parented landmark read in world coordinates")
    check(close(model.landmark("LL3_cusp_tip"), (0, 0, -5)), "lower landmark")
    check([t.name for t in model.upper] == ["UR6", "UR1"], "upper teeth found")
    check([t.name for t in model.lower] == ["LL3"], "lower teeth found")
    check(report.duplicates == ["UR6_mesial.001"], "duplicate reported, not read")
    check(report.ignored_empties == ["Empty"], "other empties reported")
    check(report.unknown_landmarks == ["UR1_cusp_tip"], "unknown landmark reported")
    check(list(model.points) == ["occlusalplane.anterior"], "extra points read, missing one skipped")
    check(close(model.points["occlusalplane.anterior"], (0, 30, 0)), "extra point position")


def test_matrix_world_refreshed_after_script_move():
    reset()
    parent = empty("Parent", (0, 0, 0))
    empty("UR6_mesial", (1, 0, 0), parent=parent)
    bpy.context.view_layer.update()
    parent.location = (0, 0, 7)          # moved by a script, no scene update yet
    model, _ = blender_io.read_study_model()
    check(close(model.landmark("UR6_mesial"), (1, 0, 7)), "reads up-to-date position after a script move")


def test_rename_hook():
    reset()
    empty("ur6m", (1, 1, 1))
    empty("UR6_distal", (2, 2, 2))
    old_names = {"ur6m": "UR6_mesial"}
    model, report = blender_io.read_study_model(rename=old_names.get)
    check(close(model.landmark("UR6_mesial"), (1, 1, 1)), "old name read through rename hook")
    check(report.renamed == [("ur6m", "UR6_mesial")], "rename reported")
    check(bpy.data.objects.get("ur6m") is not None, "object in the file keeps its old name")


def test_missing_landmark_is_an_error_not_origin():
    reset()
    empty("UR6_mesial", (1, 1, 1))
    model, _ = blender_io.read_study_model()
    try:
        model.landmark("UR6_distal")
        check(False, "missing landmark raises")
    except LookupError as e:
        check("UR6_distal" in str(e), "missing landmark raises and names it")
    check(bpy.data.objects.get("UR6_distal") is None, "no empty created for the missing landmark")


def test_perimeter_curve_read_in_world_coordinates():
    reset()
    curve = bpy.data.curves.new("lowerarchperimeter", "CURVE")
    spline = curve.splines.new("POLY")
    spline.points.add(2)                       # 3 points
    for p, co in zip(spline.points, ((0, 0, 0), (3, 4, 0), (3, 4, 12))):
        p.co = (*co, 1)
    obj = bpy.data.objects.new("lowerarchperimeter", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.scale = (2, 2, 2)                      # world length = 2 * (5 + 12) = 34
    model, report = blender_io.read_study_model()
    length = sum((b - a).length for a, b in model.lower.perimeter_edges)
    check(abs(length - 34) < 1e-4, "perimeter curve read with object scale (34 mm)")
    check(model.upper.perimeter_edges == [], "no upper curve -> empty")
    check(report.ignored_empties == [], "curve not reported as an ignored empty")


def test_two_stages_from_two_collections():
    """One way to hold time points in one file: one collection per stage."""
    reset()
    from ortho_study_model.core.model import Case
    pts = {"mesial": (22, 5, 0), "distal": (22, -5, 0), "facial": (26, 0, 4)}
    move = Matrix.Translation((0, 2, 0)) @ Matrix.Rotation(math.radians(5), 4, "Z")
    for label, matrix in (("T0", Matrix.Identity(4)), ("T1", move)):
        coll = bpy.data.collections.new(label)
        bpy.context.scene.collection.children.link(coll)
        for lm, co in pts.items():
            obj = bpy.data.objects.new(f"UR6_{lm}", None)   # same name in both -> Blender adds .001
            coll.objects.link(obj)
            obj.location = matrix @ Vector(co)
    case = Case("demo")
    for label in ("T0", "T1"):
        coll = bpy.data.collections[label]
        model, report = blender_io.read_study_model(objects=coll.all_objects, rename=lambda n: n.split(".")[0])
        case.add_stage(label, model)
    r = case.tooth_motion("UR6", "T0", "T1")
    check(abs(r["rotation"] - 5) < 1e-3, "rotation between stages read from two collections (5 deg)")
    check(r["residual"] < 1e-4, "rigid fit residual ~0")


def test_old_names_read_by_default():
    """Files that still have old short names are read through the toolkit's
    converter without renaming anything in the file."""
    reset()
    empty("ur6m", (1, 1, 1))
    empty("lr1b", (0, 3, -4))
    model, report = blender_io.read_study_model()
    check(close(model.landmark("UR6_mesial"), (1, 1, 1)), "ur6m read as UR6_mesial")
    check(close(model.landmark("LR1_facial"), (0, 3, -4)), "lr1b read as LR1_facial")
    check(bpy.data.objects.get("ur6m") is not None, "file unchanged")


run_tests(globals())
