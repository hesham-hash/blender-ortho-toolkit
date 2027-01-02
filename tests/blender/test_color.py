# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Dental Vertex Color.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_color.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402  (bpy first: with the PyPI bpy module, bmesh/mathutils need it)

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import add_cube

load_new()

from ortho_study_model.tools.color import is_tool_material  # noqa: E402


def cast(name):
    obj = add_cube(name)
    obj.data.color_attributes.new("Col", 'BYTE_COLOR', 'POINT')
    return obj


def test_material_reads_the_colour_attribute():
    empty_scene()
    cast("UpperBase")
    bpy.context.scene.dental_vc_attr_name = "Col"
    bpy.ops.dental.apply_vertex_color_material()
    mat = bpy.data.objects["UpperBase"].data.materials[0]
    assert mat.name == "PLY_VertexColor_Mat"
    attr = next(n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeAttribute")
    assert attr.attribute_name == "Col"
    link = attr.outputs["Color"].links[0]
    assert link.to_node.bl_idname == "ShaderNodeBsdfPrincipled" and link.to_socket.name == "Base Color"


def test_only_selected():
    empty_scene()
    cast("UpperBase")
    cast("LowerBase")
    for o in bpy.data.objects:
        o.select_set(o.name == "LowerBase")
    bpy.context.scene.dental_vc_only_selected = True
    bpy.ops.dental.apply_vertex_color_material()
    assert len(bpy.data.objects["UpperBase"].data.materials) == 0
    assert len(bpy.data.objects["LowerBase"].data.materials) == 1


def test_only_meshes_with_the_colour_attribute():
    # Fix 13 (v0.5.0): the plane / other meshes keep their material.
    empty_scene()
    cast("UpperBase")
    plane = add_cube("Occlusal_Plane")
    red = bpy.data.materials.new("OcclusalPlane_Mat")
    plane.data.materials.append(red)
    bpy.context.scene.dental_vc_only_selected = False
    bpy.ops.dental.apply_vertex_color_material()
    assert plane.data.materials[0] == red
    assert bpy.data.objects["UpperBase"].data.materials[0].name == "PLY_VertexColor_Mat"


def test_never_overwrites_someone_elses_material():
    # Fix 13 (v0.5.0): a hand-made material with the same name is left alone.
    empty_scene()
    cast("UpperBase")
    mine = bpy.data.materials.new("PLY_VertexColor_Mat")
    mine.node_tree.nodes.new("ShaderNodeTexNoise")
    nodes_before = len(mine.node_tree.nodes)
    try:
        bpy.ops.dental.apply_vertex_color_material()
    except RuntimeError as e:
        assert "already exists" in str(e)
    assert len(mine.node_tree.nodes) == nodes_before
    assert len(bpy.data.objects["UpperBase"].data.materials) == 0



def test_a_material_made_under_the_first_name_of_the_plugin_is_recognised():
    # Files from Ortho Toolkit (up to version 0.13.0) hold this mark.
    mat = bpy.data.materials.new("made_by_an_older_version")
    mat.use_nodes = True
    mat.node_tree.nodes.new("ShaderNodeMath")       # so that only the mark can tell
    assert not is_tool_material(mat)
    mat["ortho_toolkit_vertex_color"] = True
    assert is_tool_material(mat)


run_tests(globals())
