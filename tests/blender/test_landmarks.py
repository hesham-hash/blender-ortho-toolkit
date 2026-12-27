# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: converting old landmark names (fix 15, v0.5.0).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_landmarks.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import add_landmarks

load_new()


def test_old_file_is_converted_when_opened():
    empty_scene()
    add_landmarks({"ur6m": (1, 0, 0), "lr1o": (0, 1, 0), "overjet.upper": (0, 0, 1)})
    path = os.path.join(tempfile.mkdtemp(), "old_names.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    names = sorted(o.name for o in bpy.data.objects)
    assert names == ["LR1_incisal_tip", "UR6_mesial", "overjet.upper"], names
    assert tuple(bpy.data.objects["UR6_mesial"].location) == (1, 0, 0)


def test_button_never_overwrites():
    empty_scene()
    add_landmarks({"ur6m": (1, 0, 0), "UR6_mesial": (2, 0, 0), "ur6d": (3, 0, 0)})
    bpy.ops.object.convert_landmark_names()
    names = sorted(o.name for o in bpy.data.objects)
    assert names == ["UR6_distal", "UR6_mesial", "ur6m"], names
    assert tuple(bpy.data.objects["UR6_mesial"].location) == (2, 0, 0)


run_tests(globals())
