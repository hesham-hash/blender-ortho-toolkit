# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Study-model measurements: everything Blender measures, in the order of the
YAML report.

The tooth widths are listed here, because many analyses use them. Every other
measurement is in the file of its analysis (MEASUREMENTS in
core/analyses/<name>.py). The formulas are in core/measuring.py, which also
says what a `source` is. Nothing here touches the Blender scene.

Values are kept at full precision here and rounded to 2 decimals only
when the report is written (rounded() below; fix 7, v0.5.0).
Units: Blender units (mm); angles in degrees.
"""
import datetime

from .analyses import collect, in_order
from .analyses.parts import Measurement
from .measuring import (  # noqa: F401 (also used from here)
    angle_at_point,
    angle_between_lines,
    depth_below_occlusal_plane,
    distance_1d,
    distance_2d,
    distance_3d,
    get_axis_index,
    get_curve_length,
    get_perpendicular_distance,
)


# ----------------------------
# Tables: what is measured
# ----------------------------
def tooth_measurements(jaw, side):
    """{tooth number: {"md": Measurement, "fl": ...}} for one side, first
    incisor to first molar: mesiodistal width; lower incisors also faciolingual."""
    q = ("U" if jaw == "upper" else "L") + ("R" if side == "right" else "L")
    table = {}
    for n in range(1, 7):
        ends = {"md": ("distal", "mesial")}
        if jaw == "lower" and n in (1, 2):
            ends["fl"] = ("facial", "lingual")
        table[n] = {name: Measurement(jaw, name, distance_3d, (f"{q}{n}_{a}", f"{q}{n}_{b}"),
                                      label=f"{q}{n} {name}", group=f"{jaw}_teeth")
                    for name, (a, b) in ends.items()}
    return table


# The measurements of the analyses, in the order of the report. One that is
# not named here is measured after all of these (Lundström, and every new
# analysis), so the old values and "missing" messages keep their places.
UPPER_FIRST = ("Space available", "Posterior arch width", "PMD", "MPV", "PMBAW", "MMV",
               "Available anterior arch length", "Palatal height")
LOWER_FIRST = ("Space available", "R2-R3", "R1-R2", "L1-R1", "L2-L1", "L3-L2", "overjet",
               "overbite", "Lower incisor height", "Available anterior arch length",
               "curveofspee.r", "curveofspee.l")


def _tables(jaw, first):
    """({name: Measurement} of the names in `first`, {name: Measurement} of the others)."""
    found = [m for m in collect("MEASUREMENTS", lambda m: (m.jaw, m.name)) if m.jaw == jaw]
    found = in_order(found, first, lambda m: m.name)
    return ({m.name: m for m in found if m.name in first},
            {m.name: m for m in found if m.name not in first})


UPPER_MEASUREMENTS, UPPER_LATER = _tables("upper", UPPER_FIRST)
LOWER_MEASUREMENTS, LOWER_LATER = _tables("lower", LOWER_FIRST)


# ----------------------------
# Evaluating the tables
# ----------------------------
def build_teeth_section(source, tooth_config, errors, prefix):
    """Evaluate a {tooth_num: {label: Measurement}} table, collecting errors."""
    result = {}
    for tooth_num, measurements in tooth_config.items():
        entry = {}
        for label, m in measurements.items():
            try:
                entry[label] = _measure(source, m.fn, m.args)
            except (KeyError, ZeroDivisionError) as e:
                errors.append(f"{prefix} tooth {tooth_num} [{label}]: {e}")
        if entry:
            result[tooth_num] = entry
    return result


def build_named_measurements(source, config, errors, prefix):
    """Evaluate a {label: Measurement} table. A label containing '.' nests the
    result, e.g. 'curveofspee.r' -> result['curveofspee']['r']."""
    result = {}
    for label, m in config.items():
        try:
            value = _measure(source, m.fn, m.args)
        except (KeyError, ZeroDivisionError) as e:
            errors.append(f"{prefix} [{label}]: {e}")
            continue

        if "." in label:
            parent, child = label.split(".", 1)
            result.setdefault(parent, {})[child] = value
        else:
            result[label] = value
    return result


def rounded(data, decimals=2):
    """Copy of a measurements dict with every number rounded (for the report).
    Fix 7 (v0.5.0): before, each formula rounded its own result."""
    if isinstance(data, dict):
        return {key: rounded(value, decimals) for key, value in data.items()}
    if isinstance(data, float):
        return round(data, decimals)
    return data


class RecordingSource:
    """Wraps a source and remembers which landmarks and curves were used
    (for the report's meta.landmarks_used, v0.6.0).
    Returns exactly what the wrapped source returns.

    A name counts as used only if the measurement that read it succeeded
    (see _measure): a landmark read by a measurement that then failed
    because another landmark was missing is not listed."""

    def __init__(self, source):
        self.source = source
        self.used = set()
        self.pending = set()      # read by the measurement running now

    def location(self, name):
        value = self.source.location(name)
        self.pending.add(name)
        return value

    def curve_edges(self, name):
        value = self.source.curve_edges(name)
        self.pending.add(name)
        return value


def _measure(source, fn, args):
    """fn(source, *args); with a RecordingSource, the names it read are
    kept only if fn succeeded. The value itself is never changed."""
    if not isinstance(source, RecordingSource):
        return fn(source, *args)
    source.pending.clear()
    value = fn(source, *args)          # raises -> pending is dropped next time
    source.used.update(source.pending)
    return value


def gather_measurements(source, blend_file=None, provenance=None):
    """Build the full measurements dict, collecting non-fatal errors along the way.
    `blend_file` is the .blend file name written in the report (or None).
    `provenance` (A4, v0.6.0): extra meta fields, e.g. toolkit and Blender
    version; they are added AFTER the existing meta keys, which are unchanged.
    Returns (data, errors)."""
    errors = []
    recorder = RecordingSource(source)
    source = recorder

    upper = {
        "teeth": {
            "right": build_teeth_section(source, tooth_measurements("upper", "right"), errors, "upper right"),
            "left": build_teeth_section(source, tooth_measurements("upper", "left"), errors, "upper left"),
        }
    }
    upper.update(build_named_measurements(source, UPPER_MEASUREMENTS, errors, "upper"))

    lower = {
        "teeth": {
            "right": build_teeth_section(source, tooth_measurements("lower", "right"), errors, "lower right"),
            "left": build_teeth_section(source, tooth_measurements("lower", "left"), errors, "lower left"),
        }
    }
    lower.update(build_named_measurements(source, LOWER_MEASUREMENTS, errors, "lower"))
    upper.update(build_named_measurements(source, UPPER_LATER, errors, "upper"))
    lower.update(build_named_measurements(source, LOWER_LATER, errors, "lower"))

    meta = {
        "units": "mm",
        "exported": datetime.datetime.now().isoformat(timespec="seconds"),
        "blend_file": blend_file,
    }
    meta.update(provenance or {})
    meta["landmarks_used"] = sorted(recorder.used)

    data = {"meta": meta, "upper": upper, "lower": lower}
    return data, errors
