# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Case (v0.10.0): show several stages of one patient (T0, T1, aligner
steps...) together, superimpose them on the palatal rugae, and report how
each tooth moved.

Use it in a separate "case" .blend file. Each stage stays its own normal
.blend file; Link Stage links it in (it is not copied), so the landmarks of
the teeth are edited in the stage file. The points of the superimposition and
of the reference plane are placed here, on each model. See docs/case.md.

The panel shows only the steps that are left for the chosen pair of stages:
steps_left().
"""
import os

import bpy

from ..core.canine_points import PALATAL_POINTS
from ..core.settings import SettingsError
from ..core.superimposition_points import DESCRIPTIONS, points_needed
from ..core.measurements import rounded
from ..core.model import canine_movement as canine
from ..core.model.analysis import copied_points, movement_report
from ..core.paths import name_only, yaml_file_in
from ..core.version import toolkit_version
from ..blender import case_points, case_stages
from ..blender.log import logged, report
from ..blender.preferences import SAVE_FIRST, blend_file_meta, record_full_path, unsaved_relative
from ..blender.placed_points import confirm, is_placed
from ..blender.snapping import snap_to_face_once
from ..blender.ui import ORDER, TAB
from .canine_movement import chosen, ticked_palatal_points

# Blender needs the strings of dynamic enum items to stay alive.
_stage_items = []


def stage_items(self, context):
    _stage_items.clear()
    for label in case_stages.stage_instances():
        _stage_items.append((label, label, f"Stage {label}"))
    if not _stage_items:
        _stage_items.append(("NONE", "(no stages)", "Link a stage first"))
    return _stage_items


def default_report_path():
    name = bpy.path.display_name_from_filepath(bpy.data.filepath) if bpy.data.filepath else "case"
    return f"//{name}_movement.yaml"


def movement_report_path(scene):
    """The Output Folder + <case>_movement.yaml; empty = next to the case file.
    v0.12.1: a saved value ending in .yaml is used as it is."""
    path = scene.ortho_case.output_path
    if not path:
        return default_report_path()
    return yaml_file_in(path, os.path.basename(default_report_path()))


class ORTHO_OT_LinkStage(bpy.types.Operator):
    """Link a stage .blend file (e.g. T1) into this case file"""
    bl_idname = "ortho.link_stage"
    bl_label = "Link Stage"
    bl_options = {'REGISTER', 'UNDO'}

    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default="*.blend", options={'HIDDEN'})
    label: bpy.props.StringProperty(
        name="Stage name",
        description="Name of the stage, e.g. T0, T1, aligner_05. Empty = the file name")

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    @logged
    def execute(self, context):
        if not self.filepath or not os.path.isfile(bpy.path.abspath(self.filepath)):
            report(self, {'ERROR'}, "Choose a .blend file.")
            return {'CANCELLED'}
        if bpy.data.filepath and os.path.samefile(bpy.path.abspath(self.filepath), bpy.data.filepath):
            report(self, {'ERROR'}, "This is the case file itself; choose a stage file.")
            return {'CANCELLED'}
        label = self.label or bpy.path.display_name_from_filepath(self.filepath)
        s = context.scene.ortho_case
        before, fixed = list(case_stages.stage_instances()), s.fixed_stage
        try:
            case_stages.link_stage(bpy.path.abspath(self.filepath), label)
        except Exception as e:
            report(self, {'ERROR'}, f"Could not link the stage: {e}")
            return {'CANCELLED'}
        if before:                      # ready to superimpose the new stage on the fixed one
            s.fixed_stage, s.moving_stage = fixed, label
        report(self, {'INFO'}, f"Stage {label} linked.")
        return {'FINISHED'}


def few(names):
    """The first names of a list, for a message."""
    return ", ".join(names[:5]) + (" ..." if len(names) > 5 else "")


def what_to_do(label, problem):
    """A fit_problem() of a stage as a sentence with the way out."""
    kind, words = problem
    if kind == case_stages.CHECK_AGAIN:
        return f"{label}: {words}. Check the fit and press Fit Is Right, or superimpose it again."
    return f"{label}: {words}. Superimpose it again."


class ORTHO_OT_UpdateStages(bpy.types.Operator):
    """Bring in what changed in the stage files since they were linked, also new and deleted points. \
