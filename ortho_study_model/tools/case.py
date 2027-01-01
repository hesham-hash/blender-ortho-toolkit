# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Case (v0.10.0): show several stages of one patient (T0, T1, aligner
steps...) together, superimpose them on the palatal rugae, and compare them.

Use it in a separate "case" .blend file. Each stage stays its own normal
.blend file; Link Stage links it in (it is not copied), so the landmarks of
the teeth are edited in the stage file. The points of the superimposition and
of the reference plane are placed here, on each model. See docs/case.md.

What can be compared is read from the stage files: the analyses ticked there,
with their choices (blender/case_comparisons.py). The panel names what is
missing and in which file, and shows only the steps that are left for the
chosen pair of stages: steps_left(). A comparison of values, such as a width,
needs no superimposition, so nothing is asked for it.
"""
import os
import textwrap

import bpy

from ..core import compare, study
from ..core.analysis_choices import words as choice_words
from ..core.analysis_points import MODULES
from ..core.comparison_photos import TIMEPOINT_COLORS, scene_color
from ..core.settings import SettingsError
from ..core.superimposition_points import DESCRIPTIONS, PALATAL_POINTS, points_needed
from ..core.measurements import rounded
from ..core.model.analysis import copied_points
from ..core.paths import name_only, yaml_file_in
from ..core.version import toolkit_version
from ..blender import case_comparisons, case_points, case_stages
from ..blender.log import logged, report
from ..blender.preferences import SAVE_FIRST, blend_file_meta, record_full_path, unsaved_relative
from ..blender.placed_points import confirm, is_placed
from ..blender.snapping import snap_to_face_once
from ..blender.ui import ORDER, TAB
from .landmark_setup import NAMES_SHOWN, draw_current_point, draw_keys, draw_not_placed

LINE = 36                       # letters that fit on a line of the panel at its usual width

# Blender needs the strings of dynamic enum items to stay alive.
_stage_items = []


def stage_items(self, context):
    _stage_items.clear()
    for label in case_stages.stage_instances():
        _stage_items.append((label, label, f"Stage {label}"))
    if not _stage_items:
        _stage_items.append(("NONE", "(no stages)", "Link a stage first"))
    return _stage_items


def ticked_palatal_points(scene):
    """Names of the points ticked for the superimposition, in a fixed order."""
    ticked = scene.ortho_case.palatal_points
    return [name for name in PALATAL_POINTS if name in ticked]


def default_report_path():
    name = bpy.path.display_name_from_filepath(bpy.data.filepath) if bpy.data.filepath else "case"
    return f"//{name}_comparison.yaml"


def comparison_path(scene):
    """The Output Folder + <case>_comparison.yaml; empty = next to the case file.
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
    """Bring in what changed in the stage files since they were linked: points, models, and the \
analyses ticked there. Save the stage files first. The superimposition is kept"""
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
    """Names of the points the ticked comparisons need on this stage for their
    reference: what case_points() of the analysis files asks for."""
    return case_comparisons.points_in_case(case_comparisons.ticked(scene), label)


def needs_superimposition(scene):
    """Labels of the ticked comparisons that need the superimposition."""
    labels = dict(case_comparisons.names_and_labels())
    return [labels[name] for name in case_comparisons.ticked(scene)
            if case_comparisons.needs_superimposition(name)]


def wants_superimposition(scene):
    """True if a ticked comparison or the pictures need it, or the user asked for it."""
    s = scene.ortho_case
    return bool(s.superimpose_anyway or s.plain_views or needs_superimposition(scene))


def lacking(label, names):
    absent, waiting = case_stages.missing_points(label, names)
    return absent + waiting


def steps_left(scene, read_shape=False):
    """What is left to do, in order: a list of (step, stage, point names). The
    steps: LINK, CHOOSE, POINTS, SUPERIMPOSE, CHECK, NEXT, REFERENCE. Those of
    the superimposition are only there when a ticked comparison needs it, or
    when the user wants to superimpose anyway."""
    s, instances = scene.ortho_case, case_stages.stage_instances()
    if len(instances) < 2:
        return [("LINK", "", [])]
    steps = []
    if wants_superimposition(scene):
        steps += superimposition_steps(scene, instances, read_shape)
    for label in instances:
        names = lacking(label, reference_points(scene, label))
        if names:
            steps.append(("REFERENCE", label, names))
    return steps


