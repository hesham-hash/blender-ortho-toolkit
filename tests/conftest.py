# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Lets the tests import the bpy-free `core` package directly,
without going through ortho_study_model/__init__.py (which needs bpy).

pytest runs only the core tests in this folder. The Blender tests
(tests/blender/) need Blender and are run with `blender -b ... --python <file>` instead."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ortho_study_model"))

collect_ignore = ["blender_harness.py", "blender_scenes.py"]
collect_ignore_glob = ["blender/*"]