Save the stage files first. The superimposition is kept"""
    bl_idname = "ortho.update_stages"
    bl_label = "Update Stages"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        changes, failed = [], False
        for label in case_stages.stage_instances():
            try:
                added, removed, moved = case_stages.update_stage(label)
            except Exception as e:
                report(self, {'ERROR'}, f"Could not update the stage: {e}")
                failed = True
                continue
            if added:
                changes.append(f"{label}: {len(added)} new ({few(added)})")
            if removed:
                changes.append(f"{label}: {len(removed)} removed ({few(removed)})")
            if moved:
                changes.append(moved)
        for label in case_stages.stage_instances():
            problem = case_stages.fit_problem(label)
            if problem:
                report(self, {'WARNING'}, what_to_do(label, problem))
        if failed and not changes:
            return {'CANCELLED'}
        report(self, {'INFO'}, "Stages updated. " + ("; ".join(changes) or "No new objects") + ". If a "
               "hand-made rugae area, or a point used to superimpose, changed: superimpose again.")
        return {'FINISHED'}


class ORTHO_OT_RemoveStage(bpy.types.Operator):
    """Remove this stage, and its points in this file, from the case file (its own .blend file is \
not changed)"""
    bl_idname = "ortho.remove_stage"
    bl_label = "Remove Stage"
    bl_options = {'REGISTER', 'UNDO'}

    label: bpy.props.StringProperty()

    @logged
    def execute(self, context):
        case_stages.remove_stage(self.label)
        report(self, {'INFO'}, f"Stage {self.label} removed from the case file.")
        return {'FINISHED'}


# ----------------------------------------------------------------- what is left to do
def superimposition_points(scene, label):
    """Names of the points the chosen superimposition needs on this stage."""
    s = scene.ortho_case
    moving = label == s.moving_stage
    if not moving and label != s.fixed_stage:
        return []
    area = s.rugae_area
    if moving and area in ('A', 'B') and case_stages.uses_saved_area(label, area):
        area = 'MANUAL'                 # an older stage file that has the area already
    return points_needed(area, ticked_palatal_points(scene), s.start_from_points, moving)


def reference_points(scene, label):
    """Names of the points the ticked canine movement methods need on this
    stage for the reference plane (and for the rugae line)."""
    try:
        choice, _ = chosen(scene)
    except SettingsError:               # shown in the Canine Movement box
        return []
    first = label == next(iter(case_stages.stage_instances()))
    return [name for name in canine.points_needed(choice, first) if name in DESCRIPTIONS]


def lacking(label, names):
    absent, waiting = case_stages.missing_points(label, names)
    return absent + waiting


def steps_left(scene, read_shape=False):
    """What is left to do for the chosen pair of stages, in order: a list of
    (step, stage, point names). The steps: LINK, CHOOSE, POINTS, SUPERIMPOSE,
    CHECK, REFERENCE."""
    s, instances = scene.ortho_case, case_stages.stage_instances()
    if len(instances) < 2:
        return [("LINK", "", [])]
    if s.fixed_stage == s.moving_stage:
        return [("CHOOSE", "", [])]
    steps, moving = [], instances[s.moving_stage]
    problem = case_stages.fit_problem(s.moving_stage, read_shape)
    if s.rugae_area == 'NONE':
        if "ortho_superimposed_on" in moving:
            steps.append(("SUPERIMPOSE", s.moving_stage, []))
    elif (moving.get("ortho_superimposed_on") != s.fixed_stage
          or moving.get("ortho_superimposition_area") != s.rugae_area
          or (problem and problem[0] == case_stages.SUPERIMPOSE_AGAIN)):
        for label in (s.moving_stage, s.fixed_stage):
            names = lacking(label, superimposition_points(scene, label))
            if names:
                steps.append(("POINTS", label, names))
        steps += [("SUPERIMPOSE", s.moving_stage, []), ("CHECK", s.moving_stage, [])]
    elif problem or not moving.get("ortho_fit_checked"):
        steps.append(("CHECK", s.moving_stage, []))
    for label in instances:
        names = lacking(label, reference_points(scene, label))
        if names:
            steps.append(("REFERENCE", label, names))
    return steps


STEP_WORDS = {
    "LINK": "Link the stages, one by one",
    "CHOOSE": "Choose two different stages",
    "POINTS": "{label}: place the points to superimpose",
    "SUPERIMPOSE": "Superimpose {label}",
    "CHECK": "{label}: check the fit by eye",
    "REFERENCE": "{label}: place the reference points",
}


# ----------------------------------------------------------------- the points
class ORTHO_OT_AddCasePoints(bpy.types.Operator):
    """Put the points that are missing at suggested places on this model, ready to be moved. They \
