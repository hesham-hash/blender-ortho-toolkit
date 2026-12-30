# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Study-model analyses (Bolton, Pont, ...) calculated from a measurements
report, one module per analysis. No bpy.

Every analysis module has the same two parts:

    NAME          short name, e.g. "bolton"
    calculate(v)  -> dict of unrounded numbers and plain sentences;
                     v is a values.Values; a missing value raises MissingValue

What the PDF report shows of a result is in pdf_sections.py.

To add an analysis: write the module, add it to ANALYSES and, to show it in
the PDF report, to REPORT_ORDER, pdf_sections.py and CHOICES in
core/analysis_points.py. See docs/developer/analyses.md.
"""
from dataclasses import dataclass, field

from . import (arch_perimeter, ashley_howe, bolton, curve_of_spee, korkhaus, linder_harth,
               little, lundstrom, overjet_overbite, peck, pont, tanaka_johnston)
from .values import BadValue, MissingValue, Values

# Every analysis, in the order they are calculated (and listed when skipped).
ANALYSES = (
    tanaka_johnston,
    arch_perimeter,
    ashley_howe,
    korkhaus,
    pont,
    linder_harth,
    peck,
    little,
    bolton,
    curve_of_spee,
    overjet_overbite,
    lundstrom,
)

# The analyses in the PDF report, in its order.
REPORT_ORDER = (
    arch_perimeter,
    lundstrom,
    bolton,
    ashley_howe,
    pont,
    linder_harth,
    korkhaus,
    little,
    peck,
    overjet_overbite,
    curve_of_spee,
)


@dataclass
class Results:
    values: Values
    done: list = field(default_factory=list)       # [(module, result dict)]
    skipped: list = field(default_factory=list)    # [(module, reason)]

    def ran(self, module):
        return any(m is module for m, _ in self.done)

    def skipped_text(self):
        """e.g. 'pont (missing upper MPV), linder_harth (missing upper MPV)'."""
        return ", ".join(f"{m.NAME} ({reason})" for m, reason in self.skipped)


def run_one(module, v):
    """(result, None) or (None, reason it was skipped)."""
    try:
        return module.calculate(v), None
    except MissingValue as e:
        return None, f"missing {e.args[0]}"
    except BadValue as e:
        return None, str(e)
    except ZeroDivisionError:
        return None, "a value it divides by is 0"


def chosen_names(report):
    """The analyses the user chose (meta.analyses in the report, written by
    Export since v0.13.0), or None = all of them (an older report, or a YAML
    without that line)."""
    meta = (report or {}).get("meta")
    names = meta.get("analyses") if isinstance(meta, dict) else None
    return list(names) if isinstance(names, (list, tuple)) else None


def run_all(report, analyses=ANALYSES, chosen=None):
    """Run the analyses on a measurements report (the YAML as a dict).
    An analysis that lacks a value is skipped; the others still run.

    v0.13.0: only the CHOSEN analyses of the report run:
    `chosen` = list of analysis names, default = the report's meta.analyses,
    and if that is missing too, all of them. An analysis that was not
    chosen is left out completely (not listed as skipped). Tanaka-Johnston
    is not in the PDF or the panel's list, so it always runs; with a choice
    it is not listed as skipped either (nobody asked for it)."""
    if chosen is None:
        chosen = chosen_names(report)
    results = Results(Values(report))
    for module in analyses:
        if chosen is not None and module in REPORT_ORDER and module.NAME not in chosen:
            continue
        result, reason = run_one(module, results.values)
        if reason is None:
            results.done.append((module, result))
        elif chosen is None or module in REPORT_ORDER:
            results.skipped.append((module, reason))
    return results
