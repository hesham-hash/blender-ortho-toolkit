# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Reading the values an analysis needs from a measurements report.

The report is the dict written to (or read from) the measurements YAML:

    upper:
      teeth: {right: {1: {md: 9.12}, ...}, left: {...}}
      MPV: 31.3
    lower:
      curveofspee: {r: 0.29, l: 4.16}

Teeth are named like the object model (core/model/anatomy.py): UR1, LL3.
A value that is not in the report raises MissingValue naming it, e.g.
"LL3 md", so the analysis that needed it can be skipped while the others
still run. No bpy.
"""
from numbers import Number

from ..model.anatomy import ToothId


class MissingValue(LookupError):
    """A value is not in the report. The message names it: 'upper MPV'."""


class BadValue(ValueError):
    """A value is in the report but is not a number (e.g. a typo made
    while editing the YAML by hand)."""


def _number(value, label):
    if value is None:
        raise MissingValue(label)
    if isinstance(value, bool) or not isinstance(value, Number):
        raise BadValue(f"{label} is not a number: {value!r}")
    return value


class Values:
    def __init__(self, report):
        self.report = report or {}

    def md(self, tooth):
        """Mesiodistal width of a tooth, e.g. v.md("UR1")."""
        return self._tooth(tooth, "md")

    def fl(self, tooth):
        """Faciolingual width of a tooth, e.g. v.fl("LR2")."""
        return self._tooth(tooth, "fl")

    def value(self, *path):
        """A named value: v.value("upper", "MPV"),
        v.value("lower", "curveofspee", "r")."""
        label = " ".join(path)
        node = self.report
        for key in path:
            if not isinstance(node, dict) or key not in node:
                raise MissingValue(label)
            node = node[key]
        return _number(node, label)

    def report_order(self, tooth):
        """Where the tooth comes in the report (sides and teeth in the
        order the YAML lists them). Sums add teeth in this order, so
        they always give exactly the same last digit."""
        tooth_id = ToothId.parse(tooth)
        try:
            sides = list(self.report[tooth_id.arch]["teeth"])
            side = self.report[tooth_id.arch]["teeth"][tooth_id.side]
            numbers = [int(n) for n in side]
            return (sides.index(tooth_id.side), numbers.index(tooth_id.position))
        except (KeyError, TypeError, ValueError):
            return (99, 99)          # not in the report: md() will say so

    def _tooth(self, tooth, key):
        tooth_id = ToothId.parse(tooth)
        label = f"{tooth_id.name} {key}"
        try:
            side = self.report[tooth_id.arch]["teeth"][tooth_id.side]
        except (KeyError, TypeError):
            raise MissingValue(label) from None
        # YAML gives the tooth number as an int; accept "1" too.
        entry = side.get(tooth_id.position, side.get(str(tooth_id.position)))
        if not isinstance(entry, dict) or key not in entry:
            raise MissingValue(label)
        return _number(entry[key], label)
