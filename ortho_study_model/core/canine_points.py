# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The palate and canine points of the Stages tab: what each one marks and
where a new one starts. No bpy.

Nothing here changes a measurement. The starting places are rough, like those
in core/landmark_setup.py (same coordinates: the aligned scene): every point
has to be moved to its real place.
"""
from .landmark_setup import default_landmarks

# Palate points the user can tick for a superimposition on points.
PALATAL_POINTS = {
    "rugae.third.right.medial": "3rd ruga right, medial end",
    "rugae.third.left.medial": "3rd ruga left, medial end",
    "rugae.third.right.lateral": "3rd ruga right, lateral end",
    "rugae.third.left.lateral": "3rd ruga left, lateral end",
    "rugae.first.right.medial": "1st ruga right, medial end",
    "rugae.first.left.medial": "1st ruga left, medial end",
    "incisive_papilla": "Incisive papilla",
}
COLLECTION = "Canine Movement"


def starting_places(anterior=None, right_posterior=None, left_posterior=None):
    """{name: (x, y, z)} of every point of core/model/canine_movement.py and
    of PALATAL_POINTS, from the three occlusal plane points (or defaults)."""
    known = {name: pos for name, _, _, pos in
             default_landmarks(anterior, right_posterior, left_posterior)}
    middle = known["occlusalplane.superior"][0]
    floor = known["UR3_mesial"][2]
    y3, y4, y6 = (known[f"UR{n}_distal"][1] for n in (3, 4, 6))
    places = {
        "raphe.anterior": (middle, y4, floor + 12),
        "raphe.posterior": (middle, y6, floor + 14),
        "incisive_papilla": (middle, known["UR1_mesial"][1] - 7, floor + 5),
    }
    for side, right in (("right", 1), ("left", -1)):
        q = "UR" if side == "right" else "UL"
        places[f"rugae.first.{side}.medial"] = (middle + right * 2, y3 + 2, floor + 9)
        places[f"rugae.third.{side}.medial"] = (middle + right * 2, y4, floor + 12)
        places[f"rugae.third.{side}.lateral"] = (middle + right * 10, y4 - 2, floor + 9)
        mesial, distal = known[f"{q}3_mesial"], known[f"{q}3_distal"]
        x, y, z = ((a + b) / 2 for a, b in zip(mesial, distal))
        places[f"{q}3_mesial"], places[f"{q}3_distal"] = mesial, distal
        places[f"{q}3_cusp_tip"] = (x, y, z - 4)
        places[f"{q}3_cervical_midpoint"] = (x + right * 2, y + 1, z + 6)
        places[f"{q}3_mesial_marginal_ridge"] = (mesial[0] - right, mesial[1] - 1, z)
        places[f"{q}3_distal_marginal_ridge"] = (distal[0] - right, distal[1], z)
        x, y, z = known[f"{q}6_mesial"]
        places[f"{q}6_mesiobuccal_cusp"] = (x + right * 3, y - 2, z - 3)
    return places
