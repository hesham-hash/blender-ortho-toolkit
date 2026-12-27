# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
import copy
import math

import pytest
from mathutils import Matrix, Vector

from core.model import Case, Frame, StudyModel, Tooth, rigid_fit, rotation_angle

UR6 = {"mesial": (22, 5, 0), "distal": (22, -5, 0), "facial": (26, 0, 4),
       "mesiobuccal_cusp": (25, 3, -1), "lingual": (17, 0, 2)}


def close(a, b, tol=1e-4):
    return (Vector(a) - Vector(b)).length < tol


def stage_with(landmarks, frame=None):
    m = StudyModel(frame=frame or Frame.world())
    m.upper.add(Tooth("UR6", landmarks))
    return m


def moved(landmarks, matrix):
    return {n: matrix @ Vector(p) for n, p in landmarks.items()}


# --- rigid_fit ------------------------------------------------------------------
def test_rigid_fit_recovers_a_known_move():
    move = (Matrix.Translation((1, -2, 3)) @ Matrix.Rotation(math.radians(12), 4, "Z")
            @ Matrix.Rotation(math.radians(-7), 4, "X"))
    src = [Vector(p) for p in UR6.values()]
    m = rigid_fit(src, [move @ p for p in src])
    for p in src:
        assert close(m @ p, move @ p)
    assert rotation_angle(m) == pytest.approx(rotation_angle(move), abs=1e-3)


def test_rigid_fit_never_mirrors():
    src = [Vector(p) for p in UR6.values()]
    mirrored = [Vector((-p.x, p.y, p.z)) for p in src]
    m = rigid_fit(src, mirrored)
    assert m.to_3x3().determinant() == pytest.approx(1, abs=1e-5)


def test_rigid_fit_needs_three_points_off_a_line():
    with pytest.raises(ValueError):
        rigid_fit([(0, 0, 0), (1, 0, 0)], [(0, 0, 0), (1, 0, 0)])
    with pytest.raises(ValueError):
        rigid_fit([(0, 0, 0), (1, 0, 0), (2, 0, 0)], [(0, 0, 0), (1, 0, 0), (2, 0, 0)])


# --- case -------------------------------------------------------------------------
def test_stages_in_order_and_lookup():
    c = Case("patient")
    c.add_stage("T0", stage_with(UR6))
    c.add_stage("T1", stage_with(UR6))
    assert c.labels == ["T0", "T1"]
    with pytest.raises(ValueError):
        c.add_stage("T0", stage_with(UR6))
    with pytest.raises(KeyError, match="T2"):
        c.stage("T2")


def test_landmark_displacement_in_frame_axes():
    c = Case()
    c.add_stage("T0", stage_with(UR6))
    c.add_stage("T1", stage_with(moved(UR6, Matrix.Translation((0, 2, 0)))))   # 2 mm anterior
    assert close(c.landmark_displacement("UR6", "mesial", "T0", "T1"), (0, 2, 0))


def test_tooth_motion_translation_and_rotation():
    c = Case()
    c.add_stage("T0", stage_with(UR6))
    centre = sum((Vector(p) for p in UR6.values()), Vector()) / len(UR6)
    # rotate 10 degrees about a vertical axis through the tooth centre, then 1.5 mm anterior
    move = (Matrix.Translation((0, 1.5, 0)) @ Matrix.Translation(centre)
            @ Matrix.Rotation(math.radians(10), 4, "Z") @ Matrix.Translation(-centre))
    c.add_stage("T1", stage_with(moved(UR6, move)))
    r = c.tooth_motion("UR6", "T0", "T1")
    assert r["rotation"] == pytest.approx(10, abs=1e-3)
    assert close(r["translation"], (0, 1.5, 0))
    assert r["residual"] < 1e-4
    assert r["landmarks"] == sorted(UR6)


def test_tooth_motion_uses_each_stage_frame():
    """Same tooth position relative to its frame -> no movement, even if
    the whole T1 model sits somewhere else in the Blender scene."""
    shift = Matrix.Translation((30, -10, 5)) @ Matrix.Rotation(math.radians(40), 4, "Z")
    t1 = stage_with(UR6)
    t1.transform(shift)          # moves teeth AND frame together
    c = Case()
    c.add_stage("T0", stage_with(UR6))
    c.add_stage("T1", t1)
    r = c.tooth_motion("UR6", "T0", "T1")
    assert r["rotation"] == pytest.approx(0, abs=1e-2)
    assert close(r["translation"], (0, 0, 0), 1e-3)


