# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/study.py: the blinded tables for the statistics of a study.

Run from the repo root (Linux):  python -m pytest tests
"""
import csv
import os

import pytest
import yaml

from core import study
from core.batch import flatten
from core.study import ModelId, model_id

SYNTHETIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "synthetic")


def synthetic(name):
    with open(os.path.join(SYNTHETIC, name), encoding="utf-8") as f:
        return yaml.safe_load(f)


# --- File name -> case code ------------------------------------------------
@pytest.mark.parametrize("path, expected", [
    ("/data/C01/T0.blend", ModelId("C01", "T0", 1)),
    ("/data/C01/T4_r2.blend", ModelId("C01", "T4", 2)),
    ("/data/C01_T0.blend", ModelId("C01", "T0", 1)),
    ("/data/any folder/AB-012_T4_r2.blend", ModelId("AB-012", "T4", 2)),
    ("/data/c01/t0.blend", ModelId("C01", "T0", 1)),            # Windows ignores case
])
def test_code_time_point_and_repeat_come_from_the_name(path, expected):
    assert model_id(path) == expected


@pytest.mark.parametrize("path", [
    "/data/Smith/T0.blend",               # a name, not a code
    "/data/Smith_T0.blend",
    "/data/Smith01/T0.blend",             # more than 3 letters
    "/data/C01/T0 final.blend",
    "/data/C01/before.blend",
    "/data/C01.blend",                    # no time point
    "/data/C01/Smith_T0.blend",           # the file name decides
    "/data/T0/T4.blend",                  # T0 is a time point, not a case
])
def test_a_name_that_is_not_a_code_is_refused(path):
    with pytest.raises(ValueError):
        model_id(path)


def test_models_are_sorted_and_the_stages_file_is_left_out():
    paths = ["/d/C10/T0.blend", "/d/C2/T4.blend", "/d/C2/T0_r2.blend", "/d/C2/T0.blend",
             "/d/C2/case.blend", "/d/C2_case.blend"]
    models, skipped, problems = study.study_models(paths)
    assert [(m.case, m.timepoint, m.repeat) for m, _ in models] == [
        ("C2", "T0", 1), ("C2", "T0", 2), ("C2", "T4", 1), ("C10", "T0", 1)]
    assert skipped == ["/d/C2/case.blend", "/d/C2_case.blend"]
    assert not problems


def test_two_files_for_the_same_model_are_a_problem():
    _, _, problems = study.study_models(["/d/C01/T0.blend", "/d/old/C01_T0.blend", "/d/x.blend"])
    assert [path for path, _ in problems] == ["/d/old/C01_T0.blend", "/d/x.blend"]


# --- The rows --------------------------------------------------------------
def test_every_row_is_there_once():
    rows = study.study_rows()
    assert len(rows) == 96 and sum(1 for r in rows if r.column) == 60
    keys = [(r.measurement, r.jaw, r.side, r.tooth) for r in rows]
    assert len(set(keys)) == len(keys)


def test_values_are_those_of_the_report_and_the_analyses():
    report, results = synthetic("case.yaml"), synthetic("expected_results.yaml")
    rows = study.study_rows()
    values = study.row_values(rows, report)
    measured = flatten({k: v for k, v in report.items() if k != "meta"})
    named = {}
    for row, value in zip(rows, values):
        named[row.name()] = value
        if row.column:
            assert value == measured[row.column], row
        else:
            for analysis in row.analyses:           # the same number in each of them
                expected = results[analysis]
                for key in row.path:
                    expected = expected[key]
                assert value == pytest.approx(expected, abs=1e-12), row
    # a few written out, to check that the names say the right thing
    assert named["upper right UR3 md_width"] == 7.7
    assert named["lower left LL2 fl_width"] == 6.4
    assert named["lower right contact_R2-R3"] == 1.2
    assert named["lower left curve_of_spee"] == 1.8
    assert named["upper left Lundstrom_S6_available"] == 17.1
    assert named["lower Little_index"] == pytest.approx(4.8)
    assert named["lower Lundstrom_total"] == pytest.approx(-0.7)


def test_the_choice_ticked_in_the_file_does_not_matter():
    report = synthetic("case.yaml")
    everything = study.row_values(study.study_rows(), report)
    report["meta"]["analyses"] = ["little"]
    assert study.row_values(study.study_rows(), report) == everything


def test_only_the_chosen_analyses():
    names = [r.name() for r in study.study_rows(["little"])]
    assert names == ["lower right contact_R2-R3", "lower right contact_R1-R2", "lower contact_L1-R1",
                     "lower left contact_L2-L1", "lower left contact_L3-L2", "lower Little_index"]
    both = [r.name() for r in study.study_rows(["little", "overjet_overbite"])]
    assert set(names) < set(both) and "overbite_percent" in both
    # every analysis alone gives all its values from only its measurements
    report = synthetic("case.yaml")
    for name in study.analysis_names():
        rows = study.study_rows([name])
        assert any(r.column for r in rows) and any(r.analyses for r in rows), name
        columns = [r.column for r in rows if r.column]
        reduced = study._report_with(columns)
        assert None not in study.row_values(rows, reduced), name
        assert None not in study.row_values(rows, report), name


# --- The tables ------------------------------------------------------------
def test_missing_values_keep_their_rows(tmp_path):
    report = synthetic("case.yaml")
    del report["lower"]["overbite"]
    report["meta"].update(alignment="aligned", units_warnings=[], blend_file="Smith.blend",
                          blend_path="/data/Smith/T0.blend")
    rows = study.study_rows()
    data_rows, file_row = study.model_tables(ModelId("C01", "T0"), rows, report, "1.2.3", "5.0.1")
    path = tmp_path / "study_data.csv"
    study.write_table(str(path), study.DATA_COLUMNS, data_rows)
    assert "Smith" not in path.read_text(encoding="utf-8") + str(file_row)
    with open(path, newline="", encoding="utf-8") as f:
        read = list(csv.DictReader(f))
    assert len(read) == 96
    assert [r["measurement"] for r in read if r["value"] == ""] == ["overbite", "overbite_percent"]
    assert {(r["case"], r["timepoint"], r["repeat"], r["toolkit_version"]) for r in read} == {
        ("C01", "T0", "1", "1.2.3")}
    check = dict(zip(study.FILE_COLUMNS, file_row))
    assert check["status"] == "ok" and check["alignment"] == "aligned"
    assert check["missing_count"] == 2 and check["missing"] == "overbite; overbite_percent"


def test_a_file_that_failed_keeps_its_empty_rows():
    rows = study.study_rows()
    data_rows, file_row = study.model_tables(ModelId("C01", "T0"), rows, None, "1.2.3", "5.0.1")
    assert len(data_rows) == 96
    assert {r[study.DATA_COLUMNS.index("value")] for r in data_rows} == {""}
    assert file_row[study.FILE_COLUMNS.index("status")] == "failed"
