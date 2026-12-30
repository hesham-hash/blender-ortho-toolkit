# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Points the plugin suggested and the user has not placed yet.

The plugin puts new points at suggested places. Such a point must not be
measured before the user has moved it to its right place, or has confirmed
that it is already right:

    mark_suggested(obj, cast)   when the plugin has put the point there
    is_placed(obj)              False until the user moves or confirms it
    confirm(obj)                the suggested place is right

The mark is a custom property on the object that remembers the suggested
place. So it is saved in the .blend file, Undo brings it back, and it can
also be read on objects linked into a case file. An object without the mark
is placed: points in older files, and points the user made.

"Moved" means moved by the user, on the model. A point has NOT moved if it
is still at the same place in one of these two ways:

    own    in its own coordinates (moving its parent changes nothing here);
    cast   seen from the cast it was put on (moving the cast together with
           its points, or clearing the parent, changes nothing here).

Curves (the arch perimeter) work the same way, with all their control points.

A tool that moves some objects and not others (Align) calls mark_again()
afterwards for the points that were not placed before.
"""
import bpy
from mathutils import Matrix, Vector

MARK = "ortho_suggested"
TOLERANCE = 0.001          # mm; smaller differences are only rounding


def local_points(obj):
    """The point of an empty, or the control points of a curve, in the
    object's local coordinates."""
    if obj.type != 'CURVE':
        return [Vector((0.0, 0.0, 0.0))]
    points = []
    for spline in obj.data.splines:
        used = spline.bezier_points if spline.type == 'BEZIER' else spline.points
        points += [p.co.to_3d() for p in used]
    return points


def _handle_types(obj):
    """The handle types of a Bezier curve. They are AUTO in a suggested curve;
    Blender changes the type when the user drags a handle."""
    if obj.type != 'CURVE':
        return ""
    return " ".join(kind for spline in obj.data.splines for p in spline.bezier_points
                    for kind in (p.handle_left_type, p.handle_right_type))


def _flat(matrix, points):
    return [value for p in points for value in matrix @ p]


def _cast(obj, name):
    """The cast called `name` in the same .blend file as `obj` (in a case file
    every linked timepoint has its own UpperBase), or None."""
    if not name:
        return None
    return bpy.data.objects.get((name, obj.library.filepath if obj.library else None))


def _from_cast(cast):
    """Matrix from world coordinates to the cast's own coordinates."""
    return cast.matrix_world.inverted_safe() if cast is not None else Matrix()


def _same(old, new):
    return len(old) == len(new) and all(abs(a - b) <= TOLERANCE for a, b in zip(old, new))


def mark_suggested(obj, cast=None):
    """Remember where `obj` is now as a suggested place: not placed yet.
    `cast` is the model it was put on, if any."""
    bpy.context.view_layer.update()      # so matrix_world is up to date
    points = local_points(obj)
    obj[MARK] = {
        "own": _flat(obj.matrix_basis, points),
        "cast": cast.name if cast is not None else "",
        "on_cast": _flat(_from_cast(cast) @ obj.matrix_world, points),
        "handles": _handle_types(obj),
    }


def mark_again(obj):
    """After a tool, not the user, has moved things: the place where `obj` is
    now is the suggested one."""
    mark_suggested(obj, _cast(obj, obj[MARK]["cast"]))


def is_placed(obj):
    """False while `obj` is still where the plugin suggested it. Only reads, so
    it can be used while Blender draws. After a script moved something, call
    refresh() (blender/scene.py) first."""
    mark = obj.get(MARK)
    if mark is None:
        return True
    if mark["handles"] != _handle_types(obj):
        return True
    points = local_points(obj)
    if _same(mark["own"], _flat(obj.matrix_basis, points)):
        return False
    cast = _cast(obj, mark["cast"])
    return cast is None or not _same(
        mark["on_cast"], _flat(_from_cast(cast) @ obj.matrix_world, points))


def confirm(obj):
    """The place is right: from now on `obj` counts as placed."""
    if MARK in obj:
        del obj[MARK]


def not_placed():
    """The objects of this file (linked ones left out) that are not placed yet."""
    return [obj for obj in bpy.data.objects if obj.library is None and not is_placed(obj)]
