# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Dental Vertex Color.

Creates (or updates) a Principled BSDF material that reads the scan's
colour attribute and assigns it to mesh objects. Pure bpy, so nothing
moved to core/.

Class names, bl_idname and property names are the same as the old
color.py, so existing .blend files keep their settings.

Fix 18 (v0.5.0): no longer sets Material.use_nodes (deprecated in Blender
5.0, removed in 6.0). In 5.0 every material already has a node tree.
Fix 13 (v0.5.0):
- Only meshes that HAVE the chosen colour attribute (the scans, and bases
  built from them) get the material. Before, with "Only Selected" off,
  slot 0 of every mesh was replaced (planes and other objects too).
- A material with the chosen name that this tool did not make is never
  overwritten (before, all its nodes were deleted and rebuilt).
"""
import bpy
from ..blender.ui import ORDER, TAB
from ..blender.log import logged, report

# Custom property set on materials made by this tool. It is saved in .blend files, so it keeps
# the plugin's first name (Ortho Toolkit): never change it.
MADE_BY_TOOL = "ortho_toolkit_vertex_color"


def is_tool_material(mat):
    """True if `mat` was made by this tool: marked by v0.5.0 or later, or
    exactly the three nodes the old plugin built (output, Principled BSDF,
    attribute), so materials from old .blend files are still updated."""
    if mat.get(MADE_BY_TOOL):
        return True
    if mat.node_tree is None:
        return False
    kinds = sorted(n.bl_idname for n in mat.node_tree.nodes)
    return kinds == ["ShaderNodeAttribute", "ShaderNodeBsdfPrincipled", "ShaderNodeOutputMaterial"]


def has_color_attribute(obj, attr_name):
    return obj.type == 'MESH' and attr_name in obj.data.attributes


def make_vertex_color_material(
    mat_name="PLY_VertexColor_Mat",
    attr_name="Col",
    roughness=0.5,
    specular=0.5,
):
    """
    Create or update a material that reads the mesh color attribute
    and feeds it into a Principled BSDF.
    """
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(mat_name)
    elif not is_tool_material(mat):
        raise ValueError(f"A material called '{mat_name}' already exists and was not made "
                         f"by this tool. Choose another Material Name.")
    mat[MADE_BY_TOOL] = True

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type="ShaderNodeOutputMaterial")
    output.location = (350, 0)

    principled = nodes.new(type="ShaderNodeBsdfPrincipled")
    principled.location = (80, 0)
    principled.inputs["Roughness"].default_value = roughness

    if "Specular IOR Level" in principled.inputs:
        principled.inputs["Specular IOR Level"].default_value = specular
    elif "Specular" in principled.inputs:
        principled.inputs["Specular"].default_value = specular    

    color_attr = nodes.new(type="ShaderNodeAttribute")
    color_attr.location = (-260, 0)
    color_attr.attribute_name = attr_name

    links.new(color_attr.outputs["Color"], principled.inputs["Base Color"])
    links.new(principled.outputs["BSDF"], output.inputs["Surface"])

    return mat


def assign_material_to_meshes(material, attr_name, only_selected=False):
    """
    Assign the material to the mesh objects (all, or only the selected ones)
    that have the colour attribute `attr_name`.
    Returns (assigned, skipped): skipped = meshes without that attribute.
    """
    objects = bpy.context.selected_objects if only_selected else bpy.context.scene.objects

    count = 0
    skipped = 0
    for obj in objects:
        if obj.type != 'MESH':
            continue
        if not has_color_attribute(obj, attr_name):
            skipped += 1
            continue

        if obj.data.materials:
            obj.data.materials[0] = material
        else:
            obj.data.materials.append(material)

        count += 1

    return count, skipped


class DENTAL_OT_apply_vertex_color_material(bpy.types.Operator):
    bl_idname = "dental.apply_vertex_color_material"
    bl_label = "Apply Principled Color Material"
    bl_description = "Create/update a Principled BSDF material that reads the scan color attribute and assign it to mesh objects"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        scene = context.scene

        try:
            material = make_vertex_color_material(
                mat_name=scene.dental_vc_mat_name,
                attr_name=scene.dental_vc_attr_name,
                roughness=scene.dental_vc_roughness,
                specular=scene.dental_vc_specular,
            )
        except ValueError as e:
            report(self, {'ERROR'}, str(e))
            return {'CANCELLED'}

        count, skipped = assign_material_to_meshes(
            material=material,
            attr_name=scene.dental_vc_attr_name,
            only_selected=scene.dental_vc_only_selected,
        )

        message = f"Applied material to {count} mesh object(s)."
        if skipped:
            message += (f" Skipped {skipped} without the colour attribute "
                        f"'{scene.dental_vc_attr_name}'.")
        report(self, {'INFO'}, message)
        return {'FINISHED'}


class DENTAL_PT_vertex_color_panel(bpy.types.Panel):
    bl_label = "Color"
    bl_idname = "DENTAL_PT_vertex_color_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = TAB["color"]
    bl_order = ORDER["color"]

    def draw(self, context):
        layout = self.layout
        scene = context.scene

        layout.prop(scene, "dental_vc_mat_name")
        layout.prop(scene, "dental_vc_attr_name")
        layout.prop(scene, "dental_vc_only_selected")
        layout.prop(scene, "dental_vc_roughness")
        layout.prop(scene, "dental_vc_specular")
        layout.operator("dental.apply_vertex_color_material", icon='MATERIAL')


classes = (
    DENTAL_OT_apply_vertex_color_material,
    DENTAL_PT_vertex_color_panel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    bpy.types.Scene.dental_vc_mat_name = bpy.props.StringProperty(
        name="Material Name",
        default="PLY_VertexColor_Mat",
    )
    bpy.types.Scene.dental_vc_attr_name = bpy.props.StringProperty(
        name="Color Attribute",
        default="Col",
        description="Use the exact color attribute name from the imported PLY",
    )
    bpy.types.Scene.dental_vc_only_selected = bpy.props.BoolProperty(
        name="Only Selected",
        default=False,
        description="Assign the material only to selected mesh objects",
    )
    bpy.types.Scene.dental_vc_roughness = bpy.props.FloatProperty(
        name="Roughness",
        default=0.5,
        min=0.0,
        max=1.0,
        description="Higher values make the surface look more matte",
    )
    bpy.types.Scene.dental_vc_specular = bpy.props.FloatProperty(
        name="Specular",
        default=0.5,
        min=0.0,
        max=1.0,
        description="Specular reflectance for the Principled shader",
    )


def unregister():
    del bpy.types.Scene.dental_vc_specular
    del bpy.types.Scene.dental_vc_roughness
    del bpy.types.Scene.dental_vc_only_selected
    del bpy.types.Scene.dental_vc_attr_name
    del bpy.types.Scene.dental_vc_mat_name

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
