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

Superimposition: its points are placed in the case file, on each stage
(blender/case_points.py). The standard areas A and B are worked out from them
when superimposing, with the rules of core/model/rugae_area.py. Points and
areas that are already in a stage file (older cases, or a hand-made vertex
group "rugae") are used where the case file has none.

superimpose() also remembers the two models it fitted. fit_problem() says when
one of them was aligned or trimmed later: the fit is then no longer valid.
"""
import json
import os

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from . import case_points, model_io
from .chosen_analyses import choices_in_file
from .placed_points import is_placed
from .scene import edges_of
from ..core.analyses import collect
from ..core.analysis_choices import first_choices
from ..core.analysis_points import MODULES
from ..core.landmark_names import old_name
from ..core.model.anatomy import split_landmark_name
from ..core.model.case import Case
from ..core.model.registration import fit_points, icp_point_to_plane
from ..core.model.geometry import Frame, rigid_fit
from ..core.model import rugae_area
from ..core.model.canine_movement import Stage
from ..core.occlusal_frame import compute_occlusal_frame
from ..core.superimposition_points import DESCRIPTIONS, area_points, suggested_places

RUGAE_GROUP = "rugae"
# Vertex group per superimposition area. MANUAL = the hand-selected 'rugae'
# group. A and B are only found in stage files made before the points moved to
# the case file.
AREA_GROUPS = {"A": "rugae_A", "B": "rugae_B", "MANUAL": RUGAE_GROUP}
LINK_NUMBER = "ortho_link_number"       # on the stage's empty: 1 = linked first
# Object types brought in from a stage file (cameras and lights stay out).
STAGE_OBJECT_TYPES = {'MESH', 'EMPTY', 'CURVE'}

# Each stage's objects are sorted into three groups (child collections of
# the stage collection). Only the models are shown at first; the other two
# can be shown from the Case panel (v0.10.1: grids and points came
# along with the model and could not be hidden on their own).
GROUPS = ("models", "landmarks", "other")
VISIBLE_AT_LINK = {"models": True, "landmarks": False, "other": False}
# Every point and curve an analysis can read, besides those of the teeth.
POINT_NAMES = frozenset((*model_io.DEFAULT_POINTS, *DESCRIPTIONS,
                         *(item.name for part in ("POINTS", "CURVES")
                           for item in collect(part, lambda item: item.name))))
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
    its collections, its points here, and its library file if nothing uses it
    any more."""
    case_points.remove_points(label)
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


def refresh_stages():
    """Bring every matrix_world up to date, also in stages that are hidden.
    Blender does not work out the places of a hidden stage: after opening the
    case file or reloading a stage, all its points would be read at 0, 0, 0.
    So a hidden stage is shown for a moment. Raises ValueError for a stage that
    is hidden in another way (in a collection that is switched off).
    Not for a panel: Blender does not allow changes while it draws."""
    instances = stage_instances()
    hidden = [(obj, obj.hide_viewport, obj.hide_get()) for obj in instances.values()
              if obj.hide_viewport or obj.hide_get()]
    for obj, _, in_view in hidden:
        obj.hide_viewport = False
        if in_view:
            obj.hide_set(False)
    bpy.context.view_layer.update()
    for obj, everywhere, in_view in hidden:
        if in_view:
            obj.hide_set(True)
        obj.hide_viewport = everywhere
    nowhere = Matrix.Identity(4)
    for label in instances:
        for obj in stage_objects(label):
            if (object_group(obj) == "models" and obj.matrix_world == nowhere
                    and case_points.shifted(case_points.file_matrix(obj), nowhere, obj)):
                raise ValueError(f"Stage {label} can't be read while it is hidden. Show its collection.")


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
    choices = read_choices(filepath)            # first: a mistake in the settings file stops it here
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
    instance[LINK_NUMBER] = 1 + max(
        (o.get(LINK_NUMBER, 0) for o in stage_instances().values() if o != instance), default=0)
    bpy.context.scene.collection.objects.link(instance)
    instance[CHOICES] = choices
    return instance


