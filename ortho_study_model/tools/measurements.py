# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Dental Measurement Exporter.

Reads the landmark empties, computes tooth widths, arch widths, arch
length, overjet/overbite, curve of Spee etc. and writes them to a YAML
file; calculates the analyses and writes them to a PDF report next to the
.blend file (v0.13.0), and the numbers of the ticked analyses to a CSV table
next to the YAML file (core/study.py). The formulas and the list of
measurements live in core/measurements.py, the analyses in core/analyses/.

Class names, bl_idname and property names are the same as the old
measurements.py, so existing .blend files keep their settings.
"""
import os

import bpy

from ..core.analysis_points import MODULES, label, missing_points, without_choice
from ..core.extra_report import ExtraReportError, run_extra_report
from ..core.landmark_names import old_name
from ..core.analyses import compares_positions
from ..core.analyses.pdf import report_pdf_path
from ..core import study
from ..core.measurements import gather_measurements, rounded
from ..core.paths import by_folder, written_files
from ..core.version import toolkit_version
from ..blender.preferences import (SAVE_FIRST, blend_file_meta, draw_folder_used, file_settings,
                                   measurements_yaml_path, unsaved_relative)
from ..blender.alignment import ALIGNED, NOT_ALIGNED, alignment_status
from ..blender.chosen_analyses import all_choices, chosen_analyses
from ..blender.placed_points import is_placed
from ..blender.scene import get_curve_edges, get_world_location
from ..blender.units import units_warnings
from ..core.units import unit_settings_problem
from ..blender.ui import ORDER, TAB
from ..blender.log import logged, report

# These measurements read X/Y/Z directly, so they are only right in an
# aligned scene (occlusal plane = XY, +Y anterior, +Z up).
NEEDS_ALIGNMENT = "overjet, overbite, R2-R3 ... L3-L2"


def alignment_message(scene):
    """Warning text if the scene isn't (or can't be checked to be) aligned,
    otherwise "". Fix 8 (v0.5.0)."""
    status = alignment_status(scene)
    if status == ALIGNED:
        return ""
    if status == NOT_ALIGNED:
        problem = "Scene is not aligned to the occlusal plane"
    else:
        problem = "Alignment could not be checked (align landmarks missing or not placed yet)"
    return f"{problem}: {NEEDS_ALIGNMENT} assume an aligned scene. Run Align first."


# ----------------------------
# Reading landmarks from the scene
# ----------------------------
class SceneSource:
    """Gives core/measurements.py the landmark positions from the scene,
    in world coordinates (so parented landmarks are read correctly)."""

    def location(self, name):
        # Fix 15: a file whose landmarks were not converted yet still works
        # with the old short name (e.g. ur6m for UR6_mesial), but only if
        # there is no UR6_mesial: one that is not placed yet is an error.
        if bpy.data.objects.get(name) is None:
            old = old_name(name)
            if old is not None and bpy.data.objects.get(old) is not None:
                return get_world_location(old)
        return get_world_location(name)

    def curve_edges(self, name):
        return get_curve_edges(name)


def scene_provenance(scene):
    """Extra report fields saying how the numbers were made (v0.6.0).
    Added after the old meta keys; meta.landmarks_used is added by
    core.measurements.gather_measurements."""
    fields = {
        # None unless the Preferences allow the full path (folder names)
        "blend_path": blend_file_meta()["blend_path"],
        "toolkit_version": toolkit_version(),
        "blender_version": bpy.app.version_string,
        "alignment": alignment_status(scene),
        "units_warnings": units_warnings(scene),       # [] = none
        # v0.13.0: the analyses ticked in Measurements > Points;
        # the report shows only these (core.analyses.run_all reads it)
        "analyses": chosen_analyses(scene),
    }
    choices = all_choices(scene)
    if choices:                 # only then, for the same reason as below
        fields["choices"] = {name: {key: list(value) if isinstance(value, tuple) else value
                                    for key, value in chosen.items()}
                             for name, chosen in choices.items()}
    waiting = points_to_do(scene)[1]
    if waiting:                 # only then, so a finished case has the same keys as before
        fields["not_placed"] = waiting
    return fields


def point_object(name):
    """The landmark or curve, also under its old short name (fix 15, as
    SceneSource reads it), or None."""
    return bpy.data.objects.get(name) or bpy.data.objects.get(old_name(name) or "")


def points_to_do(scene):
    """(missing, not placed yet): names of the points the chosen analyses still
    need. A point not placed yet (blender/placed_points.py) is not measured."""
    chosen, choices = chosen_analyses(scene), all_choices(scene)
    missing = missing_points(chosen, lambda name: point_object(name) is not None, choices)
    waiting = missing_points(chosen, lambda name: name in missing or is_placed(point_object(name)),
                             choices)
    return missing, waiting


def for_the_case_file(scene):
    """The ticked analyses that are not in the report of one model: they compare
    positions, in the case file."""
    return [name for name in chosen_analyses(scene) if compares_positions(MODULES[name])]


def only_for_the_case_file(scene):
    """True if every ticked analysis is one of those: no PDF of this model."""
    return bool(chosen_analyses(scene)) and for_the_case_file(scene) == chosen_analyses(scene)


def position_problem(scene, name):
    """Why an analysis for the case file is not ready, or ""."""
    choices = all_choices(scene)
    if without_choice([name], choices):
        return "nothing chosen in it"
    lacking = missing_points([name], lambda p: point_object(p) is not None and is_placed(point_object(p)),
                             choices)
    return f"missing or not placed yet: {', '.join(lacking[:3])}{' ...' if len(lacking) > 3 else ''}" \
        if lacking else ""


def missing_points_message(scene, limit=8):
    """'3 point(s) missing for the chosen analyses: a, b, c', the same for the
    points not placed yet, or '' (v0.13.0)."""
    missing, waiting = points_to_do(scene)
    unchosen = without_choice(chosen_analyses(scene), all_choices(scene))
    return "; ".join(unchosen + [
        f"{len(names)} point(s) {what}: " + ", ".join(names[:limit])
        + (" ..." if len(names) > limit else "")
        for names, what in ((missing, "missing for the chosen analyses"),
                            (waiting, "not placed yet (move or confirm them)")) if names])


def table_path(yaml_path):
    """The CSV table is next to the YAML file, with the same name."""
    return os.path.splitext(yaml_path)[0] + ".csv"


def write_table_of(data, filepath):
    """Write the table of this file: the measurements the ticked analyses need
    and the values they give, not rounded. Returns the path, or None when no
    ticked analysis gives a number."""
    chosen = [name for name in data["meta"]["analyses"] if name in study.analysis_names()]
    if not chosen:
        return None
    rows = study.study_rows(chosen)
    values = [("", row, value) for row, value in zip(rows, study.row_values(rows, data))]
    study.write_table(filepath, study.DATA_COLUMNS, study.patient_rows(
        bpy.data.filepath, values, [toolkit_version(), bpy.app.version_string]))
    return filepath


def gather_scene_measurements():
    """Returns (data, errors) for the current scene."""
    bpy.context.view_layer.update()   # make sure matrix_world is up to date
    return gather_measurements(SceneSource(), blend_file_meta()["blend_file"],
                               provenance=scene_provenance(bpy.context.scene))


def export_measurements(filepath, pdf_path=None, extra_report=None):
    """Measures the scene once, then writes the YAML to `filepath` and, with
    a `pdf_path`, the PDF report there (v0.13.0). The PDF is calculated from
    the values as written in the YAML (rounded). With `extra_report` (a Python
    file of the user, core/extra_report.py), that one is then run on the same
    results.
    Without an analysis for the report of one model (only analyses that are
    compared in the case file are ticked), no PDF is written.
    Returns (missing measurement errors, analyses Results or None,
    {"PDF report", "table" or "extra report": error message}, [the table and the
    files of the extra report]). The YAML is written even if the others fail."""
    # Imported here, not at the top, so that if PyYAML is missing only the
    # export fails, not the whole extension (align etc. still load).
    from ..core.report import write_yaml
    from ..core.analyses import run_all
    from ..core.analyses.pdf import write_pdf

    data, errors = gather_scene_measurements()
    report = rounded(data)                   # round only here (fix 7)
    write_yaml(report, filepath)
    results, failed, extra_files = None, {}, []
    try:
        results = run_all(report)
        if pdf_path and not only_for_the_case_file(bpy.context.scene):
            write_pdf(results, pdf_path, case_name=os.path.basename(bpy.data.filepath),
                      version=toolkit_version())
    except Exception as e:                   # noqa: BLE001 (the YAML is still good)
        failed["PDF report"] = str(e)
    try:
        table = write_table_of(data, table_path(filepath))
        extra_files += [os.path.abspath(table)] if table else []
    except Exception as e:                   # noqa: BLE001 (a table open in Excel is locked)
        failed["table"] = str(e)
    if extra_report and results is not None:
        try:
            extra_files += run_extra_report(extra_report, results, filepath, toolkit_version())
        except ExtraReportError as e:
            failed["extra report"] = str(e)
    return errors, results, failed, extra_files


def analyses_message(results):
    """'Analyses skipped: pont (missing upper MPV), ...' or ''."""
    return f"Analyses skipped: {results.skipped_text()}" if results.skipped else ""


# ----------------------------
# Operators
# ----------------------------
class OBJECT_OT_ExportDentalMeasurements(bpy.types.Operator):
    bl_idname = "object.export_dental_measurements"
    bl_label = "📏 Export Dental Measurements"
    bl_description = ("Writes the measurements to a YAML file in the Output Folder, and the "
                      "analyses to a PDF report next to the .blend file and a CSV table next to the YAML file")
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        pdf_path = report_pdf_path(bpy.data.filepath)     # None for an unsaved file
        filepath = bpy.path.abspath(measurements_yaml_path(context.scene))   # fix 16

        if unsaved_relative(measurements_yaml_path(context.scene)):
            report(self, {'ERROR'}, SAVE_FIRST)
            return {'CANCELLED'}

        try:
            errors, results, failed, extra_files = export_measurements(
                filepath, pdf_path, file_settings().get("extra_report"))
        except Exception as e:
            report(self, {'ERROR'}, f"Export failed: {e}")
            return {'CANCELLED'}

        if not pdf_path:
            report(self, {'WARNING'}, "No PDF report: save the .blend file first "
                                      "(the PDF is written next to it).")
        for what, problem in failed.items():
            report(self, {'WARNING'}, f"Not written: the {what} ({problem})")
        if results is not None and analyses_message(results):
            report(self, {'WARNING'}, analyses_message(results))

        not_aligned = alignment_message(context.scene)
        if not_aligned:
            report(self, {'WARNING'}, not_aligned)
        for problem in units_warnings(context.scene):      # A3 (v0.6.0)
            report(self, {'WARNING'}, problem)

        # v0.12.1: the full path of every file written, in the message and
        # in the panel (with Open Folder). Where the files go is unchanged.
        later = for_the_case_file(context.scene)
        if later:
            report(self, {'INFO'}, ", ".join(label(name) for name in later)
                   + ": compared in the case file, so not in this report.")
        no_pdf = "PDF report" in failed or only_for_the_case_file(context.scene)
        written = written_files(pdf_path, filepath, no_pdf, extra_files)
        remember_export(context, written)
        where = ", ".join(written)
        # v0.13.0: only the points the CHOSEN analyses need are reported
        # missing or not placed yet (the measurements of the others are simply not there).
        missing = missing_points_message(context.scene, limit=5)
        if missing:
            report(self, {'WARNING'}, f"Exported to {where}, but " + missing)
        else:
            report(self, {'INFO'}, "Dental measurements exported to " + where)

        return {'FINISHED'}


# v0.12.1: the files of the last export, shown in the panel. Kept on the
# WindowManager (not saved in the .blend), with the .blend path, so another
# file opened later does not show them.
def remember_export(context, files):
    context.window_manager.ortho_last_export = "\n".join([bpy.data.filepath] + files)


def last_export(context):
    """The files of this .blend file's last export in this session, or []."""
    lines = context.window_manager.ortho_last_export.split("\n")
    if len(lines) < 2 or lines[0] != bpy.data.filepath:
        return []
    return lines[1:]


