# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Light Brightness.

Scales the energy of every light by x1.05 or /1.05. Pure bpy, so
nothing moved to core/.

Class names and bl_idname are the same as the old brightness.py.

Each light datablock is scaled once, even if several light objects share
it (fix 12, v0.5.0: before, a shared one was scaled once per object).
"""
import bpy
from ..blender.ui import ORDER, TAB
from ..blender.log import logged, report


STEP_FACTOR = 1.05
INVERSE_STEP_FACTOR = 1.0 / STEP_FACTOR


def iter_lights():
    """Yield each light datablock used by objects in the current blend file,
    once (a datablock shared by several light objects is yielded once)."""
    seen = set()
    for obj in bpy.data.objects:
        if obj.type == 'LIGHT' and obj.data is not None and obj.data.name not in seen:
            seen.add(obj.data.name)
            yield obj.data


class LIGHT_OT_increase_brightness(bpy.types.Operator):
    bl_idname = "light.increase_brightness_5pct"
    bl_label = "Increase Lights 5%"
    bl_description = "Increase the energy of all lights by 5%"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        count = 0
        for light in iter_lights():
            light.energy *= STEP_FACTOR
            count += 1

        report(self, {'INFO'}, f"Increased brightness of {count} light(s) by 5%.")
        return {'FINISHED'}


class LIGHT_OT_decrease_brightness(bpy.types.Operator):
    bl_idname = "light.decrease_brightness_5pct"
    bl_label = "Decrease Lights 5%"
    bl_description = "Decrease the energy of all lights by 5%"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        count = 0
        for light in iter_lights():
            light.energy *= INVERSE_STEP_FACTOR
            if light.energy < 0.0:
                light.energy = 0.0
            count += 1

        report(self, {'INFO'}, f"Decreased brightness of {count} light(s) by 5%.")
        return {'FINISHED'}


class LIGHT_PT_brightness_panel(bpy.types.Panel):
    bl_label = "Brightness"
    bl_idname = "LIGHT_PT_brightness_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = TAB["brightness"]
    bl_order = ORDER["brightness"]

    def draw(self, context):
        layout = self.layout
        layout.operator("light.increase_brightness_5pct", icon='LIGHT_SUN')
        layout.operator("light.decrease_brightness_5pct", icon='LIGHT_DATA')


classes = (
    LIGHT_OT_increase_brightness,
    LIGHT_OT_decrease_brightness,
    LIGHT_PT_brightness_panel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
