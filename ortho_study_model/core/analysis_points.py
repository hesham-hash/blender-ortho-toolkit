# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Which points each analysis needs. No bpy.

At the start of the measurement step the user ticks the analyses they
want (Analysis tab > Measurements > Points). Then:

  - "Add Measurement Points" adds only the points and curves those
    analyses need, and only the ones that are not there yet;
  - Previous / Next visit only those points;
  - Export, Check Setup and the PDF report show only the chosen analyses
    (the choice is written to the report as meta.analyses, which
    core.analyses.run_all reads).

Nothing here changes a measurement. The points are listed in the file of
each analysis (CURVES and POINTS in core/analyses/<name>.py).
tests/test_analysis_points.py checks those lists against the formulas: each
analysis runs with exactly its points, and is skipped if any one of them
is missing. An analysis with choices inside it (OPTIONS, e.g. which teeth) only
needs the points of those choices: needed() in its file.

The 3 occlusal plane points are placed in Setup (before Align); the curve
of Spee also reads them. occlusalplane.superior is optional for every
analysis (it only decides which way is "up"), so no analysis lists it.
"""
from .analyses import WITH_BOX, compares_positions
from .analysis_choices import first_choices, nothing_chosen

# (analysis module, label in the panel, names of the points and curves it can read)
# In the order of the tick boxes.
CHOICES = tuple((module, module.LABEL, [item.name for item in (*module.CURVES, *module.POINTS)])
                for module in WITH_BOX)
MODULES = {module.NAME: module for module in WITH_BOX}


def choice_names():
    """The analysis names (module NAME) that can be chosen, in the order of the boxes."""
    return list(MODULES)


def names_at_first():
    """The analyses ticked in a new file: all that are in the report of one
    model. The others compare positions, and ask for a choice first."""
    return [name for name, module in MODULES.items() if not compares_positions(module)]


def label(name):
    """'bolton' -> 'Bolton'."""
    return MODULES[name].LABEL


def points_for(names, choices=None):
    """Every point and curve the named analyses read in a timepoint file, each
    once, in the order of CHOICES. Unknown names raise KeyError.

    choices: {analysis name: what is chosen inside it}. An analysis with
    OPTIONS that is not in it gives all its points (choices=None), or those of
    a new file."""
    out = []
    for name in names:
        module = MODULES[name]
        if choices is None or not module.OPTIONS:
            found = [item.name for item in (*module.CURVES, *module.POINTS)]
        else:
            found = module.needed(choices.get(name) or first_choices(module))
        out += [point for point in found if point not in out]
    return out


def missing_points(names, exists, choices=None):
    """The points the named analyses need that `exists(point)` says are
    not there, in the order of points_for."""
    return [point for point in points_for(names, choices) if not exists(point)]


def without_choice(names, choices):
    """["Canine retraction: choose Methods ..."] for the named analyses in
    which the user still has to choose something."""
    lines = []
    for name in names:
        option = nothing_chosen(MODULES[name], choices.get(name) or first_choices(MODULES[name]))
        if option:
            lines.append(f"{label(name)}: nothing chosen in {option}")
    return lines
