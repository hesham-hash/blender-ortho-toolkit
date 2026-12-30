# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Align to Occlusal Plane.

Moves the selected objects (and the four landmarks) so the occlusal plane
becomes the XY plane, upper toward +Z, anterior toward +Y, and the world
origin sits on the midline, on the occlusal plane, halfway between the
front and the back of the selected casts (fix 1, v0.5.0).

Class names, bl_idname and property names are the same as the old align.py,
so existing .blend files keep their settings.
"""
import bpy
import numpy as np

from ..core.occlusal_frame import (
    build_alignment_matrix,
    check_sides,
    compute_occlusal_frame,
    origin_at_middle,
)
from ..blender.placed_points import mark_again, not_placed
from ..blender.scene import get_world_location
from ..blender.ui import ORDER, TAB
from ..blender.log import logged, report
from .units import draw_units_row
from ..blender.old_addons import draw_old_addons_warning
from .landmark_setup import draw_align_button, names_not_placed


# ----------------------------
# Moving objects
# ----------------------------
def mesh_world_points(objects):
    """All vertices of the mesh objects in `objects`, in world coordinates,
    as an (N, 3) numpy array (empty if there are none)."""
    arrays = []
    for obj in objects:
        if obj.type != 'MESH' or len(obj.data.vertices) == 0:
            continue
        co = np.empty(len(obj.data.vertices) * 3)
        obj.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        m = np.array(obj.matrix_world)
        arrays.append(co @ m[:3, :3].T + m[:3, 3])
    return np.vstack(arrays) if arrays else np.empty((0, 3))


def align_objects(objects, anterior_name, right_post_name, left_post_name, superior_name):
    """Returns True if the origin was put in the middle of the selected
    casts, False if no mesh was selected (landmark origin used instead)."""
    names = (anterior_name, right_post_name, left_post_name, superior_name)
    a, r, l, s = (get_world_location(n) for n in names)

    origin, x_axis, y_axis, z_axis = compute_occlusal_frame(a, r, l, s)
    points = mesh_world_points(objects)
    centred = len(points) > 0
    if centred:
        origin = origin_at_middle(origin, y_axis, points)
    transform = build_alignment_matrix(origin, x_axis, y_axis, z_axis)

    # Check r/l sides before touching anything
    check_sides(transform, r, l)

    waiting = not_placed()       # suggested points: Align does not count as placing them

    # Move the models and the landmarks (so re-running is stable)
    to_move = set(objects) | {bpy.data.objects[n] for n in names}

    # skip children of anything already being moved (they follow their parent)
    def has_moved_ancestor(o):
        p = o.parent
        while p:
            if p in to_move:
                return True
            p = p.parent
        return False

    for obj in [o for o in to_move if not has_moved_ancestor(o)]:
        obj.matrix_world = transform @ obj.matrix_world
    bpy.context.view_layer.update()
    for obj in waiting:
        mark_again(obj)

    # Self-test printout (Window > Toggle System Console)
    a = get_world_location(anterior_name)
    s = get_world_location(superior_name)
    r = get_world_location(right_post_name)
    l = get_world_location(left_post_name)
    print(f"a=({a.x:.3f},{a.y:.3f},{a.z:.3f}) s=({s.x:.3f},{s.y:.3f},{s.z:.3f})")
    print(f"r=({r.x:.3f},{r.y:.3f},{r.z:.3f}) l=({l.x:.3f},{l.y:.3f},{l.z:.3f})")
    return centred


# ----------------------------
# Scene properties
# ----------------------------
class OcclusalAlignSettings(bpy.types.PropertyGroup):
    anterior_name: bpy.props.StringProperty(
        name="Anterior", default="occlusalplane.anterior",
        description="Landmark at the front of the occlusal plane (becomes +Y direction)",
    )
    right_posterior_name: bpy.props.StringProperty(
        name="Right Posterior", default="occlusalplane.right.posterior",
    )
    left_posterior_name: bpy.props.StringProperty(
        name="Left Posterior", default="occlusalplane.left.posterior",
    )
    superior_name: bpy.props.StringProperty(
        name="Superior (mid-sagittal)", default="occlusalplane.superior",
        description="Landmark in the mid-sagittal plane that should end up on +Z (i.e. toward the upper model)",
    )


# ----------------------------
# Operator
# ----------------------------
class OBJECT_OT_align_to_occlusal_plane(bpy.types.Operator):
    """Rotate/move the selected objects so the occlusal plane (defined by 3
    landmarks) becomes the XY plane, upper toward +Z, frontal toward +Y"""
    bl_idname = "object.align_to_occlusal_plane"
    bl_label = "Align Selected to Occlusal Plane"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return len(context.selected_objects) > 0

    @logged
    def execute(self, context):
        s = context.scene.occlusal_align_settings
        selected = list(context.selected_objects)

        if not selected:
            report(self, {'ERROR'}, "No objects selected.")
            return {'CANCELLED'}

        names = (s.anterior_name, s.right_posterior_name, s.left_posterior_name, s.superior_name)
        waiting = names_not_placed(names)
        if waiting:
            report(self, {'ERROR'}, "Not aligned. Not placed yet: " + ", ".join(waiting)
                   + ". Move each one to its place, or confirm it if it is already right.")
            return {'CANCELLED'}

        try:
            centred = align_objects(selected, *names)
        except (KeyError, ValueError) as e:
            report(self, {'ERROR'}, str(e))
            return {'CANCELLED'}

        if not centred:
            report(self, {'WARNING'}, "No mesh selected: origin placed from the landmarks "
                                      "instead of the middle of the casts.")
        report(self, {'INFO'}, f"Aligned {len(selected)} object(s) to the occlusal plane.")
        return {'FINISHED'}


# ----------------------------
# UI Panel
# ----------------------------
class VIEW3D_PT_occlusal_align_panel(bpy.types.Panel):
    bl_label = "Align"
    bl_idname = "VIEW3D_PT_occlusal_align_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = TAB["align"]
    bl_order = ORDER["align"]

    def draw(self, context):
        layout = self.layout
        draw_old_addons_warning(layout)            # v0.12.1: old add-ons clash
        draw_units_row(layout, context.scene)      # v0.8.0: scene units first
        # v0.11.0: moved here from Measurements (Setup tab = start of a case)
        layout.operator("object.convert_landmark_names", icon='SORTALPHA')

        s = getattr(context.scene, "occlusal_align_settings", None)
        if s is None:                              # deleted by an old add-on
            return

        box = layout.box()
        box.label(text="Landmark Objects")
        box.prop(s, "anterior_name")
        box.prop(s, "right_posterior_name")
        box.prop(s, "left_posterior_name")
        box.prop(s, "superior_name")
        draw_align_button(box, context)                     # v0.12.1: new file, add the 4 points

        layout.separator()
        layout.operator("object.align_to_occlusal_plane", icon='ORIENTATION_LOCAL')

        if not context.selected_objects:
            layout.label(text="Select objects to align first.", icon='INFO')


# ----------------------------
# Registration
# ----------------------------
classes = (
    OcclusalAlignSettings,
    OBJECT_OT_align_to_occlusal_plane,
    VIEW3D_PT_occlusal_align_panel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.occlusal_align_settings = bpy.props.PointerProperty(type=OcclusalAlignSettings)


def unregister():
    del bpy.types.Scene.occlusal_align_settings
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
