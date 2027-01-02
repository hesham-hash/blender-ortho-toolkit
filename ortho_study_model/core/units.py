# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Units check (v0.6.0). No bpy.

Every tool treats 1 Blender unit as 1 mm and the report says "units: mm".
Nothing here changes a value: these functions only return warning text
("" = no problem found). Two separate checks:

1. Scene unit settings. Blender shows 1 unit as 1 mm when the Unit System
   is Metric and the Unit Scale is 0.001. Any other Unit Scale means the
   numbers Blender shows in the interface are not the numbers the toolkit
   reports. Unit System "None" has no unit, so it is not flagged.

2. Size of the model. The distance between the right and left posterior
   landmarks of the Align panel (molar region) is about 30 to 70 when the
   scan is in mm. A value far outside PLAUSIBLE_WIDTH_MM means the scan was
   probably exported or imported in another unit (e.g. metres: 0.05).
"""

MM_UNIT_SCALE = 0.001                 # Unit Scale at which 1 unit = 1 mm
PLAUSIBLE_WIDTH_MM = (10.0, 200.0)    # generous on purpose: only gross errors


def unit_settings_problem(system, scale_length):
    """Warning text if the scene's unit settings do not make 1 unit = 1 mm.
    `system` and `scale_length` are scene.unit_settings.system / .scale_length."""
    if system == "NONE":
        return ""
    if system == "IMPERIAL":
        return ("Scene Unit System is Imperial; the toolkit reports 1 unit as 1 mm "
                "(set Metric, Unit Scale 0.001)")
    if abs(scale_length - MM_UNIT_SCALE) > 1e-9:
        shown_mm = scale_length * 1000.0
        return (f"Scene Unit Scale is {scale_length:g} (Blender shows 1 unit as "
                f"{shown_mm:g} mm); the toolkit reports 1 unit as 1 mm "
                f"(Unit Scale 0.001)")
    return ""


def model_size_problem(width):
    """Warning text if `width` (distance between the right and left posterior
    landmarks, in Blender units) is implausible for a model in mm.
    `width` None = landmarks missing, nothing to check."""
    if width is None:
        return ""
    low, high = PLAUSIBLE_WIDTH_MM
    if low <= width <= high:
        return ""
    return (f"Right-left posterior landmark distance is {width:.4g} units, "
            f"expected about 30 to 70 if 1 unit = 1 mm: the scan may be in another "
            f"unit (metres, cm or micrometres)")


def unit_problems(system, scale_length, width):
    """All warnings as a list of strings (empty list = no problem found)."""
    return [p for p in (unit_settings_problem(system, scale_length),
                        model_size_problem(width)) if p]