def superimposition_steps(scene, instances, read_shape):
    """The steps for the chosen pair, then the other stages, one by one."""
    s = scene.ortho_case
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
    if s.rugae_area != 'NONE' and s.fixed_stage == next(iter(instances)):
        steps += [("NEXT", label, []) for label in case_comparisons.not_superimposed()
                  if label != s.moving_stage]
    return steps


STEP_WORDS = {
    "LINK": "Link the stages, one by one",
    "CHOOSE": "Choose two different stages",
    "POINTS": "{label}: place the points to superimpose",
    "SUPERIMPOSE": "Superimpose {label}",
    "CHECK": "{label}: check the fit by eye",
    "NEXT": "Superimpose {label} too",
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


def stage_of_the_step(scene):
    """The stage whose points the user is placing, for the keys: that of the
    first step that is left, or else that of the current point."""
    steps = steps_left(scene)
    if steps and steps[0][0] in ("POINTS", "REFERENCE"):
        return steps[0][1]
    current = bpy.data.objects.get(scene.ortho_case.current_point)
    return case_comparisons.is_case_point(current)


class ORTHO_OT_CasePointStep(bpy.types.Operator):
    """Select the previous / next point of this stage, and show only this stage, so that the point \
snaps to the right model. The view does not move"""
    bl_idname = "ortho.case_point_step"
    bl_label = "Next Point"
    bl_options = {'REGISTER', 'UNDO'}

    label: bpy.props.StringProperty(options={'SKIP_SAVE'})
    direction: bpy.props.IntProperty(default=1)
    only_not_placed: bpy.props.BoolProperty(
        name="Only Not Placed", default=False, options={'SKIP_SAVE'},
        description="Pass over the points that are already placed")

    @logged
    def execute(self, context):
        label = self.label or stage_of_the_step(context.scene)
        if label not in case_stages.stage_instances() or not walk(label):
            report(self, {'WARNING'}, "No points yet in this case file: press Add Points.")
            return {'CANCELLED'}
        snap_to_face_once(context.scene)
        step(context, label, self.direction, self.only_not_placed)
        return {'FINISHED'}


class ORTHO_OT_ConfirmCasePoint(bpy.types.Operator):
    """The selected point is already right where the plugin suggested it: count it as placed, \
and go to the next point that is not placed yet (Shift+Enter)"""
    bl_idname = "ortho.confirm_case_point"
    bl_label = "Confirm and Next"
    bl_options = {'REGISTER', 'UNDO'}

    label: bpy.props.StringProperty(options={'SKIP_SAVE'})

    @logged
    def execute(self, context):
        obj = context.active_object
        label = case_comparisons.is_case_point(obj)
        if not label or (self.label and label != self.label):
            report(self, {'WARNING'}, f"Select a point of {self.label or 'a stage'} first (Previous / Next).")
            return {'CANCELLED'}
        confirm(obj)
        context.scene.ortho_case.current_point = obj.name
        report(self, {'INFO'}, f"{obj.name}: placed.")
        step(context, label, 1, waiting_only=True)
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


# The colours of two timepoints on the pictures. Blender shows a linked stage in the
# colour of its empty, so the stage files are not touched.
FIT_COLORS = {"fixed": scene_color(TIMEPOINT_COLORS[0]), "moving": scene_color(TIMEPOINT_COLORS[1])}


class ORTHO_OT_ShowFit(bpy.types.Operator):
    """Show the two stages in two colours, dark green = fixed and dark yellow = moving. Where they \
fit well both colours are mixed in small spots; one plain colour means that model lies in front. Press \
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


def reasons_not_to_measure(names):
    """Sentences, for the stages whose numbers would be wrong: a model was
    aligned or trimmed after it was superimposed, or after its points were
    placed in this file. names: what is compared; values of each model do not
    depend on the superimposition."""
    case_stages.refresh_stages()
    superimposed = any(case_comparisons.needs_superimposition(name) for name in names)
    reasons = []
    for label in case_stages.stage_instances():
        problem = case_stages.fit_problem(label) if superimposed else None
        if problem:
            reasons.append(what_to_do(label, problem))
        elif (case_comparisons.points_in_case(names, label) or superimposed) \
                and case_stages.points_left_behind(label):
            reasons.append(f"{label}: it was aligned again after its points were placed in this file. "
                           "Press Update Stages.")
    return reasons


def take_care(names):
    """(what the reader has to know about the numbers, {stage: copied points}).
    Only about the points these comparisons use."""
    instances, wanted = case_stages.stage_instances(), case_comparisons.every_point(names)
    labels, notes = list(instances), []
    superimposed = any(case_comparisons.needs_superimposition(name) for name in names)
    # A copied point is also wrong when only the superimposition uses it.
    looked_at = wanted | set(DESCRIPTIONS) if superimposed else wanted
    places = {label: case_stages.landmark_places(label) for label in labels}
    copied = {}
    for label in labels[1:]:
        copied[label] = [name for name in copied_points(places[labels[0]], places[label])
                         if name in looked_at]
        if copied[label]:
            notes.append(f"{label}: {len(copied[label])} point(s) are exact copies of {labels[0]}'s: "
                         f"{few(copied[label])}. If {label}'s file began as a copy, place them again on "
                         "its own model.")
    if superimposed:
        missing = [label for label in labels[1:] if "ortho_superimposed_on" not in instances[label]]
        if missing:
            notes.append("Not superimposed yet: " + ", ".join(missing) + ". "
                         "Movement is then measured in each file's own position.")
    for name in names:
        source, others = case_comparisons.choices_of(name)[1:] if name in MODULES else ("", [])
        if others:
            notes.append(f"{MODULES[name].LABEL}: {', '.join(others)} has other choices than {source}. "
                         f"Those of {source} are used.")
    for label in labels:
        waiting = [name for name in case_stages.not_placed(label) if name in wanted]
        if waiting:
            notes.append(f"{label}: {len(waiting)} point(s) not placed yet, so not measured: {few(waiting)}.")
        added, deleted = case_stages.not_up_to_date(label)
        if added or deleted:
            notes.append(f"{label} is not up to date: {few(added + deleted)}. Press Update Stages and "
                         "export again.")
        elif case_stages.choices_changed(label):
            notes.append(f"{label} is not up to date: other analyses or choices are ticked in its file "
                         "now. Press Update Stages and export again.")
        if not case_stages.stage_is_aligned(label):
            notes.append(f"{label} is not aligned in its own file, or it can't be checked: values and "
                         "directions assume an aligned file.")
    return notes, copied


def stages_meta(copied):
    """The report lines about each stage."""
    meta = {}
    for label, inst in case_stages.stage_instances().items():
        meta[label] = {
            "file": stage_file_text(inst["ortho_stage_file"]),
            "superimposed_on": inst.get("ortho_superimposed_on"),
            "superimposition_rms_mm": inst.get("ortho_superimposition_rms_mm"),
            "superimposition_area": inst.get("ortho_superimposition_area"),
        }
        if "ortho_superimposition_points" in inst:
            meta[label]["superimposition_points"] = inst["ortho_superimposition_points"]
        if copied.get(label):
            meta[label]["copied_points"] = copied[label]
    return meta


def timepoint_lines(stages):
    """One line about each stage, for the PDF."""
    lines = []
    for label, stage in stages.items():
        line = f"{label}: {stage['file']}"
        if stage["superimposed_on"]:
            area = {"POINTS": "points", "MANUAL": "manual area"}.get(
                stage["superimposition_area"], f"area {stage['superimposition_area']}")
            line += (f", superimposed on {stage['superimposed_on']} ({area}, RMS "
                     f"{stage['superimposition_rms_mm']:.3f} mm)")
        lines.append(line)
    return lines


class ORTHO_OT_ExportComparison(bpy.types.Operator):
    """Write what is ticked above: a report (YAML and PDF) and a table (CSV) with the values at each \
timepoint and the changes from the first one"""
    bl_idname = "ortho.export_comparison"
    bl_label = "Export Comparison"
    bl_options = {'REGISTER'}

    @logged
    def execute(self, context):
        from ..core.compare_pdf import write_pdf   # PyYAML and fpdf2 only needed here
        from ..core.report import write_yaml
        path = comparison_path(context.scene)
        if unsaved_relative(path):
            report(self, {'ERROR'}, SAVE_FIRST)
            return {'CANCELLED'}
        labels, names = list(case_stages.stage_instances()), case_comparisons.ticked(context.scene)
        if len(labels) < 2:
            report(self, {'ERROR'}, "Link two timepoints or more first.")
            return {'CANCELLED'}
        if not names:
            report(self, {'ERROR'}, "Nothing is ticked: tick what to compare first.")
            return {'CANCELLED'}
        refused = reasons_not_to_measure(names)
        if refused:
            report(self, {'ERROR'}, "Nothing exported. " + " ".join(refused))
            return {'CANCELLED'}
        filepath = bpy.path.abspath(path)
        stem = os.path.splitext(filepath)[0]
        try:
            comparisons, movement, planes = case_comparisons.run(names)
            notes, copied = take_care(names)
            stages = stages_meta(copied)
            meta = {
                **blend_file_meta(),
                "toolkit_version": toolkit_version(),
                "blender_version": bpy.app.version_string,
                "stages": stages,
            }
            if planes:
                meta["occlusal_plane_from"] = planes
            if notes:
                meta["take_care"] = notes
            data = {"meta": meta, "comparisons": {c.name: compare.report_part(c) for c in comparisons},
                    **movement}
            write_yaml(rounded(data), filepath)
            study.write_table(stem + ".csv", study.DATA_COLUMNS, study.patient_rows(
                bpy.data.filepath, compare.table_values(comparisons, labels),
                [toolkit_version(), bpy.app.version_string]))
            write_pdf(stem + ".pdf", comparisons, labels, timepoint_lines(stages), notes,
                      case_name=os.path.basename(bpy.data.filepath) or None, version=toolkit_version())
        except Exception as e:
            report(self, {'ERROR'}, f"Export failed: {e}")
            return {'CANCELLED'}
        for text in notes:
            report(self, {'WARNING'}, text)
        for c in comparisons:
            if c.problems:
                report(self, {'WARNING'}, f"{c.label}: {len(c.problems)} not measured: "
                       + "; ".join(c.problems[:5]) + (" ..." if len(c.problems) > 5 else ""))
        report(self, {'INFO'}, f"Comparison exported to {filepath}, and the same name with .pdf and .csv")
        return {'FINISHED'}


# One tick per comparison, saved in the case file. None is ticked at first.
Comparisons = type("Comparisons", (bpy.types.PropertyGroup,), {
    "__annotations__": {
        name: bpy.props.BoolProperty(
            name=text, default=False,
            description=(f"Compare {text} between the timepoints" if name in MODULES else
                         "How each tooth moved, from all points of the tooth that both models have"))
        for name, text in case_comparisons.names_and_labels()
    },
})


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
    superimpose_anyway: bpy.props.BoolProperty(
        name="Superimpose the Timepoints", default=False,
        description="Show the steps of the superimposition although nothing that is ticked needs it, "
                    "for example to make pictures")
    plain_views: bpy.props.BoolProperty(
        name="Also the Models without Points", default=False,
        description="Save Views also makes the five standard views of the superimposed models, each "
                    "timepoint in its own colour, with nothing drawn on them")
    current_point: bpy.props.StringProperty(name="Current Point", default="")
    colors_before: bpy.props.StringProperty(
        name="Shading Before", default="", options={'HIDDEN'},
        description="The viewport shading to go back to while the fit is shown in two colours")
    # v0.12.1: a folder (was a file picker that asked for a file name).
    output_path: bpy.props.StringProperty(
        name="Output Folder", subtype='DIR_PATH', default="",
        description="Folder for the report and the table (<case file name>_comparison). "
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
        if len(stages) > 1:
            draw_comparisons(layout, context.scene)
            draw_superimposition(layout, context.scene)
        draw_steps(layout, context.scene)
        if len(stages) < 2:
            return
        layout.separator()
        layout.prop(s, "output_path")
        layout.label(text="Using: " + comparison_path(context.scene),
                     icon='PREFERENCES' if not s.output_path else 'FILE')
        layout.operator("ortho.export_comparison", icon='EXPORT')
        layout.prop(s, "plain_views")
        layout.operator("ortho.save_comparison_views", icon='RENDER_STILL')


def draw_comparisons(layout, scene):
    """What can be compared, and for a ticked one what is missing and where."""
    box = layout.box()
    box.label(text="Compare", icon='CHECKBOX_HLT')
    unread = case_comparisons.not_read()
    if unread:
        box.label(text=f"{', '.join(unread)}: not read yet", icon='ERROR')
        box.label(text="Press Update Stages")
    try:
        states = {label: case_stages.point_states(label) for label in case_stages.stage_instances()}
        labels = dict(case_comparisons.names_and_labels())
        for name in case_comparisons.listed():
            missing = case_comparisons.lacking(name, states)
            row = box.row()
            row.prop(scene.ortho_comparisons, name, text=labels[name])
            row.label(text="", icon='ERROR' if missing.any() else 'CHECKMARK')
            if getattr(scene.ortho_comparisons, name):
                draw_choices(box, name)
                draw_lacking(box, missing)
    except SettingsError as e:
        box.label(text=str(e), icon='ERROR')
    box.label(text="More: tick it in the timepoint files")


def draw_choices(layout, name):
    """What was chosen inside the analysis, in the timepoint files."""
    if name not in MODULES or not MODULES[name].OPTIONS:
        return
    choices, source, others = case_comparisons.choices_of(name)
    column = layout.column(align=True)
    if source:
        for label, chosen in choice_words(MODULES[name], choices):
            for line in textwrap.wrap(f"{label.split(' (')[0]}: {chosen}", LINE, subsequent_indent="    "):
                column.label(text=line)
    if others:
        column.label(text=f"{', '.join(others)} has other choices;", icon='ERROR')
        column.label(text=f"those of {source} are used")


def draw_lacking(layout, missing):
    """What is missing, by file, one name to a line: long names are cut off."""
    column = layout.column(align=True)
    if missing.nothing_chosen:
        column.label(text=f"Nothing chosen in {missing.nothing_chosen}:", icon='ERROR')
        column.label(text="choose it in a timepoint file")
    for label, absent, waiting in missing.in_file:
        for names, what in ((absent, "missing"), (waiting, "not placed yet")):
            if names:
                column.label(text=f"In {label}'s own file, {len(names)} {what}:", icon='ERROR')
                for name in names[:NAMES_SHOWN]:
                    column.label(text="    " + name)
                if len(names) > NAMES_SHOWN:
                    column.label(text=f"    ... and {len(names) - NAMES_SHOWN} more")
    if missing.in_file:
        column.label(text="Place and save them there,")
        column.label(text="then press Update Stages")
    if missing.here or missing.not_superimposed:
        column.label(text="In this file: see the steps below", icon='INFO')


def draw_superimposition(layout, scene):
    """The choices of the superimposition: only when they are needed."""
    s, needed = scene.ortho_case, needs_superimposition(scene)
    if needed:
        layout.label(text="Superimposition, needed for:")
        for name in needed:
            layout.label(text="    " + name)
    else:
        layout.prop(s, "superimpose_anyway")
        if not wants_superimposition(scene):
            return
    layout.prop(s, "fixed_stage")
    layout.prop(s, "moving_stage")
    layout.prop(s, "rugae_area")
    if s.rugae_area in ('A', 'B', 'MANUAL'):
        layout.prop(s, "start_from_points")
    if s.rugae_area == 'POINTS' or (s.start_from_points and s.rugae_area != 'NONE'):
        layout.column(align=True).prop(s, "palatal_points")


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
    superimposing = len(case_stages.stage_instances()) > 1 and wants_superimposition(scene)
    if not steps and not superimposing:
        return
    box = layout.box()
    for number, (kind, label, names) in enumerate(steps, start=1):
        text = STEP_WORDS[kind].format(label=label)
        if kind == "SUPERIMPOSE" and s.rugae_area == 'NONE':
            text = f"Put {label} back where its own file has it"
        box.label(text=f"{number}. {text}")
        if number > 1:
            continue
        if kind == "POINTS":
            draw_only_moving(box, scene)
        elif kind == "REFERENCE":
            draw_what_for(box, scene, label, names)
        if kind in ("POINTS", "REFERENCE"):
            draw_points(box, scene, label, names, kind == "REFERENCE")
        elif kind == "SUPERIMPOSE":
            box.operator("ortho.superimpose_stages", icon='MOD_SHRINKWRAP')
        elif kind == "CHECK":
            box.operator("ortho.show_fit", icon='MOD_BOOLEAN', depress=bool(s.colors_before))
            box.operator("ortho.confirm_fit", icon='CHECKMARK')
            box.operator("ortho.superimpose_stages", text="Superimpose Again", icon='MOD_SHRINKWRAP')
        elif kind == "NEXT":
            box.label(text=f"Choose {label} as Moving, above")
    if not steps:
        box.label(text=f"{s.moving_stage} on {s.fixed_stage}: checked"
                  if s.rugae_area != 'NONE' else "Nothing left to do here", icon='CHECKMARK')
        if s.rugae_area != 'NONE':
            box.operator("ortho.show_fit", icon='MOD_BOOLEAN', depress=bool(s.colors_before))
            box.operator("ortho.superimpose_stages", text="Superimpose Again", icon='MOD_SHRINKWRAP')
            if walk(s.moving_stage):
                draw_walk(box, s, s.moving_stage)


def draw_only_moving(layout, scene):
    """Say that the fixed stage needs no points, when that is so."""
    s = scene.ortho_case
    if not superimposition_points(scene, s.fixed_stage):
        text = (f"{s.fixed_stage} needs none for this: the area of {s.moving_stage} is fitted "
                f"onto the whole upper model of {s.fixed_stage}")
        for line in textwrap.wrap(text, LINE):
            layout.label(text=line)


def draw_what_for(layout, scene, label, names):
    """The reference points that are left, and the methods that need them."""
    reasons = case_comparisons.what_points_are_for(case_comparisons.ticked(scene), label)
    groups = {}                     # points for the same methods go together
    for name in names:
        groups.setdefault(tuple(reasons[name]), []).append(name)
    column = layout.column(align=True)
    for needed_for, points in groups.items():
        for name in points:
            column.label(text=name)
        for text in needed_for:
            for line in textwrap.wrap("for " + text, LINE, initial_indent="    ",
                                      subsequent_indent="        "):
                column.label(text=line)


def draw_points(layout, scene, label, names, reference):
    """The buttons to add, walk through and confirm the points of one stage."""
    here = case_points.points_of(case_stages.stage_instances()[label])
    if not all(name in here for name in names):
        op = layout.operator("ortho.add_case_points", icon='EMPTY_AXIS')
        op.label, op.reference = label, reference
        return
    draw_walk(layout, scene.ortho_case, label)
    layout.label(text="Move it: G, then hold Ctrl to snap")
    confirm_op, next_op = draw_not_placed(layout, names, "ortho.confirm_case_point", "ortho.case_point_step")
    confirm_op.label = next_op.label = label
    next_op.direction, next_op.only_not_placed = 1, True


def draw_walk(layout, s, label):
    row = layout.row(align=True)
    for direction, text, icon in ((-1, "Previous", 'TRIA_LEFT'), (1, "Next", 'TRIA_RIGHT')):
        op = row.operator("ortho.case_point_step", text=text, icon=icon)
        op.label, op.direction = label, direction
    draw_keys(layout)
    point = case_points.points_of(case_stages.stage_instances()[label]).get(
        s.current_point[len(label) + 1:])
    if point is not None and s.current_point == point.name:
        draw_current_point(layout, point.name, DESCRIPTIONS[s.current_point[len(label) + 1:]],
                           not is_placed(point))


classes = (
    CaseSettings,
    Comparisons,
    ORTHO_OT_LinkStage,
    ORTHO_OT_UpdateStages,
    ORTHO_OT_RemoveStage,
    ORTHO_OT_AddCasePoints,
    ORTHO_OT_CasePointStep,
    ORTHO_OT_ConfirmCasePoint,
    ORTHO_OT_SuperimposeStages,
    ORTHO_OT_ShowFit,
    ORTHO_OT_ConfirmFit,
    ORTHO_OT_ExportComparison,
    VIEW3D_PT_OrthoCase,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ortho_case = bpy.props.PointerProperty(type=CaseSettings)
    bpy.types.Scene.ortho_comparisons = bpy.props.PointerProperty(type=Comparisons)


def unregister():
    del bpy.types.Scene.ortho_comparisons
    del bpy.types.Scene.ortho_case
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
