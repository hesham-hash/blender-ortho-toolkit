# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The settings file: your own defaults in one small text file. No bpy.

    render_folder: "//renders"
    measurements_folder: "//../model"
    measurements_file: "case.yaml"
    full_path_in_reports: true
    extra_report: "my_report.py"
    canine_movement:
      methods: [along_raphe, rotation]
      canine_point: both

The file is kept outside the toolkit, is chosen once in the Preferences, and
every line is optional (docs/preferences.md). It only says WHERE and WHAT is
written: landmarks, formulas and limits are not settings, so the same version
of the toolkit gives everyone the same numbers. canine_movement chooses which
of the toolkit's methods are used for canine retraction, and the report names them.

A mistake in the file is never skipped: read_settings() raises SettingsError
with the line, and the export stops. Otherwise a typing error could send a
report to another folder without anyone noticing.
"""
import os
import re

from .analyses import WITH_BOX
from .analysis_choices import from_settings
from .paths import is_yaml_file, name_only

FULL_PATH = re.compile(r"/|[A-Za-z]:[\\/]|\\\\")     # Linux, Windows, Windows network


class SettingsError(ValueError):
    """The settings file cannot be used. The message says which line and why."""


# ----------------------------------------------------------------- one check per kind of value
# Each takes the value and the folder of the settings file, and returns the
# value to use or raises ValueError with what is wrong.
def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("must be a text")
    if not value.isprintable():            # "D:\new" in double quotes: \n is a new line
        raise ValueError(r"holds a hidden character: write \ as / or use 'single quotes'")
    return value


def _folder(value, settings_folder):
    if not (_text(value).startswith("//") or FULL_PATH.match(value)):
        raise ValueError("must start with // (the folder of the .blend file) or be a full path")
    return value


def _yaml_name(value, settings_folder):
    if name_only(_text(value)) != value or not is_yaml_file(value):
        raise ValueError("must be a file name that ends in .yaml, without a folder")
    return value


def _yes_no(value, settings_folder):
    if not isinstance(value, bool):
        raise ValueError("must be true or false")
    return value


def _script(value, settings_folder):
    if name_only(_text(value)) != value or not value.lower().endswith(".py"):
        raise ValueError("must be the name of a .py file next to the settings file")
    path = os.path.join(settings_folder, value)
    if not os.path.isfile(path):
        raise ValueError(f"there is no {value} next to the settings file")
    return path


def _choices_of(module):
    return lambda value, settings_folder: from_settings(module, value)


SETTINGS = {
    "render_folder": _folder,
    "measurements_folder": _folder,
    "measurements_file": _yaml_name,
    "full_path_in_reports": _yes_no,
    "extra_report": _script,
    # the usual choices of an analysis, e.g. canine_movement (SETTING in its file)
    **{module.SETTING: _choices_of(module) for module in WITH_BOX if module.SETTING},
}


# ----------------------------------------------------------------- reading the file
def read_settings(path):
    """The settings in the file, as a dict with only the lines it has.
    "extra_report" is given as a full path."""
    import yaml            # here, so that the other tools work without PyYAML

    name = name_only(path)

    def problem(text, line=None):
        return SettingsError(f"{name}{f', line {line}' if line else ''}: {text}")

    try:
        with open(path, encoding="utf-8-sig") as f:      # -sig: Windows Notepad
            text = f.read()
    except OSError as e:
        raise SettingsError(f"Settings file: cannot read {path} ({e.strerror})") from None
    except UnicodeDecodeError:
        raise problem("is not a text file") from None

    try:
        node = yaml.compose(text, Loader=yaml.SafeLoader)
        values = yaml.safe_load(text)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        what = getattr(e, "problem", None) or "is not a valid settings file"
        if "escape character" in what:                   # "D:\cases" in double quotes
            what += r" (write \ as / or use 'single quotes')"
        raise problem(what, mark.line + 1 if mark else None) from None

    if node is None:                                     # empty, or only comments
        return {}
    if not isinstance(values, dict):
        raise problem("each line must be  name: value", node.start_mark.line + 1)

    settings = {}
    folder = os.path.dirname(os.path.abspath(path))
    for key_node, _ in node.value:
        key, line = key_node.value, key_node.start_mark.line + 1
        if key not in SETTINGS:
            raise problem(f"unknown setting {key!r} (known: {', '.join(SETTINGS)})", line)
        if key in settings:
            raise problem(f"{key} is written twice", line)
        try:
            settings[key] = SETTINGS[key](values[key], folder)
        except ValueError as e:
            raise problem(f"{key} {e}", line) from None
    return settings