are kept in this case file and move with the stage. Existing points are never moved"""
    bl_idname = "ortho.add_case_points"
    bl_label = "Add Points"
    bl_options = {'REGISTER', 'UNDO'}

    label: bpy.props.StringProperty()
    reference: bpy.props.BoolProperty(
        name="Reference Points",
        description="The points of the reference plane, not those of the superimposition")

    @logged
    def execute(self, context):
        scene = context.scene
        if self.label not in case_stages.stage_instances():
            report(self, {'ERROR'}, "Choose a stage.")
            return {'CANCELLED'}
        names = (reference_points if self.reference else superimposition_points)(scene, self.label)
        snap_to_face_once(scene)
        try:
            added = case_stages.add_points(self.label, names)
        except Exception as e:
            report(self, {'ERROR'}, f"Could not add the points: {e}")
            return {'CANCELLED'}
        if added and not case_stages.stage_is_aligned(self.label):
            report(self, {'WARNING'}, f"{self.label} is not aligned in its own file (or it can't be "
                   "checked): the suggested places are far off, and areas A and B need an aligned file.")
        report(self, {'INFO'}, f"{self.label}: added {len(added)} point(s) at suggested places. Move "
               "each one to its place, or confirm it." if added else "Nothing to add.")
        case_stages.show_only(self.label)
        if added:
            select_point(context, self.label, added[0])
        return {'FINISHED'}


def select_point(context, label, name):
    obj = case_points.points_of(case_stages.stage_instances()[label])[name]
    context.view_layer.update()
    if obj.hide_get():
        obj.hide_set(False)
    for other in context.selected_objects:
        other.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj
    context.scene.ortho_case.current_point = obj.name


def walk(label):
    """The points a stage has in this file, in the order to place them."""
    points = case_points.points_of(case_stages.stage_instances()[label])
    return [name for name in DESCRIPTIONS if name in points]


def step(context, label, direction, waiting_only=False):
    """Select the next (1) or previous (-1) point of a stage. With waiting_only,
    the next one that is not placed yet, if there is one."""
    names, current = walk(label), context.scene.ortho_case.current_point
    current = current[len(label) + 1:] if current.startswith(label + " ") else ""
    start = names.index(current) if current in names else (-1 if direction > 0 else 0)
    order = [names[(start + direction * i) % len(names)] for i in range(1, len(names) + 1)]
    if waiting_only:
        points = case_points.points_of(case_stages.stage_instances()[label])
        order = [name for name in order if not is_placed(points[name])]
        if not order:
            return
    name = order[0]
    case_stages.show_only(label)
    select_point(context, label, name)


class ORTHO_OT_CasePointStep(bpy.types.Operator):
    """Select the previous / next point of this stage, and show only this stage, so that the point \
