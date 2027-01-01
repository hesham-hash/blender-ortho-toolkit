# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The canine retraction study (core/model/canine_movement.py) on a made-up case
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
    EACH_MODEL, MEASUREMENTS, NUMBERS, SUPERIMPOSED, Stage, measure, points_needed)
from core.model.registration import fit_points  # noqa: E402

BOTH = (SUPERIMPOSED, EACH_MODEL)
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
@pytest.mark.parametrize("label", list(known.STAGES))
def test_known_movement(label, move):
    values, problems = measure(stage("T0", move), stage(label, move), BOTH)
    assert problems == [] and set(values) == set(NUMBERS)
    for name, sides in values.items():
        value = known.expected(label)[known.measurement_of(name)]
        for side in ("right", "left"):                   # the same value and sign on both sides
            assert sides[side]["change"] == pytest.approx(value, abs=2e-3), (name, side)


def test_the_values_of_one_timepoint():
    values, _ = measure(stage("T0"), stage("T1"), BOTH)
    for name, value in known.AT_T0.items():
        for number in (name, f"{name}_superimposed", f"{name}_each_model"):
            if number in values:
                for side in ("right", "left"):
                    assert values[number][side]["first"] == pytest.approx(value, abs=2e-3), (number, side)


def test_the_numbers_in_the_manual():
    """docs/case.md: one movement, and what each distance gives."""
    e = known.expected("T1")
    assert [round(e[name], 2) for name in (
        "canine_to_rugae", "canine_straight_line", "molar_to_rugae", "extraction_space")] == [3.00, 3.04, 1.00, 2.96]


def test_a_canine_that_only_rotates_does_not_look_tipped():
    values, _ = measure(stage("T0"), stage("T2"), (SUPERIMPOSED,))
    assert values["canine_tipping"]["right"]["change"] == pytest.approx(0, abs=2e-3)
    assert values["canine_rotation_superimposed"]["right"]["change"] == pytest.approx(-10, abs=2e-3)


def test_no_movement_gives_zero():
    first = stage("T0")
    values, _ = measure(first, Stage("T1", first.model, first.occlusal, "T0"), BOTH)
    for name, sides in values.items():
        assert sides["right"]["change"] == pytest.approx(0, abs=1e-6), name


def test_every_measurement_has_a_known_answer_and_a_source():
    assert set(known.expected("T1")) == set(MEASUREMENTS)
    assert all(m.source and m.definition for m in MEASUREMENTS.values())


# --- the reference ------------------------------------------------------------------
def test_only_the_direction_of_the_raphe_matters_for_the_movement():
    """3 mm distal and 0.5 mm toward the midline, along a raphe placed 5 degrees off."""
    angle = math.radians(5)
    front = Vector((16 * math.sin(angle), 2 + 16 * math.cos(angle), 13))     # turned to the right
    along, across = 3 * math.cos(angle), 0.5 * math.sin(angle)
    values, _ = measure(stage("T0", palate={**PALATE, "raphe.anterior": front}), stage("T1"), (SUPERIMPOSED,))
    found = values["canine_to_rugae_superimposed"]
    assert found["right"]["change"] == pytest.approx(along + across, abs=1e-4)
    assert found["left"]["change"] == pytest.approx(along - across, abs=1e-4)
    moved = {n: Vector(p) + Vector((3, -4, 2)) for n, p in PALATE.items()}   # same direction
    values, _ = measure(stage("T0", palate=moved), stage("T1"), (SUPERIMPOSED,))
    assert values["canine_to_rugae_superimposed"]["right"]["change"] == pytest.approx(3, abs=1e-4)


def test_each_model_alone_uses_its_own_palate():
    """No superimposition: the later scan lies somewhere else and still gives the answer."""
    values, problems = measure(stage("T0"), stage("T2", ANYWHERE, superimposed_on=""), (EACH_MODEL,))
    assert problems == []
    for name, sides in values.items():
        assert sides["left"]["change"] == pytest.approx(
            known.expected("T2")[known.measurement_of(name)], abs=2e-3), name


