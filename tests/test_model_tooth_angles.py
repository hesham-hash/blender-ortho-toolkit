# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
import math

import pytest
from mathutils import Matrix, Vector

from core.model import Frame, MissingLandmark, StudyModel, Tooth
from core.model.measures.tooth_angles import rotation, tipping

WORLD = Frame.world()       # +x = patient's right, +y = anterior, +z = superior


def tooth(name, **landmarks):
    return Tooth(name, landmarks)


# --- rotation -----------------------------------------------------------------
def test_rotation_molar_parallel_to_midline_is_zero():
    t = tooth("UR6", mesial=(20, 5, 0), distal=(20, -5, 0))
    assert rotation(t, WORLD) == pytest.approx(0, abs=1e-6)


def test_rotation_mesial_in_is_positive_and_mirrored():
    right = tooth("UR6", mesial=(19, 5, 0), distal=(20, -5, 0))
    left = tooth("UL6", mesial=(-19, 5, 0), distal=(-20, -5, 0))
    expected = math.degrees(math.atan2(1, 10))
    assert rotation(right, WORLD) == pytest.approx(expected, abs=1e-4)
    assert rotation(left, WORLD) == pytest.approx(expected, abs=1e-4)


def test_rotation_mesial_out_is_negative():
    t = tooth("LR6", mesial=(21, 5, 0), distal=(20, -5, 0))
    assert rotation(t, WORLD) < 0


def test_rotation_incisor_and_mesial_in_increase():
    straight = tooth("UR1", mesial=(0.5, 30, 0), distal=(8.5, 30, 0))
    assert rotation(straight, WORLD) == pytest.approx(90, abs=1e-4)
    # mesial end turned lingually (backward): more mesial-in -> larger
    turned = tooth("UR1", mesial=(0.5, 29, 0), distal=(8.5, 30, 0))
    assert rotation(turned, WORLD) > 90
    mirrored = tooth("UL1", mesial=(-0.5, 29, 0), distal=(-8.5, 30, 0))
    assert rotation(mirrored, WORLD) == pytest.approx(rotation(turned, WORLD), abs=1e-4)


def test_rotation_ignores_height_difference():
    t = tooth("UR6", mesial=(19, 5, 3), distal=(20, -5, -2))
    assert rotation(t, WORLD) == pytest.approx(math.degrees(math.atan2(1, 10)), abs=1e-4)


# --- tipping ------------------------------------------------------------------
def test_tipping_upright_is_zero():
    t = tooth("UR6", mesial=(20, 5, 0), distal=(20, -5, 0),
              mesiobuccal_cusp=(22, 3, -3), facial=(22, 3, 4))
    assert tipping(t, WORLD) == pytest.approx(0, abs=1e-6)


def test_tipping_mesial_crown_positive_all_quadrants():
    expected = math.degrees(math.atan2(1, 6))
    ur6 = tooth("UR6", mesial=(20, 5, 0), distal=(20, -5, 0),
                mesiobuccal_cusp=(22, 4, -3), facial=(22, 3, 3))
    ul6 = tooth("UL6", mesial=(-20, 5, 0), distal=(-20, -5, 0),
                mesiobuccal_cusp=(-22, 4, -3), facial=(-22, 3, 3))
    lr6 = tooth("LR6", mesial=(20, 5, 0), distal=(20, -5, 0),
                mesiobuccal_cusp=(22, 4, 3), facial=(22, 3, -3))
    ll6 = tooth("LL6", mesial=(-20, 5, 0), distal=(-20, -5, 0),
                mesiobuccal_cusp=(-22, 4, 3), facial=(-22, 3, -3))
    for t in (ur6, ul6, lr6, ll6):
        assert tipping(t, WORLD) == pytest.approx(expected, abs=1e-4), t.name


def test_tipping_distal_crown_negative():
    t = tooth("LR5", mesial=(18, 12, 0), distal=(18, 5, 0),
              buccal_cusp=(20, 8, 3), facial=(20, 9, -4))
    assert tipping(t, WORLD) < 0


def test_tipping_incisor_uses_incisal_tip():
    # UR1: mesial is toward the midline (-x). Crown tip 1 mm mesial of gingival point.
    t = tooth("UR1", mesial=(0.5, 30, 0), distal=(8.5, 30, 0),
              incisal_tip=(3.5, 31, -3), facial=(4.5, 30, 6))
    assert tipping(t, WORLD) == pytest.approx(math.degrees(math.atan2(1, 9)), abs=1e-4)


def test_tipping_canine_and_premolar_work():
    c = tooth("LL3", mesial=(-5, 25, 0), distal=(-10, 20, 0), cusp_tip=(-8, 23, 4), facial=(-8, 23, -5))
    p = tooth("UL4", mesial=(-12, 18, 0), distal=(-14, 11, 0), buccal_cusp=(-15, 15, -3), facial=(-15, 15, 5))
    assert tipping(c, WORLD) == pytest.approx(0, abs=1e-5)
    assert tipping(p, WORLD) == pytest.approx(0, abs=1e-5)


def test_tipping_missing_facial_named():
    t = tooth("UR6", mesial=(20, 5, 0), distal=(20, -5, 0), mesiobuccal_cusp=(22, 3, -3))
    with pytest.raises(MissingLandmark, match="UR6_facial"):
        tipping(t, WORLD)


# --- both: independent of where the model sits ----------------------------------
def test_angles_same_after_moving_whole_model():
    m = StudyModel()
    m.upper.add(tooth("UR6", mesial=(19, 5, 1), distal=(20, -5, 0),
                      mesiobuccal_cusp=(22, 4, -3), facial=(22, 3, 3)))
    rot0, tip0 = rotation(m.tooth("UR6"), m.frame), tipping(m.tooth("UR6"), m.frame)
    move = (Matrix.Translation((5, -7, 12)) @ Matrix.Rotation(math.radians(25), 4, "X")
            @ Matrix.Rotation(math.radians(-40), 4, "Z"))
    m.transform(move)
    assert rotation(m.tooth("UR6"), m.frame) == pytest.approx(rot0, abs=1e-3)
    assert tipping(m.tooth("UR6"), m.frame) == pytest.approx(tip0, abs=1e-3)
