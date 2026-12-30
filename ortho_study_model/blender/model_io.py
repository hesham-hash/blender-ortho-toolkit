# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Reading the dental object model (core/model) from the Blender scene.

read_study_model() takes a snapshot of the landmarks in the current
Blender file and returns a StudyModel. It only READS: it never creates,
moves, renames or deletes anything in the scene (unlike the old
ortho_analysis_package, whose Point() created a missing empty at the
origin).

Landmark positions are WORLD coordinates (matrix_world), the rule for
every tool in the toolkit, so parenting and object transforms count.
"""
from dataclasses import dataclass, field

import bpy

from ..core.landmark_names import new_name
from ..core.model.anatomy import split_landmark_name
from ..core.model.model import StudyModel
from .placed_points import is_placed


@dataclass
class ReadReport:
    """What read_study_model() did not turn into landmarks, so a panel
    can show it to the user."""
    # Objects whose name is a landmark name plus Blender's ".001" ending.
    duplicates: list = field(default_factory=list)
    # Empties whose name is not in the UR6_mesial style (and not in point_names).
    ignored_empties: list = field(default_factory=list)
    # "UR1_cusp_tip"-style names: valid spelling but not in the standard
    # landmark list for that tooth type (often a typo). Still read.
    unknown_landmarks: list = field(default_factory=list)
    # Objects renamed through `rename`: (name in file, name used).
    renamed: list = field(default_factory=list)
    # Points and curves the plugin suggested and the user has not placed yet
    # (placed_points.py). Not read: they count as missing.
    not_placed: list = field(default_factory=list)


def _world_position(obj, transform=None):
    p = obj.matrix_world.translation.copy()
    return transform @ p if transform is not None else p


# Non-tooth points read into model.points by default (missing ones are
# skipped): the Align tool's four landmarks.
DEFAULT_POINTS = (
    "occlusalplane.anterior", "occlusalplane.right.posterior",
    "occlusalplane.left.posterior", "occlusalplane.superior",
)

# Names of the arch perimeter curves, as in the measurements plugin.
PERIMETER_CURVES = {"upper": "upperarchperimeter", "lower": "lowerarchperimeter"}


def _world_edges(obj, transform=None):
    """Edges of the object's evaluated mesh, [(start, end), ...] in world
    coordinates. Same method as the toolkit's blender/scene.get_curve_edges."""
    world = obj.matrix_world.copy()
    if transform is not None:
        world = transform @ world
    mesh = obj.to_mesh()
    try:
        return [(world @ mesh.vertices[e.vertices[0]].co,
                 world @ mesh.vertices[e.vertices[1]].co) for e in mesh.edges]
    finally:
        obj.to_mesh_clear()


def read_study_model(name=None, objects=None, upper_mesh=None, lower_mesh=None,
                     point_names=DEFAULT_POINTS, rename=new_name, transform=None):
    """Snapshot of the landmarks in the file.

    name        model name (default: the .blend file name, or "").
    objects     objects to look at (default: every object in the file).
    upper_mesh, lower_mesh
                names of the scan mesh objects, stored as labels only.
    The arch perimeter curves (upperarchperimeter / lowerarchperimeter)
    are read into model.upper / model.lower .perimeter_edges if present.

    point_names non-tooth points to read into model.points (default:
                DEFAULT_POINTS). Missing ones are skipped.
    rename      function old_name -> new_name (or None), so files that
                still have old short names (ur6m) are read without renaming
                anything in the file. Default: core.landmark_names.new_name.

    transform   optional 4x4 matrix applied to every position read, e.g.
                the collection-instance matrix of a linked stage
                (see blender_case.py). Default: none.

    Returns (StudyModel, ReadReport).
    """
    # Make sure matrix_world is up to date if a script moved something
    # just before (Blender only recomputes it on a scene update).
    bpy.context.view_layer.update()

    if objects is None:
        objects = bpy.data.objects
    if name is None:
        name = bpy.path.display_name_from_filepath(bpy.data.filepath) if bpy.data.filepath else ""

    model = StudyModel(name=name)
    model.upper.mesh_name = upper_mesh
    model.lower.mesh_name = lower_mesh
    report = ReadReport()
    wanted_points = set(point_names)

    waiting = [o for o in objects if not is_placed(o)]
    report.not_placed = sorted(o.name for o in waiting)
    objects = [o for o in objects if o not in waiting]

    # Look the curves up in `objects` (not bpy.data.objects by name): linked
    # stage files can each have an object with the same name.
    by_name = {o.name: o for o in objects}
    for arch, curve_name in PERIMETER_CURVES.items():
        curve = by_name.get(curve_name)
        if curve is not None:
            model.arch(arch).perimeter_edges = _world_edges(curve, transform)

    for obj in sorted(objects, key=lambda o: o.name):
        obj_name = obj.name
        if obj_name in wanted_points:
            model.points[obj_name] = _world_position(obj, transform)
            continue

        if rename is not None:
            new_name = rename(obj_name)
            if new_name and new_name != obj_name:
                report.renamed.append((obj_name, new_name))
                obj_name = new_name

        parts = split_landmark_name(obj_name)
        if parts is None:
            base, dot, suffix = obj_name.rpartition(".")
            if dot and suffix.isdigit() and split_landmark_name(base) is not None:
                report.duplicates.append(obj.name)
            elif obj.type == 'EMPTY':
                report.ignored_empties.append(obj.name)
            continue

        tooth_id, landmark = parts
        tooth = model.arch(tooth_id.arch).get_or_add(tooth_id)
        if landmark in tooth.landmarks:
            # Two objects map to the same landmark (only possible via rename).
            report.duplicates.append(obj.name)
            continue
        tooth.set_landmark(landmark, _world_position(obj, transform))
        if landmark not in tooth.expected_landmarks():
            report.unknown_landmarks.append(obj_name)

    return model, report
