# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The canine movement methods (core/model/canine_movement.py) on a made-up case
with known movements (known_movement.py). No Blender.
Run from the repo root:  python -m pytest tests
"""
import math
import os
import sys
from types import SimpleNamespace

import pytest
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import known_movement as known  # noqa: E402
from core.analyses import canine_retraction  # noqa: E402
from core.analysis_choices import asked_by, first_choices, from_settings  # noqa: E402
from core.model import Case, Frame, StudyModel, Tooth, split_landmark_name  # noqa: E402
from core.model.anatomy import NOT_IN_TOOTH_MOTION  # noqa: E402
from core.model.canine_movement import (  # noqa: E402
    METHODS, OPTIONS, Choice, Stage, measure, points_needed)
from core.model.registration import fit_points  # noqa: E402

ALL = Choice(tuple(METHODS), canine_point="both")
PALATE = {"raphe.anterior": (0, 18, 13), "raphe.posterior": (0, 2, 14),
          "rugae.third.right.medial": (2, 18, 12), "rugae.third.left.medial": (-2, 18, 12)}
# Turned and moved in all directions, as a file that was never aligned.
ANYWHERE = (Matrix.Translation((12, -30, 7)) @ Matrix.Rotation(math.radians(70), 4, "Z")
            @ Matrix.Rotation(math.radians(-25), 4, "X") @ Matrix.Rotation(math.radians(15), 4, "Y"))


def stage(label, move=None, palate=PALATE, teeth=None, superimposed_on="T0"):
    model = StudyModel(label)
    for name, p in (teeth or known.tooth_landmarks(label)).items():
        tooth, landmark = split_landmark_name(name)
        model.upper.get_or_add(tooth).set_landmark(landmark, p)
    model.points = {name: Vector(p) for name, p in palate.items()}
    if move is not None:
        model.transform(move)
    return Stage(label, model, model.frame, "" if label == "T0" else superimposed_on)


# --- known answers --------------------------------------------------------------
@pytest.mark.parametrize("move", [None, ANYWHERE], ids=["aligned", "turned in space"])
@pytest.mark.parametrize("view", list(OPTIONS["tipping_view"]))
@pytest.mark.parametrize("line", ["same_side", "midpoint"])
@pytest.mark.parametrize("label", list(known.STAGES))
def test_known_movement(label, line, view, move):
    choice = Choice(tuple(METHODS), "both", line, view)
    values, problems = measure(stage("T0", move), stage(label, move), choice)
    assert problems == []
    for (method, point), value in known.expected(label, view).items():
        for tooth in ("UR3", "UL3"):                 # the same value and sign on both sides
            assert known.result(values, method, tooth, point) == pytest.approx(value, abs=2e-3), \
                (method, point, tooth)


def test_a_canine_that_only_rotates_does_not_look_tipped_in_its_own_view():
    """Seen at right angles to the raphe, it does."""
    for view, tipped in (("to_canine", 0.0), ("to_raphe", 2.486)):
        values, _ = measure(stage("T0"), stage("T2"), Choice(("tipping",), tipping_view=view))
        for tooth in ("UR3", "UL3"):
            assert values["tipping"][tooth]["change"] == pytest.approx(tipped, abs=2e-3), (view, tooth)


def test_the_numbers_in_the_manual():
    """docs/case.md: one movement, three different numbers."""
    e = known.expected("T1")
    assert round(e["along_raphe", "cusp_tip"], 2) == 3.00
    assert round(e["straight_line", "cusp_tip"], 2) == 3.04
    assert round(e["canine_to_molar", None], 2) == 3.42


def test_no_movement_gives_zero():
    first = stage("T0")
    later = Stage("T1", first.model, first.occlusal, "T0")
    values, _ = measure(first, later, ALL)
    for (method, point) in known.expected("T1"):
        assert known.result(values, method, "UR3", point) == pytest.approx(0, abs=1e-6)


def test_every_method_has_a_known_answer_and_a_source():
    assert {method for method, _ in known.expected("T1")} == set(METHODS) == set(known.RESULT)
    assert all(method.source and method.definition for method in METHODS.values())


# --- what the methods depend on ---------------------------------------------------
def test_only_the_direction_of_the_raphe_matters_in_along_raphe():
    """3 mm distal and 0.5 mm toward the midline, along a raphe placed 5 degrees off."""
    angle = math.radians(5)
    front = Vector((16 * math.sin(angle), 2 + 16 * math.cos(angle), 13))     # turned to the right
    first = stage("T0", palate={**PALATE, "raphe.anterior": front})
    values, _ = measure(first, stage("T1"), Choice(("along_raphe",)))
    along, across = 3 * math.cos(angle), 0.5 * math.sin(angle)
    assert values["along_raphe"]["UR3"]["cusp_tip"]["distal_movement"] == pytest.approx(along + across, abs=1e-4)
    assert values["along_raphe"]["UL3"]["cusp_tip"]["distal_movement"] == pytest.approx(along - across, abs=1e-4)
    moved = {n: Vector(p) + Vector((3, -4, 2)) for n, p in PALATE.items()}   # same direction
    values, _ = measure(stage("T0", palate=moved), stage("T1"), Choice(("along_raphe",)))
    assert values["along_raphe"]["UR3"]["cusp_tip"]["distal_movement"] == pytest.approx(3, abs=1e-4)


def test_along_raphe_is_the_change_in_distance_to_any_plane_at_right_angles_to_the_raphe():
    """Such as the plane through the midpoint of the two medial rugae points."""
    first, later = stage("T0"), stage("T1")
    right, left = (Vector(PALATE[f"rugae.third.{side}.medial"]) for side in ("right", "left"))
    raphe = Vector(PALATE["raphe.anterior"]) - Vector(PALATE["raphe.posterior"])
    raphe.z = 0                                       # seen from occlusal
    raphe.normalize()
    values, _ = measure(first, later, Choice(("along_raphe",)))
    for on_plane in ((right + left) / 2, right, Vector((0, -40, 3))):
        a, b = ((s.tooth_point("UR3", "cusp_tip") - on_plane).dot(raphe) for s in (first, later))
        assert values["along_raphe"]["UR3"]["cusp_tip"]["distal_movement"] == pytest.approx(a - b, abs=1e-5)


def test_rugae_line_uses_the_palate_of_each_model():
    """No superimposition: the later scan lies somewhere else and still gives the answer."""
    choice = Choice(("rugae_line", "canine_to_molar", "rotation_own_raphe"))
    values, problems = measure(stage("T0"), stage("T2", ANYWHERE, superimposed_on=""), choice)
    assert problems == []
    assert values["rugae_line"]["UR3"]["cusp_tip"]["distal_movement"] == pytest.approx(3, abs=1e-3)
    assert values["rugae_line"]["UR3"]["cusp_tip"]["first"] == pytest.approx(5, abs=1e-4)      # 23 - 18
    assert values["rotation_own_raphe"]["UL3"]["change"] == pytest.approx(-10, abs=2e-3)


def test_rugae_line_same_side_or_midpoint():
    """The right ruga placed 1 mm further back in the later model only."""
    later = stage("T1", palate={**PALATE, "rugae.third.right.medial": (2, 17, 12)})
    for line, right, left in (("same_side", 2, 3), ("midpoint", 2.5, 2.5)):
        values, _ = measure(stage("T0"), later, Choice(("rugae_line",), rugae_line=line))
        assert values["rugae_line"]["UR3"]["cusp_tip"]["distal_movement"] == pytest.approx(right, abs=1e-4)
        assert values["rugae_line"]["UL3"]["cusp_tip"]["distal_movement"] == pytest.approx(left, abs=1e-4)


# --- nothing is measured from half the data ------------------------------------------
def test_not_superimposed_is_said_and_not_measured():
    values, problems = measure(stage("T0"), stage("T1", superimposed_on=""), ALL)
    assert set(values) == {"rugae_line", "canine_to_molar", "rotation_own_raphe"}
    assert "T0->T1 along_raphe: T1 is not superimposed on T0" in problems
    _, problems = measure(stage("T0"), stage("T2", superimposed_on="T1"),
                          Choice(("straight_line",)))                    # on another stage
    assert problems == ["T0->T2 straight_line: T2 is not superimposed on T0"]


def test_missing_point_is_named_and_the_rest_is_measured():
    teeth = known.tooth_landmarks("T1")
    del teeth["UR3_cervical_midpoint"], teeth["UL3_cusp_tip"]
    values, problems = measure(stage("T0"), stage("T1", teeth=teeth),
                               Choice(("along_raphe", "tipping"), canine_point="both"))
    assert set(values["along_raphe"]["UR3"]) == {"cusp_tip"}
    assert set(values["along_raphe"]["UL3"]) == {"cervical_midpoint"}
    assert "tipping" not in values
    assert "T0->T1 along_raphe UR3: UR3_cervical_midpoint is missing in T1" in problems
    assert "T0->T1 tipping UL3: UL3_cusp_tip is missing in T1" in problems


@pytest.mark.parametrize("front, words", [
    ((0, 1, 13), "raphe.anterior is not in front of raphe.posterior in T0"),
    ((0, 2.5, 14), "less than 1 mm apart"), (None, "raphe.anterior is missing in T0")])
def test_bad_raphe_points(front, words):
    palate = {k: v for k, v in PALATE.items() if k != "raphe.anterior"}
    if front:
        palate["raphe.anterior"] = front
    values, problems = measure(stage("T0", palate=palate), stage("T1"), Choice(("along_raphe",)))
    assert values == {} and words in problems[0]


# --- the report ------------------------------------------------------------------------
def test_the_report_says_what_each_method_means():
    methods = canine_retraction.about(dict(choices(("rugae_line", "tipping")), rugae_line="midpoint"))
    assert list(methods) == ["rugae_line", "tipping"]
    assert methods["rugae_line"]["rugae_line"] == "midpoint"
    assert methods["rugae_line"]["canine_point"] == "cusp_tip"
    assert methods["tipping"]["source"]


@pytest.mark.parametrize("line", list(OPTIONS["rugae_line"]))
@pytest.mark.parametrize("view", list(OPTIONS["tipping_view"]))
def test_the_analysis_gives_every_number_of_the_methods(line, view):
    """compare() only names the numbers of measure(): none is changed, lost or doubled."""
    first, later = stage("T0"), stage("T3")
    chosen = dict(choices(METHODS), canine_point="both", rugae_line=line, tipping_view=view)
    values, _ = measure(first, later, Choice(tuple(METHODS), "both", line, view))
    numbers, problems = canine_retraction.compare(first, later, chosen)

    def leaves(node):
        return [v for child in node.values() for v in leaves(child)] if isinstance(node, dict) else [node]

    assert problems == []
    assert sorted(n.value for n in numbers) == sorted(leaves(values))
    assert len({(n.name, n.tooth, n.at) for n in numbers}) == len(numbers)
    assert {n.side for n in numbers if n.tooth == "UR3"} == {"right"}


def choices(methods):
    return dict(first_choices(canine_retraction), methods=tuple(methods))


# --- the points to place --------------------------------------------------------------
def test_points_needed():
    assert points_needed(Choice()) == []
    assert points_needed(Choice(("straight_line",))) == ["UR3_cusp_tip", "UL3_cusp_tip"]
    first = points_needed(Choice(("along_raphe",)))
    assert first == ["raphe.anterior", "raphe.posterior", "UR3_cusp_tip", "UL3_cusp_tip"]
    assert points_needed(Choice(("along_raphe",)), first_model=False) == first[2:]
    assert points_needed(Choice(("rugae_line",)), first_model=False)[:2] == first[:2]


@pytest.mark.parametrize("method", list(METHODS))
@pytest.mark.parametrize("line", list(OPTIONS["rugae_line"]))
@pytest.mark.parametrize("view", list(OPTIONS["tipping_view"]))
def test_the_points_asked_for_are_enough_and_none_is_extra(method, line, view):
    choice = Choice((method,), "both", line, view)

    def with_only(label, names):
        s = stage(label)
        s.model.points = {n: p for n, p in s.model.points.items() if n in names}
        for tooth in s.model.upper:
            tooth.landmarks = {n: p for n, p in tooth.landmarks.items() if f"{tooth.name}_{n}" in names}
        return s

    first, later = points_needed(choice), points_needed(choice, first_model=False)
    assert measure(with_only("T0", first), with_only("T1", later), choice)[1] == []
    for name in first:
        rest = [n for n in first if n != name]
        assert measure(with_only("T0", rest), with_only("T1", later), choice)[1], name
    for name in later:
        rest = [n for n in later if n != name]
        assert measure(with_only("T0", first), with_only("T1", rest), choice)[1], name


# --- the whole-tooth report keeps its values --------------------------------------------
def test_new_points_do_not_change_the_whole_tooth_movement():
    old = {n: p for n, p in known.CANINE.items() if n not in NOT_IN_TOOTH_MOTION}
    old["facial"] = (19, 23, 6)

    def motion(extra):
        case = Case()
        for label, move in (("T0", Matrix.Identity(4)), ("T1", Matrix.Translation((-0.5, -3, 0)))):
            model = StudyModel(label)
            model.upper.add(Tooth("UR3", {n: move @ Vector(p) for n, p in {**old, **extra}.items()}))
            case.add_stage(label, model)
        return case.tooth_motion("UR3", "T0", "T1")

    before, after = motion({}), motion({n: (9, 9, 9) for n in NOT_IN_TOOTH_MOTION})
    assert after["landmarks"] == before["landmarks"]
    assert after["movement"] == before["movement"] and after["residual"] == before["residual"]


# --- superimposition on points -----------------------------------------------------------
def test_fit_points_undoes_a_known_move_and_gives_the_rms():
    fixed = [Vector(p) for p in PALATE.values()]
    result = fit_points(fixed, [ANYWHERE @ p for p in fixed])
    for p in fixed:
        assert (result.matrix @ (ANYWHERE @ p) - p).length < 1e-4
    assert result.rms < 1e-4 and result.pairs_used == 4
    # two pairs of points 2 mm further apart, on both sides of the middle: 1 mm left at each
    square = [(5, 0, 0), (-5, 0, 0), (0, 5, 0), (0, -5, 0)]
    wide = [(6, 0, 0), (-6, 0, 0), (0, 6, 0), (0, -6, 0)]
    assert fit_points(square, wide).rms == pytest.approx(1)
    with pytest.raises(ValueError, match="At least 3"):
        fit_points(fixed[:2], fixed[:2])


# --- the settings file --------------------------------------------------------------------
def test_choice_from_settings():
    def choice(value):
        return Choice(**from_settings(canine_retraction, value))
    assert choice({"methods": ["tipping"]}) == Choice(("tipping",))
    assert choice({"methods": ["rugae_line"], "rugae_line": "midpoint"}).rugae_line == "midpoint"


@pytest.mark.parametrize("value, words", [
    ("along_raphe", "must have lines below it"), ({}, "at least one of: along_raphe"),
    ({"methods": []}, "at least one of"), ({"methods": ["best"]}, "unknown value 'best' in methods"),
    ({"methods": ["tipping"], "point": "x"}, "unknown line 'point'"),
    ({"methods": ["tipping"], "canine_point": "tip"}, "canine_point must be one of: cusp_tip")])
def test_mistakes_in_the_settings(value, words):
    with pytest.raises(ValueError, match=words):
        from_settings(canine_retraction, value)


def test_what_each_case_point_is_for():
    along, rugae = (METHODS[name].label for name in ("along_raphe", "rugae_line"))
    choices = {**first_choices(canine_retraction), "methods": ("along_raphe", "rugae_line")}
    assert asked_by(canine_retraction, choices, first=True) == {
        "raphe.anterior": [along, rugae], "raphe.posterior": [along, rugae],
        "rugae.third.right.medial": [rugae], "rugae.third.left.medial": [rugae]}
    assert asked_by(canine_retraction, choices, first=False)["raphe.anterior"] == [rugae]
    assert asked_by(canine_retraction, first_choices(canine_retraction), first=True) == {}


def test_a_point_needed_whatever_is_chosen_is_for_the_analysis():
    option = SimpleNamespace(name="sides", many=True, values=(("left", "Left", ""), ("right", "Right", "")))
    module = SimpleNamespace(LABEL="Made up", OPTIONS=(option,), case_points=lambda choices, first: ["fixed.back"])
    assert asked_by(module, {"sides": ("left", "right")}, True) == {"fixed.back": ["Made up"]}
