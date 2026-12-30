# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The PDF report of a comparison between timepoints. No bpy.

One section per compared analysis: what was chosen inside it, one table per
pair of timepoints, what the methods mean, and what could not be measured.
The look is that of the report of one model (core/analyses/pdf.py).
"""
import os

from .analyses import pdf
from .compare import pair

TITLE = "Comparison of timepoints"
NO_VALUE = "-"
UNITS = {"deg": "degrees"}


def _number(value, signed=False):
    """3.02; a change with its sign: "+3.02". 0.00 has none."""
    if value is None:
        return NO_VALUE
    text = f"{value:{'+' if signed else ''}.2f}"
    return "0.00" if float(text) == 0 else text


def _where(row):
    return row.tooth or " ".join(word for word in (row.jaw, row.side) if word) or NO_VALUE


def _table(comparison, first, later):
    """The rows of one pair. A number that only says the change (a movement) has
    no value at each timepoint."""
    heading = ["", "Measurement", first, later, "Change", "Unit"]
    rows = [heading]
    for row, values in comparison.rows:
        shown = [values.get(at) for at in (first, later, pair(first, later))]
        if all(value is None for value in shown):
            continue
        rows.append([_where(row), row.measurement.replace("_", " "),
                     _number(shown[0]), _number(shown[1]), _number(shown[2], signed=True), UNITS.get(row.unit, row.unit)])
    return rows


def sections(comparisons, labels):
    """[(title, blocks)] for pdf._section."""
    out = []
    for comparison in comparisons:
        blocks = []
        if comparison.choices:
            blocks.append(("lines", [f"{name}: {words}" for name, words in comparison.choices]))
        for later in labels[1:]:
            rows = _table(comparison, labels[0], later)
            blocks.append(("label", f"{labels[0]} to {later}"))
            if len(rows) == 1:
                blocks.append(("lines", ["Nothing could be measured."]))
            else:
                blocks.append(("table", {"rows": rows, "shaded": [0], "widths": (20, 70, 20, 20, 20, 20),
                                         "align": ("LEFT", "LEFT", "RIGHT", "RIGHT", "RIGHT", "LEFT")}))
        if comparison.about:
            blocks.append(("label", "What it means"))
            blocks.append(("bullets", [
                f"{text.get('name', name)}: {text['definition']}. Source: {text['source']}"
                for name, text in comparison.about.items()]))
        if comparison.problems:
            blocks.append(("label", "Not measured"))
            blocks.append(("bullets", comparison.problems))
        out.append((comparison.label, blocks))
    return out


def build_pdf(comparisons, labels, timepoints=(), warnings=(), case_name=None, version=None, when=None):
    """The report as an FPDF object.
    timepoints: one line about each model (its file, its superimposition);
    warnings: what the reader has to know about the numbers."""
    document = pdf.start_pdf(TITLE, case_name, version, when)
    pdf._lines(document, timepoints, indent=0)
    pdf._lines(document, ["Change = the later timepoint minus the first one, from unrounded values."],
               indent=0)
    if warnings:
        pdf._label(document, "Take care")
        pdf._bullets(document, warnings)
    for title, blocks in sections(comparisons, labels):
        pdf._section(document, title, blocks)
    return document


def write_pdf(path, *args, **kwargs):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    build_pdf(*args, **kwargs).output(path)
    return path
