# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Reading objects from the Blender scene.

Rule for every tool: landmark positions are WORLD coordinates
(matrix_world), so parenting and object transforms are taken into account.
(Decision 2, v0.5.0: measurements and plane used obj.location before.)

A point or curve that the plugin suggested and the user has not placed yet
(placed_points.py) is treated as missing: it raises the same KeyError.
"""
import bpy

from .placed_points import is_placed


def refresh():
    """Bring matrix_world up to date. After a script changes .location,
    .rotation or a parent, matrix_world keeps the OLD value until the view
    layer is updated (checked in bpy 5.0.1). Cheap when nothing changed."""
    bpy.context.view_layer.update()


def get_world_location(name):
    """World-space position of the object called `name` (always current,
    see refresh()). Raises KeyError if it does not exist (never creates one)
    or is not placed yet."""
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise KeyError(f"Missing object: '{name}'")
    refresh()
    if not is_placed(obj):
        raise KeyError(f"Not placed yet: '{name}'")
    return obj.matrix_world.translation.copy()


def remove_object_and_data(obj):
    """Delete `obj` from the file, and its mesh/curve data if nothing else
    uses that data any more."""
    data = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    if data is not None and data.users == 0:
        if isinstance(data, bpy.types.Curve):
            bpy.data.curves.remove(data)
        elif isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)


def get_curve_edges(curve_name, refresh_first=True):
    """Edges of a curve object's mesh, as a list of (start, end) vectors
    in WORLD coordinates (object scale, rotation and parents included).

    Fix 6 (v0.5.0): before, the curve's own (local) coordinates were used,
    so a scaled curve object gave a wrong length.
    Raises KeyError if the object does not exist or is not placed yet.
    refresh_first=False is only for the viewport overlay: Blender is
    drawing then, the scene is already up to date and must not be refreshed."""
    curve_obj = bpy.data.objects.get(curve_name)
    if curve_obj is None:
        raise KeyError(f"Missing curve object: '{curve_name}'")

    if refresh_first:
        refresh()
    if not is_placed(curve_obj):
        raise KeyError(f"Not placed yet: '{curve_name}'")
    return edges_of(curve_obj)


def edges_of(curve_obj):
    """The edges of get_curve_edges() for a curve object, placed or not."""
    world = curve_obj.matrix_world.copy()
    mesh = curve_obj.to_mesh()
    try:
        return [
            (world @ mesh.vertices[edge.vertices[0]].co,
             world @ mesh.vertices[edge.vertices[1]].co)
            for edge in mesh.edges
        ]
    finally:
        curve_obj.to_mesh_clear()