def test_the_rugae_line_goes_through_the_middle_of_both_rugae():
    """The right ruga placed 1 mm further back in the later model only: half a mm
    for both sides on each model alone, nothing when superimposed."""
    later = stage("T1", palate={**PALATE, "rugae.third.right.medial": (2, 17, 12)})
    values, _ = measure(stage("T0"), later, BOTH)
    for side in ("right", "left"):
        assert values["canine_to_rugae_each_model"][side]["change"] == pytest.approx(2.5, abs=1e-4)
        assert values["molar_to_rugae_each_model"][side]["change"] == pytest.approx(1.5, abs=1e-4)
        assert values["canine_to_rugae_superimposed"][side]["change"] == pytest.approx(3, abs=1e-4)


def test_a_canine_behind_the_rugae_line_is_negative():
    later = stage("T1", teeth={n: p + Vector((0, -4, 0)) for n, p in known.tooth_landmarks("T1").items()})
    values, _ = measure(stage("T0"), later, (SUPERIMPOSED,))
    found = values["canine_to_rugae_superimposed"]["right"]
    assert found["later"] == pytest.approx(-2, abs=1e-4) and found["change"] == pytest.approx(7, abs=1e-4)


# --- nothing is measured from half the data ------------------------------------------
@pytest.mark.parametrize("on", ["", "T1"])
def test_not_superimposed_is_said_and_not_measured(on):
    values, problems = measure(stage("T0"), stage("T2", superimposed_on=on), BOTH)
    assert set(values) == {n for n in NUMBERS if n.endswith("each_model")} | {"extraction_space"}
    assert problems == ["T0->T2 Superimposed: T2 is not superimposed on T0"]


def test_missing_point_is_named_and_the_rest_is_measured():
    teeth = known.tooth_landmarks("T1")
    del teeth["UR3_cervical_midpoint"], teeth["UL6_mesial"]
    values, problems = measure(stage("T0"), stage("T1", teeth=teeth), (SUPERIMPOSED,))
    assert set(values["canine_tipping"]) == {"left"} and set(values["molar_to_rugae_superimposed"]) == {"right"}
    assert set(values["molar_rotation_superimposed"]) == {"right", "left"}
    assert problems == [
        "T0->T1 Canine crown tipping, superimposed, right: UR3_cervical_midpoint is missing in T1",
        "T0->T1 Anchorage loss: first molar to rugae line, superimposed, left: UL6_mesial is missing in T1"]


@pytest.mark.parametrize("front, words", [
    ((0, 1, 13), "raphe.anterior is not in front of raphe.posterior in T0"),
    ((0, 2.5, 14), "less than 1 mm apart"), (None, "raphe.anterior is missing in T0")])
def test_bad_raphe_points(front, words):
    palate = {k: v for k, v in PALATE.items() if k != "raphe.anterior"}
    if front:
        palate["raphe.anterior"] = front
    values, problems = measure(stage("T0", palate=palate), stage("T1"), (SUPERIMPOSED,))
    assert set(values) == {"canine_tipping", "canine_straight_line", "extraction_space"}
    assert words in problems[0]


# --- the report ------------------------------------------------------------------------
def test_the_report_says_what_each_number_means():
    about = canine_retraction.about(choices(EACH_MODEL))
    assert "canine_tipping" not in about and "extraction_space" in about
    assert "raphe of the same model" in about["canine_rotation_each_model"]["definition"]
    assert "raphe of the first model" in canine_retraction.about(
        choices(SUPERIMPOSED))["canine_rotation_superimposed"]["definition"]
    assert all(text["source"] for text in about.values())


