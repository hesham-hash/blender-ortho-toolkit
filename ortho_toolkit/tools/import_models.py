# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Import Models: the first step of a case.

Imports the upper and lower scans (STL, PLY or OBJ) with their original
names (the file name) into the collection "Models", as in typical case
files (the bases go in "Models with Bases", tools/abo_base). The imported casts are also filled in as the
Base tool's Maxilla / Mandible and the Points' Upper / Lower Cast, when
those are still empty, and the first one as the Trim Models panel's Model.

Uses Blender's own importers (bpy.ops.wm.stl_import / ply_import /
obj_import, checked in bpy 5.0.1). The scans are not moved or changed.
"""
import os

import bpy

from ..core.landmark_setup import MODELS_COLLECTION
from ..blender.ui import ORDER, TAB
from ..blender.log import logged, report
from ..blender.snapping import snap_to_face_once
from .landmark_setup import get_collection
from .units import set_scene_units_mm

IMPORTERS = {
    ".stl": "stl_import",
    ".ply": "ply_import",
    ".obj": "obj_import",
}


def import_scan(context, filepath, jaw):
    """Import one file into the Models collection.
    Returns the new mesh objects. Raises ValueError for a bad file."""
    path = bpy.path.abspath(filepath)
    ext = os.path.splitext(path)[1].lower()
    if ext not in IMPORTERS:
        raise ValueError(f"{os.path.basename(path)}: only STL, PLY or OBJ files can be imported.")
    if not os.path.isfile(path):
        raise ValueError(f"File not found: {path}")

    name = os.path.splitext(os.path.basename(path))[0]
    if name in bpy.data.objects:
        raise ValueError(f"'{name}' is already in this file. Delete it first to import it again.")

    before = set(bpy.data.objects)
    getattr(bpy.ops.wm, IMPORTERS[ext])(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    if not new:
        raise ValueError(f"{os.path.basename(path)}: nothing was imported.")

    target = get_collection(context, MODELS_COLLECTION)
    for obj in new:
        for coll in list(obj.users_collection):
            coll.objects.unlink(obj)
        target.objects.link(obj)
    return [o for o in new if o.type == 'MESH']


def fill_in_casts(scene, jaw, obj):
    """Use the imported cast in the Base and Points settings, if they are empty."""
    abo = getattr(scene, "abo_settings", None)
    if abo is not None:
        if jaw == "upper" and abo.maxilla is None:
            abo.maxilla = obj
        if jaw == "lower" and abo.mandible is None:
            abo.mandible = obj
    points = getattr(scene, "ortho_landmark_setup", None)
    if points is not None:
        if jaw == "upper" and points.upper_cast is None:
            points.upper_cast = obj
        if jaw == "lower" and points.lower_cast is None:
            points.lower_cast = obj
    # Trim Models works on one scan at a time: start with the first one imported.
    trim = getattr(scene, "ortho_trim", None)
    if trim is not None and trim.model is None:
        trim.model = obj


class ORTHO_OT_ImportModels(bpy.types.Operator):
    """Import the upper and lower scans, with their file names, into the Models collection"""
    bl_idname = "ortho.import_models"
    bl_label = "Import Models"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        s = context.scene.ortho_import
        files = [(jaw, path) for jaw, path in (("upper", s.upper_path), ("lower", s.lower_path))
                 if path]
        if not files:
            report(self, {'ERROR'}, "Choose the upper and/or lower model file first.")
            return {'CANCELLED'}
        imported = []
        for jaw, path in files:
            try:
                meshes = import_scan(context, path, jaw)
            except ValueError as e:
                report(self, {'ERROR'}, str(e))
                return {'CANCELLED'}
            if meshes:
                fill_in_casts(context.scene, jaw, meshes[0])
            imported += [o.name for o in meshes]
        snap_to_face_once(context.scene)
        report(self, {'INFO'}, "Imported: " + ", ".join(imported))
        return {'FINISHED'}


# ---------------------------------------------------------------- new empty file
# v0.12.1: Blender's own File > New with "empty" on (no
# cube, camera or light), then the scene set to 1 unit = 1 mm.
# Blender loads the file AFTER this operator has finished (and only if the
# person does not cancel Blender's unsaved-changes question), so the units
# are set by a one-time load handler. That handler removes itself at the next
# file load, whatever is loaded, and only changes a file that is new
# (never saved) and empty, so opening a real case never changes its units.
@bpy.app.handlers.persistent
def _units_after_new_empty_file(*_args):
    remove_new_file_handler()
    if bpy.data.filepath == "" and len(bpy.data.objects) == 0:
        for scene in bpy.data.scenes:
            set_scene_units_mm(scene)
            snap_to_face_once(scene)


def remove_new_file_handler():
    if _units_after_new_empty_file in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_units_after_new_empty_file)


class ORTHO_OT_NewEmptyFile(bpy.types.Operator):
    """Start a new, completely empty Blender file (no cube, camera or light), \
with 1 unit = 1 mm. Blender asks first if the current file has unsaved changes"""
    bl_idname = "ortho.new_empty_file"
    bl_label = "New Empty File"

    def invoke(self, context, event):
        return self.run('INVOKE_DEFAULT')       # Blender's unsaved-changes question

    def execute(self, context):
        return self.run('EXEC_DEFAULT')         # scripts / tests: no question

    def run(self, call_context):
        remove_new_file_handler()
        bpy.app.handlers.load_post.append(_units_after_new_empty_file)
        # Nothing may use `self` or `context` after this call: the file is replaced.
        bpy.ops.wm.read_homefile(call_context, use_empty=True)
        return {'FINISHED'}


class OrthoImportSettings(bpy.types.PropertyGroup):
    upper_path: bpy.props.StringProperty(
        name="Upper Model", subtype='FILE_PATH',
        description="Upper scan (STL, PLY or OBJ). Its file name becomes the object's name",
    )
    lower_path: bpy.props.StringProperty(
        name="Lower Model", subtype='FILE_PATH',
        description="Lower scan (STL, PLY or OBJ). Its file name becomes the object's name",
    )


class VIEW3D_PT_ImportModels(bpy.types.Panel):
    bl_label = "Import Models"
    bl_idname = "VIEW3D_PT_import_models"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = TAB["import_models"]
    bl_order = ORDER["import_models"]

    def draw(self, context):
        layout = self.layout
        s = context.scene.ortho_import
        layout.operator("ortho.new_empty_file", icon='FILE_NEW')     # v0.12.1
        layout.separator()
        layout.prop(s, "upper_path")
        layout.prop(s, "lower_path")
        layout.operator("ortho.import_models", icon='IMPORT')


classes = (
    ORTHO_OT_NewEmptyFile,
    OrthoImportSettings,
    ORTHO_OT_ImportModels,
    VIEW3D_PT_ImportModels,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ortho_import = bpy.props.PointerProperty(type=OrthoImportSettings)


def unregister():
    remove_new_file_handler()
    del bpy.types.Scene.ortho_import
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
