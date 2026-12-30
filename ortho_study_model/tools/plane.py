# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Create Occlusal Plane.

Adds a red, semi-transparent disc through the three occlusalplane.*
landmarks. The disc maths (centre, radius, rotation) lives in
core/plane.py.

Class names and bl_idname are the same as the old plane.py.
"""
import bpy

from ..core.plane import disc_from_three_points
from ..blender.scene import get_world_location, remove_object_and_data
from ..blender.ui import ORDER, TAB
from ..blender.log import logged, report


def add_material(obj, name="OcclusalPlane_Mat", color=(1, 0, 0, 0.5)):
    """Assigns a colored material to the object.
    color is RGBA with values 0-1.

    Fix 18 (v0.5.0): no longer sets Material.use_nodes (deprecated in
    Blender 5.0, removed in 6.0). In 5.0 every material has a node tree.
    NOTE: blend_method is the old name of surface_render_method; still
    works in 5.0, kept.
    """
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)

    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        # Set color (use only RGB here)
        bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1)
        # Set transparency
        bsdf.inputs["Alpha"].default_value = color[3]

    # Enable transparency in Eevee/Cycles
    mat.blend_method = 'BLEND'

    # Assign to object
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def create_circle_plane_from_points(a_name, b_name, c_name, radius=0.0):
    """Adds the disc. Landmarks are read in world coordinates.
    Raises KeyError (missing landmark) or ValueError (collinear landmarks);
    fix 12, v0.5.0: before, both only printed to the system console."""
    bpy.context.view_layer.update()   # make sure matrix_world is up to date
    a = get_world_location(a_name)
    b = get_world_location(b_name)
    c = get_world_location(c_name)

    center, radius, rotation = disc_from_three_points(a, b, c, radius)

    # Replace the disc from an earlier run (fix 11, v0.5.0): before, every run
    # added another copy (Occlusal_Plane.001, .002, ...).
    for obj in list(bpy.data.objects):
        if obj.type == 'MESH' and (obj.name == "Occlusal_Plane"
                                   or obj.name.startswith("Occlusal_Plane.")):
            remove_object_and_data(obj)

    bpy.ops.mesh.primitive_circle_add(
        vertices=64,
        radius=radius,
        fill_type='NGON',
        location=center
    )
    circle_obj = bpy.context.active_object
    circle_obj.name = "Occlusal_Plane"
    add_material(circle_obj, color=(1, 0, 0, 0.5))
    if rotation is not None:
        circle_obj.rotation_euler = rotation



# ----------------------------
# Operator
# ----------------------------
class OcclusalPlaneSettings(bpy.types.PropertyGroup):
    radius: bpy.props.FloatProperty(
        name="Radius (mm)", default=0.0, min=0.0, soft_max=100.0,
        description="Disc radius. 0 = automatic: the longest side of the landmark triangle",
    )


class OBJECT_OT_create_demo_plane(bpy.types.Operator):
    bl_idname = "object.create_demo_plane"
    bl_label = "Create Occlusal Plane"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        try:
            create_circle_plane_from_points(
                "occlusalplane.anterior",
                "occlusalplane.right.posterior",
                "occlusalplane.left.posterior",
                context.scene.occlusal_plane_settings.radius,
            )
        except (KeyError, ValueError) as e:
            report(self, {'ERROR'}, str(e).strip('"'))
            return {'CANCELLED'}
        report(self, {'INFO'}, "Created the occlusal plane through the three landmarks.")
        return {'FINISHED'}


# ----------------------------
# UI Panel
# ----------------------------
class VIEW3D_PT_demo_plane_panel(bpy.types.Panel):
    bl_label = "Occlusal Plane"
    bl_idname = "VIEW3D_PT_demo_plane_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = TAB["plane"]
    bl_order = ORDER["plane"]
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.prop(context.scene.occlusal_plane_settings, "radius")
        layout.operator("object.create_demo_plane")


# ----------------------------
# Registration
# ----------------------------
classes = (
    OcclusalPlaneSettings,
    OBJECT_OT_create_demo_plane,
    VIEW3D_PT_demo_plane_panel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.occlusal_plane_settings = bpy.props.PointerProperty(type=OcclusalPlaneSettings)


def unregister():
    del bpy.types.Scene.occlusal_plane_settings
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
