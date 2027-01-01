# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""A made-up case whose tooth movements are set in advance, and the answer each
canine movement method must give. No bpy.

Used by tests/test_canine_movement.py (the calculations alone),
tests/blender/test_canine_movement.py (the whole way through Blender) and
scripts/validate_methods.py (the table in docs/validation.md).

Axes: +X = the patient's right, +Y = anterior, +Z = up (upper model, so the
teeth point down). The raphe is the Y axis. The left side mirrors the right.
All numbers are invented; nothing comes from a patient.
"""
import math

from mathutils import Matrix, Vector

# The right canine and first molar cusp at T0. The rest is mirrored from them.
CANINE = {
    "cusp_tip": (17, 23, -1), "cervical_midpoint": (18.5, 23, 5),
    "mesial": (14, 26, 1), "distal": (18, 19, 1),
}
MOLAR_CUSP = (25, 3, -1)
OCCLUSAL_PLANE = {
    "occlusalplane.anterior": (0, 30, 0), "occlusalplane.superior": (0, 10, 15),
    "occlusalplane.right.posterior": (25, -5, 0), "occlusalplane.left.posterior": (-25, -5, 0),
}

# What was moved, the same in every later model: the canine cusp tip 3.00 mm
# distally and 0.50 mm toward the midline, the first molar 1.00 mm mesially.
DISTAL, TO_MIDLINE, MOLAR_MESIAL = 3.0, 0.5, 1.0
ROTATED, TIPPED = 10.0, 8.0          # degrees: mesial end outward, crown distally
STAGES = {
    "T1": "canine moved without turning",
    "T2": f"canine also rotated {ROTATED:g} degrees, mesial end away from the midline",
    "T3": f"canine also tipped {TIPPED:g} degrees, crown distally",
}


def mirrored(p, side):
    return Vector((p[0] if side == "R" else -p[0], p[1], p[2]))


def tooth_landmarks(label):
    """{"UR3_cusp_tip": Vector, ...} of one stage: both canines and the
    mesiobuccal cusps of both first molars."""
    tip = Vector(CANINE["cusp_tip"])
    turn = Matrix.Identity(3)
    if label == "T2":           # on the right, the mesial end goes toward +X: clockwise from above
        turn = Matrix.Rotation(math.radians(-ROTATED), 3, "Z")
    if label == "T3":           # turned about the cusp tip: the cervical point goes forward
        turn = Matrix.Rotation(math.radians(-TIPPED), 3, "X")
    moved = label != "T0"
    canine = {name: tip + turn @ (Vector(p) - tip)
              + (Vector((-TO_MIDLINE, -DISTAL, 0)) if moved else Vector((0, 0, 0)))
              for name, p in CANINE.items()}
    molar = Vector(MOLAR_CUSP) + (Vector((0, MOLAR_MESIAL, 0)) if moved else Vector((0, 0, 0)))
    points = {}
    for side in "RL":
        for name, p in canine.items():
            points[f"U{side}3_{name}"] = mirrored(p, side)
        points[f"U{side}6_mesiobuccal_cusp"] = mirrored(molar, side)
    return points


def expected(label, tipping_view="to_canine"):
    """{(method, canine point or None): the value it must give}, calculated by
    hand from the numbers above, not with the toolkit.

    The angles are seen from occlusal and from the side, as in a drawing, so
    turning a tooth in one of these views changes the other view a little too."""
    tip = math.radians(TIPPED) if label == "T3" else 0.0
    turn = math.radians(ROTATED) if label == "T2" else 0.0
    # The cervical midpoint is 6 mm above the cusp tip and 1.5 mm to its side.
    # Tipping takes it 6 x sin(8) = 0.835 mm less far distally and lowers it by
    # 6 x (1 - cos(8)) = 0.058 mm. Rotating takes it 1.5 x sin(10) = 0.260 mm
    # further distally and 1.5 x (1 - cos(10)) = 0.023 mm toward the midline.
    cervical = DISTAL - 6 * math.sin(tip) + 1.5 * math.sin(turn)
    side, down = 1.5 * (1 - math.cos(turn)), 6 * (1 - math.cos(tip))
    # The mesial point is this far from the distal one: toward the midline, forward.
    # Tipping makes the forward part look shorter by cos(8).
    inward, forward = 4, 7
    turned = (math.degrees(math.atan2(inward, forward * math.cos(tip)) - math.atan2(inward, forward))
              - math.degrees(turn))
    # Seen from the side, rotating moves the cervical midpoint 0.260 mm behind the cusp tip.
    tipped = math.degrees(math.atan2(1.5 * math.sin(turn), 6)) - math.degrees(tip)
    if tipping_view == "to_canine":
        # The cusp tip is 1.5 mm nearer to the midline than the cervical midpoint and
        # 6 mm lower, so seen at right angles to the mesiodistal line it lies a little
        # mesially. Rotating turns that line too: the same view, no change. Tipping
        # takes the cusp tip 6 x sin(8) mm back and makes the line look shorter.
        def seen(back, height, line):
            return math.degrees(math.atan2((1.5 * inward - back * line) / math.hypot(inward, line), height))
        tipped = (seen(6 * math.sin(tip), 6 * math.cos(tip), forward * math.cos(tip))
                  - seen(0, 6, forward))
    return {
        ("along_raphe", "cusp_tip"): DISTAL,
        ("along_raphe", "cervical_midpoint"): cervical,
        ("rugae_line", "cusp_tip"): DISTAL,
        ("rugae_line", "cervical_midpoint"): cervical,
        ("straight_line", "cusp_tip"): math.sqrt(DISTAL ** 2 + TO_MIDLINE ** 2),
        ("straight_line", "cervical_midpoint"):
            math.sqrt(cervical ** 2 + (TO_MIDLINE + side) ** 2 + down ** 2),
        # molar 8 mm to the side and 20 mm behind; afterwards 8.5 and 16 mm
        ("canine_to_molar", None): math.sqrt(8 ** 2 + 20 ** 2) - math.sqrt(8.5 ** 2 + 16 ** 2),
        ("rotation", None): turned,
        ("rotation_own_raphe", None): turned,
        ("tipping", None): tipped,
    }


# The value of each method that expected() is about.
RESULT = {"along_raphe": "distal_movement", "rugae_line": "distal_movement",
          "straight_line": "distance", "canine_to_molar": "shortening",
          "rotation": "change", "rotation_own_raphe": "change", "tipping": "change"}


def result(values, method, tooth, point):
    """The matching number in the values of core/model/canine_movement.measure()."""
    entry = values[method][tooth]
    return (entry[point] if point else entry)[RESULT[method]]
