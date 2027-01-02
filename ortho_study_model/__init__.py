# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""OrthoStudyModel: orthodontic study model analyses for Blender.

Layout:
  core/     pure math, no bpy (tested with pytest)
  blender/  small bpy helpers shared by the tools
  tools/    one module per tool (properties, operators, panel)

To add a tool: write tools/<name>.py with register()/unregister()
and add it to TOOL_MODULES below.
"""
from .tools import (
    import_models,
    trim_models,
    units,
    landmarks,
    align,
    measurements,
    landmark_setup,
    overlay,
    case,
    comparison_views,
    plane,
    render,
    board,
    color,
    brightness,
    export_models,
    abo_base,
)

TOOL_MODULES = (
    # Registered in sidebar-tab order (v0.11.0): Setup, Base, Render, Analysis, Stages.
    import_models,   # first step of a case: the scans into the Models collection (v0.12.1)
    trim_models,     # trim the scans after importing them (v0.12.1)
    units,      # "Set Scene Units to mm" button, drawn in the Align panel (v0.8.0)
    landmarks,  # converts old landmark names (fix 15); button in the Align panel
    align,
    plane,
    abo_base,   # uses align's scene settings for its alignment check
    export_models,
    brightness,
    color,
    render,
    board,      # render board image (C3, v0.6.0); sub-panel of render
    measurements,
    landmark_setup,  # Set Up Measurement Points (v0.12.1); sub-panel of measurements
    overlay,    # measurements drawn in the viewport (B4, v0.7.0); sub-panel of measurements
    case,       # stages linked into a case file, superimposed and compared (v0.10.0)
    comparison_views,  # pictures of the compared stages; button in the case panel
)


from .blender import log, preferences


def register():
    log.register()          # log file for errors (E5, v0.6.0)
    preferences.register()
    for module in TOOL_MODULES:
        module.register()


def unregister():
    for module in reversed(TOOL_MODULES):
        module.unregister()
    preferences.unregister()
    log.unregister()
