# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
import math
import random

import pytest
from mathutils import Matrix, Vector

from core.model import Case, StudyModel, Tooth
from core.model.analysis import copied_points, movement_report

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


# --- copied points ----------------------------------------------------------------
def places(count=60, seed=1):
    r = random.Random(seed)
    return {f"p{i:02}": Vector((r.uniform(-30, 30), r.uniform(-30, 30), r.uniform(-8, 8)))
            for i in range(count)}


def placed_again(points, error, seed=2):
    """The same points placed by hand again: each a little off (standard deviation, mm)."""
    r = random.Random(seed)
    return {n: p + Vector([r.gauss(0, error) for _ in range(3)]) for n, p in points.items()}


def test_copies_are_found_also_when_the_model_was_moved():
    first = places()
    move = Matrix.Translation((12, -40, 7)) @ Matrix.Rotation(math.radians(35), 4, (0.2, 0.5, 1))
    copy = {n: move @ p for n, p in first.items()}
    assert copied_points(first, first) == copied_points(first, copy) == sorted(first)
    # ten points placed again, the others left as copies
    again = placed_again(dict(list(copy.items())[:10]), 0.2)
    assert copied_points(first, {**copy, **again}) == sorted(first)[10:]


def test_points_placed_by_hand_are_not_called_copies():
    first = places()
    for seed in range(20):
        assert copied_points(first, placed_again(first, 0.1, seed)) == []


def test_a_few_equal_distances_are_not_enough():
    first = places(3)
    assert copied_points(first, first) == []
    assert copied_points({}, {}) == [] and copied_points(places(5), {}) == []