snaps to the right model. The view does not move"""
    bl_idname = "ortho.case_point_step"
    bl_label = "Next Point"
    bl_options = {'REGISTER', 'UNDO'}

    label: bpy.props.StringProperty()
    direction: bpy.props.IntProperty(default=1)

    @logged
    def execute(self, context):
        if self.label not in case_stages.stage_instances() or not walk(self.label):
            report(self, {'WARNING'}, "No points yet: press Add Points.")
            return {'CANCELLED'}
        snap_to_face_once(context.scene)
        step(context, self.label, self.direction)
        return {'FINISHED'}


class ORTHO_OT_ConfirmCasePoint(bpy.types.Operator):
    """The selected point is already right where it was suggested. Goes on to the next one"""
    bl_idname = "ortho.confirm_case_point"
    bl_label = "Already Right"
    bl_options = {'REGISTER', 'UNDO'}

    label: bpy.props.StringProperty()

    @logged
    def execute(self, context):
        obj = context.active_object
        points = {}
        if self.label in case_stages.stage_instances():
            points = case_points.points_of(case_stages.stage_instances()[self.label])
        if obj is None or obj not in points.values():
            report(self, {'WARNING'}, f"Select a point of {self.label} first (Previous / Next).")
            return {'CANCELLED'}
        confirm(obj)
        context.scene.ortho_case.current_point = obj.name
        report(self, {'INFO'}, f"{obj.name}: placed.")
        step(context, self.label, 1, waiting_only=True)
        return {'FINISHED'}


# ----------------------------------------------------------------- the superimposition
class ORTHO_OT_SuperimposeStages(bpy.types.Operator):
    """Move the moving stage so its palate fits the fixed stage's: on the chosen area, on the ticked points, or both"""
    bl_idname = "ortho.superimpose_stages"
    bl_label = "Superimpose on Rugae"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        s = context.scene.ortho_case
        if s.fixed_stage == "NONE" or s.fixed_stage == s.moving_stage:
            report(self, {'ERROR'}, "Choose two different stages.")
            return {'CANCELLED'}
        try:
            for label in (s.fixed_stage, s.moving_stage):
                words = case_stages.follow_model(label)
                if words:
                    report(self, {'WARNING'}, words + ".")
            if s.rugae_area == 'NONE':
                case_stages.remove_superimposition(s.moving_stage)
                report(self, {'INFO'}, f"{s.moving_stage} is back where its own file has it.")
                return {'FINISHED'}
            points = ticked_palatal_points(context.scene)
            if s.rugae_area == 'POINTS':
                result = case_stages.superimpose_on_points(s.fixed_stage, s.moving_stage, points)
                self.show(context)
                report(self, {'INFO'}, f"{s.moving_stage} superimposed on {s.fixed_stage} "
                       f"(points only): RMS {result.rms:.3f} mm, {result.pairs_used} points. "
                       "Small errors in the points become larger at the teeth; see the manual.")
                return {'FINISHED'}
            if s.start_from_points and len(points) < 3:
                raise ValueError("Tick at least 3 palatal points.")
            if (s.rugae_area != 'MANUAL'
                    and not case_stages.uses_saved_area(s.moving_stage, s.rugae_area)
                    and not case_stages.stage_is_aligned(s.moving_stage)):
                report(self, {'WARNING'}, f"{s.moving_stage} is not aligned in its own file (or it "
                       "can't be checked): areas A and B assume an aligned file (+Y anterior).")
            result = case_stages.superimpose(s.fixed_stage, s.moving_stage, area=s.rugae_area,
                                             start_points=points if s.start_from_points else ())
        except Exception as e:
            report(self, {'ERROR'}, f"Superimposition failed: {e}")
            return {'CANCELLED'}
        self.show(context)
        level = {'INFO'} if result.converged else {'WARNING'}
        note = "" if result.converged else " (did not fully settle; check visually)"
        report(self, level, f"{s.moving_stage} superimposed on {s.fixed_stage} "
               f"(area {s.rugae_area.lower() if s.rugae_area == 'MANUAL' else s.rugae_area}): RMS "
               f"{result.rms:.3f} mm, {result.pairs_used} points{note}")
        return {'FINISHED'}

    def show(self, context):
        """Show both stages without their points, to look at the fit."""
        s = context.scene.ortho_case
        instances = case_stages.stage_instances()
        for label in (s.fixed_stage, s.moving_stage):
            instances[label].hide_viewport = False
            case_stages.show_points(label, False)
        if "ortho_fit_models" not in instances[s.moving_stage]:
            report(self, {'WARNING'}, "Can't tell which model is the upper one, so a later change of "
                   "it will not be noticed. Name it UpperBase in the stage files.")


