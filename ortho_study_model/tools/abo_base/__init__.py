# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""ABO Study Model Base tool (the only tool split into several files,
because the old abo_base.py was 1169 lines).

  ui.py          settings, operators, panel, alignment check
  build.py       bmesh steps: clean scan, blend surface, walls, underside, text
  base_color.py  base colours and materials
  core/abo_footprint.py  pure 2D outline maths (no bpy)
"""
from .ui import register, unregister  # noqa: F401
