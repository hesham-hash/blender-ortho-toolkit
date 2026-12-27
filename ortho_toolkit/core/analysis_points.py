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

Nothing here changes a measurement: the formulas are in
core/measurements.py and core/analyses/. This file only lists, per
analysis, the landmarks and curves its measurements read.
tests/test_analysis_points.py checks the list against the formulas: each
analysis runs with exactly its points, and is skipped if any one of them
is missing.

The 3 occlusal plane points are placed in Setup (before Align); the curve
of Spee also reads them. occlusalplane.superior is optional for every
analysis (it only decides which way is "up"), so no analysis lists it.
"""
from .analyses import (arch_perimeter, ashley_howe, bolton, curve_of_spee,
                       korkhaus, linder_harth, little, lundstrom, overjet_overbite, peck, pont)
from .landmark_setup import contact_names


def contacts(jaw, teeth):
    """Mesial and distal contact points of the teeth:
    contacts("upper", (1, 2)) -> UR1_mesial, UR1_distal, UR2_..., UL1_..."""
    u = "U" if jaw == "upper" else "L"
    return [f"{u}{side}{n}_{end}" for side in ("R", "L") for n in teeth
            for end in ("mesial", "distal")]


ALL_TEETH = (1, 2, 3, 4, 5, 6)
PONT_POINTS = (contacts("upper", (1, 2))
               + ["ur4.mpv", "ul4.mpv", "posteriorarchwidth.right", "posteriorarchwidth.left"])

# (analysis module, label in the panel, points and curves it reads)
# In the order of the report (core.analyses.REPORT_ORDER).
CHOICES = (
    (arch_perimeter, "Arch perimeter",
     ["upperarchperimeter", "lowerarchperimeter"]
     + contacts("upper", (1, 2, 3, 4, 5)) + contacts("lower", (1, 2, 3, 4, 5))),
    (lundstrom, "Lundström segments",
     contacts("upper", ALL_TEETH) + contacts("lower", ALL_TEETH)
     + contact_names("upper") + contact_names("lower")),
    (bolton, "Bolton",
     contacts("upper", ALL_TEETH) + contacts("lower", ALL_TEETH)),
    (ashley_howe, "Ashley Howe",
     contacts("upper", ALL_TEETH) + ["pmbawr", "pmbawl", "ur4.pmd", "ul4.pmd"]),
    (pont, "Pont", PONT_POINTS),
    (linder_harth, "Linder-Harth", PONT_POINTS),
    (korkhaus, "Korkhaus",
     contacts("upper", (1, 2))
     + ["palatalvault", "posteriorarchwidth.right", "posteriorarchwidth.left",
        "upper.anteriorarchlength.anterior", "upper.anteriorarchlength.right",
        "upper.anteriorarchlength.left",
        "lower.anteriorarchlength.anterior", "lower.anteriorarchlength.right",
        "lower.anteriorarchlength.left"]),
    (little, "Little",
     ["LR3_mesial", "LR2_distal", "LR2_mesial", "LR1_distal", "LR1_mesial",
      "LL1_mesial", "LL1_distal", "LL2_mesial", "LL2_distal", "LL3_mesial"]),
    (peck, "Peck and Peck",
     [f"{q}{n}_{p}" for q in ("LR", "LL") for n in (1, 2)
      for p in ("mesial", "distal", "facial", "lingual")]),
    (overjet_overbite, "Overjet and overbite",
     ["overjet.upper", "overjet.lower", "overbite.lower", "LR1_incisal_tip", "LR1_facial"]),
    (curve_of_spee, "Curve of Spee",
     [f"curveofspee.{side}.{i}" for side in ("right", "left") for i in (1, 2, 3)]
     + ["occlusalplane.anterior", "occlusalplane.right.posterior",
        "occlusalplane.left.posterior"]),
)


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
