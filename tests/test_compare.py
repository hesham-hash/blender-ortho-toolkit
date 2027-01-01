# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Comparing timepoints (core/compare.py), the table of one patient, the PDF and
the pictures of a comparison. No Blender.
Run from the repo root:  python -m pytest tests/test_compare.py
"""
import copy
import math
import os
import sys

import pytest
import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import known_movement as known  # noqa: E402
from core import compare, compare_pdf, comparison_photos, study  # noqa: E402
from core.analyses import canine_retraction, little, overjet_overbite, pont  # noqa: E402
from core.analyses.parts import on_model  # noqa: E402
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


@pytest.mark.parametrize("view", ["to_canine", "to_raphe"])
def test_the_known_movement_by_every_method(view):
    stages = [stage(label) for label in ("T0", *known.STAGES)]
    result = compare.compare(canine_retraction, {}, stages, canine_choices(tipping_view=view))
    assert result.problems == [] and list(result.about) == list(METHODS)
    names = {
        "along_raphe": "canine_along_raphe_{point}_distal_movement",
        "rugae_line": "canine_rugae_line_same_side_{point}_distal_movement",
        "straight_line": "canine_straight_line_{point}_distance",
        "canine_to_molar": "canine_to_molar_shortening",
        "rotation": "canine_rotation_change",
        "rotation_own_raphe": "canine_rotation_own_raphe_change",
        "tipping": f"canine_tipping_{view}_change"}
    for label in known.STAGES:
        for (method, point), value in known.expected(label, view).items():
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


def test_the_movement_of_every_tooth():
    stages = [stage(label) for label in ("T0", "T1")]
    for s in stages:                                # the points a whole-tooth movement needs
        for tooth in s.model.upper:
            tip = tooth.landmarks.get("cusp_tip") or tooth.landmarks["mesiobuccal_cusp"]
            for i, name in enumerate(("mesial", "distal", "facial")):
                if name not in tooth.landmarks:
                    tooth.set_landmark(name, tip + known.Vector((i, i * i, 3)))
    case = Case()
    for s in stages:
        case.add_stage(s.label, s.model)
    expected = movement_report(case)[0]["T0->T1"]["UR3"]
    data, general = compare.every_tooth(case)
    for key, (name, _) in compare.MOVEMENT.items():
        assert general.value(name, "UR3", "T0->T1") == expected[key], key
    assert data == movement_report(case)[0]
    assert {row.tooth for row, _ in general.rows} == {"UR3", "UL3", "UR6", "UL6"}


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
    assert units["canine_tipping_to_canine_change"] == "deg" and units["canine_to_molar_distance"] == "mm"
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
DEGREE = "\N{DEGREE SIGN}"


def canine_pictures(labels=("T0", "T4"), **chosen):
    return comparison_photos.pictures_for(["canine_retraction"], list(labels),
                                          choices={"canine_retraction": canine_choices(**chosen)})


def test_pictures_of_values_and_of_positions():
    pictures = comparison_photos.pictures_for(["little", compare.EVERY_TOOTH], ["T0", "T4"])
    assert [p.filename for p in pictures] == [
        "T0_little_lower.png", "T4_little_lower.png", "every_tooth_upper.png", "every_tooth_lower.png"]
    assert [p.superimposed for p in pictures] == [False, False, True, True]
    assert pictures[0].labels == ("T0",) and pictures[2].labels == ("T0", "T4")
    assert len(comparison_photos.pictures_for([], ["T0", "T4"], plain=True)) == 5
    for picture in pictures + canine_pictures():
        assert comparison_photos.view_config(picture.view)["camera"]


def test_the_canine_pictures_follow_the_chosen_methods():
    def names(*methods, labels=("T0", "T4")):
        return [p.filename[len("canine_retraction_"):-len(".png")]
                for p in canine_pictures(labels, methods=methods)]
    assert names(*METHODS) == [
        "T0_occlusal", "T0_right", "T0_left", "T4_occlusal", "T4_right", "T4_left",
        "T0_T4_movement", "T0_T4_rotation", "T0_T4_right", "T0_T4_left"]
    assert names("rugae_line") == ["T0_occlusal", "T4_occlusal"]         # nothing superimposed is needed
    assert not any(p.superimposed for p in canine_pictures(methods=("rugae_line", "canine_to_molar")))
    assert names("straight_line", labels=("T0", "T1", "T4")) == ["T0_T1_movement", "T0_T4_movement"]
    assert names() == []


@pytest.mark.parametrize("view", ["to_canine", "to_raphe"])
def test_the_numbers_on_the_canine_pictures_are_those_of_the_table(view):
    stages = {label: stage(label) for label in ("T0", "T3")}
    chosen = canine_choices(tipping_view=view)
    result = compare.compare(canine_retraction, {}, list(stages.values()), chosen)
    in_table = {f"{value:.2f}".replace("-0.00", "0.00") for _, values in result.rows for value in values.values()}
    written = {}
    for picture in canine_pictures(stages, tipping_view=view):
        labels = picture.own.draw(stages).labels
        written[picture.filename[len("canine_retraction_"):-len(".png")]] = [x.text for x in labels]
        assert labels and {x.text.split()[0 if x.text[-1] == DEGREE else -2].strip(DEGREE) for x in labels} <= in_table
    change = result.value(f"canine_tipping_{view}_change", "UR3", "T0->T3")
    assert written["T0_T3_right"] == written["T0_T3_left"] == [f"{change:.2f}{DEGREE}"]
    assert written["T0_T3_movement"].count("cusp tip 3.00 mm") == 2
    assert len(written["T0_occlusal"]) == 8                  # per side: 2 to the ruga, molar, rotation once
    assert len(written["T3_occlusal"]) == 10                 # against the raphe of T3 and of T0


@pytest.mark.parametrize("view", ["to_canine", "to_raphe"])
def test_the_side_picture_shows_the_angle_that_is_measured(view):
    """Turned for the picture, the crown axis makes the angle of the table, seen from the side."""
    stages = {label: stage(label) for label in ("T0", "T2")}
    result = compare.compare(canine_retraction, {}, list(stages.values()), canine_choices(tipping_view=view))
    for picture in canine_pictures(stages, tipping_view=view):
        if picture.labels != ("T2",) or picture.own.turn is None:
            continue
        tooth = "UR3" if picture.view == "upper_right" else "UL3"
        turn = comparison_photos.turned(*picture.own.turn(stages))
        tip, cervical = (turn @ stages["T2"].tooth_point(tooth, name) for name in ("cusp_tip", "cervical_midpoint"))
        seen = math.degrees(math.atan2(tip.y - cervical.y, cervical.z - tip.z))      # the picture shows Y and Z
        assert seen == pytest.approx(result.value(f"canine_tipping_{view}_angle", tooth, "T2"), abs=1e-3)
        drawing = picture.own.draw(stages).moved(turn)
        assert any((p - tip).length < 1e-4 for _, p in drawing.dots)


def test_a_missing_point_is_named():
    stages = {label: stage(label) for label in ("T0", "T1")}
    del stages["T0"].model.tooth("UR3").landmarks["cusp_tip"]
    picture = canine_pictures(stages)[0]
    with pytest.raises(LookupError, match="UR3_cusp_tip is missing in T0"):
        picture.own.draw(stages)


def test_what_is_drawn_for_a_position():
    stages = [stage("T0"), stage("T1")]
    names = ["UR3_cusp_tip", "UL3_cusp_tip"]
    drawing = comparison_photos.position_drawing(
        stages, names, (("raphe.anterior", "raphe.posterior"),), "upper")
    assert [kind for kind, _ in drawing.dots] == [on_model(label) for label in ("T0", "T0", "T1", "T1")]
    (reference, _), (later, moved) = drawing.strokes
    assert (reference, later) == (comparison_photos.REFERENCE, on_model("T1"))
    assert [round((b - a).length, 2) for a, b in moved] == [3.04, 3.04]
    # from the side: only that side, without the reference
    drawing = comparison_photos.position_drawing(stages, names, (), "upper_right")
    assert len(drawing.dots) == 2
    with pytest.raises(KeyError, match="UR3_facial in T0"):
        comparison_photos.position_drawing(stages, ["UR3_facial"], (), "upper")


def test_every_timepoint_has_a_colour_and_a_line_in_the_colour_key():
    labels = ["T0", "T1", "T2", "T3", "T4"]
    looks = comparison_photos.looks(labels)
    colors = [looks[label][1] for label in labels]
    assert [looks[label][0] for label in labels] == labels and len(set(colors)) == 5
    green, yellow = colors[:2]
    assert green[1] > 2 * max(green[0], green[2]) and min(yellow[:2]) > 0.5 and yellow[2] == 0
    for label in labels:                            # the points are lighter than the model, and not in the key
        name, color, _ = looks[on_model(label)]
        assert name == "" and sum(color) > sum(looks[label][1])
    assert looks[comparison_photos.REFERENCE][0] == "Reference, on T0"


def test_blender_shows_a_colour_as_it_was_chosen():
    assert comparison_photos.scene_color((0.0, 0.5, 1.0, 1.0)) == pytest.approx((0, 0.21404, 1, 1), abs=1e-4)
