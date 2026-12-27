# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
import math

import pytest
from mathutils import Matrix, Vector

from core.model import Arch, Frame, MissingLandmark, StudyModel, Tooth


def close(a, b, tol=1e-9):
    return (Vector(a) - Vector(b)).length < tol


def make_model():
    m = StudyModel("test")
    for name in ("UR1", "UL1", "UR6", "UR3", "UL6"):
        m.upper.add(name).set_landmark("mesial", (1, 2, 3))
    m.lower.add("LL3").set_landmark("cusp_tip", (0, 0, 0))
    return m


def test_missing_landmark_names_it():
    t = Tooth("UR6")
    with pytest.raises(MissingLandmark, match="UR6_mesial"):
        t.landmark("mesial")


def test_landmark_returns_copy():
    t = Tooth("UR6", {"mesial": (1, 2, 3)})
    v = t.landmark("mesial")
    v.x = 99
    assert t.landmark("mesial").x == 1


def test_missing_and_unknown_landmarks():
    t = Tooth("UR1", {"mesial": (0, 0, 0), "cusp_tip": (0, 0, 1)})
    assert "distal" in t.missing_landmarks()
    assert t.unknown_landmarks() == ["cusp_tip"]     # incisors have incisal_tip


def test_arch_refuses_wrong_arch_and_duplicates():
    a = Arch("upper")
    a.add("UR6")
    with pytest.raises(ValueError):
        a.add("LR6")
    with pytest.raises(ValueError):
        a.add("UR6")


def test_arch_order():
    m = make_model()
    assert [t.name for t in m.upper] == ["UR6", "UR3", "UR1", "UL1", "UL6"]
    assert [t.name for t in m.upper.anterior()] == ["UR3", "UR1", "UL1"]
    assert [t.name for t in m.upper.of_type("molar")] == ["UR6", "UL6"]
    assert [t.name for t in m.upper.side("left")] == ["UL1", "UL6"]


def test_model_lookup_by_name_and_fdi():
    m = make_model()
    assert m.tooth("UR6") is m.tooth(16)
    assert close(m.landmark("UR6_mesial"), (1, 2, 3))
    with pytest.raises(KeyError):
        m.tooth("LR6")


def test_tooth_transform_moves_landmarks_and_pose():
    t = Tooth("UR6", {"mesial": (1, 0, 0)}, pose=Matrix.Identity(4))
    move = Matrix.Translation((0, 0, 5)) @ Matrix.Rotation(math.radians(90), 4, "Z")
    t.transform(move)
    # mathutils stores numbers in single precision, so cos(90 deg) is ~1e-8, not 0.
    assert close(t.landmark("mesial"), (0, 1, 5), 1e-6)
    assert close(t.pose.translation, (0, 0, 5), 1e-6)


def test_model_transform_moves_everything_together():
    m = make_model()
    m.points["occlusalplane.anterior"] = Vector((0, 10, 0))
    before = m.frame.to_local(m.landmark("UR6_mesial"))
    move = Matrix.Translation((3, -2, 1)) @ Matrix.Rotation(math.radians(30), 4, "X")
    m.transform(move)
    assert close(m.points["occlusalplane.anterior"], move @ Vector((0, 10, 0)))
    # Seen from the model's own frame, nothing moved.
    assert close(m.frame.to_local(m.landmark("UR6_mesial")), before, 1e-6)


def test_frame_from_core_occlusal_frame_tuple():
    # Same shape as core.occlusal_frame.compute_occlusal_frame's return value.
    origin, x, y, z = (Vector((1, 2, 3)), Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))
    f = Frame.from_axes(origin, x, y, z)
    assert close(f.to_local((1, 2, 4)), (0, 0, 1))


def test_frame_accepts_toolkit_align_frame():
    """The Align tool's frame plugs straight into Frame."""
    from core.occlusal_frame import build_alignment_matrix, compute_occlusal_frame
    a, r, l, s = (Vector((0, 25, 1)), Vector((-22, -5, 0)),
                  Vector((23, -4, 2)), Vector((0, -10, 15)))
    origin, x, y, z = compute_occlusal_frame(a, r, l, s)
    f = Frame.from_axes(origin, x, y, z)
    # Same result as the matrix the Align tool applies.
    align = build_alignment_matrix(origin, x, y, z)
    for p in (a, r, l, s):
        assert close(f.to_local(p), align @ p, 1e-4)