# Two colours that stay apart for colour-blind users too. Blender shows a linked
# stage in the colour of its empty, so the stage files are not touched.
FIT_COLORS = {"fixed": (0.10, 0.35, 0.75, 1.0), "moving": (1.0, 0.45, 0.05, 1.0)}


class ORTHO_OT_ShowFit(bpy.types.Operator):
    """Show the two stages in two colours, blue = fixed and orange = moving. Where they fit well \
both colours are mixed in small spots; one plain colour means that model lies in front. Press \
again to go back"""
    bl_idname = "ortho.show_fit"
    bl_label = "Show in Two Colours"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        s = context.scene.ortho_case
        shading = getattr(context.space_data, "shading", None)
        if s.colors_before:
            if shading is not None:
                shading.type, shading.color_type = s.colors_before.split()
            s.colors_before = ""
            return {'FINISHED'}
        if s.fixed_stage == s.moving_stage:
            report(self, {'ERROR'}, "Choose two different stages.")
            return {'CANCELLED'}
        for label, instance in case_stages.stage_instances().items():
            instance.hide_viewport = label not in (s.fixed_stage, s.moving_stage)
            case_stages.show_points(label, False)
        instances = case_stages.stage_instances()
        instances[s.fixed_stage].color = FIT_COLORS["fixed"]
        instances[s.moving_stage].color = FIT_COLORS["moving"]
        s.colors_before = "SOLID MATERIAL"
        if shading is not None:
            s.colors_before = f"{shading.type} {shading.color_type}"
            shading.type, shading.color_type = 'SOLID', 'OBJECT'
        return {'FINISHED'}


class ORTHO_OT_ConfirmFit(bpy.types.Operator):
    """You have looked at the fit of the moving stage and it is right"""
    bl_idname = "ortho.confirm_fit"
    bl_label = "Fit Is Right"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        s = context.scene.ortho_case
        try:
            case_stages.confirm_fit(s.moving_stage)
        except (KeyError, ValueError) as e:
            report(self, {'ERROR'}, str(e))
            return {'CANCELLED'}
        if s.colors_before:
            bpy.ops.ortho.show_fit()
        report(self, {'INFO'}, f"{s.moving_stage}: fit checked.")
        return {'FINISHED'}


def stage_file_text(path):
    """The stage's .blend file as the report names it: its file name, or
    its path relative to the case file when the Preferences allow paths."""
    return path if record_full_path() else name_only(path)


def reasons_not_to_measure():
    """Sentences, for the stages whose numbers would be wrong: a model was
    aligned or trimmed after it was superimposed, or after its points were
    placed in this file."""
    case_stages.refresh_stages()
    reasons = []
    for label in case_stages.stage_instances():
        problem = case_stages.fit_problem(label)
        if problem:
            reasons.append(what_to_do(label, problem))
        elif case_stages.points_left_behind(label):
            reasons.append(f"{label}: it was aligned again after its points were placed in this file. "
                           "Press Update Stages.")
    return reasons


