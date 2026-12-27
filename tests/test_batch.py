# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/batch.py: the CSV table of a batch.

Run from the repo root (Linux):  python -m pytest tests
"""
import csv

from core import batch
from core import measurements as m
from test_measurements import DictSource


def test_flatten_joins_keys_with_dots():
    data = {"lower": {"teeth": {"right": {1: {"md": 5.0}}}, "overjet": 3.0}}
    assert batch.flatten(data) == {"lower.teeth.right.1.md": 5.0, "lower.overjet": 3.0}


def test_measurement_columns_are_every_measurement_in_report_order():
    columns = batch.measurement_columns()
    # 12 upper md + 12 lower md + 4 lower fl + 8 upper named + 10 lower named
    # + curve of Spee r and l + 6 Lundström segments per arch (v0.12.1)
    assert len(columns) == 12 + 12 + 4 + 8 + 10 + 2 + 12
    assert columns[0] == "upper.teeth.right.1.md"
    assert "lower.teeth.left.2.fl" in columns
    i = columns.index("upper.Lundstrom.S1")
    assert columns[i - 1] == "upper.Palatal height"          # after the other upper values
    assert columns[-8:] == ["lower.curveofspee.r", "lower.curveofspee.l"] + [
        f"lower.Lundstrom.S{k}" for k in range(1, 7)]
    assert len(set(columns)) == len(columns)


def test_row_has_the_same_numbers_as_the_report():
    src = DictSource({"ur1d": (0, 0, 0), "ur1m": (3.333, 4, 0)})
    data, errors = m.gather_measurements(
        src, provenance={"toolkit_version": "0.6.0", "units_warnings": ["x"],
                         "alignment": "aligned"})
    row = batch.csv_row("case1.blend", data, errors)
    md = data["upper"]["teeth"]["right"][1]["md"]
    assert row["upper.teeth.right.1.md"] == md != round(md, 2)       # full precision
    rounded_row = batch.csv_row("case1.blend", data, errors, decimals=2)
    assert rounded_row["upper.teeth.right.1.md"] == round(md, 2)
    assert row["status"] == "ok" and row["missing_count"] == len(errors)
    assert row["landmarks_used"] == "UR1_distal UR1_mesial"
    assert row["units_warnings"] == "x"


def test_csv_has_fixed_columns_and_empty_cells_for_missing(tmp_path):
    src = DictSource({"lr1d": (0, 0, 0), "lr1m": (5, 0, 0)})
    data, errors = m.gather_measurements(src)
    rows = [batch.csv_row("a.blend", data, errors),
            batch.failed_row("b.blend", "could not open")]
    path = tmp_path / "out.csv"
    columns = batch.write_csv(rows, str(path))
    with open(path, newline="", encoding="utf-8") as f:
        read = list(csv.DictReader(f))
    assert list(read[0]) == columns
    assert read[0]["lower.teeth.right.1.md"] == "5.0"
    assert read[0]["upper.teeth.right.1.md"] == ""          # not measured
    assert read[1]["status"] == "failed: could not open"
    assert read[1]["lower.teeth.right.1.md"] == ""


# --- Batch render ------------------------------------------------
def test_case_output_dir_keeps_sub_folders_and_drops_blend():
    import os
    assert batch.case_output_dir("/r", "case01/T0.blend") == os.path.join("/r", "case01", "T0")
    assert batch.case_output_dir("/r", "a.blend") == os.path.join("/r", "a")


def test_parse_views():
    import pytest
    views = ["frontal.png", "upper.png", "lower.png"]
    assert batch.parse_views("ticked", views) is None
    assert batch.parse_views("all", views) == views
    assert batch.parse_views("frontal, lower.png", views) == ["frontal.png", "lower.png"]
    with pytest.raises(ValueError):
        batch.parse_views("front", views)
