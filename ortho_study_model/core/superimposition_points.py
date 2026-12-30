# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The points placed in the case file: which ones a superimposition needs on
which timepoint, what each one marks and where a new one is suggested. No bpy.

The points of the palate are in core/analyses/shared.py. An analysis file can add
others (CASE_POINTS), for a reference that does not move.
"""
from .analyses import collect
from .analyses.shared import PALATE_POINTS
from .arch_form import ArchForm
from .model.rugae_area import MOLAR_GROOVES, RUGAE_LANDMARKS

POINTS = {**PALATE_POINTS, **{p.name: p for p in collect("CASE_POINTS", lambda point: point.name)}}

# name -> what it marks, in the order to place them.
DESCRIPTIONS = {name: point.text for name, point in POINTS.items()}

# The points the user can tick for a superimposition on points.
PALATAL_POINTS = {name: DESCRIPTIONS[name] for name in (
    "rugae.third.right.medial", "rugae.third.left.medial", "rugae.third.right.lateral",
    "rugae.third.left.lateral", "rugae.first.right.medial", "rugae.first.left.medial",
    "incisive_papilla")}


def area_points(area):
    """The points that define area "A" or "B"; none for the other choices."""
    return {"A": RUGAE_LANDMARKS, "B": RUGAE_LANDMARKS + MOLAR_GROOVES}.get(area, ())


def points_needed(area, ticked=(), start_from_points=False, moving=True):
    """Names of the points one timepoint needs for a superimposition, in the
    order to place them.

    area     "A", "B", "MANUAL", "POINTS" or "NONE"
    ticked   the palatal points the user ticked (for "POINTS" and for
             start_from_points); both timepoints need them
    moving   True for the timepoint that is moved. Only its area is used: it is
             fitted onto the whole upper model of the fixed one."""
    names = list(area_points(area)) if moving else []
    if area == "POINTS" or (start_from_points and area != "NONE"):
        names += ticked
    return [name for name in DESCRIPTIONS if name in names]


def suggested_places(anterior=None, right_posterior=None, left_posterior=None):
    """{name: (x, y, z)} of every point of DESCRIPTIONS, in the coordinates of
    an aligned file, from its three occlusal plane points (or defaults)."""
    arch = ArchForm(anterior, right_posterior, left_posterior)
    return {name: point.place(arch) for name, point in POINTS.items()}