class ORTHO_OT_ExportMovement(bpy.types.Operator):
    """Write how each tooth moved from the first stage to every later stage (YAML)"""
    bl_idname = "ortho.export_movement"
    bl_label = "Export Tooth Movement"
    bl_options = {'REGISTER'}

    @logged
    def execute(self, context):
        from ..core.report import write_yaml       # PyYAML only needed here
        if unsaved_relative(movement_report_path(context.scene)):
            report(self, {'ERROR'}, SAVE_FIRST)
            return {'CANCELLED'}
        choice, _ = chosen(context.scene)
        refused = reasons_not_to_measure()
        if refused:
            report(self, {'ERROR'}, "Nothing exported. " + " ".join(refused))
            return {'CANCELLED'}
        not_measured = []
        filepath = bpy.path.abspath(movement_report_path(context.scene))
        try:
            case, reads = case_stages.read_case(bpy.path.display_name_from_filepath(bpy.data.filepath))
            data, errors = movement_report(case)
            instances = case_stages.stage_instances()
            meta = {
                **blend_file_meta(),
                "toolkit_version": toolkit_version(),
                "blender_version": bpy.app.version_string,
                "stages": {
                    label: {
                        "file": stage_file_text(inst["ortho_stage_file"]),
                        "superimposed_on": inst.get("ortho_superimposed_on"),
                        "superimposition_rms_mm": inst.get("ortho_superimposition_rms_mm"),
                        "superimposition_area": inst.get("ortho_superimposition_area"),
                    } for label, inst in instances.items()
                },
                "not_measured": errors,
            }
            for label, inst in instances.items():
                if "ortho_superimposition_points" in inst:
                    meta["stages"][label]["superimposition_points"] = inst["ortho_superimposition_points"]
            labels = list(instances)
            places = {label: case_stages.landmark_places(label) for label in labels}
            copied = {label: copied_points(places[labels[0]], places[label]) for label in labels[1:]}
            for label, names in copied.items():
                if names:
                    meta["stages"][label]["copied_points"] = names
            if choice.methods:
                stages, planes = case_stages.read_canine_stages()
                data["canine_movement"] = {"occlusal_plane_from": planes, **canine.report(stages, choice)}
                not_measured = data["canine_movement"]["not_measured"]
            write_yaml(rounded({"meta": meta, **data}), filepath)
        except Exception as e:
            report(self, {'ERROR'}, f"Export failed: {e}")
            return {'CANCELLED'}
        not_superimposed = [l for l, i in list(instances.items())[1:]
                            if "ortho_superimposed_on" not in i]
        if not_superimposed:
            report(self, {'WARNING'}, "Not superimposed yet: " + ", ".join(not_superimposed)
                   + ". Movement is then measured in each file's own position.")
        if errors:
            report(self, {'WARNING'}, f"{len(errors)} tooth/teeth not measured: "
                   + "; ".join(errors[:5]) + (" ..." if len(errors) > 5 else ""))
        if not_measured:
            report(self, {'WARNING'}, f"Canine movement: {len(not_measured)} value(s) not measured: "
                   + "; ".join(not_measured[:5]) + (" ..." if len(not_measured) > 5 else ""))
        if not choice.methods:
            report(self, {'WARNING'}, "No canine movement in the report: no method is ticked in this "
                   "case file (ticks in the stage files don't count here).")
        for label, names in copied.items():
            if names:
                report(self, {'WARNING'}, f"{label}: {len(names)} point(s) are exact copies of "
                       f"{labels[0]}'s: {few(names)}. If {label}'s file began as a copy, place them "
                       "again on its own model.")
        for label in labels:
            waiting = case_stages.not_placed(label)
            if waiting:
                report(self, {'WARNING'}, f"{label}: {len(waiting)} point(s) not placed yet, so not "
                       f"measured: {few(waiting)}.")
            added, deleted = case_stages.not_up_to_date(label)
            if added or deleted:
                report(self, {'WARNING'}, f"{label} is not up to date: {few(added + deleted)}. Press "
                       "Update Stages and export again.")
        report(self, {'INFO'}, f"Tooth movement exported to {filepath}")
        return {'FINISHED'}


