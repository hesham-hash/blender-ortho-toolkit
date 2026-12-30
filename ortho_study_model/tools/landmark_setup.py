# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Set Up Measurement Points.

In a new .blend file the measurement landmarks don't exist yet. These
buttons add them at default places (core/landmark_setup.py) and put each
one on the nearest surface of its cast, so the user only moves them:

  Setup tab, Align panel:   Add Occlusal Plane Points  (step 1, before Align)
  Analysis tab, Measurements > Points:
                            Analyses checklist         (v0.13.0: tick the
                                                        analyses wanted first)
                            Add Measurement Points     (step 2, after Align: only
                                                        the points the ticked
                                                        analyses need,
                                                        core/analysis_points.py)
                            Previous / Next            (walk through them,
                                                        collection by collection)
                            Add Contact Points         (step 3, v0.12.1: the
                                                        Lundström segment ends,
                                                        from the user's own points)
                            Confirm and Next           (a suggested point that is
                                                        already right)

A point added here is only a suggestion: it is not placed, and not measured,
until the user moves or confirms it (blender/placed_points.py).
An existing landmark or curve is NEVER moved or replaced; only missing
ones are added. No measurement formula changes.
"""
import functools
import os

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from ..core.analysis_points import CHOICES, choice_names, label, points_for
from ..core.analyses import lundstrom
from ..core.landmark_setup import (
    ALIGN_LANDMARKS,
    GROUPS,
    MODELS_COLLECTION,
    collection_of,
    contact_point_specs,
    contact_points,
    default_curves,
    default_landmarks,
    walk_names,
)
from ..blender.alignment import ALIGNED, alignment_status
from ..blender.log import logged, report
from ..blender.placed_points import confirm, is_placed, mark_suggested
from ..blender.snapping import snap_to_face_once

EMPTY_SIZE = 0.5          # mm, radius of the sphere shown for a new landmark
DEFAULT_CASTS = {"upper": "UpperBase", "lower": "LowerBase"}

ALIGN_NAMES = [name for name, _, _ in ALIGN_LANDMARKS]
TO_DO = "Move each new one to its place, or confirm it (Shift+Enter)."


@functools.lru_cache(maxsize=1)
def descriptions():
    """name -> what the point marks (computed once; panels draw it often)."""
    texts = {name: text for name, _, text, _ in default_landmarks()}
    texts.update({name: text for name, _, text, _ in default_curves()})
    texts.update({name: text for name, _, text, _ in contact_point_specs()})
    return texts


def walk_order(walk="MEASURE", chosen=None):
    """(name, description) in the order Previous / Next visit them:
    walk "ALIGN" = the 4 alignment points (Setup), "MEASURE" = the others,
    along the arches (core/landmark_setup.py MEASUREMENT_WALK).
    v0.13.0: with `chosen` (analysis names), the measurement walk keeps
    only the points those analyses need."""
    texts = descriptions()
    names = walk_names(walk)
    if walk == "MEASURE" and chosen is not None:
        needed = set(points_for(chosen))
        names = [name for name in names if name in needed]
    return tuple((name, texts[name]) for name in names)


# ----------------------------------------------------------------- chosen analyses
def chosen_analyses(scene):
    """Names of the analyses ticked in the Points panel (v0.13.0), in report
    order. A scene without the setting (not registered) = all of them."""
    choice = getattr(scene, "ortho_analyses", None)
    if choice is None:
        return choice_names()
    return [name for name in choice_names() if getattr(choice, name)]


def choose_walk(current_name):
    """For the Shift+N / Shift+P keys: the alignment walk while the current
    point is an alignment point, or while no measurement point exists yet;
    otherwise the measurement walk."""
    if current_name in ALIGN_NAMES:
        return "ALIGN"
    if not any(bpy.data.objects.get(n) is not None for n in walk_names("MEASURE")):
        return "ALIGN"
    return "MEASURE"


# ----------------------------------------------------------------- scene helpers
def cast_for(settings, jaw):
    """The cast a landmark of `jaw` is snapped to: the field in the panel,
    else UpperBase / LowerBase, else None (no snapping)."""
    obj = settings.upper_cast if jaw == "upper" else settings.lower_cast
    if obj is None:
        obj = bpy.data.objects.get(DEFAULT_CASTS[jaw])
    return obj if obj is not None and obj.type == 'MESH' else None


class Snapper:
    """Moves points onto the nearest surface of a cast (BVH tree built once)."""

    def __init__(self, context, obj):
        self.obj = obj
        self.tree = None
        if obj is not None:
            depsgraph = context.evaluated_depsgraph_get()
            self.tree = BVHTree.FromObject(obj, depsgraph)
            self.to_local = obj.matrix_world.inverted()

    def snap(self, world_point):
        if self.tree is None:
            return Vector(world_point)
        nearest = self.tree.find_nearest(self.to_local @ Vector(world_point))[0]
        if nearest is None:
            return Vector(world_point)
        return self.obj.matrix_world @ nearest


def get_collection(context, name, parent_name=None):
    """The collection `name` (made if missing) inside `parent_name` (or the
    scene's top collection). An existing collection is used where it is."""
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        parent = (context.scene.collection if parent_name is None
                  else get_collection(context, parent_name))
        parent.children.link(coll)
    return coll


def collection_for(context, name):
    """The collection a new landmark or curve goes in (v0.12.1: the same
    collections as typical case files, core/landmark_setup.py GROUPS)."""
    collection, parent = collection_of(name)
    return get_collection(context, collection, parent)


def make_collections(context, adding):
    """The collections that will hold the points being added (`adding` =
    their names), in the walk order, plus Models. v0.13.0: a collection no
    chosen analysis uses is not made. The Lundström collections are made
    later, by Add Contact Points (v0.12.1)."""
    get_collection(context, MODELS_COLLECTION)
    contacts = {name for name, _, _, _ in contact_point_specs()}
    for collection, parent, names in GROUPS:
        if not set(names) <= contacts and set(names) & set(adding):
            get_collection(context, collection, parent)


def add_empty(collection, name, location, cast=None):
    """A new point at a suggested place on `cast`: not placed yet."""
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = 'SPHERE'
    obj.empty_display_size = EMPTY_SIZE
    obj.location = location
    collection.objects.link(obj)
    mark_suggested(obj, cast)
    return obj


def add_arch_curve(collection, name, points, cast=None):
    """A Bezier curve through `points` with automatic (smooth) handles, like
    the arch perimeter curves the user draws by hand. Its length is measured
    along the smooth curve (get_curve_edges, Blender's own resolution).
    Not placed yet, like a new point."""
    data = bpy.data.curves.new(name, type='CURVE')
    data.dimensions = '3D'
    spline = data.splines.new('BEZIER')
    spline.bezier_points.add(len(points) - 1)
    for bp, p in zip(spline.bezier_points, points):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    mark_suggested(obj, cast)
    return obj


def world(name):
    """World position of a point, or None if it is missing or not placed yet."""
    obj = bpy.data.objects.get(name)
    return None if obj is None or not is_placed(obj) else tuple(obj.matrix_world.translation)


def names_not_placed(names):
    """Which of these points are there, but not placed yet."""
    objects = [bpy.data.objects.get(name) for name in names]
    return [obj.name for obj in objects if obj is not None and not is_placed(obj)]


# ----------------------------------------------------------------- operators
class ORTHO_OT_AddLandmarks(bpy.types.Operator):
    """Add the missing landmarks at default places on the casts, ready to be moved. \
Existing landmarks are never moved"""
    bl_idname = "ortho.add_landmarks"
    bl_label = "Add Measurement Points"
    bl_options = {'REGISTER', 'UNDO'}

    only_align: bpy.props.BoolProperty(
        name="Only Occlusal Plane Points",
        description="Add only the 4 occlusal plane points used by Align",
        default=False,
    )

    @logged
    def execute(self, context):
        settings = context.scene.ortho_landmark_setup
        snap_to_face_once(context.scene)
        bpy.context.view_layer.update()
        snappers = {jaw: Snapper(context, cast_for(settings, jaw)) for jaw in ("upper", "lower")}

        if self.only_align:
            # Before Align the scene's axes are unknown: the points go around
            # the 3D cursor (aligned-frame offsets), then onto the cast.
            origin = context.scene.cursor.location.copy()
            items = [(name, jaw, origin + Vector(pos)) for name, jaw, _, pos in default_landmarks()
                     if name in ALIGN_NAMES]
            curves = []
        else:
            if alignment_status(context.scene) != ALIGNED:
                report(self, {'WARNING'}, "Scene is not aligned: points were placed as if it "
                                          "were. Run Align first for better starting places.")
            chosen = chosen_analyses(context.scene)
            if not chosen:
                report(self, {'WARNING'}, "No analysis is ticked: tick the analyses you "
                                          "want above, then add their points.")
                return {'CANCELLED'}
            a, r, l = (world(n) for n in ALIGN_NAMES[:3])
            try:
                items = [(name, jaw, Vector(pos)) for name, jaw, _, pos in default_landmarks(a, r, l)]
                curves = default_curves(a, r, l)
            except ValueError as e:
                report(self, {'ERROR'}, str(e))
                return {'CANCELLED'}
            # v0.13.0: only the points the ticked analyses need
            # (the 4 occlusal plane points are always kept: Align needs them)
            needed = set(points_for(chosen)) | set(ALIGN_NAMES)
            items = [item for item in items if item[0] in needed]
            curves = [curve for curve in curves if curve[0] in needed]

        missing = [name for name, _, _ in items] + [name for name, _, _, _ in curves]
        missing = [name for name in missing if bpy.data.objects.get(name) is None]
        if not self.only_align:
            make_collections(context, missing)
        added = there = 0
        for name, jaw, pos in items:
            if bpy.data.objects.get(name) is not None:
                there += 1
                continue                                   # never move an existing one
            add_empty(collection_for(context, name), name, snappers[jaw].snap(pos),
                      snappers[jaw].obj)
            added += 1
        for name, jaw, _, points in curves:
            if bpy.data.objects.get(name) is not None:
                there += 1
                continue
            add_arch_curve(collection_for(context, name), name,
                           [snappers[jaw].snap(p) for p in points], snappers[jaw].obj)
            added += 1

        missing_casts = [jaw for jaw, s in snappers.items() if s.tree is None]
        if added:
            message = f"Added {added} point(s)" + (
                f"; {there} were already there and were not moved. " if there else ". ") + TO_DO
        else:
            message = f"Nothing to add: all {there} point(s) were already there."
        if missing_casts:
            message += (" Not snapped to the " + " and ".join(missing_casts)
                        + " cast (choose it in Measurements > Points).")
        report(self, {'INFO'}, message)
        settings.current_name = ""          # Next starts at the first point of this step
        return {'FINISHED'}


class ORTHO_OT_AddContactPoints(bpy.types.Operator):
    """Add the 7 contact points per arch that bound the Lundström segments, each at the \
middle of your two tooth points that meet there. Move them where you would put the divider. \
Existing contact points are never moved"""
    bl_idname = "ortho.add_contact_points"
    bl_label = "Add Contact Points (Lundström)"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        # v0.12.1: a last step, after the user has placed the
        # tooth points, so their places are used.
        settings = context.scene.ortho_landmark_setup
        snap_to_face_once(context.scene)
        bpy.context.view_layer.update()
        snappers = {jaw: Snapper(context, cast_for(settings, jaw)) for jaw in ("upper", "lower")}
        needed = {b for _, _, _, between in contact_point_specs() for b in between}
        locations = {n: world(n) for n in needed if world(n) is not None}
        items, missing = contact_points(locations)

        added = 0
        for name, jaw, _, pos in items:
            if bpy.data.objects.get(name) is not None:
                continue                                   # never move an existing one
            add_empty(collection_for(context, name), name, snappers[jaw].snap(pos),
                      snappers[jaw].obj)
            added += 1

        message = f"Added {added} contact point(s)" + (
            " (existing ones left as they were). " + TO_DO if added
            else "." if missing else ": all were already there.")
        if missing:
            message += (" Not added where these tooth points are missing or not placed yet: "
                        + ", ".join(missing) + ".")
            report(self, {'WARNING'}, message)
        else:
            report(self, {'INFO'}, message)
        return {'FINISHED'}


class ORTHO_OT_LandmarkStep(bpy.types.Operator):
    """Select the previous / next landmark, in anatomical order (Shift+N / Shift+P). \
The view does not move"""
    bl_idname = "ortho.landmark_step"
    bl_label = "Next Point"
    bl_options = {'REGISTER'}

    direction: bpy.props.IntProperty(default=1)
    walk: bpy.props.EnumProperty(
        items=[('AUTO', "Auto", "Alignment points first, then the measurement points"),
               ('ALIGN', "Alignment", "The 4 alignment points"),
               ('MEASURE', "Measurement", "The measurement points, along the arches")],
        default='AUTO',
    )
    only_not_placed: bpy.props.BoolProperty(
        name="Only Not Placed", default=False, options={'SKIP_SAVE'},
        description="Pass over the points that are already placed")

    @classmethod
    def description(cls, context, properties):
        if properties.only_not_placed:
            return "Select the next point that you have not moved or confirmed yet"
        return cls.__doc__

    @logged
    def execute(self, context):
        settings = context.scene.ortho_landmark_setup
        snap_to_face_once(context.scene)
        walk = choose_walk(settings.current_name) if self.walk == 'AUTO' else self.walk
        names = points_there(context.scene, walk)
        if not names:
            button = "Add Occlusal Plane Points" if walk == "ALIGN" else "Add Measurement Points"
            report(self, {'WARNING'}, f"No points yet: press {button}.")
            return {'CANCELLED'}
        wanted = set(names_not_placed(names) if self.only_not_placed else names)
        if not wanted:
            report(self, {'INFO'}, "Every point of this step is placed.")
            return {'CANCELLED'}
        i = (names.index(settings.current_name) if settings.current_name in names
             else -1 if self.direction > 0 else 0)
        i = (i + self.direction) % len(names)
        while names[i] not in wanted:
            i = (i + self.direction) % len(names)
        select_point(context, bpy.data.objects[names[i]])
        return {'FINISHED'}


def points_there(scene, walk):
    """The names Previous / Next visit: the points of the walk that exist, in
    order (v0.13.0: only those the ticked analyses need)."""
    return [name for name, _ in walk_order(walk, chosen_analyses(scene))
            if bpy.data.objects.get(name) is not None]


def select_point(context, obj):
    """Make `obj` the current point: selected, alone, and active."""
    context.scene.ortho_landmark_setup.current_name = obj.name
    if obj.hide_get():
        obj.hide_set(False)
    for other in context.selected_objects:
        other.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj      # v0.12.1: the view is not moved


class ORTHO_OT_ConfirmPoint(bpy.types.Operator):
    """The selected point is already right where the plugin suggested it: count it as placed, \
and go to the next point that is not placed yet (Shift+Enter)"""
    bl_idname = "ortho.confirm_point"
    bl_label = "Confirm and Next"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        if obj is None or not obj.select_get() or obj.mode != 'OBJECT' or is_placed(obj):
            cls.poll_message_set("Select a point that is not placed yet, in Object Mode")
            return False
        return True

    @logged
    def execute(self, context):
        obj = context.active_object
        confirm(obj)
        context.scene.ortho_landmark_setup.current_name = obj.name
        walk = "ALIGN" if obj.name in ALIGN_NAMES else "MEASURE"
        names = points_there(context.scene, walk)
        waiting = names_not_placed(names)
        if obj.name in names and waiting:
            bpy.ops.ortho.landmark_step(direction=1, walk=walk, only_not_placed=True)
        report(self, {'INFO'}, f"{obj.name} confirmed. " + (
            f"{len(waiting)} not placed yet." if waiting else "Every point of this step is placed."))
        return {'FINISHED'}


# ----------------------------------------------------------------- settings and panel
class ORTHO_OT_ChooseAnalyses(bpy.types.Operator):
    """Tick or untick every analysis"""
    bl_idname = "ortho.choose_analyses"
    bl_label = "Choose All Analyses"
    bl_options = {'REGISTER', 'UNDO'}

    tick: bpy.props.BoolProperty(default=True)

    def execute(self, context):
        for name in choice_names():
            setattr(context.scene.ortho_analyses, name, self.tick)
        return {'FINISHED'}


class ORTHO_OT_SameChoices(bpy.types.Operator):
    """Tick the same analyses as in another .blend file, for example T0's when you start T4. \
The other file is only read"""
    bl_idname = "ortho.same_choices"
    bl_label = "Same Choices as..."
    bl_options = {'REGISTER', 'UNDO'}

    filepath: bpy.props.StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE'})
    filter_glob: bpy.props.StringProperty(default="*.blend", options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    @logged
    def execute(self, context):
        path = bpy.path.abspath(self.filepath)
        if not os.path.isfile(path):
            report(self, {'ERROR'}, "Choose a .blend file.")
            return {'CANCELLED'}
        if bpy.data.filepath and os.path.samefile(path, bpy.data.filepath):
            report(self, {'ERROR'}, "This is the file that is open; choose another one.")
            return {'CANCELLED'}
        try:
            ticked = analyses_in_file(path)
        except Exception as e:
            report(self, {'ERROR'}, f"Could not read {os.path.basename(path)}: {e}")
            return {'CANCELLED'}
        for name in choice_names():
            setattr(context.scene.ortho_analyses, name, name in ticked)
        report(self, {'INFO'}, f"Ticked as in {os.path.basename(path)}: "
               + (", ".join(label(name) for name in ticked) or "no analysis") + ".")
        return {'FINISHED'}


def analyses_in_file(path):
    """The analyses ticked in another .blend file, as it was last saved. In a
    file without choices (an older one) all are ticked, as when it is opened.
    The file's scene is read into a temporary place, not into the open file."""
    with bpy.data.temp_data() as temporary:
        with temporary.libraries.load(path) as (there, here):
            if not there.scenes:
                raise ValueError("it has no scene")
            here.scenes = there.scenes[:1]
        return chosen_analyses(here.scenes[0])


# v0.13.0: one tick box per analysis, saved in the .blend file.
# The boxes are made from the list in core/analysis_points.py, so a new
# analysis added there gets its box. All ticked by default: a case behaves
# as before until something is unticked.
AnalysisChoices = type("AnalysisChoices", (bpy.types.PropertyGroup,), {
    "__annotations__": {
        module.NAME: bpy.props.BoolProperty(
            name=text, default=True,
            description=f"Place the points for {text} and show it in the report")
        for module, text, _ in CHOICES
    },
})


class LandmarkSetupSettings(bpy.types.PropertyGroup):
    upper_cast: bpy.props.PointerProperty(
        name="Upper Cast", type=bpy.types.Object,
        poll=lambda self, obj: obj.type == 'MESH',
        description="New upper landmarks are put on this model. Empty = UpperBase",
    )
    lower_cast: bpy.props.PointerProperty(
        name="Lower Cast", type=bpy.types.Object,
        poll=lambda self, obj: obj.type == 'MESH',
        description="New lower landmarks are put on this model. Empty = LowerBase",
    )
    current_name: bpy.props.StringProperty(name="Current Point", default="")
    snap_target_set: bpy.props.BoolProperty(
        name="Snap Target Set", default=False, options={'HIDDEN'},
        description="The toolkit has set this file's snap target to Face once "
                    "(blender/snapping.py)")


class VIEW3D_PT_LandmarkSetup(bpy.types.Panel):
    bl_label = "Points"
    bl_idname = "VIEW3D_PT_landmark_setup"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_parent_id = "VIEW3D_PT_dental_tools"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.ortho_landmark_setup
        draw_analysis_choice(layout, context.scene)
        layout.prop(settings, "upper_cast")
        layout.prop(settings, "lower_cast")
        layout.operator("ortho.add_landmarks", icon='EMPTY_AXIS').only_align = False

        draw_stepper(layout, context.scene, 'MEASURE')
        # v0.12.1: last step, after the tooth points are where the user wants them
        if lundstrom.NAME in chosen_analyses(context.scene):
            layout.operator("ortho.add_contact_points", icon='EMPTY_AXIS')


def draw_analysis_choice(layout, scene):
    """The analyses tick boxes, with All / None (v0.13.0)."""
    box = layout.box()
    row = box.row()
    row.label(text="Analyses", icon='CHECKBOX_HLT')
    sub = row.row(align=True)
    sub.operator("ortho.choose_analyses", text="All").tick = True
    sub.operator("ortho.choose_analyses", text="None").tick = False
    box.operator("ortho.same_choices", icon='FILE_BLEND')
    grid = box.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
    for module, text, _ in CHOICES:
        grid.prop(scene.ortho_analyses, module.NAME, text=text)


NAMES_SHOWN = 6           # names of points not placed yet in the panel


def draw_stepper(layout, scene, walk):
    """Previous / Next buttons, what the current point marks, and the points
    not placed yet."""
    settings = scene.ortho_landmark_setup
    row = layout.row(align=True)
    op = row.operator("ortho.landmark_step", text="Previous", icon='TRIA_LEFT')
    op.direction, op.walk = -1, walk
    op = row.operator("ortho.landmark_step", text="Next", icon='TRIA_RIGHT')
    op.direction, op.walk = 1, walk
    layout.label(text="Keys: Shift+N next, Shift+P previous (Object Mode)")
    names = walk_names(walk)
    if settings.current_name in names:
        box = layout.box()
        box.label(text=settings.current_name, icon='EMPTY_AXIS')
        box.label(text=descriptions()[settings.current_name])
        if names_not_placed([settings.current_name]):
            box.label(text="Not placed yet: move it, or confirm it", icon='ERROR')
    waiting = names_not_placed(points_there(scene, walk))
    if waiting:
        layout.operator("ortho.confirm_point", text="Confirm and Next (Shift+Enter)",
                        icon='CHECKMARK')
        box = layout.box()
        box.label(text=f"Not placed yet: {len(waiting)} (red rings)", icon='ERROR')
        column = box.column(align=True)
        for name in waiting[:NAMES_SHOWN]:
            column.label(text=name)
        if len(waiting) > NAMES_SHOWN:
            column.label(text=f"... and {len(waiting) - NAMES_SHOWN} more")
        op = box.operator("ortho.landmark_step", text="Next Not Placed", icon='TRIA_RIGHT')
        op.direction, op.walk, op.only_not_placed = 1, walk, True


def draw_align_button(layout, context):
    """Step 1 button and the alignment points' Previous / Next, drawn in
    the Align panel (Setup tab)."""
    op = layout.operator("ortho.add_landmarks", text="Add Occlusal Plane Points", icon='EMPTY_AXIS')
    op.only_align = True
    draw_stepper(layout, context.scene, 'ALIGN')


# ----------------------------------------------------------------- keys
# v0.12.1: Shift+N / Shift+P (and Shift+Enter, confirm) in Object Mode. Free there in
# Blender 5.0's default keymap (checked in its keymap file); in Edit Mode
# Blender keeps its own Shift+N (recalculate normals / handles).
# Changeable in Preferences > Keymap (search "Next Point").
_keymap_items = []


def register_keys():
    keyconfig = bpy.context.window_manager.keyconfigs.addon
    if keyconfig is None:                 # background mode without a key configuration
        return
    keymap = keyconfig.keymaps.new(name="Object Mode", space_type='EMPTY')
    for key, direction in (('N', 1), ('P', -1)):
        item = keymap.keymap_items.new("ortho.landmark_step", key, 'PRESS', shift=True)
        item.properties.direction = direction
        _keymap_items.append((keymap, item))
    item = keymap.keymap_items.new("ortho.confirm_point", 'RET', 'PRESS', shift=True)
    _keymap_items.append((keymap, item))


def unregister_keys():
    for keymap, item in _keymap_items:
        keymap.keymap_items.remove(item)
    _keymap_items.clear()


classes = (
    AnalysisChoices,
    LandmarkSetupSettings,
    ORTHO_OT_ChooseAnalyses,
    ORTHO_OT_SameChoices,
    ORTHO_OT_AddLandmarks,
    ORTHO_OT_AddContactPoints,
    ORTHO_OT_LandmarkStep,
    ORTHO_OT_ConfirmPoint,
    VIEW3D_PT_LandmarkSetup,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ortho_landmark_setup = bpy.props.PointerProperty(type=LandmarkSetupSettings)
    bpy.types.Scene.ortho_analyses = bpy.props.PointerProperty(type=AnalysisChoices)
    register_keys()


def unregister():
    unregister_keys()
    del bpy.types.Scene.ortho_analyses
    del bpy.types.Scene.ortho_landmark_setup
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
