# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The points placed in the case file: which ones a superimposition needs on
which timepoint, what each one marks and where a new one is suggested. No bpy.

The palatal points and their starting places are the ones of
core/canine_points.py; the lingual grooves (area B) are added here.
"""
from .canine_points import PALATAL_POINTS, starting_places
from .landmark_setup import default_landmarks
from .model.canine_movement import RAPHE
from .model.rugae_area import MOLAR_GROOVES, RUGAE_LANDMARKS

# name -> what it marks, in the order to place them. The raphe points are the
# reference plane, placed once on the first timepoint; the occlusal plane it
# also needs comes from the Align of that timepoint.
DESCRIPTIONS = {
    **PALATAL_POINTS,
    "UR6_lingual_groove": "Lingual groove, upper right first molar",
    "UL6_lingual_groove": "Lingual groove, upper left first molar",
    **dict(zip(RAPHE, ("Mid-palatal raphe, front point", "Mid-palatal raphe, back point"))),
}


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
    corners = (anterior, right_posterior, left_posterior)
    places = starting_places(*corners)
    known = {name: pos for name, _, _, pos in default_landmarks(*corners)}
    for name, side in zip(MOLAR_GROOVES, (1, -1)):
        tooth = name[:3]
        x, y, z = ((a + b) / 2 for a, b in zip(known[f"{tooth}_mesial"], known[f"{tooth}_distal"]))
        places[name] = (x - side * 5, y, z + 3)
    return {name: places[name] for name in DESCRIPTIONS}
