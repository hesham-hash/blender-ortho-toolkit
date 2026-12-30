# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Comparing the timepoints of one patient. No bpy.

What is compared is in the analysis file (COMPARE, docs/developer/analyses.md):

  Compare("value")      every MEASUREMENTS and VALUES number of the analysis at
                        each timepoint, and its change
  Compare("position")   what compare() of the file calculates from the points

A change is always the later timepoint minus the first one, from unrounded
values. It has no inference: the limits of an analysis are for one model.
"""
from dataclasses import dataclass, field

from .analyses import compares_positions, missing_reason, run_one
from .analyses.values import MissingValue, Values
from .analysis_choices import words
from .model.analysis import movement_report
from .study import Row, calculated_row, direct_row

EVERY_TOOTH = "every_tooth"         # the general movement: not an analysis, but in the same list
EVERY_TOOTH_LABEL = "Movement of every tooth that has points"


def pair(first, later):
    return f"{first}->{later}"


@dataclass
class Comparison:
    """The result of one compared analysis."""
    name: str                       # NAME of the analysis, or EVERY_TOOTH
    label: str
    rows: list = field(default_factory=list)        # [(Row, {"T0": value, "T0->T4": change})]
    problems: list = field(default_factory=list)    # what could not be measured, and why
    choices: list = field(default_factory=list)     # [(label, words)] of the choices inside it
    about: dict = field(default_factory=dict)       # {method: {"definition": ..., ...}}

    def value(self, measurement, tooth="", at=""):
        """One number, for a test or a script."""
        found = [values[at] for row, values in self.rows
                 if row.measurement == measurement and row.tooth == tooth and at in values]
        if len(found) != 1:
            raise KeyError(f"{measurement} {tooth} {at}".strip())
        return found[0]


def _measured(module, v):
    """[(Row, value or None, what is missing or "")] for one timepoint."""
    out = []
    for m in module.MEASUREMENTS:
        value, missing = None, ""
        try:
            value = v.value(m.jaw, *m.name.split("."))
        except MissingValue as e:
            missing = missing_reason(module, e.args[0], v.report)
        out.append((direct_row(f"{m.jaw}.{m.name}"), value, missing))
    if module.VALUES:
        result, reason = run_one(module, v)
        for value in module.VALUES:
            number = result
            for key in value.path if result is not None else ():
                number = number[key]
            out.append((calculated_row(value), number, reason or ""))
    return out


def compare_values(module, reports):
    """The Comparison of a Compare("value") analysis.
    reports: {timepoint: what gather_measurements gives, not rounded}, the first
    timepoint first."""
    result = Comparison(module.NAME, module.LABEL)
    rows = {}
    for label, report in reports.items():
        for row, value, missing in _measured(module, Values(report)):
            rows.setdefault(row, {})[label] = value
            if missing:
                result.problems.append(f"{label}: {missing}")
    first, *others = reports
    for values in rows.values():
        for later in others:
            a, b = values[first], values[later]
            values[pair(first, later)] = None if a is None or b is None else b - a
    result.rows = list(rows.items())
    result.problems = list(dict.fromkeys(result.problems))
    return result


def compare_positions(module, stages, choices):
    """The Comparison of a Compare("position") analysis.
    stages: core/model/canine_movement.Stage of every timepoint, the first one
    first. choices: what is chosen in the OPTIONS of the analysis."""
    result = Comparison(module.NAME, module.LABEL, choices=words(module, choices),
                        about=module.about(choices))
    rows = {}
    first = stages[0]
    for later in stages[1:]:
        numbers, problems = module.compare(first, later, choices)
        result.problems += problems
        for n in numbers:
            at = {"first": first.label, "later": later.label}.get(n.at, pair(first.label, later.label))
            values = rows.setdefault(Row(n.name, n.jaw, n.side, n.tooth, n.unit), {})
            if values.get(at) is None:              # the first timepoint comes back in every pair
                values[at] = n.value
    result.rows = list(rows.items())
    result.problems = list(dict.fromkeys(result.problems))
    return result


def compare(module, reports, stages, choices):
    if compares_positions(module):
        return compare_positions(module, stages, choices)
    return compare_values(module, reports)


# The keys of movement_report() -> (name in the tables, unit); the names are
# those of core/analyses/tooth_position.py, because it is the same calculation.
MOVEMENT = {
    "transverse": ("tooth_transverse_movement", "mm"),
    "anteroposterior": ("tooth_anteroposterior_movement", "mm"),
    "vertical": ("tooth_vertical_movement", "mm"),
    "rotation_change": ("tooth_rotation_change", "deg"),
    "tipping_change": ("tooth_tipping_change", "deg"),
    "total_rotation": ("tooth_total_rotation", "deg"),
    "fit_residual": ("tooth_fit_residual", "mm"),
}


def every_tooth(case):
    """(movement_report() of the case, its Comparison)."""
    data, errors = movement_report(case)
    rows = {}
    for between, teeth in data.items():
        for tooth, entry in teeth.items():
            for key, (name, unit) in MOVEMENT.items():
                if key in entry:
                    row = Row(name, "upper" if tooth[0] == "U" else "lower",
                              "right" if tooth[1] == "R" else "left", tooth, unit)
                    rows.setdefault(row, {})[between] = entry[key]
    return data, Comparison(EVERY_TOOTH, EVERY_TOOTH_LABEL, list(rows.items()), errors)


# ----------------------------------------------------------------- for the files
def timepoints_and_changes(labels):
    """["T0", "T1", "T4", "T0->T1", "T0->T4"]: the order in the tables."""
    return [*labels, *(pair(labels[0], later) for later in labels[1:])]


def report_part(comparison):
    """The comparison as a part of the YAML file."""
    part = {"name": comparison.label}
    if comparison.choices:
        part["choices"] = dict(comparison.choices)
    if comparison.about:
        part["definitions"] = comparison.about
    part["values"] = {row.name(): {"unit": row.unit, **values} for row, values in comparison.rows}
    part["not_measured"] = comparison.problems
    return part


def table_values(comparisons, labels):
    """[(timepoint, Row, value)] for study.patient_rows: every number once, first
    those of each timepoint, then the changes."""
    out = {}
    for at in timepoints_and_changes(labels):
        for comparison in comparisons:
            for row, values in comparison.rows:
                key = (at, row.measurement, row.jaw, row.side, row.tooth)
                if at in values and (key not in out or out[key][2] is None):
                    out[key] = (at, row, values[at])
    return list(out.values())
