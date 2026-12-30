# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The PDF report (core/analyses/pdf_sections.py and
pdf.py, v0.13.0). No Blender needed; fpdf2 is imported from the bundled
wheel if it is not installed."""
import os
import random

import pytest
import yaml

from core.analyses import ANALYSES, REPORT_ORDER, run_all
from core.analyses import pdf_sections
from core.analyses.fmt import fixed_two, one, signed_two, two
from core.analyses.pdf import build_pdf, report_pdf_path, write_pdf

# Synthetic case (made-up values, no patient), with Lundström segments.
REFERENCE = os.path.join(os.path.dirname(__file__), "data", "synthetic", "case.yaml")


def reference_results(drop_mpv=False):
    with open(REFERENCE, encoding="utf-8") as f:
        report = yaml.safe_load(f)
    if drop_mpv:
        del report["upper"]["MPV"]
    return run_all(report)


def section_text(blocks):
    out = []
    for kind, content in blocks:
        if kind in ("subheading", "label"):
            out.append(content)
        elif kind in ("lines", "bullets"):
            out += content
        elif kind == "table":
            out += [cell for row in content["rows"] for cell in row]
    return "\n".join(out)


def test_every_analysis_in_the_report_has_a_section_and_summary():
    names = {m.NAME for m in REPORT_ORDER}
    assert set(pdf_sections.SECTIONS) == names
    assert set(pdf_sections.SUMMARY) == names
    assert {name for name, _ in pdf_sections.SUMMARY_ORDER} == names


def test_sections_in_report_order():
    titles = [title for title, _ in pdf_sections.sections(reference_results())]
    assert titles == [pdf_sections.SECTIONS[m.NAME][0] for m in REPORT_ORDER]


# Results that the PDF does not print.
NOT_PRINTED = {("curve_of_spee", "mean"), ("curve_of_spee", "leveling")}


def numbers(result, name=""):
    """(name, number) of every number in an analysis's result."""
    if isinstance(result, dict):
        for key, value in result.items():
            yield from numbers(value, key)
    elif isinstance(result, list):
        for value in result:
            yield from numbers(value, name)
    elif isinstance(result, (int, float)):
        yield name, result


def test_pdf_shows_every_number_of_the_results():
    """Every number an analysis calculates is printed, rounded to 1 or 2
    decimals, in that analysis's PDF section."""
    results = reference_results()
    sections = dict(pdf_sections.sections(results))
    for module, result in results.done:
        if module.NAME not in pdf_sections.SECTIONS:
            continue                                 # Tanaka-Johnston: not in the report
        text = section_text(sections[pdf_sections.SECTIONS[module.NAME][0]])
        for name, value in numbers(result):
            if (module.NAME, name) not in NOT_PRINTED:
                assert one(value) in text or two(value) in text, (module.NAME, name, value)


def test_missing_tooth_width_is_printed_as_dashes():
    with open(REFERENCE, encoding="utf-8") as f:
        report = yaml.safe_load(f)
    del report["upper"]["teeth"]["left"][6]          # not needed by the arch perimeter
    blocks = dict(pdf_sections.sections(run_all(report)))["Arch perimeter analysis"]
    rows = [content["rows"] for kind, content in blocks if kind == "table"][0]
    assert rows[0][-1] == "UL6" and rows[1][-1] == "--"


def test_bolton_reference_lines():
    blocks = dict(pdf_sections.sections(reference_results()))["Bolton analysis"]
    text = section_text(blocks)
    assert ("Overall ratio = Sum of mand 12 / Sum of max 12 × 100 = 87.2 / 93.4 "
            "× 100 = 93.4 %") in text
    assert "Mandibular excess = 1.9 mm" in text


def test_lundstrom_reference_lines():
    blocks = dict(pdf_sections.sections(reference_results()))[
        "Segmental arch length analysis (Lundström)"]
    tables = [content["rows"] for kind, content in blocks if kind == "table"]
    # upper: UR6 10.2 + UR5 6.6 = 16.8 required, 16.5 available
    assert tables[1][1][1] == "UR6+UR5"
    assert [row[1] for row in tables[1][2:]] == ["16.80", "16.50", "-0.30"]
    text = section_text(blocks)
    assert "Discrepancy = sum of the differences = " in text
    assert dict(pdf_sections.summary_rows(reference_results()))[
        "Segmental (Lundström)"][0][0].startswith("U: ")


def test_pont_amount_of_expansion_on_its_own_line():
    blocks = dict(pdf_sections.sections(reference_results()))["Pont's analysis"]
    assert ("MPV < CPV: Expansion is indicated in premolar region\n"
            "Amount of expansion needed in premolar region = 3.9 mm") in section_text(blocks)


def test_summary_groups_in_summary_order():
    groups = pdf_sections.summary_rows(reference_results())
    assert [label for label, _ in groups] == [label for _, label in pdf_sections.SUMMARY_ORDER]
    assert dict(groups)["Bolton analysis"][0] == ("O: 93.4 %", "Mandibular excess = 1.9 mm")


