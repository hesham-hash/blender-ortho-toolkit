# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Warn when the old standalone add-ons, or this plugin under its first name
(Ortho Toolkit, up to version 0.13.0), are still enabled (v0.12.1).

The toolkit keeps the old add-ons' setting names (so old .blend files keep
their settings). The catch: when an old add-on is disabled while the
toolkit is running, its unregister() deletes those settings, which are now
the toolkit's. The toolkit's buttons then fail, e.g.
"'Scene' object has no attribute 'dental_vc_mat_name'" (reproduced in
bpy 5.0.1: old Color enabled, toolkit enabled, old Color disabled).

Restarting Blender (or disabling and enabling the toolkit) brings the
settings back. The Align panel (Setup tab) shows a warning box when an
old add-on is enabled or settings are missing.
"""
import sys

import bpy

# bl_info["name"] of the old add-ons that share names with the toolkit.
OLD_ADDON_NAMES = (
    "ABO Study Model Base",
    "Align to Occlusal Plane",
    "Light Brightness Adjuster",
    "Dental Vertex Color Renderer",
    "Export Dental Models",
    "Dental Measurement Exporter",
    "Create occlusal Plane from 3 Points",
    "Dental Render Views",
)

# Extension id of this plugin up to version 0.13.0. It has the same buttons and settings.
FIRST_NAME_ID = "ortho_toolkit"

# Scene settings of the toolkit that the old add-ons delete when disabled.
SHARED_SCENE_SETTINGS = (
    "abo_settings",
    "occlusal_align_settings",
    "dental_vc_mat_name",
    "dental_vc_attr_name",
    "dental_vc_only_selected",
    "dental_vc_roughness",
    "dental_vc_specular",
    "dental_dir",
    "dental_format",
    "dental_export_settings",
    "dental_output_dir",
)


def enabled_old_addons():
    """Names of the old add-ons that are enabled now. Cheap (no disk
    scan), so it can run in a panel's draw()."""
    found = []
    for key in bpy.context.preferences.addons.keys():
        if key.rpartition(".")[2] == FIRST_NAME_ID:      # "bl_ext.user_default.ortho_toolkit"
            found.append("Ortho Toolkit (the old name of this plugin)")
        module = sys.modules.get(key)
        name = getattr(module, "bl_info", {}).get("name")
        if name in OLD_ADDON_NAMES:
            found.append(name)
    return sorted(found)


def missing_settings():
    """Toolkit scene settings that have been deleted (by an old add-on)."""
    return [name for name in SHARED_SCENE_SETTINGS if not hasattr(bpy.types.Scene, name)]


def draw_old_addons_warning(layout):
    """Warning box at the top of the Align panel; draws nothing if all is well."""
    old = enabled_old_addons()
    missing = missing_settings()
    if not old and not missing:
        return
    box = layout.box()
    if old:
        box.label(text="Old add-on(s) enabled, they clash with OrthoStudyModel:", icon='ERROR')
        for name in old:
            box.label(text="    " + name)
        box.label(text="Remove them in Preferences > Add-ons, then restart Blender.")
    if missing:
        box.label(text="Some OrthoStudyModel settings were deleted by an old add-on.",
                  icon='ERROR')
        box.label(text="Restart Blender to get them back.")
