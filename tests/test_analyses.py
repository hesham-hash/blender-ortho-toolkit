# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Analyses (core/analyses): known values, the synthetic case, and
missing values. No Blender needed."""
import copy
import os

import pytest
import yaml

from core.analyses import (arch_perimeter, bolton, curve_of_spee, korkhaus,
                           linder_harth, little, overjet_overbite, peck, pont, run_all,
                           shared)
from core.analyses.values import BadValue, MissingValue, Values

# Synthetic case (made-up values, no patient): tests/data/synthetic/case.yaml.
# expected_results.yaml = what today's code calculates for it (regression).
SYNTHETIC = os.path.join(os.path.dirname(__file__), "data", "synthetic")


def load(name):
    with open(os.path.join(SYNTHETIC, name), encoding="utf-8") as f:
        return yaml.safe_load(f)


def report_with_widths(upper=7.0, lower=6.0):
    """Every tooth md = `upper` / `lower`, lower incisors fl = 6.0."""
    def arch(md, fl):
        side = {n: {"md": md} for n in range(1, 7)}
        if fl:
            for n in (1, 2):
                side[n]["fl"] = 6.0
        return {"right": copy.deepcopy(side), "left": copy.deepcopy(side)}
    return {"upper": {"teeth": arch(upper, False)}, "lower": {"teeth": arch(lower, True)}}


# ---------------------------------------------------------------- reading values
def test_values_reads_teeth_and_named_values():
    v = Values(load("case.yaml"))
    assert v.md("UR6") == 10.2
    assert v.fl("LL2") == 6.4
    assert v.value("upper", "MPV") == 34.1
    assert v.value("lower", "curveofspee", "l") == 1.8


def test_missing_and_bad_values_name_the_value():
    v = Values({"upper": {"teeth": {"right": {1: {"md": "9,1"}}}, "MPV": None}})
    with pytest.raises(MissingValue, match="UL1 md"):
        v.md("UL1")
    with pytest.raises(MissingValue, match="upper MPV"):
        v.value("upper", "MPV")
    with pytest.raises(BadValue, match="UR1 md is not a number"):
        v.md("UR1")


def test_shared_tooth_lists():
    assert shared.UPPER_INCISORS == ["UR1", "UR2", "UL1", "UL2"]
    assert shared.LOWER_6 == ["LR1", "LR2", "LR3", "LL1", "LL2", "LL3"]
    assert len(shared.UPPER_12) == 12 and len(shared.LOWER_10) == 10


# ---------------------------------------------------------------- known values
def test_pont_si_32_gives_cpv_40_cmv_50():
    report = {"upper": {"teeth": {s: {1: {"md": 8.0}, 2: {"md": 8.0}} for s in ("right", "left")},
                        "MPV": 38.0, "MMV": 52.0}}
    r = pont.calculate(Values(report))
    assert (r["SI"], r["CPV"], r["CMV"]) == (32.0, 40.0, 50.0)
    assert "indicated in premolar" in r["premolar"] and "NOT" not in r["premolar"]
    assert "NOT indicated in molar" in r["molar"] and r["molar_amount"] is None
    assert r["premolar_amount"] == pytest.approx(2.0)


def test_linder_harth_indices():
    report = {"upper": {"teeth": {s: {1: {"md": 8.5}, 2: {"md": 8.5}} for s in ("right", "left")},
                        "MPV": 30.0, "MMV": 60.0}}
    r = linder_harth.calculate(Values(report))
    assert r["CPV"] == pytest.approx(40.0) and r["CMV"] == pytest.approx(34 * 100 / 65)


def test_linder_harth_sentences_use_its_own_values():
    """Approved fix: SI 31.8 -> Pont CPV 39.75, Linder-Harth CPV 37.4.
    MPV 38.5 lies between: Pont indicates expansion, Linder-Harth does not."""
    teeth = {"right": {1: {"md": 9.0}, 2: {"md": 6.9}}, "left": {1: {"md": 9.0}, 2: {"md": 6.9}}}
    v = Values({"upper": {"teeth": teeth, "MPV": 38.5, "MMV": 49.5}})
    p, lh = pont.calculate(v), linder_harth.calculate(v)
    assert "Expansion is indicated in premolar" in p["premolar"]
    assert "NOT indicated in premolar" in lh["premolar"] and lh["premolar_amount"] is None
    # CMV: Pont 49.7 > 49.5 (indicated), Linder-Harth 48.9 < 49.5 (not)
    assert p["molar"] == "MMV < CMV: Expansion is indicated in molar region"
    assert lh["molar"] == "MMV > CMV: Expansion is NOT indicated in molar region"


def test_results_are_plain_text():
    """The PDF report prints calculate()'s text as it is, so no markup in it
    ($, backslash)."""
    def texts(x):
        if isinstance(x, dict):
            for value in x.values():
                yield from texts(value)
        elif isinstance(x, str):
            yield x

    results = run_all(load("case.yaml"))
    assert len(results.done) == 12
    for module, result in results.done:
        for text in texts(result):
            assert "$" not in text and "\\" not in text, (module.NAME, text)


def test_peck_central_95_is_increased():
    r = peck._tooth(Values({"lower": {"teeth": {"right": {1: {"md": 5.7, "fl": 6.0}}}}}), "LR1")
    assert round(r["index"], 1) == 95.0
    assert r["inference"] == "Increased ratio so stripping is possible"


def test_bolton_equal_widths():
    # lower/upper = 6/7 = 85.7 % overall and anterior
    r = bolton.calculate(Values(report_with_widths(7.0, 6.0)))
    assert round(r["overall_ratio"], 1) == 85.7
    assert r["overall_excess"] == "Maxillary excess"
    assert r["anterior_excess"] == "Mandibular excess"


def test_arch_perimeter_discrepancy():
    report = report_with_widths(7.0, 6.0)
    report["upper"]["Space available"] = 66.0      # required 70 -> -4.0 moderate
    report["lower"]["Space available"] = 61.0      # required 60 -> +1.0 spacing
    r = arch_perimeter.calculate(Values(report))
    assert r["upper_discrepancy"] == -4.0
    assert r["upper_inference"] == "Moderate discrepancy in the upper arch"
    assert r["lower_inference"] == "Spacing in the lower arch"


def test_korkhaus_norm_42():
    report = report_with_widths()
    report["upper"].update({"Palatal height": 21.0, "Posterior arch width": 50.0,
                            "Available anterior arch length": 17.5})
    report["lower"]["Available anterior arch length"] = 15.5
    r = korkhaus.calculate(Values(report))
    assert r["palatal_height_index"] == 42.0
    assert r["palatal_inference"] == "Average palatal height index"
    assert r["standard_upper"] == 17.5
    assert r["upper_inference"] == "Standard upper anterior arch length"


@pytest.mark.parametrize("index, text", [(0.99, "Perfect alignment"), (3.5, "Minimal irregularity"),
                                         (6.5, "Moderate irregularity"), (9.5, "Severe irregularity"),
                                         (9.51, "Very severe irregularity")])
def test_little_threshold_edges(index, text):
    assert little._inference(index) == text


@pytest.mark.parametrize("r, l, text, leveling", [(2, 2, "Steep curve of spee", 2.5),
                                                  (0, 0, "Flat curve of spee", None),
                                                  (-1, 0.5, "Reverse curve of spee", None)])
def test_curve_of_spee(r, l, text, leveling):
    res = curve_of_spee.calculate(Values({"lower": {"curveofspee": {"r": r, "l": l}}}))
    assert res["inference"] == text and res["leveling"] == leveling


@pytest.mark.parametrize("overjet, text", [(4, "Normal overjet"), (4.01, "Increased overjet"),
                                           (0, "Normal overjet"), (-0.5, "Reverse overjet")])
def test_overjet_edges(overjet, text):
    report = {"lower": {"overjet": overjet, "overbite": 2.0, "Lower incisor height": 8.0}}
    assert overjet_overbite.calculate(Values(report))["overjet_inference"] == text


def test_open_bite():
    report = {"lower": {"overjet": 2, "overbite": -1.5, "Lower incisor height": 8.0}}
    assert overjet_overbite.calculate(Values(report))["overbite_inference"] == "Open bite"


# ---------------------------------------------------------------- synthetic case
def test_synthetic_case_hand_checked():
    """A few results worked out by hand from tests/data/synthetic/case.yaml."""
    r = dict((m.NAME, res) for m, res in run_all(load("case.yaml")).done)
    # sums of mesiodistal widths: upper 46.7 + 46.7, lower 43.6 + 43.6
    assert r["bolton"]["upper_12"] == pytest.approx(93.4)
    assert r["bolton"]["lower_12"] == pytest.approx(87.2)
    assert r["bolton"]["overall_ratio"] == pytest.approx(87.2 / 93.4 * 100)
    # arch perimeter: required = 5-5 widths (93.4 - 10.2 - 10.3 = 72.9), available 72.4
    assert r["arch_perimeter"]["upper_required"] == pytest.approx(72.9)
    assert r["arch_perimeter"]["upper_discrepancy"] == pytest.approx(-0.5)
    # Pont: SI = 8.6 + 6.6 + 8.5 + 6.7 = 30.4; CPV = SI x 100/80, CMV = SI x 100/64
    assert r["pont"]["SI"] == pytest.approx(30.4)
    assert r["pont"]["CPV"] == pytest.approx(38.0)
    assert r["pont"]["CMV"] == pytest.approx(47.5)
    assert r["pont"]["premolar_amount"] == pytest.approx(38.0 - 34.1)
    # Little: sum of the 5 contact displacements
    assert r["little"]["index"] == pytest.approx(1.4 + 0.9 + 0.5 + 0.8 + 1.2)


def test_synthetic_case_results_unchanged():
    """Every result for the synthetic case equals expected_results.yaml
    (written once from the toolkit's own results). A failure here means a
    calculation changed: check it on purpose before updating the file."""
    results = run_all(load("case.yaml"))
    assert results.skipped == []
    got = {m.NAME: res for m, res in results.done}
    expected = load("expected_results.yaml")
    assert sorted(got) == sorted(expected)
    for name, result in expected.items():
        assert _approx_tree(got[name], result), name


def _approx_tree(got, expected):
    if isinstance(expected, dict):
        return sorted(got) == sorted(expected) and all(
            _approx_tree(got[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return len(got) == len(expected) and all(_approx_tree(g, e) for g, e in zip(got, expected))
    if isinstance(expected, float):
        return got == pytest.approx(expected, abs=1e-9)
    return got == expected


# ---------------------------------------------------------------- missing values
def test_missing_mpv_skips_only_pont_and_linder_harth():
    full = {m.NAME: r for m, r in run_all(load("case.yaml")).done}
    report = load("case.yaml")
    del report["upper"]["MPV"]
    results = run_all(report)
    assert [(m.NAME, why) for m, why in results.skipped] == [
        ("pont", "missing upper MPV"), ("linder_harth", "missing upper MPV")]
    # every other result is exactly as before
    del full["pont"], full["linder_harth"]
    assert {m.NAME: r for m, r in results.done} == full


def test_missing_tooth_skips_only_its_analyses():
    report = load("case.yaml")
    del report["upper"]["teeth"]["left"][6]
    results = run_all(report)
    assert {m.NAME for m, _ in results.skipped} == {"ashley_howe", "bolton", "lundstrom"}
    assert results.ran(arch_perimeter)          # needs only 1 to 5


def test_zero_divisor_skips():
    report = load("case.yaml")
    report["lower"]["Lower incisor height"] = 0
    results = run_all(report)
    assert [(m.NAME, why) for m, why in results.skipped] == [
        ("overjet_overbite", "a value it divides by is 0")]


# ---------------------------------------------------------------- Lundström (v0.12.1)
def worked_example():
    """A worked example, the same in both arches:
    widths 8 6 | 6 7 | 7 8 | 8 7 | 7 6 | 6 8, segments 12 13 13 11 12 16."""
    right = {6: 8, 5: 6, 4: 6, 3: 7, 2: 7, 1: 8}
    left = {1: 8, 2: 7, 3: 7, 4: 6, 5: 6, 6: 8}
    available = dict(zip(["S1", "S2", "S3", "S4", "S5", "S6"], [12, 13, 13, 11, 12, 16]))
    def arch():
        return {"teeth": {"right": {n: {"md": w} for n, w in right.items()},
                          "left": {n: {"md": w} for n, w in left.items()}},
                "Lundstrom": dict(available)}
    return {"upper": arch(), "lower": arch()}


def test_lundstrom_worked_example():
    from core.analyses import lundstrom
    r = lundstrom.calculate(Values(worked_example()))["upper"]
    assert [s["required"] for s in r["segments"]] == [14, 13, 15, 15, 13, 14]
    assert [s["difference"] for s in r["segments"]] == [-2, 0, -2, -4, -1, 2]
    assert r["total"] == -7
    assert r["inference"] == "Severe discrepancy in the upper arch"
    assert r["segments"][0]["teeth"] == ["UR6", "UR5"]
    assert r["segments"][5]["teeth"] == ["UL5", "UL6"]


@pytest.mark.parametrize("total, text", [(0.5, "Spacing in the lower arch"),
                                         (-2.5, "Minimal discrepancy in the lower arch"),
                                         (-2.6, "Moderate discrepancy in the lower arch"),
                                         (-5.1, "Severe discrepancy in the lower arch")])
def test_lundstrom_total_uses_the_arch_perimeter_grades(total, text):
    from core.analyses import lundstrom
    report = worked_example()
    report["lower"]["Lundstrom"]["S6"] = 16 + (total + 7)      # move the total only
    r = lundstrom.calculate(Values(report))["lower"]
    assert abs(r["total"] - total) < 1e-9 and r["inference"] == text


def test_lundstrom_needs_both_arches():
    from core.analyses import lundstrom
    report = worked_example()
    del report["lower"]["Lundstrom"]
    results = run_all(report)
    assert ("lundstrom", "missing lower Lundstrom S1") in [(m.NAME, w) for m, w in results.skipped]
