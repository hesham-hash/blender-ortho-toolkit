# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""A temporary copy of a model, cut by a plane, for a photo of its section.

The model itself is never changed. The copy is removed after rendering.
"""
import bmesh
import bpy

from ..core.section_outline import closed_loops, solid_loops

SECTION_COLOR = (0.16, 0.24, 0.34, 1.0)     # cut surface (linear RGB), unlike plaster or gingiva


def _section_material():
    material = bpy.data.materials.new("ortho_section")
    material.use_nodes = True
    shader = next(n for n in material.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs["Base Color"].default_value = SECTION_COLOR
    shader.inputs["Roughness"].default_value = 1.0
    return material


def _pairs(edges):
    return [(e.verts[0].index, e.verts[1].index) for e in edges]


def _solid_border(bm, edges):
    """The edges around the cut, as if the base were solid. The flat bottom
    of a hollow base gets a new edge."""
    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    points = {v.index: (v.co.x, v.co.z) for e in edges for v in e.verts}
    border = []
    for loop in solid_loops(closed_loops(_pairs(edges)), points):
        for a, b in zip(loop, loop[1:] + loop[:1]):
            ends = bm.verts[a], bm.verts[b]
            border.append(bm.edges.get(ends) or bm.edges.new(ends))
    return border


def _open_edges(edges):
    """The edges of the cut that are not part of a closed loop."""
    closed = {frozenset(pair) for loop in closed_loops(_pairs(edges))
              for pair in zip(loop, loop[1:] + loop[:1])}
    return [e for e, pair in zip(edges, _pairs(edges)) if frozenset(pair) not in closed]


def cut_model(context, name, point, normal):
    """Copy the model `name`, cut the copy at the plane (point, normal) in
    world coordinates and remove the part on the side of the normal.
    The cut of a model with a base is filled as if the base were solid, also
    when it is hollow, so every base looks the same. A scan without a base is
    open, so there it stays open.

    Returns (object, outline): outline = [(start, end), ...] in world
    coordinates. (None, []) if there is no such model or the plane misses it."""
    model = bpy.data.objects.get(name)
    if model is None or model.type != 'MESH':
        return None, []
    evaluated = model.evaluated_get(context.evaluated_depsgraph_get())
    mesh = bpy.data.meshes.new_from_object(evaluated)
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.transform(model.matrix_world)
        cut = bmesh.ops.bisect_plane(
            bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5,
            plane_co=point, plane_no=normal, clear_outer=True)["geom_cut"]
        edges = [item for item in cut if isinstance(item, bmesh.types.BMEdge)]
        if not edges or not bm.faces:
            bpy.data.meshes.remove(mesh)
            return None, []
        border = _solid_border(bm, edges)
        outline = [(e.verts[0].co.copy(), e.verts[1].co.copy()) for e in border + _open_edges(edges)]
        if border:
            filled = bmesh.ops.triangle_fill(bm, edges=border, normal=normal, use_beauty=False)["geom"]
            for face in filled:
                if isinstance(face, bmesh.types.BMFace):
                    face.material_index = max(len(mesh.materials), 1)
                    face.smooth = False
        bm.to_mesh(mesh)
    finally:
        bm.free()
    if not mesh.materials:
        mesh.materials.append(None)         # the model has no material: keep its look
    mesh.materials.append(_section_material())
    copy = bpy.data.objects.new("ortho_section", mesh)
    context.scene.collection.objects.link(copy)
    return copy, outline


def remove_cut_model(copy):
    """Remove what cut_model made (None: nothing to do)."""
    if copy is None:
        return
    mesh, material = copy.data, copy.data.materials[-1]
    bpy.data.objects.remove(copy)
    bpy.data.meshes.remove(mesh)
    bpy.data.materials.remove(material)