class ORTHO_OT_OpenExportFolder(bpy.types.Operator):
    """Open this folder in the file manager"""
    bl_idname = "ortho.open_export_folder"
    bl_label = "Open Folder"

    folder: bpy.props.StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        return "Open " + properties.folder

    def execute(self, context):
        if not os.path.isdir(self.folder):
            report(self, {'ERROR'}, "Folder not found: " + self.folder)
            return {'CANCELLED'}
        bpy.ops.wm.path_open(filepath=self.folder)
        return {'FINISHED'}


class OBJECT_OT_CheckDentalSetup(bpy.types.Operator):
    """Run the measurement pass without writing a file, just to see what's missing"""
    bl_idname = "object.check_dental_setup"
    bl_label = "Check Setup"
    bl_options = {'REGISTER'}

    @logged
    def execute(self, context):
        data, errors = gather_scene_measurements()
        from ..core.analyses import run_all      # v0.12.0: per analysis
        results = run_all(rounded(data))        # v0.13.0: the chosen ones only
        chosen = chosen_analyses(context.scene)
        missing = missing_points_message(context.scene)
        not_aligned = alignment_message(context.scene)
        if not_aligned:
            report(self, {'WARNING'}, not_aligned)
        unit_problems = units_warnings(context.scene)      # A3 (v0.6.0)
        for problem in unit_problems:
            report(self, {'WARNING'}, problem)
        if not chosen:
            report(self, {'WARNING'}, "No analysis is ticked (Measurements > Points): "
                                      "the report would be empty.")
            return {'FINISHED'}
        if missing:
            report(self, {'WARNING'}, missing)
        skipped = [results.skipped_text()] if results.skipped else []
        not_ready = [name for name in for_the_case_file(context.scene) if position_problem(context.scene, name)]
        skipped += [f"{name} ({position_problem(context.scene, name)})" for name in not_ready]
        if skipped:
            ready = len(chosen) - len(results.skipped) - len(not_ready)
            report(self, {'WARNING'},
                   f"Analyses ready: {ready} of {len(chosen)} chosen; "
                   f"skipped: {', '.join(skipped)}")
        else:
            report(self, {'INFO'}, f"All {len(chosen)} chosen analyses ready: "
                                   + ", ".join(label(n) for n in chosen) + ".")
        if not missing and not not_aligned and not unit_problems:
            report(self, {'INFO'}, "All points placed. Ready to export.")
        return {'FINISHED'}


