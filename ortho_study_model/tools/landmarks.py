# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Converting old landmark names (ur6m) to the new style (UR6_mesial).

Fix 15 (v0.5.0). Happens automatically every time a .blend file is opened,
and can be run by hand with the "Convert Old Landmark Names" button in the
Measurements panel. Only objects with an old TOOTH name are renamed, and
only if the new name is not taken yet. The file on disk changes only when
you save it.
"""
import bpy
from bpy.app.handlers import persistent

from ..core.landmark_names import renames_for
from ..blender.log import logged, report


def convert_landmark_names():
    """Rename old tooth landmarks in the open file. Returns [(old, new), ...]."""
    done = renames_for(obj.name for obj in bpy.data.objects)
    for old, new in done:
        bpy.data.objects[old].name = new
    return done


@persistent
def convert_on_load(_dummy=None):
    done = convert_landmark_names()
    if done:
        print(f"OrthoStudyModel: renamed {len(done)} landmark(s) to the new names, "
              f"e.g. {done[0][0]} -> {done[0][1]}. Save the file to keep the new names.")


class OBJECT_OT_convert_landmark_names(bpy.types.Operator):
    """Rename old tooth landmarks (ur6m, lr1o, ...) to the new names (UR6_mesial, ...)"""
    bl_idname = "object.convert_landmark_names"
    bl_label = "Convert Old Landmark Names"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        done = convert_landmark_names()
        if done:
            report(self, {'INFO'}, f"Renamed {len(done)} landmark(s), e.g. "
                                   f"{done[0][0]} -> {done[0][1]}.")
        else:
            report(self, {'INFO'}, "No old landmark names found.")
        return {'FINISHED'}


def register():
    bpy.utils.register_class(OBJECT_OT_convert_landmark_names)
    bpy.app.handlers.load_post.append(convert_on_load)


def unregister():
    if convert_on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(convert_on_load)
    bpy.utils.unregister_class(OBJECT_OT_convert_landmark_names)
