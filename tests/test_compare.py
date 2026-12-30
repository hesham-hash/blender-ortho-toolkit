# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Comparing timepoints (core/compare.py), the table of one patient, the PDF and
the pictures of a comparison. No Blender.
Run from the repo root:  python -m pytest tests/test_compare.py
"""
import copy
import os
import sys

import pytest
import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import known_movement as known  # noqa: E402
from core import compare, compare_pdf, comparison_photos, study  # noqa: E402
from core.analyses import canine_retraction, little, overjet_overbite, pont, tooth_position  # noqa: E402
from core.analysis_choices import first_choices  # noqa: E402
from core.model import Case  # noqa: E402
from core.model.analysis import movement_report  # noqa: E402
from core.model.canine_movement import METHODS  # noqa: E402
from test_canine_movement import stage  # noqa: E402

CASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "synthetic", "case.yaml")


def reports():
    """Three timepoints; the contacts of the lower incisors get better."""
    with open(CASE, encoding="utf-8") as f:
        first = yaml.safe_load(f)
    found = {"T0": first}
    for label, less in (("T1", 0.5), ("T4", 1.123456)):
        found[label] = copy.deepcopy(first)
        found[label]["lower"]["R2-R3"] -= less
    return found


# ---------------------------------------------------------------- values
def test_values_at_each_timepoint_and_their_change():
    result = compare.compare(little, reports(), [], {})
    first = reports()["T0"]["lower"]["R2-R3"]
    assert result.value("contact_R2-R3", at="T0") == first
    assert result.value("contact_R2-R3", at="T4") == first - 1.123456
    assert result.value("contact_R2-R3", at="T0->T1") == pytest.approx(-0.5)
    assert result.value("Little_index", at="T0->T4") == pytest.approx(-1.123456)      # not rounded
    assert result.value("contact_L3-L2", at="T0->T4") == 0
    # every number of the analysis, at every timepoint; the first one is what changes are from
    assert len(result.rows) == len(little.MEASUREMENTS) + len(little.VALUES)
    assert all(list(values) == ["T0", "T1", "T4", "T0->T1", "T0->T4"] for _, values in result.rows)
    assert result.problems == [] and result.about == {} and result.choices == []


def test_what_is_missing_is_named_with_its_timepoint_and_has_no_change():
    found = reports()
    del found["T4"]["upper"]["MPV"]
    found["T4"]["meta"] = dict(found["T4"].get("meta") or {}, not_placed=["ur4.mpv"])
    result = compare.compare(pont, found, [], {})
    assert result.value("MPV", at="T4") is None and result.value("MPV", at="T0->T4") is None
    assert result.value("MPV", at="T0->T1") == 0
    assert result.problems == ["T4: missing upper MPV, points not placed yet"]


# ---------------------------------------------------------------- positions
def canine_choices(**chosen):
    return {**first_choices(canine_retraction), "methods": tuple(METHODS), "canine_point": "both", **chosen}


@pytest.mark.parametrize("ridges", ["contact_points", "marginal_ridges"])
def test_the_known_movement_by_every_method(ridges):
    stages = [stage(label) for label in ("T0", *known.STAGES)]
    result = compare.compare(canine_retraction, {}, stages, canine_choices(rotation_points=ridges))
    assert result.problems == [] and list(result.about) == list(METHODS)
    names = {
        "along_raphe": "canine_along_raphe_{point}_distal_movement",
        "rugae_line": "canine_rugae_line_same_side_{point}_distal_movement",
        "straight_line": "canine_straight_line_{point}_distance",
        "canine_to_molar": "canine_to_molar_shortening",
        "rotation": f"canine_rotation_{ridges}_change",
        "rotation_own_raphe": f"canine_rotation_own_raphe_{ridges}_change",
        "tipping": "canine_tipping_change"}
    for label in known.STAGES:
        for (method, point), value in known.expected(label, ridges).items():
            for tooth in ("UR3", "UL3"):
                got = result.value(names[method].format(point=point), tooth, f"T0->{label}")
                assert got == pytest.approx(value, abs=2e-3), (method, point, tooth, label)


def test_a_later_model_that_is_not_superimposed_is_named_and_not_measured():
    stages = [stage("T0"), stage("T1", superimposed_on="")]
    result = compare.compare(canine_retraction, {}, stages, canine_choices())
    assert result.value("canine_along_raphe_cusp_tip_distal_movement", "UR3", "T0->T1") is None
    assert "T0->T1 along_raphe: T1 is not superimposed on T0" in result.problems
    # methods that measure each model on its own don't need it
    assert result.value("canine_to_molar_shortening", "UR3", "T0->T1") == pytest.approx(3.42, abs=0.01)
    result = compare.compare(tooth_position, {}, stages, {"teeth": ("UR3",)})
    assert result.problems == ["T0->T1: T1 is not superimposed on T0"]
    assert all(value is None for _, values in result.rows for value in values.values())


def test_tooth_position_is_the_movement_of_only_the_chosen_teeth():
    stages = [stage(label) for label in ("T0", "T1")]
    for s in stages:                                # the points a whole-tooth movement needs
        for tooth in s.model.upper:
            tip = tooth.landmarks.get("cusp_tip") or tooth.landmarks["mesiobuccal_cusp"]
            for i, name in enumerate(("mesial", "distal", "facial")):
                if name not in tooth.landmarks:
                    tooth.set_landmark(name, tip + known.Vector((i, i * i, 3)))
    result = compare.compare(tooth_position, {}, stages, {"teeth": ("UR3",)})
    assert {row.tooth for row, _ in result.rows} == {"UR3"}
    case = Case()
    for s in stages:
        case.add_stage(s.label, s.model)
    expected = movement_report(case)[0]["T0->T1"]["UR3"]
    for key, (name, _) in compare.MOVEMENT.items():
        assert result.value(name, "UR3", "T0->T1") == expected[key], key
    # the general movement has the same numbers, for all teeth
    data, general = compare.every_tooth(case)
    assert data == movement_report(case)[0]
    assert {row.tooth for row, _ in general.rows} == {"UR3", "UL3", "UR6", "UL6"}
    assert general.value("tooth_vertical_movement", "UR3", "T0->T1") == expected["vertical"]


# ---------------------------------------------------------------- the files
@pytest.mark.parametrize("path, expected", [
    ("/data/C01/T0.blend", ("C01", "T0", 1)), ("/data/C01_T4_r2.blend", ("C01", "T4", 2)),
    ("/data/C01/case.blend", ("C01", "", 1)), ("/data/x/C01_case.blend", ("C01", "", 1)),
    ("/data/x/before.blend", ("before", "", 1)),
    ("/data/Smith/T0.blend", ("", "T0", 1)),            # a folder name is never written
    ("/data/Smith/case.blend", ("", "", 1)),
])
def test_the_case_and_timepoint_of_a_table_come_from_the_file_name(path, expected):
    assert study.patient(path) == expected


def test_the_table_has_the_columns_of_a_study_and_every_number_once():
    results = [compare.compare(a, reports(), [], {}) for a in (little, overjet_overbite)]
    values = compare.table_values(results + results, ["T0", "T1", "T4"])       # twice the same
    rows = study.patient_rows("/data/C01/case.blend", values, ["1.0", "5.0.1"])
    assert all(len(row) == len(study.DATA_COLUMNS) for row in rows)
    keys = [tuple(row[:7]) for row in rows]
    assert len(set(keys)) == len(keys) == 5 * sum(len(r.rows) for r in results)
    assert list(dict.fromkeys(row[1] for row in rows)) == ["T0", "T1", "T4", "T0->T1", "T0->T4"]
    assert ["C01", "T0->T4", 1, "Little_index", "lower", "", ""] in [row[:7] for row in rows]


def test_an_angle_has_its_own_unit():
    result = compare.compare(canine_retraction, {}, [stage("T0"), stage("T2")], canine_choices())
    units = {row.measurement: row.unit for row, _ in result.rows}
    assert units["canine_tipping_change"] == "deg" and units["canine_to_molar_distance"] == "mm"
    assert study.direct_row("upper.MPV").unit == "mm"


def test_yaml_and_pdf_hold_only_what_was_compared():
    results = [compare.compare(canine_retraction, {}, [stage("T0"), stage("T1")],
                               canine_choices(methods=("along_raphe",), canine_point="cusp_tip"))]
    part = compare.report_part(results[0])
    assert list(part["values"]) == [f"upper {side} canine_along_raphe_cusp_tip_distal_movement"
                                    for side in ("right UR3", "left UL3")]
    (title, blocks), = compare_pdf.sections(results, ["T0", "T1"])
    table = next(content for kind, content in blocks if kind == "table")
    assert title == "Canine retraction"
    assert table["rows"][1] == ["UR3", "canine along raphe cusp tip distal movement", "-", "-", "+3.00", "mm"]


def test_the_pdf_is_written(tmp_path):
    results = [compare.compare(little, reports(), [], {})]
    path = compare_pdf.write_pdf(str(tmp_path / "x.pdf"), results, ["T0", "T1", "T4"], ["T0: T0.blend"],
                                 ["T4 is not up to date"], case_name="case.blend")
    assert os.path.getsize(path) > 1000


def test_numbers_in_the_pdf():
    assert [compare_pdf._number(v, True) for v in (3, -1.499, 0.001, -0.001, None)] == [
        "+3.00", "-1.50", "0.00", "0.00", "-"]
    assert compare_pdf._number(3.0) == "3.00"


# ---------------------------------------------------------------- the pictures
def test_pictures_of_values_and_of_positions():
    pictures = comparison_photos.pictures_for(["little", "canine_retraction"], ["T0", "T4"])
    assert [p.filename for p in pictures] == [
        "T0_little_lower.png", "T4_little_lower.png", "canine_retraction_upper.png",
        "canine_retraction_upper_right.png", "canine_retraction_upper_left.png"]
    assert [p.superimposed for p in pictures] == [False, False, True, True, True]
    assert pictures[0].labels == ("T0",) and pictures[2].labels == ("T0", "T4")
    assert len(comparison_photos.pictures_for([], ["T0", "T4"], plain=True)) == 5
    for picture in pictures:
        assert comparison_photos.view_config(picture.view)["camera"]


def test_what_is_drawn_for_a_position():
    stages = [stage("T0"), stage("T1")]
    names = ["UR3_cusp_tip", "UL3_cusp_tip"]
    drawing = comparison_photos.position_drawing(
        stages, names, (("raphe.anterior", "raphe.posterior"),), "upper")
    assert [kind for kind, _ in drawing.dots] == ["T0", "T0", "T1", "T1"]
    (reference, _), (first, none), (later, moved) = drawing.strokes
    assert (reference, first, none, later) == (comparison_photos.REFERENCE, "T0", [], "T1")
    assert [round((b - a).length, 2) for a, b in moved] == [3.04, 3.04]
    # from the side: only that side, without the reference
    drawing = comparison_photos.position_drawing(stages, names, (), "upper_right")
    assert len(drawing.dots) == 2
    with pytest.raises(KeyError, match="UR3_facial in T0"):
        comparison_photos.position_drawing(stages, ["UR3_facial"], (), "upper")


def test_every_timepoint_has_a_colour_and_a_line_in_the_colour_key():
    looks = comparison_photos.looks(["T0", "T4"])
    assert looks["T0"][0] == "T0" and looks["T0"][1] != looks["T4"][1]
    assert looks[comparison_photos.REFERENCE][0] == "Reference, on T0"