# ----------------------------
# Scene properties
# ----------------------------
class DentalExportSettings(bpy.types.PropertyGroup):
    # v0.12.1: a folder (was a file picker that asked for a file name);
    # the file name is added. A saved value ending in .yaml still works.
    output_path: bpy.props.StringProperty(
        name="Output Folder",
        description="Folder for the exported YAML file (<.blend name>_measurements.yaml). "
                    "Empty = the folder set in the extension's Preferences",
        default="",      # fix 16: was a hard-coded path
        subtype='DIR_PATH',
    )


# ----------------------------
# UI Panel
# ----------------------------
class VIEW3D_PT_DentalPanel(bpy.types.Panel):
    bl_label = "Measurements"
    bl_idname = "VIEW3D_PT_dental_tools"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = TAB["measurements"]
    bl_order = ORDER["measurements"]

    def draw(self, context):
        layout = self.layout
        settings = context.scene.dental_export_settings

        pdf_path = report_pdf_path(bpy.data.filepath)              # v0.13.0
        if pdf_path:
            layout.label(text="PDF: " + os.path.basename(pdf_path), icon='FILE')
        else:
            layout.label(text="Save the file to export the PDF report", icon='INFO')
        layout.prop(settings, "output_path")
        draw_folder_used(layout, measurements_yaml_path, context.scene,
                         icon='PREFERENCES' if not settings.output_path else 'FILE')
        units = context.scene.unit_settings            # A3 (v0.6.0), settings only:
        if unit_settings_problem(units.system, units.scale_length):   # cheap enough to draw
            layout.label(text="Scene units: 1 unit is not 1 mm (see Check Setup)", icon='ERROR')
        layout.separator()
        layout.operator("object.check_dental_setup", icon='CHECKMARK')
        layout.operator("object.export_dental_measurements", icon='EXPORT')

        files = last_export(context)                                # v0.12.1
        if files:
            box = layout.box()
            box.label(text="Last export:")
            for folder, names in by_folder(files):
                col = box.column(align=True)
                col.label(text=folder, icon='FILE_FOLDER')
                for name in names:
                    col.label(text=name, icon='FILE')
                col.operator("ortho.open_export_folder", icon='FILEBROWSER').folder = folder


# ----------------------------
# Registration
# ----------------------------
classes = (
    DentalExportSettings,
    OBJECT_OT_ExportDentalMeasurements,
    ORTHO_OT_OpenExportFolder,
    OBJECT_OT_CheckDentalSetup,
    VIEW3D_PT_DentalPanel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.dental_export_settings = bpy.props.PointerProperty(type=DentalExportSettings)
    bpy.types.WindowManager.ortho_last_export = bpy.props.StringProperty()   # v0.12.1


def unregister():
    del bpy.types.WindowManager.ortho_last_export
    del bpy.types.Scene.dental_export_settings
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
