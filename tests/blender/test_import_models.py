# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Import Models (v0.12.1).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_import_models.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import add_cube

load_new()

FOLDER = tempfile.mkdtemp()


def write_scan(filename, location=(0, 0, 0)):
    """A small cube saved as STL / PLY, then removed from the scene."""
    empty_scene()
    cube = add_cube("tmp", location=location)
    for o in bpy.data.objects:
        o.select_set(o is cube)
    path = os.path.join(FOLDER, filename)
    if filename.endswith(".stl"):
        bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True)
    else:
        bpy.ops.wm.ply_export(filepath=path, export_selected_objects=True)
    bpy.data.objects.remove(cube)
    return path


def test_imports_with_file_names_into_models():
    upper = write_scan("Patient Upper.stl")
    lower = write_scan("patient_lower.ply")
    empty_scene()
    s = bpy.context.scene.ortho_import
    s.upper_path, s.lower_path = upper, lower
    assert bpy.ops.ortho.import_models() == {'FINISHED'}
    u, l = bpy.data.objects["Patient Upper"], bpy.data.objects["patient_lower"]
    assert [c.name for c in u.users_collection] == ["Models"]
    assert [c.name for c in l.users_collection] == ["Models"]
    assert "Models" in bpy.context.scene.collection.children
    # filled in for Base and Points
    assert bpy.context.scene.abo_settings.maxilla == u
    assert bpy.context.scene.abo_settings.mandible == l
    assert bpy.context.scene.ortho_landmark_setup.lower_cast == l


def test_same_file_twice_is_refused():
    upper = write_scan("again.stl")
    empty_scene()
    bpy.context.scene.ortho_import.upper_path = upper
    bpy.context.scene.ortho_import.lower_path = ""
    assert bpy.ops.ortho.import_models() == {'FINISHED'}
    try:
        bpy.ops.ortho.import_models()
    except RuntimeError as e:
        assert "already in this file" in str(e)
    assert "again.001" not in bpy.data.objects


def test_wrong_file_type_is_refused():
    empty_scene()
    bpy.context.scene.ortho_import.upper_path = os.path.join(FOLDER, "notes.txt")
    try:
        result = bpy.ops.ortho.import_models()
    except RuntimeError as e:
        result = str(e)
    assert "STL, PLY or OBJ" in str(result)


# --- v0.12.1: New Empty File ---------------------------------------------------------
def test_new_empty_file_has_nothing_and_mm_units():
    from ortho_study_model.tools.import_models import _units_after_new_empty_file
    add_cube("something")
    bpy.context.scene.unit_settings.scale_length = 1.0
    assert bpy.ops.ortho.new_empty_file() == {'FINISHED'}
    assert len(bpy.data.objects) == 0 and len(bpy.data.cameras) == 0 and len(bpy.data.lights) == 0
    units = bpy.context.scene.unit_settings
    assert (units.system, units.length_unit) == ('METRIC', 'MILLIMETERS')
    assert abs(units.scale_length - 0.001) < 1e-9
    assert bpy.context.scene.tool_settings.snap_elements == {'FACE'}
    assert _units_after_new_empty_file not in bpy.app.handlers.load_post   # one time only
    assert hasattr(bpy.types.Scene, "ortho_import")                       # toolkit still on


def test_the_handler_never_changes_a_saved_case():
    from ortho_study_model.tools import import_models
    path = os.path.join(FOLDER, "case.blend")
    empty_scene()
    add_cube("UpperBase")
    bpy.context.scene.unit_settings.scale_length = 1.0
    bpy.ops.wm.save_as_mainfile(filepath=path)
    # as if New Empty File was pressed and the unsaved-changes question cancelled
    bpy.app.handlers.load_post.append(import_models._units_after_new_empty_file)
    bpy.ops.wm.open_mainfile(filepath=path)
    assert bpy.context.scene.unit_settings.scale_length == 1.0
    assert import_models._units_after_new_empty_file not in bpy.app.handlers.load_post


run_tests(globals())
