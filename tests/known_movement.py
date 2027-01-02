# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""A made-up case whose tooth movements are set in advance, and the answer each
measurement of a canine retraction study must give. No bpy.

Used by tests/test_canine_movement.py (the calculations alone),
tests/blender/test_canine_movement.py (the whole way through Blender) and
scripts/validate_methods.py (the table in docs/validation.md).

Axes: +X = the patient's right, +Y = anterior, +Z = up (upper model, so the
teeth point down). The raphe is the Y axis. The left side mirrors the right.
All numbers are invented; nothing comes from a patient.
"""
import math

from mathutils import Matrix, Vector

# The right canine, second premolar and first molar at T0. The left ones mirror them.
CANINE = {
    "cusp_tip": (17, 23, -1), "cervical_midpoint": (18.5, 23, 5),
    "mesial": (14, 26, 1), "distal": (18, 19, 1),
}
PREMOLAR_MESIAL = (21, 12, 0)
MOLAR = {"mesial": (22, 5, 0), "mesiolingual_cusp": (19, 3, -1), "distobuccal_cusp": (26, -3, -1)}
OCCLUSAL_PLANE = {
    "occlusalplane.anterior": (0, 30, 0), "occlusalplane.superior": (0, 10, 15),
    "occlusalplane.right.posterior": (25, -5, 0), "occlusalplane.left.posterior": (-25, -5, 0),
}

# What was moved, the same in every later model: the canine cusp tip 3.00 mm
# distally and 0.50 mm toward the midline, the premolar and the molar 1.00 mm mesially.
DISTAL, TO_MIDLINE, MOLAR_MESIAL = 3.0, 0.5, 1.0
ROTATED, TIPPED = 10.0, 8.0          # degrees: mesial end outward, crown distally
MOLAR_ROTATED = 5.0                  # degrees, mesial-in, about its mesial contact point
STAGES = {
    "T1": "canine moved without turning",
    "T2": f"canine also rotated {ROTATED:g} degrees, mesial end away from the midline, "
          f"and first molar {MOLAR_ROTATED:g} degrees, mesial end toward it",
    "T3": f"canine also tipped {TIPPED:g} degrees, crown distally",
}


def mirrored(p, side):
    return Vector((p[0] if side == "R" else -p[0], p[1], p[2]))


def tooth_landmarks(label):
    """{"UR3_cusp_tip": Vector, ...} of one stage, both sides."""
    tip, contact = Vector(CANINE["cusp_tip"]), Vector(MOLAR["mesial"])
    turn, turn_molar = Matrix.Identity(3), Matrix.Identity(3)
    if label == "T2":           # on the right, the mesial end goes toward +X: clockwise from above
        turn = Matrix.Rotation(math.radians(-ROTATED), 3, "Z")
        turn_molar = Matrix.Rotation(math.radians(MOLAR_ROTATED), 3, "Z")
    if label == "T3":           # turned about the cusp tip: the cervical point goes forward
        turn = Matrix.Rotation(math.radians(-TIPPED), 3, "X")
    moved = label != "T0"
    back = Vector((-TO_MIDLINE, -DISTAL, 0)) if moved else Vector()
    forward = Vector((0, MOLAR_MESIAL, 0)) if moved else Vector()
    right = {f"3_{name}": tip + turn @ (Vector(p) - tip) + back for name, p in CANINE.items()}
    right["5_mesial"] = Vector(PREMOLAR_MESIAL) + forward
    right.update({f"6_{name}": contact + turn_molar @ (Vector(p) - contact) + forward
                  for name, p in MOLAR.items()})
    return {f"U{side}{name}": mirrored(p, side) for name, p in right.items() for side in "RL"}


# What the measurements must give at T0, calculated by hand. The rugae line is at
# y = 18 (canine_scenes.py, test_canine_movement.py).
AT_T0 = {
    "canine_to_rugae": 23 - 18, "molar_to_rugae": 18 - 5,
    "canine_rotation": math.degrees(math.atan2(4, 7)), "molar_rotation": math.degrees(math.atan2(7, 6)),
    "extraction_space": math.sqrt(3 ** 2 + 7 ** 2 + 1 ** 2),
}


def expected(label):
    """{measurement: the change it must give}, calculated by hand from the numbers
    above, not with the toolkit.

    The angles are seen from occlusal and from the side, as in a drawing, so
    tipping a canine changes the view from occlusal a little too."""
    tip = math.radians(TIPPED) if label == "T3" else 0.0
    turn = math.radians(ROTATED) if label == "T2" else 0.0
    # The mesial point is this far from the distal one: toward the midline, forward.
    # Tipping makes the forward part look shorter by cos(8).
    inward, forward = 4, 7
    turned = (math.degrees(math.atan2(inward, forward * math.cos(tip)) - math.atan2(inward, forward))
              - math.degrees(turn))

    # The cusp tip is 1.5 mm nearer to the midline than the cervical midpoint and
    # 6 mm lower, so seen at right angles to the mesiodistal line it lies a little
    # mesially. Rotating turns that line too: the same view, no change. Tipping
    # takes the cusp tip 6 x sin(8) mm back and makes the line look shorter.
    def seen(back, height, line):
        return math.degrees(math.atan2((1.5 * inward - back * line) / math.hypot(inward, line), height))
    tipped = seen(6 * math.sin(tip), 6 * math.cos(tip), forward * math.cos(tip)) - seen(0, 6, forward)

    # The distal point of the canine is 1 mm outside, 4 mm behind and 2 mm above the
    # cusp tip, which is now at 16.5, 20, -1. The premolar is now at 21, 13, 0.
    x = math.cos(turn) - 4 * math.sin(turn)
    y = -math.sin(turn) - 4 * math.cos(turn) * math.cos(tip) + 2 * math.sin(tip)
    z = 4 * math.sin(tip) + 2 * math.cos(tip)
    space = math.sqrt((21 - 16.5 - x) ** 2 + (13 - 20 - y) ** 2 + (0 + 1 - z) ** 2)
    return {
        "canine_to_rugae": DISTAL,
        "canine_rotation": turned,
        "canine_tipping": tipped,
        "canine_straight_line": math.sqrt(DISTAL ** 2 + TO_MIDLINE ** 2),
        "molar_to_rugae": MOLAR_MESIAL,
        "molar_rotation": MOLAR_ROTATED if label == "T2" else 0.0,
        "extraction_space": AT_T0["extraction_space"] - space,
    }


def measurement_of(number):
    """"canine_to_rugae_each_model" -> "canine_to_rugae"."""
    return number.removesuffix("_superimposed").removesuffix("_each_model")
