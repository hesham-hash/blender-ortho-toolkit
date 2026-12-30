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
is missing.

The 3 occlusal plane points are placed in Setup (before Align); the curve
of Spee also reads them. occlusalplane.superior is optional for every
analysis (it only decides which way is "up"), so no analysis lists it.
"""
from .analyses import REPORT_ORDER

# (analysis module, label in the panel, names of the points and curves it reads)
# In the order of the report.
CHOICES = tuple((module, module.LABEL, [item.name for item in (*module.CURVES, *module.POINTS)])
                for module in REPORT_ORDER)


def choice_names():
    """The analysis names (module NAME) that can be chosen, in report order."""
    return [module.NAME for module, _, _ in CHOICES]


def label(name):
    """'bolton' -> 'Bolton'."""
    for module, text, _ in CHOICES:
        if module.NAME == name:
            return text
    raise KeyError(name)


def points_for(names):
    """Every point and curve the named analyses read, each once, in the
    order of CHOICES. Unknown names raise KeyError."""
    known = {module.NAME: points for module, _, points in CHOICES}
    out = []
    for name in names:
        for point in known[name]:
            if point not in out:
                out.append(point)
    return out


def missing_points(names, exists):
    """The points the named analyses need that `exists(point)` says are
    not there, in the order of points_for."""
    return [point for point in points_for(names) if not exists(point)]
