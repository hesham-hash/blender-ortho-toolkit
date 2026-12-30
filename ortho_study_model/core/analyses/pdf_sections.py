# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the PDF report says, collected from the analysis files: plain text
and tables, no drawing. No bpy, no fpdf2 (pdf.py draws these blocks on the page).

Every analysis file has

    TITLE                heading of its section
    section(r, values)   -> a list of blocks; r = the result of its calculate()
    SUMMARY_NAME         its name in the summary table
    summary(r)           -> [(value text, conclusion), ...]: one row of the summary
                            table each; the first row carries the name

A block is one of:

    ("subheading", text)            e.g. "Overall ratio"
    ("label", text)                 e.g. "Measurements", "Inference"
    ("lines", [text, ...])          one line each (formulas, values)
    ("bullets", [text, ...])
    ("table", {"rows": [[cell, ...], ...], "shaded": [row numbers]})
                                    shaded rows are labels (tooth names)

Numbers are rounded by fmt.py. Only Latin-1 characters can be printed.
"""
from . import REPORT_ORDER, in_order

# NAME -> (title, section function). The PDF shows them in REPORT_ORDER.
SECTIONS = {module.NAME: (module.TITLE, module.section) for module in REPORT_ORDER}
# NAME -> function that gives its rows of the summary table.
SUMMARY = {module.NAME: module.summary for module in REPORT_ORDER}

# Order of the summary table: these, then the others in the order of the report.
SUMMARY_FIRST = ("curve_of_spee", "overjet_overbite", "arch_perimeter", "lundstrom", "little",
                 "peck", "ashley_howe", "pont", "linder_harth", "korkhaus", "bolton")
SUMMARY_ORDER = tuple((module.NAME, module.SUMMARY_NAME)
                      for module in in_order(REPORT_ORDER, SUMMARY_FIRST, lambda m: m.NAME))


def summary_rows(results):
    """[(analysis name, [(value text, conclusion), ...]), ...] for the
    analyses that ran, in the summary order."""
    done = {module.NAME: result for module, result in results.done}
    return [(label, SUMMARY[name](done[name])) for name, label in SUMMARY_ORDER if name in done]


def sections(results):
    """[(title, blocks), ...] for the analyses that ran, in REPORT_ORDER."""
    done = {module.NAME: result for module, result in results.done}
    return [(module.TITLE, module.section(done[module.NAME], results.values))
            for module in REPORT_ORDER if module.NAME in done]


def skipped_lines(results):
    """'Pont's analysis: missing upper MPV', one per analysis in the report
    that could not be calculated (Tanaka-Johnston is not in the report)."""
    reasons = {module.NAME: reason for module, reason in results.skipped}
    return [f"{m.TITLE}: {reasons[m.NAME]}" for m in REPORT_ORDER if m.NAME in reasons]
