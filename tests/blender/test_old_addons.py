# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: settings deleted by an old standalone add-on (v0.12.1).

A reported crash: "'Scene' object has no attribute 'dental_vc_mat_name'" when
pressing Apply Principled Color Material. Cause: an old single-file add-on
was enabled before the toolkit and disabled after it; its unregister()
deleted the settings that the toolkit shares with it. Here the setting is
deleted directly, as that unregister() does.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_old_addons.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests  # noqa: E402
from blender_scenes import add_cube  # noqa: E402

load_new()

from ortho_study_model.blender import old_addons  # noqa: E402


def test_nothing_is_missing_or_enabled_normally():
    assert old_addons.missing_settings() == []
    assert old_addons.enabled_old_addons() == []


def test_deleted_setting_is_reported_not_a_traceback():
    empty_scene()
    cast = add_cube("UpperBase")
    cast.data.color_attributes.new("Col", 'BYTE_COLOR', 'POINT')
    del bpy.types.Scene.dental_vc_mat_name
    assert old_addons.missing_settings() == ["dental_vc_mat_name"]
    # a clear error message (in background mode bpy.ops raises it as RuntimeError)
    try:
        bpy.ops.dental.apply_vertex_color_material()
    except RuntimeError as e:
        message = str(e)
    else:
        message = ""
    assert "deleted by an old add-on" in message and "Traceback" not in message



def test_the_plugin_under_its_first_name_is_reported():
    # Ortho Toolkit (up to version 0.13.0) has the same buttons and settings.
    addon = bpy.context.preferences.addons.new()
    addon.module = "bl_ext.user_default.ortho_toolkit"
    try:
        assert old_addons.enabled_old_addons() == ["Ortho Toolkit (the old name of this plugin)"]
    finally:
        bpy.context.preferences.addons.remove(addon)
    assert old_addons.enabled_old_addons() == []


run_tests(globals())
