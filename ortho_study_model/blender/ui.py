# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Where the panels go in the sidebar (N panel).

v0.11.0: the panels are spread over five tabs, one per step of finishing
a case (requested: one long "Ortho" tab was slow to search):

  Setup     Import Models (v0.12.1), units, old landmark names, Align, Occlusal Plane
  Base      Base (ABO), Export Models
  Render    Brightness, Color, Render (+ Board)
  Analysis  Measurements (+ Viewport Overlay)
  Stages    Case (Stages)

History: before v0.5.0 the tabs were Alignment, Occlusal Grids, Rendering
and Export; fix 17 (v0.5.0) put everything in one "Ortho" tab.

Only the tabs, the panel titles and their order changed. Operator names
(bl_idname) and the settings stored in the scene keep their old names, so
old .blend files, keymaps and scripts keep working.

A panel uses:  bl_category = TAB["<tool>"]  and  bl_order = ORDER["<tool>"]
"""
SETUP = "Setup"
BASE = "Base"
RENDER = "Render"
ANALYSIS = "Analysis"
STAGES = "Stages"

# Sidebar tab of each tool's panel.
TAB = {
    "import_models": SETUP,
    "trim_models": SETUP,
    "align": SETUP,
    "plane": SETUP,
    "abo_base": BASE,
    "export_models": BASE,
    "brightness": RENDER,
    "color": RENDER,
    "render": RENDER,
    "measurements": ANALYSIS,
    "case": STAGES,
}

# Panel order, top to bottom. Blender sorts panels by bl_order and shows the
# tabs in the order their first panel appears, so the numbers keep counting
# up across the tabs (Setup first, Stages last).
ORDER = {
    "import_models": 0,
    "trim_models": 1,
    "align": 2,
    "plane": 3,
    "abo_base": 4,
    "export_models": 5,
    "brightness": 6,
    "color": 7,
    "render": 8,
    "measurements": 9,
    "case": 10,
}
