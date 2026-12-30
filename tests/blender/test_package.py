# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: the package as a whole.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_package.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402

from blender_harness import load_new, run_tests

load_new()


def test_five_tabs_in_workflow_order():
    # v0.11.0 (was fix 17's single "Ortho" tab): one tab per step of a case.
    from ortho_study_model.blender.ui import ORDER, TAB
    panels = [c for c in bpy.types.Panel.__subclasses__()
              if getattr(c, "bl_category", "") in TAB.values() and c.is_registered]
    found = [(c.bl_category, c.bl_label) for c in sorted(panels, key=lambda c: c.bl_order)]
    assert found == [
        ("Setup", "Import Models"), ("Setup", "Trim Models"),   # Trim Models: v0.12.1
        ("Setup", "Align"), ("Setup", "Occlusal Plane"),
        ("Base", "Base (ABO)"), ("Base", "Export Models"),
        ("Render", "Brightness"), ("Render", "Color"), ("Render", "Render"),
        ("Analysis", "Measurements"),
        ("Stages", "Case (Stages)"),
    ], found
    assert sorted(ORDER) == sorted(TAB)


def test_sub_panels():
    # v0.11.0: rarely changed settings in collapsed sub-panels.
    children = {}
    for c in bpy.types.Panel.__subclasses__():
        parent = getattr(c, "bl_parent_id", "")
        if c.is_registered and parent:
            children.setdefault(parent, []).append(c.bl_label)
    assert sorted(children["VIEW3D_PT_abo_base"]) == ["Back Text", "Color", "Infill", "Shape"]
    assert children["DENTAL_PT_render_views"] == ["Board"]
    assert "VIEW3D_PT_ortho_case" not in children        # the choices are under the analysis
    assert children["VIEW3D_PT_dental_tools"] == ["Points", "Viewport Overlay"]   # Points: v0.12.1


def test_every_abo_setting_is_drawn():
    # Moving settings into sub-panels must not lose one.
    from ortho_study_model.tools.abo_base import ui
    sources = {
        "abo_settings": ui,
    }
    import inspect
    for attr, module in sources.items():
        group = type(getattr(bpy.context.scene, attr))
        text = inspect.getsource(module)
        names = [p.identifier for p in group.bl_rna.properties
                 if p.identifier not in ("rna_type", "name", "status")]
        missing = [n for n in names if f'"{n}"' not in text]
        assert not missing, (attr, missing)


def test_old_operator_names_still_work():
    # Fix 17: operator names unchanged, so old keymaps/scripts keep working.
    for idname in ("object.align_to_occlusal_plane", "object.abo_base", "object.abo_base_both",
                   "light.increase_brightness_5pct",
                   "dental.apply_vertex_color_material", "dental.render_selected_views",
                   "object.export_dental_measurements", "object.create_demo_plane"):
        module, name = idname.split(".")
        assert hasattr(getattr(bpy.ops, module), name), idname


def test_preferences_class_registered():
    # Fix 16 (v0.5.0)
    from ortho_study_model.blender.preferences import OrthoStudyModelPreferences
    assert OrthoStudyModelPreferences.is_registered


# --- E5 (v0.6.0): log file -----------------------------------------------------
def read_log():
    from ortho_study_model.blender import log
    for handler in log.logger.handlers:
        handler.flush()
    path = log.log_path()
    return open(path, encoding="utf-8").read() if os.path.exists(path) else ""


def test_operator_error_is_written_to_the_log():
    from blender_harness import empty_scene
    from blender_scenes import add_cube
    empty_scene()
    cube = add_cube("Cast", 10, (0, 0, 0))
    cube.select_set(True)
    bpy.context.view_layer.objects.active = cube
    before = len(read_log())
    try:
        bpy.ops.object.align_to_occlusal_plane()      # align landmarks missing
    except RuntimeError as e:                          # error report -> RuntimeError
        assert "Missing object" in str(e)              # same message as before
    new_text = read_log()[before:]
    assert "ERROR" in new_text and "object.align_to_occlusal_plane" in new_text, new_text
    assert "Missing object: 'occlusalplane." in new_text, new_text
    assert "session: OrthoStudyModel" in read_log()


def test_unexpected_error_is_logged_with_traceback_and_raised_again():
    from ortho_study_model.blender.log import logged

    class FakeOperator:
        bl_idname = "test.crash"

        @logged
        def execute(self, context):
            return 1 / 0

    before = len(read_log())
    try:
        FakeOperator().execute(None)
        raise AssertionError("the error must be raised again")
    except ZeroDivisionError:
        pass
    new_text = read_log()[before:]
    assert "test.crash: unexpected error" in new_text and "Traceback" in new_text, new_text


def test_unregister_closes_the_log_file():
    from blender_harness import unload_new
    from ortho_study_model.blender import log
    unload_new()
    assert log._handler is None and not log.logger.handlers
    load_new()
    assert log._handler is not None


run_tests(globals())