def test_skipped_analyses_listed():
    results = reference_results(drop_mpv=True)
    assert pdf_sections.skipped_lines(results) == [
        "Pont's analysis: missing upper MPV", "Linder Harth's analysis: missing upper MPV"]
    titles = [t for t, _ in pdf_sections.sections(results)]
    assert "Pont's analysis" not in titles and "Bolton analysis" in titles
    assert pdf_sections.skipped_lines(reference_results()) == []


def test_points_not_placed_yet_are_named_as_the_reason():
    with open(REFERENCE, encoding="utf-8") as f:
        report = yaml.safe_load(f)
    del report["upper"]["MPV"], report["upper"]["teeth"]["right"][6]["md"]
    del report["lower"]["curveofspee"], report["lower"]["overjet"]
    report.setdefault("meta", {})["not_placed"] = ["ul4.mpv", "UR6_distal", "occlusalplane.anterior"]
    lines = pdf_sections.skipped_lines(run_all(report))
    assert "Pont's analysis: missing upper MPV, points not placed yet" in lines
    assert "Bolton analysis: missing UR6 md, points not placed yet" in lines
    assert "Curve of Spee: missing lower curveofspee r, points not placed yet" in lines
    assert "Overjet and overbite: missing lower overjet" in lines          # its points are not there


def test_text_fits_the_builtin_fonts_for_random_reports():
    """Latin-1 only (the PDF's built-in fonts); checked on random reports
    that reach every inference branch."""
    rng = random.Random(7)
    base = yaml.safe_load(open(REFERENCE, encoding="utf-8"))

    def shake(node):
        if isinstance(node, dict):
            return {k: shake(v) for k, v in node.items()}
        if isinstance(node, (int, float)) and not isinstance(node, bool):
            return round(node * rng.uniform(0.6, 1.4) + rng.uniform(-3, 3), 2)
        return node

    for _ in range(40):
        results = run_all(shake(base))
        text = "\n".join(section_text(b) for _, b in pdf_sections.sections(results))
        for _, rows in pdf_sections.summary_rows(results):
            text += "\n".join(v + c for v, c in rows)
        text.encode("latin-1")


def test_write_pdf(tmp_path):
    path = write_pdf(reference_results(drop_mpv=True), str(tmp_path / "sub" / "case_report.pdf"),
                     case_name="case.blend", version="0.13.0")
    data = open(path, "rb").read()
    assert data[:5] == b"%PDF-" and len(data) > 3000


def test_pdf_contains_the_texts():
    pdf = build_pdf(reference_results(drop_mpv=True), case_name="case.blend", version="0.13.0")
    pdf.set_compression(False)
    data = bytes(pdf.output())
    for text in (b"Study model analysis", b"Case: case.blend", b"Bolton analysis", b"Summary",
                 b"Analyses not calculated", b"Pont's analysis: missing upper MPV"):
        assert text in data, text


def test_no_analysis_at_all(tmp_path):
    results = run_all({})
    assert len(results.skipped) == len(ANALYSES)
    write_pdf(results, str(tmp_path / "empty.pdf"))


@pytest.mark.parametrize("blend, pdf", [
    ("/cases/case01.blend", "/cases/case01_report.pdf"),
    ("", None),
])
def test_report_pdf_path(blend, pdf):
    assert report_pdf_path(blend) == (os.path.abspath(pdf) if pdf else None)


def test_arch_tables_add_up():
    """Arch perimeter and Lundström print 2 decimals, so what is printed adds
    up exactly: available - required = difference, and the discrepancy is
    the sum of the printed differences (with 1 decimal, 17.46 - 17.44 showed
    as 17.5 - 17.4 = 0.0)."""
    from decimal import Decimal
    rng = random.Random(7)
    for _ in range(300):
        with open(REFERENCE, encoding="utf-8") as f:
            report = yaml.safe_load(f)
        for arch in ("upper", "lower"):
            report[arch].setdefault("Lundstrom", {f"S{k}": 15.0 for k in range(1, 7)})
            for key in report[arch]["Lundstrom"]:
                report[arch]["Lundstrom"][key] = round(rng.uniform(10, 22), 2)
            report[arch]["Space available"] = round(rng.uniform(60, 80), 2)
            for side in report[arch]["teeth"].values():
                for tooth in side.values():
                    tooth["md"] = round(rng.uniform(5, 11), 2)
        results = run_all(report)
        for module, r in results.done:
            if module.NAME == "lundstrom":
                for arch in ("upper", "lower"):
                    total = Decimal(0)
                    for s in r[arch]["segments"]:
                        req = Decimal(fixed_two(s["required"]))
                        av = Decimal(fixed_two(s["available"]))
                        diff = Decimal(signed_two(s["difference"]))
                        assert av - req == diff
                        total += diff
                    assert Decimal(signed_two(r[arch]["total"])) == total
            if module.NAME == "arch_perimeter":
                for arch in ("upper", "lower"):
                    av = Decimal(fixed_two(r[arch + "_available"]))
                    req = Decimal(fixed_two(r[arch + "_required"]))
                    assert av - req == Decimal(signed_two(r[arch + "_discrepancy"]))
