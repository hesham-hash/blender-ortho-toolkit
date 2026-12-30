# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/analysis_points.py: the points each analysis needs.

The list is checked against the formulas themselves: an analysis runs
with only its own points, and is skipped if any one of them is missing.

Run from the repo root:  python -m pytest tests/test_analysis_points.py
"""
import pytest
from mathutils import Vector

from core import analysis_points as ap
from core import landmark_setup as ls
from core.analyses import (
    ANALYSES,
    REPORT_ORDER,
    canine_retraction,
    run_all,
    run_one,
    tanaka_johnston,
    tooth_position,
)
from core.analyses.values import Values
from core.analysis_choices import first_choices
from core.measurements import gather_measurements, rounded

# Default places of every point and curve (as Add Measurement Points puts them).
POINTS = {name: pos for name, _, _, pos in ls.default_landmarks()}
POINTS.update({name: pos for name, _, _, pos in ls.contact_points(POINTS)[0]})
CURVES = {name: pts for name, _, _, pts in ls.default_curves()}


class OnlySource:
    """A scene that has only the given points and curves."""

    def __init__(self, names):
        self.names = set(names)

    def location(self, name):
        if name not in self.names or name not in POINTS:
            raise KeyError(name)
        return Vector(POINTS[name])

    def curve_edges(self, name):
        if name not in self.names or name not in CURVES:
            raise KeyError(name)
        pts = [Vector(p) for p in CURVES[name]]
        return list(zip(pts[:-1], pts[1:]))


POSITIONS = [tooth_position, canine_retraction]
ONE_MODEL = [choice for choice in ap.CHOICES if choice[0] not in POSITIONS]


def report_with(names):
    data, _ = gather_measurements(OnlySource(names))
    return rounded(data)


def test_choices_are_the_report_analyses_then_those_for_the_case_file():
    assert [module for module, _, _ in ap.CHOICES] == list(REPORT_ORDER) + POSITIONS
    assert ap.choice_names() == [m.NAME for m in (*REPORT_ORDER, *POSITIONS)]
    assert ap.names_at_first() == [m.NAME for m in REPORT_ORDER]        # the others start unticked


@pytest.mark.parametrize("module, label, points", ONE_MODEL, ids=lambda x: getattr(x, "NAME", ""))
def test_analysis_runs_with_only_its_points(module, label, points):
    result, reason = run_one(module, Values(report_with(points)))
    assert reason is None, f"{label}: {reason}"


@pytest.mark.parametrize("module, label, points", ONE_MODEL, ids=lambda x: getattr(x, "NAME", ""))
def test_analysis_is_skipped_without_any_one_of_its_points(module, label, points):
    for point in points:
        rest = [p for p in points if p != point]
        result, reason = run_one(module, Values(report_with(rest)))
        assert reason is not None, f"{label} still ran without {point}: it is not needed"


def test_every_point_and_curve_belongs_to_some_analysis():
    everything = set(POINTS) | set(CURVES)
    needed = set(ap.points_for(ap.choice_names()))
    assert needed <= everything
    # occlusalplane.superior: placed in Setup for Align; optional for the analyses
    assert everything - needed == {"occlusalplane.superior"}


def test_points_for_lists_shared_points_once():
    points = ap.points_for(["pont", "linder_harth", "korkhaus"])
    assert len(points) == len(set(points))
    assert "posteriorarchwidth.right" in points
    assert ap.points_for([]) == []
    with pytest.raises(KeyError):
        ap.points_for(["not an analysis"])


def test_missing_points():
    there = {"overjet.upper", "overjet.lower"}
    assert ap.missing_points(["overjet_overbite"], there.__contains__) == [
        "overbite.lower", "LR1_incisal_tip", "LR1_facial"]


def test_an_analysis_with_choices_needs_the_points_of_those_choices():
    assert ap.points_for(["canine_retraction"], {}) == []                # nothing chosen yet
    chosen = {"canine_retraction": {**first_choices(canine_retraction), "methods": ("straight_line",)}}
    assert ap.points_for(["canine_retraction"], chosen) == ["UR3_cusp_tip", "UL3_cusp_tip"]
    assert ap.points_for(["tooth_position"], {"tooth_position": {"teeth": ("UL1",)}}) == [
        "UL1_mesial", "UL1_distal", "UL1_incisal_tip", "UL1_facial"]
    # the points of the palate are placed in the case file
    everything = ap.points_for(["canine_retraction"])
    assert not [name for name in everything if name.startswith(("raphe", "rugae"))]
    assert ap.without_choice(["bolton", "canine_retraction", "tooth_position"], chosen) == [
        "Tooth position: nothing chosen in Teeth"]


def test_label():
    assert ap.label("lundstrom") == "Lundström segments"
    with pytest.raises(KeyError):
        ap.label("nope")


# ---------------------------------------------------------------- run_all follows the choice
def full_report():
    return report_with(set(POINTS) | set(CURVES))


def test_run_all_without_a_choice_runs_everything():
    results = run_all(full_report())
    assert [m for m, _ in results.done] == list(ANALYSES)
    assert results.skipped == []


def test_run_all_runs_only_the_chosen_analyses():
    report = full_report()
    report["meta"]["analyses"] = ["bolton", "pont"]
    results = run_all(report)
    # Tanaka-Johnston is not in the list (not in the PDF): it always runs
    assert {m.NAME for m, _ in results.done} == {"bolton", "pont", tanaka_johnston.NAME}
    assert results.skipped == []


def test_not_chosen_is_not_listed_as_skipped():
    report = report_with(ap.points_for(["bolton"]))
    report["meta"]["analyses"] = ["bolton"]
    results = run_all(report)
    assert [m.NAME for m, _ in results.done] == ["tanaka_johnston", "bolton"]
    assert results.skipped == []


def test_chosen_but_missing_points_is_skipped():
    report = report_with(ap.points_for(["bolton"]))
    report["meta"]["analyses"] = ["bolton", "peck"]
    results = run_all(report)
    assert [m.NAME for m, _ in results.skipped] == ["peck"]      # needs facial/lingual too


def test_chosen_argument_wins_over_the_report():
    report = full_report()
    report["meta"]["analyses"] = ["bolton"]
    results = run_all(report, chosen=["peck"])
    assert {m.NAME for m, _ in results.done} == {"peck", tanaka_johnston.NAME}


def test_empty_choice_runs_no_report_analysis():
    report = full_report()
    report["meta"]["analyses"] = []
    results = run_all(report)
    assert [m.NAME for m, _ in results.done] == [tanaka_johnston.NAME]


def test_with_a_choice_tanaka_johnston_is_not_listed_as_skipped():
    report = report_with(ap.points_for(["overjet_overbite"]))     # no lower incisor widths
    assert "tanaka_johnston" in run_all(report).skipped_text()   # no choice: as before
    report["meta"]["analyses"] = ["overjet_overbite"]
    results = run_all(report)
    assert [m.NAME for m, _ in results.done] == ["overjet_overbite"]
    assert results.skipped == []
