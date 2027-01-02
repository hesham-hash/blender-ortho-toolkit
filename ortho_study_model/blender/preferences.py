# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Extension preferences (Edit > Preferences > Add-ons > OrthoStudyModel).

Fix 16 (v0.5.0): the output paths that used to be hard-coded defaults live
here. Each scene still has its own path field; when that field is EMPTY
(the new default) the path from the Preferences is used.

These defaults can also be kept in one text file outside the toolkit, the
settings file (core/settings.py). What it says wins over the fields here;
the Output Folder of a scene still wins over both.
"""
import os

import bpy

from ..core.paths import name_only, yaml_file_in
from ..core.settings import SettingsError, read_settings

# Default output folders: "//" = the folder of the .blend file.
DEFAULT_RENDER_DIR = "//"
# v0.12.1: the YAML setting picks a folder; the file name is added.
DEFAULT_YAML_DIR = "//"
MEASUREMENTS_ENDING = "_measurements.yaml"       # T0.blend -> T0_measurements.yaml

# Name of the extension's top package (e.g. "bl_ext.user_default.ortho_study_model"
# when installed, "ortho_study_model" in the tests).
PACKAGE = __package__.rpartition(".")[0]


# The settings in the settings file that also have a field in the Preferences.
FIELDS = {
    "render_folder": "render_output_dir",
    "measurements_folder": "measurements_yaml_path",
    "full_path_in_reports": "record_full_path",
}


def _keep_full_path(prefs, context):
    """The file window can give a path relative to the open .blend file ("//").
    The settings file is one for all .blend files, so keep its full path."""
    full = os.path.expanduser(bpy.path.abspath(prefs.settings_file))
    if full != prefs.settings_file:
        prefs.settings_file = full


class OrthoStudyModelPreferences(bpy.types.AddonPreferences):
    bl_idname = PACKAGE

    settings_file: bpy.props.StringProperty(
        name="Settings File",
        default="",
        subtype='FILE_PATH',
        update=_keep_full_path,
        description="Optional: a text file (.yaml) with your own folders and options. What it "
                    "says is used instead of the fields below. It can name a Python file that "
                    "runs after every export, so choose only a file you wrote or trust",
    )
    render_output_dir: bpy.props.StringProperty(
        name="Render Output Folder",
        default=DEFAULT_RENDER_DIR,
        subtype='DIR_PATH',
        description="Folder for rendered views when the scene's Output Folder is empty. "
                    "'//' = relative to the .blend file",
    )
    # v0.12.1: a folder (was a file picker that asked for a file name).
    # Same property name, so a saved value ending in .yaml still works.
    measurements_yaml_path: bpy.props.StringProperty(
        name="Measurements YAML Folder",
        default=DEFAULT_YAML_DIR,
        subtype='DIR_PATH',
        description="Folder for the exported measurements (<.blend name>" + MEASUREMENTS_ENDING
                    + ") when the scene's Output Folder is empty. '//' = relative to the .blend file",
    )

    # Folder names can identify a patient, so reports leave them out.
    record_full_path: bpy.props.BoolProperty(
        name="Write the Full .blend Path in Reports",
        default=False,
        description="Off: reports and rendered images hold only the file name. "
                    "On: they also hold the folders the .blend file is in, which "
                    "can contain a patient's name",
    )

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "settings_file")
        from_file = {}
        try:
            from_file = file_settings()
        except SettingsError as e:
            layout.label(text=str(e), icon='ERROR')
        for key, field in FIELDS.items():
            if key in from_file:
                draw_from_file(layout, self.bl_rna.properties[field].name, from_file[key])
            else:
                layout.prop(self, field)
        if "measurements_file" in from_file:
            draw_from_file(layout, "Measurements File Name", from_file["measurements_file"])
        if "extra_report" in from_file:
            draw_from_file(layout, "Extra Report", name_only(from_file["extra_report"]))

        # E5 (v0.6.0): where errors are logged
        from .log import log_path
        row = layout.row()
        row.label(text="Error log: " + log_path(), icon='TEXT')
        row.operator("ortho.open_log_folder", icon='FILE_FOLDER')


def draw_from_file(layout, name, value):
    """A greyed line instead of a field: the settings file decides this one."""
    if isinstance(value, bool):
        value = "on" if value else "off"
    row = layout.row()
    row.enabled = False
    row.label(text=f"{name}: {value}  (settings file)")


def get_preferences():
    """The extension's preferences, or None when it is not enabled as an
    add-on (e.g. imported by the tests); callers then use the defaults."""
    addon = bpy.context.preferences.addons.get(PACKAGE)
    return addon.preferences if addon is not None else None


# ----------------------------
# The settings file
# ----------------------------
_script_file = ""                # chosen by a batch script (--settings)
_last_read = {"file": None, "settings": {}}


def use_settings_file(path):
    """For the batch scripts, which run without Preferences: use this settings
    file ("" = none). Raises SettingsError when something in it is wrong."""
    global _script_file
    _script_file = os.path.abspath(path) if path else ""
    file_settings()


def file_settings():
    """What the settings file says ({} without one). Raises SettingsError when
    something in it is wrong; @logged shows that and stops the tool.
    Panels ask for this at every redraw, so the file is only read again
    after it has changed."""
    prefs = get_preferences()
    path = _script_file or (prefs.settings_file if prefs is not None else "")
    if not path:
        return {}
    try:
        info = os.stat(path)
        file = (path, info.st_mtime_ns, info.st_size)
    except OSError:
        file = None                                    # read_settings says why
    if file is None or file != _last_read["file"]:
        _last_read["settings"] = read_settings(path)
        _last_read["file"] = file
    return _last_read["settings"]


def draw_folder_used(layout, path_used, scene, icon='PREFERENCES'):
    """The "Using: ..." line of a panel, or what is wrong in the settings file."""
    try:
        layout.label(text="Using: " + path_used(scene), icon=icon)
    except SettingsError as e:
        layout.label(text=str(e), icon='ERROR')


# ----------------------------
# The folders and names to use
# ----------------------------
def record_full_path():
    """True when outputs may hold the full path of the .blend file. Off
    without Preferences (tests, scripts run from the source folder)."""
    if "full_path_in_reports" in file_settings():
        return file_settings()["full_path_in_reports"]
    prefs = get_preferences()
    return prefs.record_full_path if prefs is not None else False


def blend_file_meta():
    """The report lines that say which .blend file was measured: always its
    name; its full path only with the option in the Preferences (otherwise
    the line is there but empty, so every report has the same lines)."""
    path = bpy.data.filepath
    return {
        "blend_file": bpy.path.basename(path) or None,
        "blend_path": (path or None) if record_full_path() else None,
    }


# With the "//" defaults an unsaved file has no folder, so the tools stop with
# this message instead.
SAVE_FIRST = "Save the .blend file first: the output folder is relative to it."


def unsaved_relative(path):
    """True when `path` is relative to the .blend file ("//") but the file
    has not been saved yet, so there is no folder to write to."""
    return path.startswith("//") and not bpy.data.filepath


def render_output_dir(scene):
    """Scene's Output Folder, or if that is empty the folder in the settings
    file, or else the one in the Preferences."""
    from_file = file_settings()             # first: a mistake in the file stops every export
    if scene.dental_output_dir:
        return scene.dental_output_dir
    if "render_folder" in from_file:
        return from_file["render_folder"]
    prefs = get_preferences()
    return prefs.render_output_dir if prefs is not None else DEFAULT_RENDER_DIR


def measurements_file_name():
    """T0.blend -> "T0_measurements.yaml", so .blend files in the same folder
    never replace each other's measurements. The settings file can give one
    fixed name instead."""
    if "measurements_file" in file_settings():
        return file_settings()["measurements_file"]
    path = bpy.data.filepath
    name = bpy.path.display_name_from_filepath(path) if path else "untitled"
    return name + MEASUREMENTS_ENDING


def measurements_yaml_path(scene):
    """The measurements YAML file: in the scene's Output Folder, or if that is
    empty in the folder of the settings file, or else of the Preferences. A
    setting that holds a .yaml file (older files and preferences) is used as
    it is."""
    path = scene.dental_export_settings.output_path or file_settings().get("measurements_folder", "")
    if not path:
        prefs = get_preferences()
        path = prefs.measurements_yaml_path if prefs is not None else DEFAULT_YAML_DIR
    return yaml_file_in(path, measurements_file_name())


def register():
    bpy.utils.register_class(OrthoStudyModelPreferences)


def unregister():
    bpy.utils.unregister_class(OrthoStudyModelPreferences)
