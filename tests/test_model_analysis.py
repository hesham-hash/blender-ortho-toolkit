# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
import pytest
from mathutils import Vector

from core.model import Case, StudyModel, Tooth
from core.model.analysis import movement_report

UR6 = {"mesial": (22, 5, 0), "distal": (22, -5, 0), "facial": (26, 0, 4),
       "lingual": (17, 0, 2), "mesiobuccal_cusp": (25, 3, -1)}


def test_movement_report():
    c = Case()
    m0 = StudyModel()
    m0.upper.add(Tooth("UR6", UR6))
    m0.upper.add(Tooth("UL6", {"mesial": (-22, 5, 0)}))        # too few landmarks
    c.add_stage("T0", m0)
    for label, dy in (("T1", 1.0), ("T2", 2.5)):
        m = StudyModel()
        m.upper.add(Tooth("UR6", {n: Vector(p) + Vector((0, dy, 0)) for n, p in UR6.items()}))
        c.add_stage(label, m)
    data, errors = movement_report(c)
    assert list(data) == ["T0->T1", "T0->T2"]
    assert data["T0->T2"]["UR6"]["anteroposterior"] == pytest.approx(2.5, abs=1e-4)
    assert data["T0->T1"]["UR6"]["rotation_change"] == pytest.approx(0, abs=1e-3)
    assert data["T0->T1"]["UR6"]["landmarks_used"] == sorted(UR6)
    assert "T0->T1 UL6: not in stage T1" in errors


def test_movement_report_no_stages():
    assert movement_report(Case()) == ({}, ["The case has no stages."])
