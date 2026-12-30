# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the PDF report says for each analysis: plain text and tables,
no drawing. No bpy, no fpdf2 (pdf.py draws these blocks on the page).

Numbers are rounded by fmt.py. Only characters of the PDF's built-in fonts
(Latin-1) are used: x for times and +- for plus-minus are written as the
Latin-1 signs; "=>" stands for "implies".

A section is a list of blocks:

    ("subheading", text)            e.g. "Overall ratio"
    ("label", text)                 e.g. "Measurements", "Inference"
    ("lines", [text, ...])          one line each (formulas, values)
    ("bullets", [text, ...])
    ("table", {"rows": [[cell, ...], ...], "shaded": [row numbers]})
                                    shaded rows are labels (tooth names)

SECTIONS maps an analysis NAME to (title, function(result, values) -> blocks).
SUMMARY maps a NAME to function(result) -> [(value text, conclusion), ...]:
one row of the summary table each; the first row carries the analysis name.
To add an analysis to the PDF, add one entry to both.
"""
from . import (arch_perimeter, ashley_howe, bolton, curve_of_spee, korkhaus, linder_harth,
               little, lundstrom, overjet_overbite, peck, pont)
from .fmt import fixed_two, one, signed_one, signed_two, two
from .values import BadValue, MissingValue

TIMES = "×"         # x sign (Latin-1)
PLUS_MINUS = "±"    # +- sign (Latin-1)
IMPLIES = "=>"
MISSING = "--"


def mm(text):
    return f"{text} mm"


def _md(values, tooth):
    try:
        return fixed_two(values.md(tooth))   # 2 decimals, as the arch tables
    except (MissingValue, BadValue):
        return MISSING


def _teeth_row(arch):
    a = "U" if arch == "upper" else "L"
    return [f"{a}R{n}" for n in (6, 5, 4, 3, 2, 1)] + [f"{a}L{n}" for n in (1, 2, 3, 4, 5, 6)]


# ---------------------------------------------------------------- sections
def arch_perimeter_section(r, values):
    upper, lower = _teeth_row("upper"), _teeth_row("lower")
    blocks = [
        ("label", "Measurements"),
        ("table", {"rows": [upper, [_md(values, t) for t in upper],
                            lower, [_md(values, t) for t in lower]],
                   "shaded": [0, 2]}),
        ("lines", [f"Upper arch perimeter = Space available = {mm(fixed_two(r['upper_available']))}",
                   f"Lower arch perimeter = Space available = {mm(fixed_two(r['lower_available']))}"]),
        ("label", "Calculations"),
    ]
    for arch, available, required, discrepancy in (
            ("Upper", "upper_available", "upper_required", "upper_discrepancy"),
            ("Lower", "lower_available", "lower_required", "lower_discrepancy")):
        blocks.append(("lines", [
            f"{arch} arch:",
            f"    Space required = Total tooth material (TTM) = {mm(fixed_two(r[required]))}",
            f"    Discrepancy = Space available - Space required = {fixed_two(r[available])} - "
            f"{fixed_two(r[required])} = {mm(signed_two(r[discrepancy]))}",
        ]))
    blocks += [("label", "Inference"), ("bullets", [r["upper_inference"], r["lower_inference"]])]
    return blocks


def lundstrom_section(r, values):
    """Per arch: the teeth and their widths, then
    per segment its teeth, space required, space available and difference,
    and the discrepancy (their sum)."""
    blocks = []
    for arch, title in (("upper", "Maxillary arch"), ("lower", "Mandibular arch")):
        teeth = _teeth_row(arch)
        segments = r[arch]["segments"]
        blocks += [
            ("label", title),
            ("table", {"rows": [teeth, [_md(values, t) for t in teeth]], "shaded": [0]}),
            ("table", {"rows": [
                ["Segment"] + [s["segment"] for s in segments],
                ["Teeth"] + ["+".join(s["teeth"]) for s in segments],
                ["Space required"] + [fixed_two(s["required"]) for s in segments],
                ["Space available"] + [fixed_two(s["available"]) for s in segments],
                ["Difference"] + [signed_two(s["difference"]) for s in segments],
            ], "shaded": [0]}),
            ("lines", [f"Discrepancy = sum of the differences = "
                       f"{mm(signed_two(r[arch]['total']))}"]),
        ]
    blocks += [("label", "Inference"),
               ("bullets", [r["upper"]["inference"], r["lower"]["inference"]])]
    return blocks


def _bolton_conclusion(excess, excess_mm):
    return excess if excess_mm is None else f"{excess} = {mm(excess_mm)}"


def bolton_section(r, values):
    blocks = []
    for kind, teeth, norm, sd in (("Overall", 12, "91.3", "1.9"), ("Anterior", 6, "77.2", "1.65")):
        key = kind.lower()
        lower_sum = r["lower_12"] if teeth == 12 else r["lower_6"]
        upper_sum = r["upper_12"] if teeth == 12 else r["upper_6"]
        blocks += [
            ("subheading", f"{kind} ratio"),
            ("label", "Measurements & calculations"),
            ("lines", [f"{kind} ratio = Sum of mand {teeth} / Sum of max {teeth} {TIMES} 100 "
                       f"= {one(lower_sum)} / {one(upper_sum)} {TIMES} 100 "
                       f"= {one(r[key + '_ratio'])} %    (N = {norm} % {PLUS_MINUS} {sd})"]),
            ("label", "Inference"),
            ("lines", [_bolton_conclusion(r[key + "_excess"], r[key + "_excess_mm"])]),
        ]
    return blocks


def ashley_howe_section(r, values):
    return [
        ("label", "Measurements"),
        ("bullets", [f"PMD = {mm(one(r['PMD']))}", f"PMBAW = {mm(one(r['PMBAW']))}"]),
        ("label", "Calculations"),
        ("lines", [f"PMBAW% = PMBAW {TIMES} 100 / TTM = {one(r['PMBAW'])} {TIMES} 100 / "
                   f"{one(r['TTM'])} = {one(r['PMBAW_percent'])} %"]),
        ("label", "Inference"),
        ("lines", [f"PMBAW {r['expansion_sign']} PMD {IMPLIES} {r['expansion']}",
                   f"PMBAW% = {one(r['PMBAW_percent'])} ({r['extraction_sign']}) "
                   f"{IMPLIES} {r['extraction']}"]),
    ]


def _expansion_section(r, premolar_index, molar_index):
    """Pont and Linder-Harth: same layout, other indices."""
    bullets = []
    for key in ("premolar", "molar"):
        text = r[key]
        if r[key + "_amount"] is not None:       # on a second line
            text += (f"\nAmount of expansion needed in {key} region = "
                     f"{mm(one(r[key + '_amount']))}")
        bullets.append(text)
    return [
        ("label", "Measurements"),
        ("lines", [f"SI = {mm(one(r['SI']))}    (Sum of incisors)",
                   f"MPV = {mm(one(r['MPV']))}    (Measured premolar value)",
                   f"MMV = {mm(one(r['MMV']))}    (Measured molar value)"]),
        ("label", "Calculations"),
        ("lines", [f"CPV = SI {TIMES} 100 / {premolar_index} = {one(r['SI'])} {TIMES} 100 / "
                   f"{premolar_index} = {mm(one(r['CPV']))}    (Calculated premolar value)",
                   f"CMV = SI {TIMES} 100 / {molar_index} = {one(r['SI'])} {TIMES} 100 / "
                   f"{molar_index} = {mm(one(r['CMV']))}    (Calculated molar value)"]),
        ("label", "Inference"),
        ("bullets", bullets),
    ]


def pont_section(r, values):
    return _expansion_section(r, pont.PREMOLAR_INDEX, pont.MOLAR_INDEX)


def linder_harth_section(r, values):
    return _expansion_section(r, linder_harth.PREMOLAR_INDEX, linder_harth.MOLAR_INDEX)


def korkhaus_section(r, values):
    return [
        ("subheading", "Palatal height"),
        ("label", "Measurements"),
        ("bullets", [f"Palatal height = {mm(one(r['palatal_height']))}",
                     f"Posterior arch width = {mm(one(r['posterior_arch_width']))}"]),
        ("label", "Calculations"),
        ("lines", [f"Palatal height index = Palatal height / Posterior arch width {TIMES} 100 "
                   f"= {one(r['palatal_height'])} / {one(r['posterior_arch_width'])} {TIMES} 100 "
                   f"= {one(r['palatal_height_index'])} %    "
                   f"(N = {korkhaus.PALATAL_HEIGHT_INDEX_NORM} %)"]),
        ("label", "Inference"),
        ("lines", [r["palatal_inference"]]),
        ("subheading", "Anterior dental arch length"),
        ("label", "Measurements"),
        ("lines", [f"Available anterior arch length (upper arch) = {mm(one(r['available_upper']))}",
                   f"Available anterior arch length (lower arch) = {mm(one(r['available_lower']))}",
                   f"Sum of upper incisors = SIu = {mm(one(r['SI']))}"]),
        ("label", "Calculations"),
        ("lines", [f"Standard anterior arch length (upper arch) = Lu = SIu {TIMES} 100 / 160 "
                   f"= {one(r['SI'])} {TIMES} 100 / 160 = {mm(one(r['standard_upper']))}",
                   f"Standard anterior arch length (lower arch) = Ll = Lu - 2 "
                   f"= {one(r['standard_upper'])} - 2 = {mm(one(r['standard_lower']))}"]),
        ("label", "Inference"),
        ("bullets", [r["lower_inference"], r["upper_inference"]]),
    ]


# Little: the contact points, right to left.
LITTLE_COLUMNS = (("LR3-LR2", "R2-R3"), ("LR2-LR1", "R1-R2"), ("LR1-LL1", "L1-R1"),
                  ("LL1-LL2", "L2-L1"), ("LL2-LL3", "L3-L2"))


def little_section(r, values):
    return [
        ("label", "Measurements (mm)"),
        ("table", {"rows": [[label for label, _ in LITTLE_COLUMNS],
                            [two(r["contacts"][key]) for _, key in LITTLE_COLUMNS]],
                   "shaded": [0]}),
        ("label", "Calculations & inference"),
        ("lines", [f"Sum of measures = {two(r['index'])} {IMPLIES} {r['inference']}"]),
    ]


PECK_ORDER = ("LR2", "LR1", "LL1", "LL2")


def peck_section(r, values):
    lines = []
    for tooth in PECK_ORDER:
        t = r[tooth]
        low, high = peck.NORMS[int(tooth[2])]
        lines.append(f"{tooth} index = MD / FL {TIMES} 100 = {one(t['md'])} / {one(t['fl'])} "
                     f"{TIMES} 100 = {one(t['index'])}    (N = {low}-{high} %) "
                     f"{IMPLIES} {t['inference']}")
    return [("lines", lines)]


def overjet_overbite_section(r, values):
    return [("lines", [
        f"Overjet = {mm(two(r['overjet']))} {IMPLIES} {r['overjet_inference']}",
        f"Overbite in mm = {mm(two(r['overbite']))}",
        f"Overbite percentage = {two(r['overbite'])} / {two(r['incisor_height'])} {TIMES} 100 "
        f"= {two(r['overbite_percent'])} % {IMPLIES} {r['overbite_inference']}",
    ])]


def curve_of_spee_section(r, values):
    return [("lines", [
        f"Right curve of Spee = {mm(two(r['right']))} {IMPLIES} {r['right_inference']}",
        f"Left curve of Spee = {mm(two(r['left']))} {IMPLIES} {r['left_inference']}",
    ])]


# NAME -> (title, section function). The PDF shows them in REPORT_ORDER.
SECTIONS = {
    arch_perimeter.NAME: ("Arch perimeter analysis", arch_perimeter_section),
    lundstrom.NAME: ("Segmental arch length analysis (Lundström)", lundstrom_section),
    bolton.NAME: ("Bolton analysis", bolton_section),
    ashley_howe.NAME: ("Ashley Howe's analysis", ashley_howe_section),
    pont.NAME: ("Pont's analysis", pont_section),
    linder_harth.NAME: ("Linder Harth's analysis", linder_harth_section),
    korkhaus.NAME: ("Korkhaus", korkhaus_section),
    little.NAME: ("Little's irregularity index (LII)", little_section),
    peck.NAME: ("Peck & Peck ratio", peck_section),
    overjet_overbite.NAME: ("Overjet and overbite", overjet_overbite_section),
    curve_of_spee.NAME: ("Curve of Spee", curve_of_spee_section),
}


# ---------------------------------------------------------------- summary
def _expansion_rows(r, cpv_label="CPV", cmv_label="CMV"):
    rows = []
    for key, measured, calculated in (("premolar", "MPV", "CPV"), ("molar", "MMV", "CMV")):
        text = r[key]
        if r[key + "_amount"] is not None:
            text += f"\nExpansion needed = {mm(one(r[key + '_amount']))}"
        rows.append((f"{measured} = {mm(one(r[measured]))}, {calculated} = {mm(one(r[calculated]))}",
                     text))
    return rows


SUMMARY = {
    curve_of_spee.NAME: lambda r: [(f"R: {mm(two(r['right']))}", r["right_inference"]),
                                   (f"L: {mm(two(r['left']))}", r["left_inference"])],
    overjet_overbite.NAME: lambda r: [
        (f"Overjet: {mm(two(r['overjet']))}", r["overjet_inference"]),
        (f"Overbite: {mm(two(r['overbite']))}, {two(r['overbite_percent'])} %",
         r["overbite_inference"])],
    arch_perimeter.NAME: lambda r: [
        (f"U: {mm(signed_two(r['upper_discrepancy']))}", r["upper_inference"]),
        (f"L: {mm(signed_two(r['lower_discrepancy']))}", r["lower_inference"])],
    lundstrom.NAME: lambda r: [
        (f"U: {mm(signed_two(r['upper']['total']))}", r["upper"]["inference"]),
        (f"L: {mm(signed_two(r['lower']['total']))}", r["lower"]["inference"])],
    little.NAME: lambda r: [(mm(two(r["index"])), r["inference"])],
    peck.NAME: lambda r: [(f"{tooth}: {one(r[tooth]['index'])} %", r[tooth]["inference"])
                          for tooth in PECK_ORDER],
    ashley_howe.NAME: lambda r: [
        (f"PMD = {mm(one(r['PMD']))}, PMBAW = {mm(one(r['PMBAW']))}",
         f"PMBAW {r['expansion_sign']} PMD {IMPLIES} {r['expansion']}"),
        (f"PMBAW% = {one(r['PMBAW_percent'])} %",
         f"{r['extraction_sign']} {IMPLIES} {r['extraction']}")],
    pont.NAME: lambda r: [(f"SI = {mm(one(r['SI']))}", "")] + _expansion_rows(r),
    linder_harth.NAME: _expansion_rows,
    korkhaus.NAME: lambda r: [
        (f"Palatal height index: {one(r['palatal_height_index'])} %", r["palatal_inference"]),
        ("Anterior arch length", r["lower_inference"]),
        ("", r["upper_inference"])],
    bolton.NAME: lambda r: [
        (f"O: {one(r['overall_ratio'])} %",
         _bolton_conclusion(r["overall_excess"], r["overall_excess_mm"])),
        (f"A: {one(r['anterior_ratio'])} %",
         _bolton_conclusion(r["anterior_excess"], r["anterior_excess_mm"]))],
}

# Order of the summary table and the names in it.
SUMMARY_ORDER = (
    (curve_of_spee.NAME, "Curve of Spee"),
    (overjet_overbite.NAME, "Overjet and overbite"),
    (arch_perimeter.NAME, "Arch perimeter analysis"),
    (lundstrom.NAME, "Segmental (Lundström)"),
    (little.NAME, "Little's irregularity index"),
    (peck.NAME, "Peck and Peck ratio"),
    (ashley_howe.NAME, "Ashley Howe"),
    (pont.NAME, "Pont"),
    (linder_harth.NAME, "Linder Harth"),
    (korkhaus.NAME, "Korkhaus"),
    (bolton.NAME, "Bolton analysis"),
)


def summary_rows(results):
    """[(analysis name, [(value text, conclusion), ...]), ...] for the
    analyses that ran, in the summary order."""
    done = {module.NAME: result for module, result in results.done}
    return [(label, SUMMARY[name](done[name])) for name, label in SUMMARY_ORDER if name in done]


def sections(results):
    """[(title, blocks), ...] for the analyses that ran, in REPORT_ORDER."""
    from . import REPORT_ORDER
    done = {module.NAME: result for module, result in results.done}
    out = []
    for module in REPORT_ORDER:
        if module.NAME in done:
            title, make = SECTIONS[module.NAME]
            out.append((title, make(done[module.NAME], results.values)))
    return out


def skipped_lines(results):
    """'Pont's analysis: missing upper MPV', one per analysis in the report
    that could not be calculated (Tanaka-Johnston is not in the report)."""
    from . import REPORT_ORDER
    reasons = {module.NAME: reason for module, reason in results.skipped}
    return [f"{SECTIONS[m.NAME][0]}: {reasons[m.NAME]}" for m in REPORT_ORDER if m.NAME in reasons]