class CaseSettings(bpy.types.PropertyGroup):
    fixed_stage: bpy.props.EnumProperty(name="Fixed", items=stage_items,
                                        description="Stage that stays in place (usually T0)")
    moving_stage: bpy.props.EnumProperty(name="Moving", items=stage_items,
                                         description="Stage that is moved onto the fixed one")
    rugae_area: bpy.props.EnumProperty(
        name="Area",
        description="What the superimposition uses. A and B: Vasilakos et al. 2017",
        items=(
            ("A", "A: 3rd rugae + 5 mm",
             "Medial 2/3 of the third rugae and 5 mm dorsal to them. Needs the ends of the third "
             "rugae on the moving stage"),
            ("B", "B: A + midpalatal stripe",
             "Area A plus a 6 mm stripe along the raphe back to the first molars' "
             "lingual grooves. Needs these too"),
            ("MANUAL", "Manual", "Your own selection: the vertex group 'rugae' in the moving stage's file"),
            ("POINTS", "Points only", "No area: fit the ticked palatal points (at least 3)"),
            ("NONE", "None", "No superimposition: put the moving stage back where its own file has it"),
        ),
        default="A",
    )
    start_from_points: bpy.props.BoolProperty(
        name="Start from Points", default=False,
        description="First fit the ticked palatal points, then the area. For stages that are "
                    "far apart")
    palatal_points: bpy.props.EnumProperty(
        name="Palatal Points", options={'ENUM_FLAG'},
        description="Points used to superimpose, placed on both stages. Tick at least 3",
        items=[(name, words, name, 1 << i) for i, (name, words) in enumerate(PALATAL_POINTS.items())])
    current_point: bpy.props.StringProperty(name="Current Point", default="")
    colors_before: bpy.props.StringProperty(
        name="Shading Before", default="", options={'HIDDEN'},
        description="The viewport shading to go back to while the fit is shown in two colours")
    # v0.12.1: a folder (was a file picker that asked for a file name).
    output_path: bpy.props.StringProperty(
        name="Output Folder", subtype='DIR_PATH', default="",
        description="Folder for the tooth movement YAML file (<case file name>_movement.yaml). "
                    "Empty = next to the case file")


class VIEW3D_PT_OrthoCase(bpy.types.Panel):
    bl_label = "Case (Stages)"
    bl_idname = "VIEW3D_PT_ortho_case"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = TAB["case"]
    bl_order = ORDER["case"]
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        s = context.scene.ortho_case
        layout.operator("ortho.link_stage", icon='LINK_BLEND')
        stages = case_stages.stage_instances()
        if stages:
            layout.operator("ortho.update_stages", icon='FILE_REFRESH')
        box = layout.box()
        if not stages:
            box.label(text="No stages linked yet")
        for label, inst in stages.items():
            row = box.row(align=True)
            row.prop(inst, "hide_viewport", text="", emboss=False,
                     icon='HIDE_ON' if inst.hide_viewport else 'HIDE_OFF')
            on = inst.get("ortho_superimposed_on")
            rms = inst.get("ortho_superimposition_rms_mm")
            row.label(text=label)
            # v0.10.1: landmarks and other objects (grids, curves) can be shown
            # on their own; hidden at first. Models follow the stage's eye icon.
            for group, icon in (("landmarks", 'EMPTY_AXIS'), ("other", 'CURVE_DATA')):
                coll = case_stages.group_collection(label, group)
                if coll is not None:
                    row.prop(coll, "hide_viewport", text="", icon=icon, invert_checkbox=True,
                             toggle=True)
            coll = bpy.data.collections.get(case_points.collection_name(label))
            if coll is not None:
                row.prop(coll, "hide_viewport", text="", icon='EMPTY_ARROWS', invert_checkbox=True,
                         toggle=True)
            row.operator("ortho.remove_stage", text="", icon='X', emboss=False).label = label
            if on:
                area = inst.get("ortho_superimposition_area", "")
                area = {"A": "area A, ", "B": "area B, ", "POINTS": "points, "}.get(area, "")
                box.label(text=f"on {on}: {area}RMS {rms:.3f} mm")
            problem = problem_words(label)
            if problem:
                box.label(text=problem, icon='ERROR')
        layout.separator()
        layout.prop(s, "fixed_stage")
        layout.prop(s, "moving_stage")
        layout.prop(s, "rugae_area")
        if s.rugae_area in ('A', 'B', 'MANUAL'):
            layout.prop(s, "start_from_points")
        if s.rugae_area == 'POINTS' or (s.start_from_points and s.rugae_area != 'NONE'):
            layout.column(align=True).prop(s, "palatal_points")
        draw_steps(layout, context.scene)
        layout.separator()
        layout.prop(s, "output_path")
        layout.label(text="Using: " + movement_report_path(context.scene),
                     icon='PREFERENCES' if not s.output_path else 'FILE')
        layout.operator("ortho.export_movement", icon='EXPORT')