# ----------------------------------------------------------------- the analyses chosen in the stage files
CHOICES = "ortho_choices"           # on the stage's empty: what is ticked in its file, as JSON


def read_choices(path):
    """Which analyses are ticked in a stage's file, and what is chosen inside
    them, as the text that is kept on the stage's empty. The panel shows them at
    every redraw, and reading the file takes too long for that. Link Stage and
    Update Stages read it again. Raises SettingsError."""
    ticked, choices = choices_in_file(path)
    return json.dumps({"analyses": ticked, "choices": choices})


def stage_choices(label):
    """(names of the ticked analyses, {name: choices}) of a stage's file, or
    None for a case file from before they were remembered."""
    return choices_from(stage_instances()[label].get(CHOICES))


def choices_from(text):
    """stage_choices() from the text on the empty. A name this version of the
    toolkit does not know is left out."""
    if not text:
        return None
    kept = json.loads(text)
    choices = {}
    for name, chosen in kept["choices"].items():
        if name in MODULES:
            choices[name] = first_choices(MODULES[name])
            for option in MODULES[name].OPTIONS:
                if option.name in chosen:
                    known = [value for value, _, _ in option.values]
                    if option.many:
                        choices[name][option.name] = tuple(v for v in known if v in chosen[option.name])
                    elif chosen[option.name] in known:
                        choices[name][option.name] = chosen[option.name]
    return [name for name in kept["analyses"] if name in MODULES], choices


