# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tooth rotation and tipping, in degrees, signed.

Definition:
- Positive rotation = mesial-in. Positive tipping = crown tipped mesially.
- Right and left teeth are mirrored, so a value means the same thing on
  both sides.
- Rotation uses the mesial and distal contact points.
- Tipping uses the long axis: crown tip -> gingival point, where the
  gingival point is the `facial` landmark (crown tip of a molar:
  mesiobuccal cusp tip; premolar: buccal cusp tip; canine: cusp tip;
  incisor: incisal tip; see anatomy.CROWN_TIP).

Both are measured in the model's reference frame (model.frame):
  z = occlusal plane normal, y = anterior along the midsagittal plane,
  +x = patient's right (the Align tool puts the right posterior point on +X).
When the model was aligned with the Align tool, this frame is simply the
world axes, which is the default.

These replace the old ortho_analysis_package's calculate_rotation_angle
and calculate_tipping_angle, which were unsigned and broken for most teeth.
The numbers are NOT the same as the old code's; see each function for how
they relate.
"""
import math

from mathutils import Vector

from ..anatomy import CROWN_TIP


def _mesial_direction(tooth, frame):
    """Distal -> mesial contact, flattened onto the occlusal plane."""
    d = tooth.landmark("mesial") - tooth.landmark("distal")
    d = d - d.dot(frame.z) * frame.z
    if d.length < 1e-9:
        raise ValueError(f"{tooth.name}: mesial and distal points are on one "
                         "vertical line; rotation/tipping can't be measured.")
    return d.normalized()


def _toward_midline(tooth, frame):
    """Unit vector in the occlusal plane pointing from this tooth's side
    toward the midline (patient's right is +x)."""
    return -frame.x if tooth.id.side == "right" else frame.x


def rotation(tooth, frame):
    """Rotation of the tooth around the vertical axis, in degrees (-180..180).

    Seen from occlusal, it is the angle between the anterior direction of
    the midsagittal line and the tooth's distal->mesial line, counted
    positive when the mesial end turns toward the midline.

    So: 0 = mesiodistal line parallel to the midline (mesial end forward),
    90 = perpendicular to it (typical for central incisors).
    An INCREASE always means more mesial-in (mesiolingual) rotation, on
    either side and in either arch. Compare a tooth with itself over time,
    or with its antimere, not with zero.

    Old package: 180 minus an unsigned 0..180 angle whose reference
    direction depended on the order of the landmarks, so old numbers can't
    be converted to these reliably.
    """
    d = _mesial_direction(tooth, frame)
    return math.degrees(math.atan2(d.dot(_toward_midline(tooth, frame)),
                                   d.dot(frame.y)))


def tipping(tooth, frame):
    """Mesiodistal tipping (angulation) of the long axis, in degrees.

    Long axis = gingival point (`facial` landmark) -> crown tip. It is seen in the tooth's
    mesiodistal plane (through the mesial and distal points, perpendicular
    to the occlusal plane) and compared with the perpendicular to the
    occlusal plane.

    0 = upright. Positive = crown tip mesial of the gingival point
    (crown tipped mesially). Same meaning on right and left, upper and lower.

    Old package: 180 - unsigned angle to the occlusal plane, so an upright
    tooth gave 90 there (and only canines worked).
    """
    tip = tooth.landmark(CROWN_TIP[tooth.tooth_type])
    gingival = tooth.landmark("facial")
    axis = tip - gingival
    # The crown points toward the occlusal plane: down for upper teeth,
    # up for lower teeth (z points from the occlusal plane toward the
    # upper arch's superior landmark).
    occlusal = -frame.z if tooth.id.arch == "upper" else Vector(frame.z)
    m = _mesial_direction(tooth, frame)
    along_md = axis.dot(m)
    vertical = axis.dot(occlusal)
    if abs(along_md) < 1e-9 and abs(vertical) < 1e-9:
        raise ValueError(f"{tooth.name}: long axis is perpendicular to the "
                         "mesiodistal plane; tipping can't be measured.")
    return math.degrees(math.atan2(along_md, vertical))
