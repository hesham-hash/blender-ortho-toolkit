# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stages of a case in Blender: link stage files into a case file and
superimpose them on the palatal rugae. Uses bpy.

Layout (docs/developer/object-model.md 10.1):
- Each time point is its own normal .blend file (T0.blend, T1.blend ...),
  with the standard landmark names. It is edited there.
- A case file LINKS each stage (File > Link, done here by link_stage()).
  The stage's objects go into a collection named after the stage, which is
  shown through one "collection instance" empty with the same name.
  Moving that empty moves the whole stage; the superimposition is stored
  as that empty's transform. Same-named landmarks from different stage
  files don't clash, because linked objects belong to their own file.
- Blender refreshes the objects a case file already has, but does not add
  the ones made later in the stage file: update_stage() does that.

Rugae area: in each stage's upper model, select the rugae area in Edit Mode
and save it as a vertex group named "rugae" (Ctrl+G). superimpose() uses it.
"""
import os

import bpy
from mathutils import Matrix

from . import model_io
from ..core.canine_points import PALATAL_POINTS
from ..core.model.anatomy import split_landmark_name
from ..core.model.case import Case
from ..core.model.geometry import rigid_fit
from ..core.model.registration import fit_points, icp_point_to_plane
from ..core.model.geometry import Frame
from ..core.model import rugae_area
from ..core.model.canine_movement import RAPHE, RUGA, Stage
from ..core.occlusal_frame import compute_occlusal_frame

RUGAE_GROUP = "rugae"
# Vertex group per superimposition area (v0.10.2: both A and B,
# chosen per case). MANUAL = the hand-selected 'rugae' group.
AREA_GROUPS = {"A": "rugae_A", "B": "rugae_B", "MANUAL": RUGAE_GROUP}
# Object types brought in from a stage file (cameras and lights stay out).
STAGE_OBJECT_TYPES = {'MESH', 'EMPTY', 'CURVE'}

# Each stage's objects are sorted into three groups (child collections of
# the stage collection). Only the models are shown at first; the other two
# can be shown from the Case panel (v0.10.1: grids and points came
# along with the model and could not be hidden on their own).
GROUPS = ("models", "landmarks", "other")
VISIBLE_AT_LINK = {"models": True, "landmarks": False, "other": False}
# Meshes that are tool helpers, not dental models.
NOT_A_MODEL_PREFIXES = ("Occlusal_Plane",)


def object_group(obj):
    """'models', 'landmarks' or 'other' for a stage object."""
    if obj.type == 'MESH' and not obj.name.startswith(NOT_A_MODEL_PREFIXES):
        return "models"
    if obj.type == 'EMPTY':
        return "landmarks"
    return "other"          # curves (grids, arch perimeter, base text), plane disc


def group_collection(label, group):
    """The child collection of a stage holding one group, or None."""
    return bpy.data.collections.get(f"{label} {group}")


def _remove_leftovers(label):
    """Remove what is left of a stage whose empty was deleted by hand:
    its collections, and its library file if nothing uses it any more."""
    libraries = set()
    for name in [label] + [f"{label} {g}" for g in GROUPS]:
        coll = bpy.data.collections.get(name)
        if coll is None or coll.library is not None:
            continue
        for obj in coll.objects:
            if obj.library is not None:
                libraries.add(obj.library)
        bpy.data.collections.remove(coll)
    for lib in libraries:
        still_used = any(o.library == lib and o.users_collection for o in bpy.data.objects)
        if not still_used:
            bpy.data.libraries.remove(lib)


def _add_objects(label, objects):
    """Put linked objects in the right group of a stage. Returns their names."""
    added = []
    for obj in objects:
        if obj is None:
            continue
        if obj.type in STAGE_OBJECT_TYPES:
            group_collection(label, object_group(obj)).objects.link(obj)
            added.append(obj.name)
        else:
            # cameras, lights: not part of a stage (and they would stay
            # in the file unused until it is saved and reopened)
            bpy.data.objects.remove(obj)
    return added


def link_stage(filepath, label):
    """Link the objects of a stage .blend file into this (case) file.
    Creates collection `label` with three child collections ('<label>
    models', '<label> landmarks', '<label> other') and an empty `label`
    in the scene that shows it. Only the models are visible at first.
    Returns the empty. Refuses if a stage with this label exists; if only
    leftovers of a deleted stage exist, they are removed first."""
    if label in stage_instances():
        raise ValueError(f"A stage called {label!r} is already linked.")
    _remove_leftovers(label)
    if label in bpy.data.objects or label in bpy.data.collections:
        raise ValueError(f"An object or collection called {label!r} already exists "
                         "in this file; choose another stage name.")
    with bpy.data.libraries.load(filepath, link=True) as (src, dst):
        dst.objects = list(src.objects)
    top = bpy.data.collections.new(label)
    groups = {}
    for group in GROUPS:
        groups[group] = bpy.data.collections.new(f"{label} {group}")
        top.children.link(groups[group])
        visible = VISIBLE_AT_LINK[group]
        groups[group].hide_viewport = not visible
        groups[group].hide_render = not visible
    _add_objects(label, dst.objects)
    instance = bpy.data.objects.new(label, None)
    instance.instance_type = 'COLLECTION'
    instance.instance_collection = top
    instance["ortho_stage_file"] = bpy.path.relpath(filepath)
    bpy.context.scene.collection.objects.link(instance)
    return instance


def stage_objects(label):
    return list(stage_instances()[label].instance_collection.all_objects)


def stage_path(label):
    """Full path of the stage's own .blend file."""
    for obj in stage_objects(label):
        if obj.library is not None:
            return bpy.path.abspath(obj.library.filepath)
    return bpy.path.abspath(stage_instances()[label]["ortho_stage_file"])


def update_stage(label):
    """Bring a linked stage up to date with its own file, as it was last saved:
    moved points, points and models added since it was linked, and points deleted
    there. The stage stays where it is, so the superimposition is kept.
    Returns (names added, names removed)."""
    path = stage_path(label)
    if not os.path.isfile(path):
        raise ValueError(f"Stage {label}: its file was not found ({os.path.basename(path)}).")
    for library in {obj.library for obj in stage_objects(label) if obj.library is not None}:
        library.reload()
    # An object that is gone from the stage file is kept by Blender as an
    # empty stand-in at 0, 0, 0.
    gone = [obj for obj in stage_objects(label) if obj.is_missing]
    removed = [obj.name for obj in gone]
    for obj in gone:
        bpy.data.objects.remove(obj)
    here = {obj.name for obj in stage_objects(label)}
    with bpy.data.libraries.load(path, link=True) as (src, dst):
        dst.objects = [name for name in src.objects if name not in here]
    added = _add_objects(label, dst.objects)
    bpy.context.view_layer.update()
    return added, removed


def is_landmark(name):
    """True for the points the tooth and canine movement can use."""
    return (split_landmark_name(name) is not None
            or name in model_io.DEFAULT_POINTS + RAPHE + tuple(PALATAL_POINTS))


def not_up_to_date(label):
    """Landmarks that differ between a linked stage and its own file: (added in
    the file since, deleted from it since). ([], []) if the file can't be read."""
    deleted = [obj.name for obj in stage_objects(label) if obj.is_missing and is_landmark(obj.name)]
    path = stage_path(label)
    if not os.path.isfile(path):
        return [], deleted
    here = {obj.name for obj in stage_objects(label)}
    with bpy.data.libraries.load(path, link=True) as (src, _):      # only reads the names
        added = [name for name in src.objects if name not in here and is_landmark(name)]
    return added, deleted


def landmark_places(label):
    """{name: position in the stage's own file} of a stage's landmarks."""
    bpy.context.view_layer.update()
    return {obj.name: obj.matrix_world.translation.copy() for obj in stage_objects(label)
            if is_landmark(obj.name) and not obj.is_missing}


def remove_stage(label):
    """Remove a linked stage from the case file (the stage's own .blend
    file is not touched)."""
    instance = stage_instances().get(label)
    if instance is not None:
        bpy.data.objects.remove(instance)
    _remove_leftovers(label)


def set_group_visible(label, group, visible):
    """Show or hide one group of a stage, in the viewport and in renders."""
    coll = group_collection(label, group)
    if coll is not None:
        coll.hide_viewport = not visible
        coll.hide_render = not visible


def stage_instances():
    """The stage empties in this file, in the order they were linked:
    {label: empty}."""
    return {o.name: o for o in bpy.data.objects
            if o.instance_type == 'COLLECTION' and "ortho_stage_file" in o}


def stage_matrix(instance):
    """World matrix applied to the stage's objects by its instance empty."""
    offset = instance.instance_collection.instance_offset
    return instance.matrix_world @ Matrix.Translation(-offset)


def read_stage(label, **kwargs):
    """StudyModel of one linked stage, in the case file's coordinates
    (the superimposition included). kwargs go to model_io.read_study_model."""
    bpy.context.view_layer.update()
    instance = stage_instances()[label]
    return model_io.read_study_model(
        name=label, objects=list(instance.instance_collection.all_objects),
        transform=stage_matrix(instance), **kwargs)


def read_case(name="", **kwargs):
    """Case with every linked stage, in link order. Returns (Case, {label: ReadReport})."""
    case, reports = Case(name), {}
    for label in stage_instances():
        model, report = read_stage(label, **kwargs)
        case.add_stage(label, model)
        reports[label] = report
    return case, reports


def read_canine_stages():
    """The stages for core/model/canine_movement.py, in link order, and where
    the occlusal plane of each one comes from: its four occlusal plane points,
    or, if they are missing, the axes of its file (right if it was aligned).
    Returns ([Stage], {label: "points" / "file axes"})."""
    names = model_io.DEFAULT_POINTS + RAPHE + (RUGA.format(side="right"), RUGA.format(side="left"))
    case, _ = read_case(point_names=names)
    stages, planes = [], {}
    for label, instance in stage_instances().items():
        model = case.stage(label)
        try:
            occlusal = Frame(*compute_occlusal_frame(*(model.points[n] for n in model_io.DEFAULT_POINTS)))
            planes[label] = "points"
        except (KeyError, ValueError):
            turned = stage_matrix(instance).to_3x3()
            occlusal = Frame(stage_matrix(instance).translation, *(c.normalized() for c in turned.col))
            planes[label] = "file axes"
        stages.append(Stage(label, model, occlusal, instance.get("ortho_superimposed_on", "")))
    return stages, planes


def rugae_points(label, group=RUGAE_GROUP, whole_mesh=False):
    """World positions and normals (case-file coordinates) of the vertices in
    the stage's rugae vertex group; with whole_mesh=True, of every vertex of
    the mesh that has the group. Raises ValueError if no object has it."""
    bpy.context.view_layer.update()
    instance = stage_instances()[label]
    for obj in instance.instance_collection.all_objects:
        if obj.type != 'MESH' or group not in obj.vertex_groups:
            continue
        gi = obj.vertex_groups[group].index
        world = stage_matrix(instance) @ obj.matrix_world
        normal_matrix = world.to_3x3().inverted_safe().transposed()
        points, normals = [], []
        for v in obj.data.vertices:
            if whole_mesh or any(g.group == gi and g.weight > 0 for g in v.groups):
                points.append(world @ v.co)
                normals.append((normal_matrix @ v.normal).normalized())
        if len(points) < 6:
            raise ValueError(f"Stage {label}: the '{group}' vertex group on "
                             f"{obj.name} has only {len(points)} vertices.")
        return points, normals
    if group == RUGAE_GROUP:
        how = "Select the rugae area in Edit Mode and press Ctrl+G to make one."
    else:
        how = ("Open the stage file, place the rugae landmarks and press "
               "Make Rugae Areas (Case panel).")
    raise ValueError(f"Stage {label}: no mesh has a '{group}' vertex group. {how}")


def make_rugae_areas(mesh_obj, frame=None):
    """In a STAGE file: build the vertex groups 'rugae_A' (always) and
    'rugae_B' (if both molar lingual grooves are placed) on the upper model
    `mesh_obj`, from the rugae landmarks (core/model/rugae_area.py).
    Existing groups with these names are replaced. The scene should be
    aligned (frame = world axes by default).
    Returns {'A': vertex count, 'B': vertex count or None}."""
    if mesh_obj is None or mesh_obj.type != 'MESH':
        raise ValueError("Select the upper model (a mesh) first.")
    bpy.context.view_layer.update()
    frame = frame or Frame.world()
    points = {}
    for name in rugae_area.RUGAE_LANDMARKS + rugae_area.MOLAR_GROOVES:
        obj = bpy.data.objects.get(name)
        if obj is not None:
            points[name] = obj.matrix_world.translation.copy()
    world = mesh_obj.matrix_world
    normal_matrix = world.to_3x3().inverted_safe().transposed()
    verts = [world @ v.co for v in mesh_obj.data.vertices]
    normals = [(normal_matrix @ v.normal).normalized() for v in mesh_obj.data.vertices]
    counts = {"A": None, "B": None}
    for area in ("A", "B"):
        try:
            outlines = rugae_area.area_outlines(points, frame, area)
        except KeyError:
            if area == "A":
                raise
            break                                  # no molar grooves: only A
        chosen = rugae_area.select_area(verts, normals, outlines, points, frame)
        name = AREA_GROUPS[area]
        old = mesh_obj.vertex_groups.get(name)
        if old is not None:
            mesh_obj.vertex_groups.remove(old)
        group = mesh_obj.vertex_groups.new(name=name)
        if chosen:
            group.add(chosen, 1.0, 'REPLACE')
        counts[area] = len(chosen)
    return counts


def palatal_pairs(fixed_label, moving_label, names):
    """[(point on the moving stage, the same point on the fixed stage), ...]
    for the named landmarks. Raises ValueError for fewer than 3 names, and
    names the landmarks that are missing."""
    if len(names) < 3:
        raise ValueError("Tick at least 3 palatal points.")
    points = {label: read_stage(label, point_names=names)[0].points
              for label in (moving_label, fixed_label)}
    missing = [f"{name} in {label}" for label in points for name in names if name not in points[label]]
    if missing:
        raise ValueError("Missing: " + ", ".join(missing) + ".")
    return [(points[moving_label][name], points[fixed_label][name]) for name in names]


def superimpose_on_points(fixed_label, moving_label, names):
    """Superimpose stage `moving_label` onto `fixed_label` with the named
    landmarks only (3 or more). Moves the moving stage's empty and returns the
    RegistrationResult; its rms is of the distances left between the points."""
    pairs = palatal_pairs(fixed_label, moving_label, names)
    result = fit_points([fixed for _, fixed in pairs], [moving for moving, _ in pairs])
    _place(moving_label, fixed_label, result, "POINTS", names)
    return result


def remove_superimposition(label):
    """Put a stage back where its own file has it."""
    instance = stage_instances()[label]
    instance.matrix_world = Matrix.Identity(4)
    for key in SUPERIMPOSITION_KEYS:
        if key in instance:
            del instance[key]
    bpy.context.view_layer.update()


SUPERIMPOSITION_KEYS = ("ortho_superimposed_on", "ortho_superimposition_rms_mm",
                        "ortho_superimposition_area", "ortho_superimposition_points")


def _place(moving_label, fixed_label, result, area, point_names=()):
    """Move the moving stage by the result, and record how it was found."""
    instance = stage_instances()[moving_label]
    instance.matrix_world = result.matrix @ instance.matrix_world
    instance["ortho_superimposed_on"] = fixed_label
    instance["ortho_superimposition_rms_mm"] = result.rms
    instance["ortho_superimposition_area"] = area
    if point_names:
        instance["ortho_superimposition_points"] = ", ".join(point_names)
    elif "ortho_superimposition_points" in instance:
        del instance["ortho_superimposition_points"]
    bpy.context.view_layer.update()


def superimpose(fixed_label, moving_label, picked_pairs=None, area="MANUAL", start_points=(),
                **icp_options):
    """Superimpose stage `moving_label` onto `fixed_label` on the rugae:
    the moving stage's area is fitted onto the fixed stage's whole upper model.

    area: 'A' or 'B' (standard areas, vertex groups rugae_A / rugae_B made
    by make_rugae_areas in each stage file) or 'MANUAL' (group 'rugae').

    picked_pairs: optional [(point_on_moving, point_on_fixed), ...] (3 or
    more, case-file coordinates) for a rough start when the stages are far
    apart, like CloudCompare's point-pair alignment.

    start_points: the same, from the names of landmarks placed in both stages.

    Moves the moving stage's empty and returns the RegistrationResult
    (rms in mm, as CloudCompare reports)."""
    group = AREA_GROUPS[area]
    # The moving stage's area is fitted onto the fixed stage's WHOLE model
    # (as in CloudCompare: crop the moving cloud, keep the full reference).
    # Fitting area onto area pulled the result toward the area's edges
    # (v0.10.2 test: 0.38 degrees off with area A).
    fixed_pts, fixed_normals = rugae_points(fixed_label, group, whole_mesh=True)
    moving_pts, _ = rugae_points(moving_label, group)
    if start_points:
        picked_pairs = palatal_pairs(fixed_label, moving_label, start_points)
    initial = None
    if picked_pairs:
        initial = rigid_fit([a for a, _ in picked_pairs], [b for _, b in picked_pairs])
    result = icp_point_to_plane(fixed_pts, fixed_normals, moving_pts,
                                initial=initial, **icp_options)
    _place(moving_label, fixed_label, result, area, start_points)
    return result