def choices_changed(label):
    """True if the stage's file was saved with other choices since they were
    read. False when the file can't be read."""
    path = stage_path(label)
    if not os.path.isfile(path):
        return False
    return choices_from(read_choices(path)) != stage_choices(label)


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
    Returns (names added, names removed, what happened to its points here)."""
    path = stage_path(label)
    if not os.path.isfile(path):
        raise ValueError(f"Stage {label}: its file was not found ({os.path.basename(path)}).")
    choices = read_choices(path)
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
    stage_instances()[label][CHOICES] = choices
    refresh_stages()
    return added, removed, follow_model(label)


def is_landmark(name):
    """True for the points a comparison can use."""
    return split_landmark_name(name) is not None or name in POINT_NAMES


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
    """{name: position in the stage's own file} of the landmarks placed there."""
    refresh_stages()
    return {obj.name: obj.matrix_world.translation.copy() for obj in stage_objects(label)
            if is_landmark(obj.name) and not obj.is_missing and is_placed(obj)}


# ----------------------------------------------------------------- the upper model and its points
def upper_model(label):
    """The upper model of a stage: UpperBase, else the model with a saved
    superimposition area, else the only model. Raises ValueError."""
    models = [obj for obj in stage_objects(label) if object_group(obj) == "models" and not obj.is_missing]
    for obj in models:
        if obj.name == "UpperBase":
            return obj
    with_area = [obj for obj in models if set(AREA_GROUPS.values()) & set(obj.vertex_groups.keys())]
    for found in (with_area, models):
        if len(found) == 1:
            return found[0]
    raise ValueError(f"Stage {label}: can't tell which model is the upper one. Name it UpperBase in "
                     "its own file, save, and press Update Stages.")


def follow_model(label):
    """Bring the stage's points in this file along if its upper model was moved
    in its own file (case_points.follow_model). Returns what happened, or ""."""
    instance = stage_instances()[label]
    if not case_points.points_of(instance):
        return ""
    return case_points.follow_model(instance, upper_model(label))


def placed_places(label):
    """{point name: place in the stage's own file} of the superimposition and
    reference points placed on a stage: in this case file, or else in its own
    file. A point that is not placed yet is left out."""
    refresh_stages()
    places = {obj.name: obj.matrix_world.translation.copy() for obj in stage_objects(label)
              if obj.name in DESCRIPTIONS and not obj.is_missing and is_placed(obj)}
    for name, obj in case_points.points_of(stage_instances()[label]).items():
        if is_placed(obj):
            places[name] = case_points.own_place(obj)
    return places


def point_states(label):
    """{name: True when it is placed} of every point and curve of a stage, in
    its own file and in this one. Only reads, so a panel can ask it."""
    states = {obj.name: is_placed(obj) for obj in stage_objects(label) if not obj.is_missing}
    for name, obj in case_points.points_of(stage_instances()[label]).items():
        states[name] = is_placed(obj) or states.get(name, False)
    return states


def missing_points(label, names, states=None):
    """(names that don't exist on the stage, names that are not placed yet).
    states: point_states() of the stage, when it is asked more than once."""
    states = point_states(label) if states is None else states
    absent, waiting = [], []
    for name in names:
        # an older file can still have the old short name (ur6m)
        state = states.get(name, states.get(old_name(name)))
        if state is None:
            absent.append(name)
        elif not state:
            waiting.append(name)
    return absent, waiting


def not_placed(label):
    """Names of the points of a stage that are not placed yet: in this file, and
    landmarks in its own file, except those that are placed here instead."""
    here = case_points.points_of(stage_instances()[label])
    names = [obj.name for obj in stage_objects(label)
             if is_landmark(obj.name) and obj.name not in here and not obj.is_missing and not is_placed(obj)]
    return names + [name for name, obj in here.items() if not is_placed(obj)]


def missing_text(labels, names):
    """"Missing: ... Not placed yet: ..." for these stages, or ""."""
    absent, waiting = [], []
    for label in labels:
        a, b = missing_points(label, names)
        absent += [f"{name} in {label}" for name in a]
        waiting += [f"{name} in {label}" for name in b]
    parts = [f"{title}: {', '.join(found)}." for title, found in
             (("Missing", absent), ("Not placed yet", waiting)) if found]
    return " ".join(parts)


def add_points(label, names):
    """Add the points of `names` that the stage does not have placed yet, at
    suggested places on its upper model. Existing ones are never moved.
    Returns the names added."""
    follow_model(label)
    instance, model = stage_instances()[label], upper_model(label)
    here = case_points.points_of(instance)
    placed = placed_places(label)
    new = [name for name in names if name not in here and name not in placed]
    if not new:
        return []
    linked = landmark_places(label)
    places = suggested_places(*(linked.get(name) for name in model_io.DEFAULT_POINTS[:3]))
    mesh = bmesh.new()
    mesh.from_mesh(model.data)
    surface = BVHTree.FromBMesh(mesh)
    mesh.free()
    to_model = model.matrix_world.inverted()
    for name in new:
        nearest = surface.find_nearest(to_model @ Vector(places[name]))[0]
        case_points.add_point(instance, name, places[name] if nearest is None
                              else model.matrix_world @ nearest)
    instance[case_points.POINTS_ON] = case_points.model_state(model)
    bpy.context.view_layer.update()
    return new


def stage_is_aligned(label):
    """True if the stage's own file is aligned, by the test of
    blender/alignment.py. False also when its occlusal plane points are
    missing, so that it can't be checked."""
    linked = landmark_places(label)
    try:
        origin, _, y_axis, z_axis = compute_occlusal_frame(
            *(linked[name] for name in model_io.DEFAULT_POINTS))
    except (KeyError, ValueError):
        return False
    return abs(origin.z) <= 0.1 and z_axis.z >= 0.999 and y_axis.y >= 0.999


def show_only(label):
    """Show one stage and its points, so that a point snaps to the right model."""
    for name, instance in stage_instances().items():
        instance.hide_viewport = name != label
        show_points(name, name == label)


def show_points(label, visible):
    coll = bpy.data.collections.get(case_points.collection_name(label))
    if coll is not None:
        coll.hide_viewport = not visible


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
    {label: empty}. The first one is the reference of every movement.

    Blender itself lists objects by name, so link_stage() numbers the stages.
    Case files made before that have no numbers: their stages stay in the order
    of their names, before any stage linked later."""
    found = [o for o in bpy.data.objects
             if o.instance_type == 'COLLECTION' and "ortho_stage_file" in o]
    return {o.name: o for o in sorted(found, key=lambda o: o.get(LINK_NUMBER, 0))}


def stage_matrix(instance):
    """World matrix applied to the stage's objects by its instance empty."""
    offset = instance.instance_collection.instance_offset
    return instance.matrix_world @ Matrix.Translation(-offset)


def read_stage(label, **kwargs):
    """StudyModel of one linked stage, in the case file's coordinates
    (the superimposition included). kwargs go to model_io.read_study_model."""
    refresh_stages()
    instance = stage_instances()[label]
    model, report = model_io.read_study_model(
        name=label, objects=[obj for obj in stage_objects(label) if is_placed(obj)],
        transform=stage_matrix(instance), **kwargs)
    # The points of this case file come first.
    wanted = kwargs.get("point_names", model_io.DEFAULT_POINTS)
    for name, obj in case_points.points_of(instance).items():
        if name in wanted and is_placed(obj):
            model.points[name] = stage_matrix(instance) @ case_points.own_place(obj)
    return model, report


def read_case(name="", **kwargs):
    """Case with every linked stage, in link order. Returns (Case, {label: ReadReport})."""
    case, reports = Case(name), {}
    for label in stage_instances():
        model, report = read_stage(label, **kwargs)
        case.add_stage(label, model)
        reports[label] = report
    return case, reports


def read_compared_stages(point_names=()):
    """The stages as compare() of an analysis file gets them, in link order, and
    where the occlusal plane of each one comes from: its four occlusal plane
    points, or, if they are missing, the axes of its file (right if it was
    aligned). point_names: points to read besides those of the teeth and the
    palate. Returns ([Stage], {label: "points" / "file axes"})."""
    names = tuple(dict.fromkeys((*model_io.DEFAULT_POINTS, *DESCRIPTIONS, *(
        name for name in point_names if split_landmark_name(name) is None))))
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


class StageSource:
    """Gives core/measurements.py the points of one linked stage, in the
    coordinates of its own file: the same numbers as Export in that file. Call
    refresh_stages() first."""

    def __init__(self, label):
        self.objects = {obj.name: obj for obj in stage_objects(label) if not obj.is_missing}

    def _object(self, name):
        obj = self.objects.get(name) or self.objects.get(old_name(name) or "")
        if obj is None:
            raise KeyError(f"Missing object: '{name}'")
        if not is_placed(obj):
            raise KeyError(f"Not placed yet: '{name}'")
        return obj

    def location(self, name):
        return self._object(name).matrix_world.translation.copy()

    def curve_edges(self, name):
        return edges_of(self._object(name))


def surface(label, obj, indices=None):
    """Positions and normals (case-file coordinates) of these vertices of a
    stage's model; without `indices`, of all of them."""
    refresh_stages()
    world = stage_matrix(stage_instances()[label]) @ obj.matrix_world
    normal_matrix = world.to_3x3().inverted_safe().transposed()
    vertices = obj.data.vertices
    chosen = vertices if indices is None else [vertices[i] for i in indices]
    return ([world @ v.co for v in chosen],
            [(normal_matrix @ v.normal).normalized() for v in chosen])


def area_vertices(obj, points, area):
    """Indices of the vertices of `obj` in area "A" or "B", from the points
    {name: place}. Everything in the coordinates of the stage's own file, which
    must be aligned (core/model/rugae_area.py). Raises KeyError for a missing
    point."""
    frame = Frame.world()
    outlines = rugae_area.area_outlines(points, frame, area)
    world = obj.matrix_world
    normal_matrix = world.to_3x3().inverted_safe().transposed()
    return rugae_area.select_area(
        [world @ v.co for v in obj.data.vertices],
        [(normal_matrix @ v.normal).normalized() for v in obj.data.vertices],
        outlines, points, frame)


def group_model(label, area):
    """The stage's model with a saved vertex group for this area, or None."""
    for obj in stage_objects(label):
        if obj.type == 'MESH' and AREA_GROUPS[area] in obj.vertex_groups:
            return obj
    return None


def uses_saved_area(label, area):
    """True if the area saved in the stage's own file is used: always for
    MANUAL; for A and B when the case file has none of the area's points."""
    if area == "MANUAL":
        return True
    here = case_points.points_of(stage_instances()[label])
    return (group_model(label, area) is not None
            and not set(area_points(area)) & set(here))


def area_of_stage(label, area):
    """(model, indices of its vertices in the superimposition area).
    Raises ValueError with what is missing."""
    if uses_saved_area(label, area):
        obj, name = group_model(label, area), AREA_GROUPS[area]
        if obj is None:
            raise ValueError(f"Stage {label}: no mesh has a '{name}' vertex group. Select the rugae "
                             "area in Edit Mode in its own file and press Ctrl+G to make one.")
        group = obj.vertex_groups[name].index
        indices = [v.index for v in obj.data.vertices
                   if any(g.group == group and g.weight > 0 for g in v.groups)]
    else:
        missing = missing_text([label], area_points(area))
        if missing:
            raise ValueError(missing)
        obj = upper_model(label)
        indices = area_vertices(obj, placed_places(label), area)
    if len(indices) < 6:
        raise ValueError(f"Stage {label}: area {area} has only {len(indices)} vertices on {obj.name}. "
                         "Check that its points are on the palate.")
    return obj, indices


def palatal_pairs(fixed_label, moving_label, names):
    """[(point on the moving stage, the same point on the fixed stage), ...]
    for the named landmarks. Raises ValueError for fewer than 3 names, and
    names the landmarks that are missing."""
    if len(names) < 3:
        raise ValueError("Tick at least 3 palatal points.")
    missing = missing_text((moving_label, fixed_label), names)
    if missing:
        raise ValueError(missing)
    points = {label: read_stage(label, point_names=names)[0].points
              for label in (moving_label, fixed_label)}
    return [(points[moving_label][name], points[fixed_label][name]) for name in names]


def superimpose_on_points(fixed_label, moving_label, names):
    """Superimpose stage `moving_label` onto `fixed_label` with the named
    landmarks only (3 or more). Moves the moving stage's empty and returns the
    RegistrationResult; its rms is of the distances left between the points."""
    follow_model(fixed_label)
    follow_model(moving_label)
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


# On the empty of the moved stage. The last ones remember what was fitted: the
# two upper models, where the stage was put against the fixed one, and whether
# the user has checked the fit by eye.
SUPERIMPOSITION_KEYS = ("ortho_superimposed_on", "ortho_superimposition_rms_mm",
                        "ortho_superimposition_area", "ortho_superimposition_points",
                        "ortho_fit_models", "ortho_fit_place", "ortho_fit_checked")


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
    _remember_fit(moving_label, checked=False)


def _remember_fit(label, checked):
    instances = stage_instances()
    instance, fixed_label = instances[label], instances[label]["ortho_superimposed_on"]
    try:
        instance["ortho_fit_models"] = {
            "moving": case_points.model_state(upper_model(label)),
            "fixed": case_points.model_state(upper_model(fixed_label))}
    except ValueError:                 # Points only needs no model, so it is not refused
        if "ortho_fit_models" in instance:
            del instance["ortho_fit_models"]
    instance["ortho_fit_place"] = [v for row in _place_on(instance, instances[fixed_label]) for v in row]
    instance["ortho_fit_checked"] = checked


def _place_on(instance, fixed):
    """Where a stage is, seen from the stage it was superimposed on. Also right
    for a hidden stage, so that the panel can ask it."""
    there, here = (case_points.file_matrix(obj) @ Matrix.Translation(-obj.instance_collection.instance_offset)
                   for obj in (fixed, instance))
    return there.inverted() @ here


def confirm_fit(label):
    """The user has looked at the fit and it is right. Raises ValueError if the
    stage has to be superimposed (again) first."""
    if "ortho_superimposed_on" not in stage_instances()[label]:
        raise ValueError(f"{label} is not superimposed yet.")
    problem = fit_problem(label)
    if problem and problem[0] == SUPERIMPOSE_AGAIN:
        raise ValueError(f"{problem[1]}: superimpose {label} again first.")
    _remember_fit(label, checked=True)


SUPERIMPOSE_AGAIN, CHECK_AGAIN = "superimpose", "check"


def fit_problem(label, read_shape=True):
    """Why the superimposition of a stage is not valid any more, or None:

      (SUPERIMPOSE_AGAIN, words)  a model was moved: the fit is gone
      (CHECK_AGAIN, words)        a model has another shape but is where it
                                  was: superimpose again, or look and confirm

    None too for a stage that is not superimposed, and for a case made before
    this was remembered. read_shape=False is the quick check, for a panel."""
    instances = stage_instances()
    instance = instances[label]
    models, fixed_label = instance.get("ortho_fit_models"), instance.get("ortho_superimposed_on")
    if models is None or fixed_label is None:
        return None
    if fixed_label not in instances:
        return (SUPERIMPOSE_AGAIN, f"{label} was superimposed on {fixed_label}, which is not in this file")
    changed = []
    for stage, state in ((label, models["moving"]), (fixed_label, models["fixed"])):
        model = upper_model(stage)
        if case_points.moved(state, model):
            return (SUPERIMPOSE_AGAIN, f"{stage} was aligned again or moved in its own file")
        if case_points.reshaped(state, model, read_shape):
            changed.append(stage)
    if case_points.shifted(case_points.matrix(instance["ortho_fit_place"]),
                           _place_on(instance, instances[fixed_label]), upper_model(label)):
        return (SUPERIMPOSE_AGAIN, f"{label} or {fixed_label} was moved in this case file")
    if changed:
        return (CHECK_AGAIN, f"the upper model of {' and '.join(changed)} was changed (for example "
                             "trimmed) in its own file")
    return None


def points_left_behind(label):
    """True if the stage was aligned again and its points in this file have not
    been brought along yet (Update Stages does it)."""
    instance = stage_instances()[label]
    return bool(case_points.points_of(instance)) and case_points.points_left_behind(
        instance, upper_model(label))


def superimpose(fixed_label, moving_label, picked_pairs=None, area="MANUAL", start_points=(),
                **icp_options):
    """Superimpose stage `moving_label` onto `fixed_label` on the rugae:
    the moving stage's area is fitted onto the fixed stage's whole upper model.

    area: 'A' or 'B' (standard areas, from the points placed on the moving
    stage) or 'MANUAL' (the vertex group 'rugae' in its own file).

    picked_pairs: optional [(point_on_moving, point_on_fixed), ...] (3 or
    more, case-file coordinates) for a rough start when the stages are far
    apart, like CloudCompare's point-pair alignment.

    start_points: the same, from the names of landmarks placed in both stages.

    Moves the moving stage's empty and returns the RegistrationResult
    (rms in mm, as CloudCompare reports)."""
    follow_model(fixed_label)
    follow_model(moving_label)
    # The moving stage's area is fitted onto the fixed stage's WHOLE model
    # (as in CloudCompare: crop the moving cloud, keep the full reference).
    # Fitting area onto area pulled the result toward the area's edges
    # (v0.10.2 test: 0.38 degrees off with area A).
    fixed_pts, fixed_normals = surface(
        fixed_label, group_model(fixed_label, area) or upper_model(fixed_label))
    moving_pts, _ = surface(moving_label, *area_of_stage(moving_label, area))
    if start_points:
        picked_pairs = palatal_pairs(fixed_label, moving_label, start_points)
    initial = None
    if picked_pairs:
        initial = rigid_fit([a for a, _ in picked_pairs], [b for _, b in picked_pairs])
    result = icp_point_to_plane(fixed_pts, fixed_normals, moving_pts,
                                initial=initial, **icp_options)
    _place(moving_label, fixed_label, result, area, start_points)
    return result
