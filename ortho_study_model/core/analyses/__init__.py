# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Study-model analyses (Bolton, Pont, ...), one file per analysis. No bpy.

To add an analysis, add ONE file to this folder; nothing else changes. It is
found by itself and gets its tick box, points, measurements, report section,
CSV columns and photos. What the file holds: docs/developer/analyses.md; a
short example to copy: little.py.

The analyses calculate from a measurements report (the YAML file as a dict):
calculate(v) gives a dict of unrounded numbers and plain sentences; v is a
values.Values; a missing value raises MissingValue and only that analysis is
skipped. An analysis that compares positions (Compare("position")) needs two
timepoints: it has compare() instead, which core/compare.py calls.
"""
import importlib
import pkgutil
from dataclasses import dataclass, field

from ..measuring import depth_below_occlusal_plane
from .parts import Compare
from .shared import OCCLUSAL_PLANE_POINTS
from .values import BadValue, MissingValue, Values

# The files of this folder that are not an analysis. Every other .py file is one.
HELPERS = ("fmt", "parts", "pdf", "pdf_sections", "shared", "values")

# The order in the PDF report and the list of tick boxes. An analysis that is
# not named here comes after these, so a new one needs no change; add its name
# only to move it to another place.
REPORT_FIRST = ("arch_perimeter", "lundstrom", "bolton", "ashley_howe", "pont", "linder_harth",
                "korkhaus", "little", "peck", "overjet_overbite", "curve_of_spee",
                "tooth_position", "canine_retraction")
# The order they are calculated (and listed when skipped).
CALCULATED_FIRST = ("tanaka_johnston", "arch_perimeter", "ashley_howe", "korkhaus", "pont",
                    "linder_harth", "peck", "little", "bolton", "curve_of_spee",
                    "overjet_overbite", "lundstrom")

NOT_PLACED = "points not placed yet"

# What a file must have, and what it may leave out (with the value it then gets).
REQUIRED = ("NAME", "SOURCE")
REQUIRED_WITH_BOX = ("LABEL", "TITLE", "POINTS")
OPTIONAL = {"POINTS": (), "CURVES": (), "CASE_POINTS": (), "MEASUREMENTS": (), "VALUES": (),
            "LINE_KINDS": {}, "PHOTOS": (), "OPTIONS": (), "SETTING": "", "COMPARE": Compare("value")}


def in_order(items, first, key):
    """The items, those whose key is in `first` in that order, then the others."""
    place = {name: i for i, name in enumerate(first)}
    return sorted(items, key=lambda item: place.get(key(item), len(place)))


def in_report(module):
    """An analysis with a section() is in the PDF report of a model.
    One without it is only calculated (Tanaka-Johnston) or only compared."""
    return hasattr(module, "section")


def compares_positions(module):
    return module.COMPARE.how == "position"


def _required(module):
    """The names the file must have."""
    needed = list(REQUIRED)
    if in_report(module) or compares_positions(module):
        needed += REQUIRED_WITH_BOX
    if in_report(module):
        needed += ["calculate", "summary", "PHOTOS"]
    if compares_positions(module):
        needed.append("compare")
    elif not in_report(module):
        needed.append("calculate")
    return needed


def _add_functions(module):
    """The functions a file may leave out. `choices` = what the user chose in
    its OPTIONS."""
    defaults = {
        # names of the points it needs in each timepoint file
        "needed": lambda choices: [item.name for item in (*module.CURVES, *module.POINTS)],
        # names of the points it needs in the case file, on the first or on a later timepoint
        "case_points": lambda choices, first: [p.name for p in module.CASE_POINTS] if first else [],
        # True if the timepoints have to be superimposed
        "superimposed": lambda choices: module.COMPARE.needs_superimposition,
        # {"name of a method": {"definition": ..., ...}}, written in the comparison
        "about": lambda choices: {},
    }
    for name, function in defaults.items():
        if not hasattr(module, name):
            setattr(module, name, function)


def _load():
    """Every analysis file, by file name."""
    modules = []
    for name in sorted(info.name for info in pkgutil.iter_modules(__path__)):
        if name in HELPERS:
            continue
        module = importlib.import_module(f"{__name__}.{name}")
        if not hasattr(module, "COMPARE"):
            module.COMPARE = OPTIONAL["COMPARE"]
        missing = [part for part in _required(module) if not hasattr(module, part)]
        if missing:
            raise ValueError(f"core/analyses/{name}.py has no {', '.join(missing)}")
        if module.NAME != name:
            raise ValueError(f"core/analyses/{name}.py: NAME must be the name of the file, {name!r}")
        for part, value in OPTIONAL.items():
            if not hasattr(module, part):
                setattr(module, part, value)
        _add_functions(module)
        if in_report(module) and not hasattr(module, "SUMMARY_NAME"):
            module.SUMMARY_NAME = module.LABEL
        modules.append(module)
    return modules


_modules = _load()

# Every analysis that calculates from one model, in the order they are calculated.
ANALYSES = tuple(in_order((m for m in _modules if hasattr(m, "calculate")), CALCULATED_FIRST,
                          lambda m: m.NAME))
# The analyses with a tick box, in the order of the boxes.
WITH_BOX = tuple(in_order((m for m in _modules if in_report(m) or compares_positions(m)),
                          REPORT_FIRST, lambda m: m.NAME))
# The analyses in the PDF report of a model, in its order.
REPORT_ORDER = tuple(filter(in_report, WITH_BOX))


def collect(part, key):
    """All items of one part of the files, e.g. every Point of all POINTS, in
    the order of the tick boxes. Something two analyses share is there once; two
    different things with the same key are an error."""
    found = {}
    for module in WITH_BOX + tuple(m for m in ANALYSES if m not in WITH_BOX):
        for item in getattr(module, part):
            if found.setdefault(key(item), item) != item:
                raise ValueError(f"core/analyses/{module.NAME}.py: {part} has another "
                                 f"{key(item)!r} than the analysis before it. Give it another "
                                 "name, or import it from there if it is the same thing.")
    return list(found.values())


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


def points_of_value(module, label):
    """The points a value is measured from: "upper MPV" -> {"ur4.mpv", "ul4.mpv"},
    "UR1 md" -> {"UR1_mesial", "UR1_distal"}. `label` is the name of a MissingValue."""
    tooth, _, width = label.partition(" ")
    ends = {"md": ("mesial", "distal"), "fl": ("facial", "lingual")}.get(width, ())
    names = {f"{tooth}_{end}" for end in ends}
    for m in module.MEASUREMENTS:
        if f"{m.jaw} {m.name.replace('.', ' ')}" == label:
            names.update(m.args)
            if m.fn is depth_below_occlusal_plane:
                names.update(point.name for point in OCCLUSAL_PLANE_POINTS[:3])
    return names


def missing_reason(module, label, report):
    """'missing upper MPV'; the reason too if its points are there but the
    user has not placed them yet (meta.not_placed in the report)."""
    meta = report.get("meta")
    waiting = (meta.get("not_placed") or ()) if isinstance(meta, dict) else ()
    if points_of_value(module, label).intersection(waiting):
        return f"missing {label}, {NOT_PLACED}"
    return f"missing {label}"


def run_one(module, v):
    """(result, None) or (None, reason it was skipped)."""
    try:
        return module.calculate(v), None
    except MissingValue as e:
        return None, missing_reason(module, e.args[0], v.report)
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
