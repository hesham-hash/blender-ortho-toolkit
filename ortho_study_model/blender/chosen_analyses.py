# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Which analyses are ticked in a .blend file, and what is chosen inside them.
Uses bpy.

The tick boxes and the choices are made from the analysis files
(tools/landmark_setup.py, scene.ortho_analyses), so a new analysis needs
nothing here. Several tools read them, and the case file reads them from the
timepoint files: choices_in_file().
"""
import bpy

from ..core.analysis_choices import first_choices
from ..core.analysis_points import MODULES, choice_names, names_at_first
from .preferences import file_settings


def option_name(module, option):
    """The name of the property that holds a choice inside an analysis."""
    return f"{module.NAME}__{option.name}"


def chosen_analyses(scene):
    """Names of the ticked analyses, in the order of the boxes. A scene without
    the setting (not registered) = those that are ticked in a new file."""
    ticks = getattr(scene, "ortho_analyses", None)
    if ticks is None:
        return names_at_first()
    return [name for name in choice_names() if getattr(ticks, name)]


def choices_in(scene, module):
    """(choices inside one analysis, True when they come from the settings
    file). The settings file is used while nothing is ticked in the .blend
    file. Raises SettingsError."""
    ticks = getattr(scene, "ortho_analyses", None)
    choices = first_choices(module)
    if ticks is not None:
        for option in module.OPTIONS:
            chosen = getattr(ticks, option_name(module, option))
            choices[option.name] = (tuple(value for value, _, _ in option.values if value in chosen)
                                    if option.many else chosen)
    if module.SETTING and not any(choices[o.name] for o in module.OPTIONS if o.many):
        from_file = file_settings().get(module.SETTING)
        if from_file is not None:
            return dict(from_file), True
    return choices, False


def all_choices(scene):
    """{name: choices} of the ticked analyses that have choices inside them."""
    return {name: choices_in(scene, MODULES[name])[0] for name in chosen_analyses(scene)
            if MODULES[name].OPTIONS}


def choices_in_file(path):
    """(ticked analyses, {name: choices}) of another .blend file, as it was last
    saved. A file without choices (an older one) gives what a new file has.
    The file's scene is read into a temporary place, not into the open file."""
    with bpy.data.temp_data() as temporary:
        with temporary.libraries.load(path) as (there, here):
            if not there.scenes:
                raise ValueError("it has no scene")
            here.scenes = there.scenes[:1]
        return chosen_analyses(here.scenes[0]), all_choices(here.scenes[0])
