# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Light Brightness.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_brightness.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402  (bpy first: with the PyPI bpy module, bmesh/mathutils need it)

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import add_light

load_new()


def test_up_then_down_is_back_to_start():
    empty_scene()
    light = add_light("Key", 100.0).data
    bpy.ops.light.increase_brightness_5pct()
    assert abs(light.energy - 105.0) < 1e-4
    bpy.ops.light.decrease_brightness_5pct()
    assert abs(light.energy - 100.0) < 1e-4


def test_shared_light_data_is_scaled_once():
    # Fix 12 (v0.5.0): before, 100 * 1.05 * 1.05 (once per object).
    empty_scene()
    a = add_light("A", 100.0)
    add_light("B", data=a.data)
    bpy.ops.light.increase_brightness_5pct()
    assert abs(a.data.energy - 100.0 * 1.05) < 1e-3


run_tests(globals())
