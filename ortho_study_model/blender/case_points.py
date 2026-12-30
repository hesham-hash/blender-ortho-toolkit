# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Points of a stage that live in the case file, and what the stage's upper
model looked like when they were placed. Uses bpy.

A case point is an empty called "<stage> <point>", for example
"T4 rugae.third.right.medial". Its parent is the stage's empty, so it moves
with the stage. Its place is therefore in the coordinates of the stage's OWN
file, whatever the superimposition: own_place().

A model state is what we remember of an upper model: where it was in its own
file, and its shape. Comparing two states tells whether the model was aligned
or trimmed in the meantime.
"""
import hashlib

import bpy
import numpy as np
from mathutils import Matrix, Vector

from ..core.superimposition_points import DESCRIPTIONS
from .placed_points import is_placed, mark_suggested

POINT_SIZE = 0.5           # mm, radius of the sphere, as in tools/landmark_setup.py
MOVED_MM = 0.001           # smaller differences are only rounding
POINTS_ON = "ortho_points_on"       # on the stage's empty: the model state of its points


# ----------------------------------------------------------------- the points
def collection_name(label):
    return f"{label} points"


def points_of(instance):
    """{point name: its empty} of the points this stage has in the case file."""
    start = instance.name + " "
    return {obj.name[len(start):]: obj for obj in instance.children
            if obj.library is None and obj.type == 'EMPTY' and obj.name.startswith(start)
            and obj.name[len(start):] in DESCRIPTIONS}


def own_place(obj):
    """Where a case point is, in the coordinates of its stage's own file."""
    # Not from matrix_world: that also holds the superimposition and its rounding.
    offset = obj.parent.instance_collection.instance_offset
    return offset + (obj.matrix_parent_inverse @ obj.matrix_basis).translation


def _put(obj, own):
    offset = obj.parent.instance_collection.instance_offset
    obj.location = obj.matrix_parent_inverse.inverted() @ (Vector(own) - offset)


def add_point(instance, name, own):
    """A new point of this stage at a suggested place: not placed yet."""
    coll = bpy.data.collections.get(collection_name(instance.name))
    if coll is None:
        coll = bpy.data.collections.new(collection_name(instance.name))
        bpy.context.scene.collection.children.link(coll)
    obj = bpy.data.objects.new(f"{instance.name} {name}", None)
    obj.empty_display_type = 'SPHERE'
    obj.empty_display_size = POINT_SIZE
    coll.objects.link(obj)
    obj.parent = instance
    _put(obj, own)
    mark_suggested(obj)
    return obj


def remove_points(label):
    """Delete the points of a stage from the case file."""
    coll = bpy.data.collections.get(collection_name(label))
    if coll is not None and coll.library is None:
        for obj in list(coll.objects):
            bpy.data.objects.remove(obj)
        bpy.data.collections.remove(coll)


# ----------------------------------------------------------------- the model
def file_matrix(obj):
    """The object's matrix_world in its own file. Worked out from its settings,
    because Blender keeps matrix_world empty for a stage that is hidden."""
    own = obj.matrix_basis
    return own if obj.parent is None else file_matrix(obj.parent) @ obj.matrix_parent_inverse @ own


def model_state(obj):
    """What to remember of an upper model."""
    coords = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", coords)
    return {"place": [v for row in file_matrix(obj) for v in row],
            "vertices": len(obj.data.vertices),
            "shape": hashlib.sha256(coords.tobytes()).hexdigest()}


def matrix(numbers):
    """The 4x4 matrix that was kept as 16 numbers."""
    return Matrix([list(numbers)[i:i + 4] for i in range(0, 16, 4)])


def shifted(old, new, obj):
    """True if the matrix `new` puts `obj` somewhere else than `old` does."""
    return any((old @ Vector(c) - new @ Vector(c)).length > MOVED_MM for c in obj.bound_box)


def moved(state, obj):
    """True if the model is not where it was in its own file: aligned again."""
    return shifted(matrix(state["place"]), file_matrix(obj), obj)


def reshaped(state, obj, read_shape=True):
    """True if the model has another shape than it had: trimmed, for example.
    read_shape=False only counts the vertices. That is quick enough for a
    panel, which Blender draws many times a second."""
    if state["vertices"] != len(obj.data.vertices):
        return True
    return read_shape and state["shape"] != model_state(obj)["shape"]


def points_left_behind(instance, model):
    """True if the model was aligned again since the points were placed on it."""
    state = instance.get(POINTS_ON)
    return state is not None and bool(points_of(instance)) and moved(state, model)


def follow_model(instance, model):
    """Bring the stage's points along if its model was moved in its own file.
    Returns what happened, in words, or "".

    Only moved (Align): the points make the same move, so each stays on the
    same spot of the model. Only trimmed: the rest of the model is where it
    was, so nothing to do. Both: the move can't be known, so the points count
    as not placed until the user has looked at them."""
    points, state = points_of(instance), instance.get(POINTS_ON)
    words = ""
    if points and state is not None and moved(state, model):
        if reshaped(state, model):
            for obj in points.values():
                mark_suggested(obj)
            words = (f"{instance.name}: its model was moved and changed in its own file, so its "
                     f"{len(points)} point(s) here count as not placed. Place them again")
        else:
            move = file_matrix(model) @ matrix(state["place"]).inverted()
            for obj in points.values():
                waiting = not is_placed(obj)
                _put(obj, move @ own_place(obj))
                if waiting:
                    mark_suggested(obj)
            words = (f"{instance.name}: its model was moved in its own file; its "
                     f"{len(points)} point(s) here moved with it")
    instance[POINTS_ON] = model_state(model)
    bpy.context.view_layer.update()
    return words