def problem_words(label):
    """The line under a stage in the panel, or ""."""
    try:
        problem = case_stages.fit_problem(label, read_shape=False)
        if problem is None and case_stages.points_left_behind(label):
            return "Aligned again: press Update Stages"
    except ValueError as e:                         # no upper model any more
        return str(e)
    if problem is None:
        return ""
    return "Changed: " + ("superimpose again" if problem[0] == case_stages.SUPERIMPOSE_AGAIN
                          else "check the fit again")


def draw_steps(layout, scene):
    """The steps that are left, in order; the first one with its buttons."""
    s = scene.ortho_case
    try:
        steps = steps_left(scene)
    except ValueError as e:
        layout.label(text=str(e), icon='ERROR')
        return
    box = layout.box()
    for number, (kind, label, names) in enumerate(steps, start=1):
        words = STEP_WORDS[kind].format(label=label)
        if kind == "SUPERIMPOSE" and s.rugae_area == 'NONE':
            words = f"Put {label} back where its own file has it"
        box.label(text=f"{number}. {words}")
        if number > 1:
            continue
        if kind in ("POINTS", "REFERENCE"):
            draw_points(box, scene, label, names, kind == "REFERENCE")
        elif kind == "SUPERIMPOSE":
            box.operator("ortho.superimpose_stages", icon='MOD_SHRINKWRAP')
        elif kind == "CHECK":
            box.operator("ortho.show_fit", icon='MOD_BOOLEAN', depress=bool(s.colors_before))
            box.operator("ortho.confirm_fit", icon='CHECKMARK')
            box.operator("ortho.superimpose_stages", text="Superimpose Again", icon='MOD_SHRINKWRAP')
    if not steps:
        box.label(text=f"{s.moving_stage} on {s.fixed_stage}: checked"
                  if s.rugae_area != 'NONE' else "Nothing left to do here", icon='CHECKMARK')
        if s.rugae_area != 'NONE':
            box.operator("ortho.show_fit", icon='MOD_BOOLEAN', depress=bool(s.colors_before))
            box.operator("ortho.superimpose_stages", text="Superimpose Again", icon='MOD_SHRINKWRAP')
            if walk(s.moving_stage):
                draw_walk(box, s, s.moving_stage)


def draw_points(layout, scene, label, names, reference):
    """The buttons to add, walk through and confirm the points of one stage."""
    here = case_points.points_of(case_stages.stage_instances()[label])
    if not all(name in here for name in names):
        op = layout.operator("ortho.add_case_points", icon='EMPTY_AXIS')
        op.label, op.reference = label, reference
        return
    layout.label(text=f"{len(names)} not placed yet", icon='INFO')
    draw_walk(layout, scene.ortho_case, label)
    layout.label(text="Move it: G, then hold Ctrl to snap")
    layout.operator("ortho.confirm_case_point", icon='CHECKMARK').label = label


def draw_walk(layout, s, label):
    row = layout.row(align=True)
    for direction, text, icon in ((-1, "Previous", 'TRIA_LEFT'), (1, "Next", 'TRIA_RIGHT')):
        op = row.operator("ortho.case_point_step", text=text, icon=icon)
        op.label, op.direction = label, direction
    point = case_points.points_of(case_stages.stage_instances()[label]).get(
        s.current_point[len(label) + 1:])
    if point is not None and s.current_point == point.name:
        layout.label(text=DESCRIPTIONS[s.current_point[len(label) + 1:]],
                     icon='CHECKMARK' if is_placed(point) else 'EMPTY_AXIS')


classes = (
    CaseSettings,
    ORTHO_OT_LinkStage,
    ORTHO_OT_UpdateStages,
    ORTHO_OT_RemoveStage,
    ORTHO_OT_AddCasePoints,
    ORTHO_OT_CasePointStep,
    ORTHO_OT_ConfirmCasePoint,
    ORTHO_OT_SuperimposeStages,
    ORTHO_OT_ShowFit,
    ORTHO_OT_ConfirmFit,
    ORTHO_OT_ExportMovement,
    VIEW3D_PT_OrthoCase,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ortho_case = bpy.props.PointerProperty(type=CaseSettings)


def unregister():
    del bpy.types.Scene.ortho_case
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
