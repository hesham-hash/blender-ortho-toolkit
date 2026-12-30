# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Case (v0.10.0): show several stages of one patient (T0, T1, aligner
steps...) together, superimpose them on the palatal rugae, and report how
each tooth moved.

Use it in a separate "case" .blend file. Each stage stays its own normal
.blend file; Link Stage links it in (it is not copied), so the landmarks
are edited in the stage file. See docs/case.md.
"""
import os

import bpy

from ..core.canine_points import PALATAL_POINTS
from ..core.measurements import rounded
from ..core.model import canine_movement as canine
from ..core.model.analysis import copied_points, movement_report
from ..core.paths import name_only, yaml_file_in
from ..core.version import toolkit_version
from ..blender import case_stages
from ..blender.alignment import ALIGNED, alignment_status
from ..blender.log import logged, report
from ..blender.preferences import SAVE_FIRST, blend_file_meta, record_full_path, unsaved_relative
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
        try:
            case_stages.link_stage(bpy.path.abspath(self.filepath), label)
        except Exception as e:
            report(self, {'ERROR'}, f"Could not link the stage: {e}")
            return {'CANCELLED'}
        report(self, {'INFO'}, f"Stage {label} linked.")
        return {'FINISHED'}


def few(names):
    """The first names of a list, for a message."""
    return ", ".join(names[:5]) + (" ..." if len(names) > 5 else "")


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
                added, removed = case_stages.update_stage(label)
            except Exception as e:
                report(self, {'ERROR'}, f"Could not update the stage: {e}")
                failed = True
                continue
            if added:
                changes.append(f"{label}: {len(added)} new ({few(added)})")
            if removed:
                changes.append(f"{label}: {len(removed)} removed ({few(removed)})")
        if failed and not changes:
            return {'CANCELLED'}
        report(self, {'INFO'}, "Stages updated. " + ("; ".join(changes) or "No new objects") + ". If a "
               "rugae area, or a point used to superimpose, changed: superimpose again.")
        return {'FINISHED'}


class ORTHO_OT_RemoveStage(bpy.types.Operator):
    """Remove this stage from the case file (its own .blend file is not changed)"""
    bl_idname = "ortho.remove_stage"
    bl_label = "Remove Stage"
    bl_options = {'REGISTER', 'UNDO'}

    label: bpy.props.StringProperty()

    @logged
    def execute(self, context):
        case_stages.remove_stage(self.label)
        report(self, {'INFO'}, f"Stage {self.label} removed from the case file.")
        return {'FINISHED'}


class ORTHO_OT_MakeRugaeAreas(bpy.types.Operator):
    """In a stage file: build the standard rugae areas A and B on the selected upper model, from the rugae landmarks"""
    bl_idname = "ortho.make_rugae_areas"
    bl_label = "Make Rugae Areas"
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        obj = context.active_object
        if obj is None or obj.type != 'MESH':
            obj = bpy.data.objects.get("UpperBase")
        try:
            counts = case_stages.make_rugae_areas(obj)
        except Exception as e:
            report(self, {'ERROR'}, f"Could not make the rugae areas: {e}")
            return {'CANCELLED'}
        if alignment_status(context.scene) != ALIGNED:
            report(self, {'WARNING'}, "Scene is not aligned (or can't be checked): the "
                   "areas assume an aligned scene (+Y anterior). Run Align first.")
        b = (f"B: {counts['B']} vertices" if counts["B"] is not None
             else "B not made (place UR6_lingual_groove and UL6_lingual_groove)")
        level = {'WARNING'} if not counts["A"] else {'INFO'}
        report(self, level, f"{obj.name}: rugae area A: {counts['A']} vertices; {b}. "
               "Save this file, then superimpose in the case file.")
        return {'FINISHED'}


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
            if s.rugae_area == 'NONE':
                case_stages.remove_superimposition(s.moving_stage)
                report(self, {'INFO'}, f"{s.moving_stage} is back where its own file has it.")
                return {'FINISHED'}
            points = ticked_palatal_points(context.scene)
            if s.rugae_area == 'POINTS':
                result = case_stages.superimpose_on_points(s.fixed_stage, s.moving_stage, points)
                report(self, {'INFO'}, f"{s.moving_stage} superimposed on {s.fixed_stage} "
                       f"(points only): RMS {result.rms:.3f} mm, {result.pairs_used} points. "
                       "Small errors in the points become larger at the teeth; see the manual.")
                return {'FINISHED'}
            if s.start_from_points and len(points) < 3:
                raise ValueError("Tick at least 3 palatal points.")
            result = case_stages.superimpose(s.fixed_stage, s.moving_stage, area=s.rugae_area,
                                             start_points=points if s.start_from_points else ())
        except Exception as e:
            report(self, {'ERROR'}, f"Superimposition failed: {e}")
            return {'CANCELLED'}
        level = {'INFO'} if result.converged else {'WARNING'}
        note = "" if result.converged else " (did not fully settle; check visually)"
        report(self, level, f"{s.moving_stage} superimposed on {s.fixed_stage} "
               f"(area {s.rugae_area.lower() if s.rugae_area == 'MANUAL' else s.rugae_area}): RMS "
               f"{result.rms:.3f} mm, {result.pairs_used} points{note}")
        return {'FINISHED'}


def stage_file_text(path):
    """The stage's .blend file as the report names it: its file name, or
    its path relative to the case file when the Preferences allow paths."""
    return path if record_full_path() else name_only(path)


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
             "Medial 2/3 of the third rugae and 5 mm dorsal to them (vertex group rugae_A)"),
            ("B", "B: A + midpalatal stripe",
             "Area A plus a 6 mm stripe along the raphe back to the first molars' "
             "lingual grooves (vertex group rugae_B)"),
            ("MANUAL", "Manual", "Your own selection, vertex group 'rugae'"),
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
        box = layout.box()                       # v0.10.2
        box.label(text="In each stage file:")
        box.operator("ortho.make_rugae_areas", icon='GROUP_VERTEX')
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
            area = inst.get("ortho_superimposition_area", "")
            area = {"A": " A", "B": " B", "POINTS": " points"}.get(area, "")
            row.label(text=label if not on else f"{label}  on {on}{area}, RMS {rms:.3f} mm")
            # v0.10.1: landmarks and other objects (grids, curves) can be shown
            # on their own; hidden at first. Models follow the stage's eye icon.
            for group, icon in (("landmarks", 'EMPTY_AXIS'), ("other", 'CURVE_DATA')):
                coll = case_stages.group_collection(label, group)
                if coll is not None:
                    row.prop(coll, "hide_viewport", text="", icon=icon, invert_checkbox=True,
                             toggle=True)
            row.operator("ortho.remove_stage", text="", icon='X', emboss=False).label = label
        layout.separator()
        layout.prop(s, "fixed_stage")
        layout.prop(s, "moving_stage")
        layout.prop(s, "rugae_area")
        if s.rugae_area in ('A', 'B', 'MANUAL'):
            layout.prop(s, "start_from_points")
        if s.rugae_area == 'POINTS' or (s.start_from_points and s.rugae_area != 'NONE'):
            layout.column(align=True).prop(s, "palatal_points")
        layout.operator("ortho.superimpose_stages", icon='MOD_SHRINKWRAP')
        layout.separator()
        layout.prop(s, "output_path")
        layout.label(text="Using: " + movement_report_path(context.scene),
                     icon='PREFERENCES' if not s.output_path else 'FILE')
        layout.operator("ortho.export_movement", icon='EXPORT')


classes = (
    CaseSettings,
    ORTHO_OT_LinkStage,
    ORTHO_OT_UpdateStages,
    ORTHO_OT_RemoveStage,
    ORTHO_OT_MakeRugaeAreas,
    ORTHO_OT_SuperimposeStages,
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
