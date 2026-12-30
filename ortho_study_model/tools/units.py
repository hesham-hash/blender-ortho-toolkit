# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Set the scene to 1 unit = 1 mm (v0.8.0).

A button at the top of the Align panel (the start of the workflow). It only
changes how Blender SHOWS lengths: Unit System Metric, Unit Scale 0.001,
Length Millimeters. No object moves and no number changes: coordinates,
measurements, exported STL/PLY files and renders are identical before and
after (checked in Blender 5.0.1). The units warning (A3) stays for files
that are not set this way.
"""
import bpy

from ..blender.log import logged, report
from ..core.units import MM_UNIT_SCALE, unit_settings_problem


def set_scene_units_mm(scene):
    units = scene.unit_settings
    units.system = 'METRIC'
    units.scale_length = MM_UNIT_SCALE
    units.length_unit = 'MILLIMETERS'


def scene_units_ok(scene):
    units = scene.unit_settings
    return unit_settings_problem(units.system, units.scale_length) == ""


class ORTHO_OT_SetSceneUnitsMM(bpy.types.Operator):
    """Make Blender show 1 unit as 1 mm (Metric, Unit Scale 0.001, Millimeters). \
Nothing moves and no value changes"""
    bl_idname = "ortho.set_scene_units_mm"
    bl_label = "Set Scene Units to mm"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        set_scene_units_mm(context.scene)
        report(self, {'INFO'}, "Scene units set: 1 unit = 1 mm.")
        return {'FINISHED'}


def draw_units_row(layout, scene):
    """The units line drawn at the top of the Align panel."""
    if scene_units_ok(scene):
        layout.label(text="Scene units: 1 unit = 1 mm", icon='CHECKMARK')
    else:
        layout.operator("ortho.set_scene_units_mm", icon='ERROR')


def register():
    bpy.utils.register_class(ORTHO_OT_SetSceneUnitsMM)


def unregister():
    bpy.utils.unregister_class(ORTHO_OT_SetSceneUnitsMM)