def test_the_analysis_gives_every_number():
    """compare() only names the numbers of measure(): none is changed, lost or doubled."""
    first, later = stage("T0"), stage("T3")
    values, _ = measure(first, later, BOTH)
    numbers, problems = canine_retraction.compare(first, later, choices(*BOTH))
    wanted = [value for name, sides in values.items() for side in sides.values() for at, value in side.items()
              if at == "change" or name != "canine_straight_line"]
    assert problems == []
    assert sorted(n.value for n in numbers) == sorted(wanted)
    assert len({(n.name, n.side, n.at) for n in numbers}) == len(numbers)
    assert {n.side for n in numbers if n.tooth in ("UR3", "UR6")} == {"right"}


def choices(*ways):
    return {"reference": ways}


# --- the points to place --------------------------------------------------------------
def test_points_needed():
    assert points_needed(()) == []
    palate = ["raphe.anterior", "raphe.posterior", "rugae.third.right.medial", "rugae.third.left.medial"]
    teeth = [f"{side}{point}" for side in ("UR", "UL") for point in (
        "3_cusp_tip", "3_mesial", "3_distal", "3_cervical_midpoint", "6_mesial", "6_mesiolingual_cusp",
        "6_distobuccal_cusp", "5_mesial")]
    assert points_needed((SUPERIMPOSED,)) == palate + teeth
    assert points_needed((SUPERIMPOSED,), first_model=False) == teeth
    alone = palate + [name for name in teeth if "cervical" not in name]
    assert points_needed((EACH_MODEL,)) == points_needed((EACH_MODEL,), first_model=False) == alone


@pytest.mark.parametrize("ways", [(SUPERIMPOSED,), (EACH_MODEL,), BOTH])
def test_the_points_asked_for_are_enough_and_none_is_extra(ways):
    def with_only(label, names):
        s = stage(label)
        s.model.points = {n: p for n, p in s.model.points.items() if n in names}
        for tooth in s.model.upper:
            tooth.landmarks = {n: p for n, p in tooth.landmarks.items() if f"{tooth.name}_{n}" in names}
        return s

    first, later = points_needed(ways), points_needed(ways, first_model=False)
    assert measure(with_only("T0", first), with_only("T1", later), ways)[1] == []
    for name in first:
        rest = [n for n in first if n != name]
        assert measure(with_only("T0", rest), with_only("T1", later), ways)[1], name
    for name in later:
        rest = [n for n in later if n != name]
        assert measure(with_only("T0", first), with_only("T1", rest), ways)[1], name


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
    assert from_settings(canine_retraction, {"reference": ["each_model", "superimposed"]}) == choices(*BOTH)


@pytest.mark.parametrize("value, words", [
    ("superimposed", "must have lines below it"), ({}, "at least one of: superimposed"),
    ({"reference": []}, "at least one of"), ({"reference": ["best"]}, "unknown value 'best' in reference"),
    ({"reference": ["superimposed"], "point": "x"}, "unknown line 'point'")])
def test_mistakes_in_the_settings(value, words):
    with pytest.raises(ValueError, match=words):
        from_settings(canine_retraction, value)


def test_what_each_case_point_is_for():
    asked = asked_by(canine_retraction, choices(*BOTH), first=True)
    assert len(asked) == 4 and set(map(tuple, asked.values())) == {("Superimposed", "Each model alone")}
    assert set(map(tuple, asked_by(canine_retraction, choices(*BOTH), first=False).values())) == {
        ("Each model alone",)}
    assert asked_by(canine_retraction, first_choices(canine_retraction), first=True) == {}


def test_a_point_needed_whatever_is_chosen_is_for_the_analysis():
    option = SimpleNamespace(name="sides", many=True, values=(("left", "Left", ""), ("right", "Right", "")))
    module = SimpleNamespace(LABEL="Made up", OPTIONS=(option,), case_points=lambda choices, first: ["fixed.back"])
    assert asked_by(module, {"sides": ("left", "right")}, True) == {"fixed.back": ["Made up"]}