def test_tooth_motion_residual_flags_inconsistent_landmarks():
    t1 = dict(UR6)
    t1["mesial"] = (22, 6, 0)    # only one landmark moved 1 mm: not a rigid move
    c = Case()
    c.add_stage("T0", stage_with(UR6))
    c.add_stage("T1", stage_with(t1))
    assert c.tooth_motion("UR6", "T0", "T1")["residual"] > 0.3


def test_tooth_motion_too_few_common_landmarks():
    c = Case()
    c.add_stage("T0", stage_with({"mesial": (0, 1, 0), "distal": (0, -1, 0)}))
    c.add_stage("T1", stage_with({"mesial": (0, 1, 0), "distal": (0, -1, 0), "facial": (2, 0, 0)}))
    with pytest.raises(ValueError, match="at least 3"):
        c.tooth_motion("UR6", "T0", "T1")


def test_measure_over_time():
    c = Case()
    c.add_stage("T0", stage_with(UR6))
    wider = dict(UR6, mesial=(22, 6, 0))
    c.add_stage("T1", stage_with(wider))
    result = c.measure_over_time(
        lambda m: (m.tooth("UR6").landmark("mesial") - m.tooth("UR6").landmark("distal")).length)
    assert result == {"T0": pytest.approx(10), "T1": pytest.approx(11)}


# --- clinical, mirrored movement signs ----------------------------
@pytest.mark.parametrize("tooth_name, x_sign, upper", [
    ("UR6", 1, True), ("UL6", -1, True), ("LR6", 1, False), ("LL6", -1, False)])
def test_movement_signs_mirrored(tooth_name, x_sign, upper):
    """Each tooth moves 1 mm buccal, 2 mm anterior, 0.5 mm extrusion."""
    start = {"mesial": (x_sign * 22, 5, 0), "distal": (x_sign * 22, -5, 0),
             "facial": (x_sign * 26, 0, 4 if upper else -4)}
    shift = Vector((x_sign * 1.0, 2.0, -0.5 if upper else 0.5))
    m0, m1 = StudyModel(), StudyModel()
    m0.arch("upper" if upper else "lower").add(Tooth(tooth_name, start))
    m1.arch("upper" if upper else "lower").add(
        Tooth(tooth_name, {n: Vector(p) + shift for n, p in start.items()}))
    c = Case()
    c.add_stage("T0", m0)
    c.add_stage("T1", m1)
    expected = {"transverse": 1.0, "anteroposterior": 2.0, "vertical": 0.5}
    for k, v in c.landmark_movement(tooth_name, "mesial", "T0", "T1").items():
        assert v == pytest.approx(expected[k], abs=1e-5), (tooth_name, k)
    for k, v in c.tooth_motion(tooth_name, "T0", "T1")["movement"].items():
        assert v == pytest.approx(expected[k], abs=1e-4), (tooth_name, k)


def test_rotation_change_mirrored():
    """Both first molars rotate 5 degrees mesial-in -> +5 on both sides."""
    c = Case()
    for label, angle in (("T0", 0), ("T1", 5)):
        m = StudyModel()
        for name, sx in (("UR6", 1), ("UL6", -1)):
            centre = Vector((sx * 22, 0, 0))
            # mesial-in: mesial end turns toward the midline
            turn = Matrix.Translation(centre) @ Matrix.Rotation(math.radians(sx * angle), 4, "Z") \
                @ Matrix.Translation(-centre)
            pts = {"mesial": (sx * 22, 5, 0), "distal": (sx * 22, -5, 0),
                   "facial": (sx * 26, 0, 4), "mesiobuccal_cusp": (sx * 25, 3, -1)}
            m.upper.add(Tooth(name, {n: turn @ Vector(p) for n, p in pts.items()}))
        c.add_stage(label, m)
    for name in ("UR6", "UL6"):
        r = c.tooth_motion(name, "T0", "T1")
        assert r["rotation_change"] == pytest.approx(5, abs=1e-3), name
        assert r["rotation"] == pytest.approx(5, abs=1e-3), name


def test_angle_change_none_when_landmark_missing():
    c = Case()
    c.add_stage("T0", stage_with(UR6))
    c.add_stage("T1", stage_with(UR6))
    r = c.tooth_motion("UR6", "T0", "T1")
    assert r["tipping_change"] is not None          # UR6 has facial + MB cusp
    no_tip = {k: v for k, v in UR6.items() if k != "mesiobuccal_cusp"}
    c2 = Case()
    c2.add_stage("T0", stage_with(no_tip))
    c2.add_stage("T1", stage_with(no_tip))
    assert c2.tooth_motion("UR6", "T0", "T1")["tipping_change"] is None
