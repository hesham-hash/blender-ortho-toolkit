# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Export Dental Models.

Exports UpperBase / LowerBase to upper / lower .stl or .ply in a folder.
Pure bpy, so nothing moved to core/.

Class names, bl_idname and property names are the same as the old
export_models.py, so existing .blend files keep their settings.
"""
import os
import bpy
from ..blender.ui import ORDER, TAB
from ..blender.log import logged, report
from ..blender.preferences import SAVE_FIRST, unsaved_relative

MODELS = (("LowerBase", "lower"), ("UpperBase", "upper"))


class DENTAL_OT_export(bpy.types.Operator):
    bl_idname = "dental.export_models"
    bl_label = "Export Models"

    @logged
    def execute(self, context):
        s = context.scene
        ext = s.dental_format
        if unsaved_relative(s.dental_dir):
            report(self, {'ERROR'}, SAVE_FIRST)
            return {'CANCELLED'}
        folder = bpy.path.abspath(s.dental_dir)
        os.makedirs(folder, exist_ok=True)

        objs = []
        for obj_name, _ in MODELS:
            obj = s.objects.get(obj_name)
            if obj is None:
                report(self, {'ERROR'}, f"Object '{obj_name}' not found")
                return {'CANCELLED'}
            objs.append(obj)

        if context.object and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')

        old_sel = list(context.selected_objects)
        old_active = context.view_layer.objects.active

        try:
            for obj, (_, out_name) in zip(objs, MODELS):
                bpy.ops.object.select_all(action='DESELECT')
                obj.select_set(True)
                context.view_layer.objects.active = obj
                path = os.path.join(folder, f"{out_name}.{ext}")
                if ext == 'stl':
                    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True)
                else:
                    bpy.ops.wm.ply_export(filepath=path, export_selected_objects=True)
        finally:
            bpy.ops.object.select_all(action='DESELECT')
            for o in old_sel:
                o.select_set(True)
            context.view_layer.objects.active = old_active

        report(self, {'INFO'}, f"Exported lower/upper as .{ext} to {folder}")
        return {'FINISHED'}


class DENTAL_PT_panel(bpy.types.Panel):
    bl_label = "Export Models"
    bl_idname = "DENTAL_PT_export"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = TAB["export_models"]
    bl_order = ORDER["export_models"]
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        s = context.scene
        col = self.layout.column()
        col.prop(s, "dental_dir")
        col.prop(s, "dental_format")
        col.operator("dental.export_models", icon='EXPORT')


def register():
    bpy.types.Scene.dental_dir = bpy.props.StringProperty(
        name="Folder", subtype='DIR_PATH', default="//")
    bpy.types.Scene.dental_format = bpy.props.EnumProperty(
        name="Format",
        items=[('stl', "STL", ""), ('ply', "PLY", "")],
        default='stl')
    bpy.utils.register_class(DENTAL_OT_export)
    bpy.utils.register_class(DENTAL_PT_panel)


def unregister():
    bpy.utils.unregister_class(DENTAL_PT_panel)
    bpy.utils.unregister_class(DENTAL_OT_export)
    del bpy.types.Scene.dental_format
    del bpy.types.Scene.dental_dir
