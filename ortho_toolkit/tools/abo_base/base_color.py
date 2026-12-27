# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""ABO base: colouring the base faces (gypsum / match scan border / custom).

Moved unchanged from the old abo_base.py.

Fix 18 (v0.5.0): no longer sets Material.use_nodes (deprecated in Blender
5.0, removed in 6.0). In 5.0 every material already has a node tree.
make_material always creates a new material; the old ones are removed
when the base is regenerated (fix 11, tools/abo_base/ui.py).
"""
import numpy as np
import bpy
from mathutils.kdtree import KDTree

FADE = 8.0             # mm, distance over which the base color gradient fades


def make_material(name, color, attribute=None):
    """Simple matte material, showing either `color` or a color attribute."""
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    shader = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = 0.6
    if attribute:
        node = mat.node_tree.nodes.new('ShaderNodeAttribute')
        node.attribute_name = attribute
        mat.node_tree.links.new(node.outputs["Color"], shader.inputs["Base Color"])
    return mat


def color_base(result, scan, mode, custom):
    """Color all non-scan faces. Returns a warning or an empty string."""
    mesh = result.data
    for material in scan.data.materials:          # keep textures / scan material
        mesh.materials.append(material)
    if mode == 'NONE':
        return ""

    flag = mesh.attributes["abo_scan"].data
    from_scan = [flag[f.index].value == 1 for f in mesh.polygons]
    scan_verts, base_verts = set(), set()
    for face in mesh.polygons:
        (scan_verts if from_scan[face.index] else base_verts).update(face.vertices)

    colors = mesh.color_attributes
    attr = colors.active_color or (colors[0] if len(colors) else None)
    color, warning = tuple(custom), ""
    gradient = None                     # per-vertex colors for the base, if any

    if mode == 'MATCH':
        if attr is None:
            return "No scan colors found: base left uncolored."
        # Colors of the scan along the seam (corner colors averaged per vertex).
        n = len(attr.data)
        rgba = np.empty(n * 4)
        attr.data.foreach_get("color", rgba)
        rgba = rgba.reshape(-1, 4)
        if attr.domain == 'POINT':
            owner = np.arange(n)
            usable = np.ones(n, bool)
        else:
            owner = np.empty(n, int)
            mesh.loops.foreach_get("vertex_index", owner)
            totals = np.empty(len(mesh.polygons), int)
            mesh.polygons.foreach_get("loop_total", totals)
            usable = np.repeat(np.array(from_scan), totals)
        seam = sorted(scan_verts & base_verts)
        sums, counts = {}, {}
        for i in np.nonzero(usable & np.isin(owner, seam))[0]:
            sums[owner[i]] = sums.get(owner[i], 0) + rgba[i, :3]
            counts[owner[i]] = counts.get(owner[i], 0) + 1
        seam_color = {v: sums[v] / counts[v] for v in sums}
        color = tuple(float(c) for c in np.median(list(seam_color.values()), axis=0))

        # Gradient: nearest seam colors close to the seam, fading to the median
        # color over FADE mm so the walls and bottom stay uniform.
        tree = KDTree(len(seam_color))
        keys = list(seam_color)
        for i, v in enumerate(keys):
            tree.insert(mesh.vertices[v].co, i)
        tree.balance()
        gradient = {}
        for v in base_verts - scan_verts:
            near = tree.find_n(mesh.vertices[v].co, 8)
            weights = np.array([1 / (d * d + 1e-6) for _, _, d in near])
            local = sum(w * seam_color[keys[i]] for w, (_, i, _) in zip(weights, near)) / weights.sum()
            t = min(1.0, near[0][2] / FADE)
            t = t * t * (3 - 2 * t)
            gradient[v] = (1 - t) * local + t * np.array(color)

    if attr is not None:
        def paint(vertex):
            if gradient is None:
                rgb = color
            elif vertex in gradient:
                rgb = gradient[vertex]
            else:
                # Fix 14 (v0.5.0): a seam vertex (shared by scan and base faces).
                # Only reached with colours on face corners; before, this was a
                # KeyError crash. The seam's own scan colour is used, which is
                # what the gradient fades from anyway.
                rgb = seam_color.get(vertex, color)
            return (*rgb, 1)
        if attr.domain == 'POINT':
            for i in base_verts - scan_verts:
                attr.data[i].color = paint(i)
        else:
            for face in mesh.polygons:
                if not from_scan[face.index]:
                    for i in face.loop_indices:
                        attr.data[i].color = paint(mesh.loops[i].vertex_index)

    if not mesh.materials:
        mesh.materials.append(make_material(
            "ABO_scan", color, attr.name if attr is not None else None))
    mesh.materials.append(make_material(
        "ABO_base", color, attr.name if gradient is not None else None))
    for face in mesh.polygons:
        if not from_scan[face.index]:
            face.material_index = len(mesh.materials) - 1
    return warning

