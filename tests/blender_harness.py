# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared helpers for the Blender tests (tests/blender/).

Those files need Blender. Run them with, for example:

    blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_render.py

They also run with the `bpy` module from PyPI (python tests/blender/test_render.py).
pytest skips that folder (see tests/conftest.py).
"""
import os
import sys
import traceback

import bpy

TESTS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(TESTS)

if REPO not in sys.path:
    sys.path.insert(0, REPO)


# ----------------------------------------------------------------- loading code
def empty_scene():
    """Remove all objects and data, and every stored scene setting, so
    every test starts from exactly the same empty scene."""
    for data in (bpy.data.objects, bpy.data.meshes, bpy.data.curves,
                 bpy.data.materials, bpy.data.cameras, bpy.data.lights,
                 bpy.data.images):
        for item in list(data):
            data.remove(item)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    scene = bpy.context.scene
    for key in list(scene.keys()):      # custom properties
        del scene[key]
    # Settings stored by add-ons (Scene properties defined in Python): back to
    # their defaults, so values left by one run never leak into the next.
    for prop in scene.bl_rna.properties:
        if prop.is_runtime:
            scene.property_unset(prop.identifier)
    scene.camera = None


def load_new():
    """Import and register the new package (ortho_study_model/)."""
    import ortho_study_model
    ortho_study_model.register()
    return ortho_study_model


def unload_new():
    import ortho_study_model
    ortho_study_model.unregister()


# ----------------------------------------------------------------- running
def run_tests(namespace):
    """Run every function called test_* in `namespace` (pass globals()),
    print PASS/FAIL, and exit with code 1 if anything failed."""
    tests = [(name, fn) for name, fn in namespace.items()
             if name.startswith("test_") and callable(fn)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS  {name}")
        except Exception:
            failed += 1
            print(f"FAIL  {name}")
            traceback.print_exc()
    print(f"\n{len(tests) - failed} passed, {failed} failed")
    sys.stdout.flush()
    if failed:
        sys.exit(1)
