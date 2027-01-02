# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Writing the analyses as a finished PDF report. No bpy. Uses
fpdf2 (bundled as a wheel, imported only here, so the rest of the toolkit
works without it).

What each analysis says is in pdf_sections.py; this file only puts it on
the page: a title block, one section per analysis that could be calculated,
the summary table, and, on a page of its own at the end, the analyses that
could not be calculated and why (by design).

Only the PDF's built-in fonts are used (Helvetica), so no font file is
bundled; they hold Latin-1 characters only.
"""
import datetime
import glob
import os
import sys
import warnings

from . import NOT_PLACED, pdf_sections

TITLE = "Study model analysis"
MARGIN = 18                 # mm
ACCENT = (40, 70, 120)      # dark blue for headings
GREY = (110, 110, 110)
LABEL_FILL = (225, 230, 240)   # table header / tooth-name rows
LINE_HEIGHT = 5.5


def report_pdf_path(blend_path):
    """'/cases/case01.blend' -> '/cases/case01_report.pdf' (next to the .blend
    file, by design). None for an unsaved file."""
    if not blend_path:
        return None
    folder, name = os.path.split(os.path.abspath(blend_path))
    return os.path.join(folder, os.path.splitext(name)[0] + "_report.pdf")


def _latin1(text):
    """The built-in fonts hold Latin-1 only; anything else becomes '?'
    instead of stopping the report."""
    return text.encode("latin-1", "replace").decode("latin-1")


# ortho_study_model/wheels: Blender installs these with the extension. When the
# toolkit runs from its source folder instead (tests, scripts), the two
# pure-Python wheels are imported straight from the .whl files.
WHEELS = os.path.join(os.path.dirname(__file__), "..", "..", "wheels")
PURE_WHEELS = ("fpdf2-*-py3-none-any.whl", "fonttools-*-py3-none-any.whl")


def _import_fpdf():
    try:
        import fpdf                # noqa: F401
    except ImportError:
        for pattern in PURE_WHEELS:
            for wheel in sorted(glob.glob(os.path.join(WHEELS, pattern)))[-1:]:
                if wheel not in sys.path:
                    sys.path.append(wheel)
    with warnings.catch_warnings():
        # fpdf2 warns that Pillow is missing: Pillow is only for images,
        # and the report has none.
        warnings.simplefilter("ignore")
        import fpdf
    return fpdf


def _make_pdf_class():
    FPDF = _import_fpdf().FPDF     # imported here: only the PDF needs fpdf2

    class ReportPDF(FPDF):
        footer_text = ""

        def footer(self):
            self.set_y(-12)
            self.set_font("Helvetica", size=8)
            self.set_text_color(*GREY)
            self.cell(0, 5, _latin1(self.footer_text), align="L")
            self.cell(0, 5, f"Page {self.page_no()} of {{nb}}", align="R",
                      new_x="LMARGIN", new_y="NEXT")
            self.set_text_color(0, 0, 0)

    return ReportPDF


def _need(pdf, height):
    """Start a new page if less than `height` mm are left on this one."""
    if pdf.get_y() + height > pdf.h - pdf.b_margin:
        pdf.add_page()


def _heading(pdf, text, size, before):
    _need(pdf, 25)
    pdf.ln(before)
    pdf.set_font("Helvetica", "B", size)
    pdf.set_text_color(*ACCENT)
    pdf.multi_cell(0, size * 0.5, _latin1(text), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(1)


def _label(pdf, text):
    _need(pdf, 12)
    pdf.ln(1)
    pdf.set_font("Helvetica", "BI", 10)
    pdf.cell(0, LINE_HEIGHT, _latin1(text), new_x="LMARGIN", new_y="NEXT")


def _lines(pdf, lines, indent=4):
    pdf.set_font("Helvetica", size=10)
    for line in lines:
        pdf.set_x(pdf.l_margin + indent)
        pdf.multi_cell(0, LINE_HEIGHT, _latin1(line), align="L",
                       new_x="LMARGIN", new_y="NEXT")


def _bullets(pdf, items, indent=4):
    pdf.set_font("Helvetica", size=10)
    for item in items:
        pdf.set_x(pdf.l_margin + indent)
        pdf.cell(5, LINE_HEIGHT, "-")
        pdf.multi_cell(0, LINE_HEIGHT, _latin1(item), align="L",
                       new_x="LMARGIN", new_y="NEXT")


def _table(pdf, content):
    from fpdf.fonts import FontFace
    shade = FontFace(fill_color=LABEL_FILL)
    pdf.set_font("Helvetica", size=9)
    pdf.ln(1)
    with pdf.table(text_align=content.get("align", "CENTER"), first_row_as_headings=False,
                   col_widths=content.get("widths"), line_height=LINE_HEIGHT, padding=1) as table:
        for i, cells in enumerate(content["rows"]):
            row = table.row(style=shade if i in content.get("shaded", ()) else None)
            for c in cells:
                row.cell(_latin1(c))
    pdf.ln(2)


def _section(pdf, title, blocks):
    _heading(pdf, title, 14, before=4)
    for kind, content in blocks:
        if kind == "subheading":
            _heading(pdf, content, 11, before=2)
        elif kind == "label":
            _label(pdf, content)
        elif kind == "lines":
            _lines(pdf, content)
        elif kind == "bullets":
            _bullets(pdf, content)
        elif kind == "table":
            _table(pdf, content)
        else:
            raise ValueError(f"unknown block {kind!r}")


def _summary(pdf, groups):
    """The summary table on a page of its own; the analysis name spans
    its rows."""
    from fpdf.enums import VAlign
    from fpdf.fonts import FontFace
    pdf.add_page()
    _heading(pdf, "Summary", 14, before=0)
    pdf.set_font("Helvetica", size=9)
    with pdf.table(col_widths=(28, 36, 46), text_align="LEFT", v_align=VAlign.M,
                   line_height=LINE_HEIGHT - 0.5, padding=1.2,
                   headings_style=FontFace(emphasis="BOLD", fill_color=LABEL_FILL)) as table:
        heading = table.row()
        for text in ("Analysis", "Result", "Conclusion"):
            heading.cell(text)
        for label, rows in groups:
            for i, (value, conclusion) in enumerate(rows):
                row = table.row()
                if i == 0:
                    row.cell(_latin1(label), rowspan=len(rows))
                row.cell(_latin1(value))
                row.cell(_latin1(conclusion))


def start_pdf(title, case_name=None, version=None, when=None):
    """A new report with its title block, as an FPDF object."""
    when = when or datetime.datetime.now()
    pdf = _make_pdf_class()()
    pdf.set_margins(MARGIN, MARGIN, MARGIN)
    pdf.set_auto_page_break(True, margin=18)
    pdf.footer_text = f"OrthoStudyModel {version or ''}".rstrip()
    pdf.set_title(title)
    pdf.set_creator(pdf.footer_text)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    pdf.set_text_color(*GREY)
    info = []
    if case_name:
        info.append(f"Case: {case_name}")
    info.append(f"Date: {when.strftime('%Y-%m-%d %H:%M')}")
    pdf.cell(0, LINE_HEIGHT, _latin1("     ".join(info)), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.set_draw_color(*ACCENT)
    pdf.line(MARGIN, pdf.get_y() + 2, pdf.w - MARGIN, pdf.get_y() + 2)
    pdf.ln(4)
    return pdf


def build_pdf(results, case_name=None, version=None, when=None):
    """The report as an FPDF object (not yet written)."""
    pdf = start_pdf(TITLE, case_name, version, when)
    sections = pdf_sections.sections(results)
    for title, blocks in sections:
        _section(pdf, title, blocks)
    if sections:
        _summary(pdf, pdf_sections.summary_rows(results))
    else:
        _lines(pdf, ["No analysis could be calculated."], indent=0)

    skipped = pdf_sections.skipped_lines(results)
    if skipped:
        pdf.add_page()
        _heading(pdf, "Analyses not calculated", 14, before=0)
        text = ("These analyses are not in this report because a value they need is "
                "missing or wrong. Add the missing landmarks in Blender and export again.")
        if any(NOT_PLACED in line for line in skipped):
            text += " A suggested point counts only after you move it or confirm it."
        _lines(pdf, [text], indent=0)
        pdf.ln(2)
        _bullets(pdf, skipped)
    return pdf


def write_pdf(results, path, case_name=None, version=None, when=None):
    """Write the report to `path` (folders made if needed). Returns path."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    build_pdf(results, case_name, version, when).output(path)
    return path
