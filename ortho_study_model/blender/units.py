# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Units check for the current scene (v0.6.0).

Warns only. Never changes the scene's unit settings or any value.
The rules are in core/units.py.
"""
from ..core.units import unit_problems
from .scene import get_world_location


def posterior_width(scene):
    """Distance between the Align panel's right and left posterior
    landmarks, or None if the Align settings or the landmarks are missing."""
    s = getattr(scene, "occlusal_align_settings", None)
    if s is None:
        return None
    try:
        r = get_world_location(s.right_posterior_name)
        l = get_world_location(s.left_posterior_name)
    except KeyError:
        return None
    return (r - l).length


def units_warnings(scene):
    """List of warning strings for `scene` (empty = nothing found)."""
    units = scene.unit_settings
    return unit_problems(units.system, units.scale_length, posterior_width(scene))
