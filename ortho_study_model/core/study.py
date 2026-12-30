# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Study data: every model of a study in one blinded table for the statistics.
No bpy. Used by scripts/batch_measure.py --study (docs/batch.md).

    study_data.csv    one row per case x time point x repeat x measurement
    study_files.csv   one row per model: was it measured, aligned, what is missing

Nothing is calculated here. The direct measurements come from
core/measurements.py and the calculated values from core/analyses/, both
unrounded.

Blinding: of a file's name only the case code, the time point and the repeat
are used (model_id). A name that is not a code stops the run. Paths, file
names and error messages are never written in the tables, and there is no
column for the group.
"""
import csv
import os
import re
from dataclasses import dataclass

from .analyses import REPORT_ORDER, run_all
from .analyses.values import MissingValue, Values
from .batch import flatten, measurement_columns

KEY_COLUMNS = ["case", "timepoint", "repeat"]
DATA_COLUMNS = KEY_COLUMNS + ["measurement", "jaw", "side", "tooth", "value", "unit",
                              "toolkit_version", "blender_version"]
FILE_COLUMNS = KEY_COLUMNS + ["status", "alignment", "units_warnings", "missing_count", "missing",
                              "toolkit_version", "blender_version", "measured"]
DATA_FILE, FILES_FILE = "study_data.csv", "study_files.csv"


# ----------------------------------------------------------------- file name -> case code
CODE = r"[A-Za-z]{1,3}-?\d{1,4}"                 # C01, AB-012
TIME = r"(?P<time>[Tt]\d)(?:_[Rr](?P<repeat>\d))?"     # T0, T0_r2
IN_FOLDER = re.compile(TIME)                           # C01/T0.blend
IN_NAME = re.compile(rf"(?P<case>{CODE})_{TIME}")      # C01_T0.blend
STAGES_FILE = re.compile(rf"(?:{CODE}_)?case", re.IGNORECASE)     # case.blend (Stages tab)


@dataclass(frozen=True)
class ModelId:
    case: str
    timepoint: str
    repeat: int = 1

    def sort_key(self):
        letters, number = re.fullmatch(r"(\D+)(\d+)", self.case).groups()
        return letters, int(number), self.case, self.timepoint, self.repeat


def _stem(path):
    return os.path.splitext(os.path.basename(path))[0]


def is_stages_file(path):
    """case.blend or C01_case.blend: the file of the Stages tab, not a model."""
    return STAGES_FILE.fullmatch(_stem(path)) is not None


def model_id(path):
    """ModelId of C01/T0.blend, C01_T0.blend, or with _r2 at the end for a
    second measurement. Raises ValueError when the name does not fit."""
    folder = os.path.basename(os.path.dirname(path))
    match = IN_NAME.fullmatch(_stem(path))
    if match:
        case = match["case"]
    else:
        match = IN_FOLDER.fullmatch(_stem(path))
        if not match:
            raise ValueError("the file name must be T0 or C01_T0 (a second measurement: T0_r2)")
        case = folder
        # A folder called T0 is a time point, not a case.
        if not re.fullmatch(CODE, case) or re.fullmatch(r"[Tt]\d", case):
            raise ValueError("its folder must be a case code: 1 to 3 letters and a number, e.g. C01")
    return ModelId(case.upper(), match["time"].upper(), int(match["repeat"] or 1))


def study_models(paths):
    """(models, skipped, problems) for the .blend files of the study:
    models = [(ModelId, path)] in the order of the table, skipped = the Stages
    case files, problems = [(path, what is wrong)], which must stop the run."""
    models, skipped, problems = {}, [], []
    for path in paths:
        if is_stages_file(path):
            skipped.append(path)
            continue
        try:
            model = model_id(path)
        except ValueError as e:
            problems.append((path, str(e)))
            continue
        if model in models:
            problems.append((path, f"the same case, time point and repeat as {models[model]}"))
        else:
            models[model] = path
    return sorted(models.items(), key=lambda item: item[0].sort_key()), skipped, problems


# ----------------------------------------------------------------- the rows
@dataclass(frozen=True)
class Row:
    """What one row of the table holds, before it has a value."""
    measurement: str
    jaw: str
    side: str
    tooth: str
    unit: str
    column: str = ""          # direct measurement: its column in core/batch.py
    analyses: tuple = ()      # calculated value: the analyses that give it,
    path: tuple = ()          # and where it is in their result

    def name(self):
        """e.g. 'upper right UR1 md_width'."""
        return " ".join(part for part in (self.jaw, self.side, self.tooth, self.measurement) if part)


SIDES = {"R": "right", "L": "left"}
SEGMENT_SIDE = {"S1": "right", "S2": "right", "S3": "right", "S4": "left", "S5": "left", "S6": "left"}
CONTACT_SIDE = {"R2-R3": "right", "R1-R2": "right", "L1-R1": "", "L2-L1": "left", "L3-L2": "left"}


def _direct_row(column):
    """'upper.teeth.right.6.md' -> its Row."""
    jaw, name, *rest = column.split(".")
    side = tooth = ""
    if name == "teeth":
        side, number, kind = rest
        measurement, tooth = f"{kind}_width", f"{jaw[0]}{side[0]}{number}".upper()
    elif name == "Lundstrom":
        measurement, side = f"Lundstrom_{rest[0]}_available", SEGMENT_SIDE[rest[0]]
    elif name == "curveofspee":
        measurement, side = "curve_of_spee", {"r": "right", "l": "left"}[rest[0]]
    elif name in CONTACT_SIDE:
        measurement, side = f"contact_{name}", CONTACT_SIDE[name]
    elif name in ("overjet", "overbite"):
        measurement, jaw = name, ""             # between the jaws
    else:
        measurement = name.replace(" ", "_")
    return Row(measurement, jaw, side, tooth, "mm", column=column)


def _calculated_rows():
    rows = []

    def add(analyses, measurement, jaw, unit, *path, side="", tooth=""):
        analyses = (analyses,) if isinstance(analyses, str) else analyses
        rows.append(Row(measurement, jaw, side, tooth, unit, analyses=analyses, path=path))

    for jaw in ("upper", "lower"):
        add("arch_perimeter", "arch_perimeter_required", jaw, "mm", f"{jaw}_required")
        add("arch_perimeter", "arch_perimeter_discrepancy", jaw, "mm", f"{jaw}_discrepancy")
        for i, (segment, side) in enumerate(SEGMENT_SIDE.items()):
            add("lundstrom", f"Lundstrom_{segment}_difference", jaw, "mm",
                jaw, "segments", i, "difference", side=side)
        add("lundstrom", "Lundstrom_total", jaw, "mm", jaw, "total")
    add("bolton", "Bolton_overall_ratio", "", "%", "overall_ratio")
    add("bolton", "Bolton_anterior_ratio", "", "%", "anterior_ratio")
    add("ashley_howe", "Howes_PMBAW_percent", "upper", "%", "PMBAW_percent")
    add(("pont", "linder_harth", "korkhaus"), "sum_upper_incisors", "upper", "mm", "SI")
    for analysis, name in (("pont", "Pont"), ("linder_harth", "Linder_Harth")):
        add(analysis, f"{name}_calculated_premolar_width", "upper", "mm", "CPV")
        add(analysis, f"{name}_calculated_molar_width", "upper", "mm", "CMV")
    for jaw in ("upper", "lower"):
        add("korkhaus", "Korkhaus_standard_anterior_arch_length", jaw, "mm", f"standard_{jaw}")
    add("korkhaus", "Korkhaus_palatal_height_index", "upper", "%", "palatal_height_index")
    add("little", "Little_index", "lower", "mm", "index")
    for tooth in ("LR2", "LR1", "LL1", "LL2"):
        add("peck", "Peck_index", "lower", "%", tooth, "index", side=SIDES[tooth[1]], tooth=tooth)
    add("overjet_overbite", "overbite_percent", "", "%", "overbite_percent")
    add("curve_of_spee", "curve_of_spee_mean", "lower", "mm", "mean")
    return rows


def analysis_names():
    """The analyses that can be chosen, in the order of the PDF report."""
    return [module.NAME for module in REPORT_ORDER]


def _report_with(columns):
    """A measurements report that has a value for just these columns."""
    report = {}
    for column in columns:
        *parents, last = column.split(".")
        node = report
        for key in parents:
            node = node.setdefault(int(key) if key.isdigit() else key, {})
        node[last] = 1.0
    return report


def _runs_without(module, column, columns):
    try:
        module.calculate(Values(_report_with([c for c in columns if c != column])))
    except MissingValue:
        return False
    return True


def study_rows(analyses=None):
    """The Rows of every model, always the same and in the same order: the
    direct measurements, then the calculated values.

    analyses: names from analysis_names(); then only the measurements those
    analyses need and the values they give. None = everything. The needed
    measurements are found by trying the analyses, not from a second list."""
    columns = measurement_columns()
    calculated = _calculated_rows()
    needed = columns
    if analyses is not None:
        modules = [module for module in REPORT_ORDER if module.NAME in analyses]
        needed = [c for c in columns
                  if not all(_runs_without(module, c, columns) for module in modules)]
        calculated = [row for row in calculated if set(row.analyses) & set(analyses)]
    return [_direct_row(c) for c in needed] + calculated


def row_values(rows, data):
    """The value of each Row for one model, or None where it could not be
    measured or calculated. data = what gather_measurements returns
    (unrounded); None = a file that could not be measured."""
    if data is None:
        return [None] * len(rows)
    measured = flatten({key: value for key, value in data.items() if key != "meta"})
    # every analysis, whatever is ticked in the .blend file
    done = {module.NAME: result for module, result in run_all(data, chosen=analysis_names()).done}

    def value(row):
        if row.column:
            return measured.get(row.column)
        for name in row.analyses:
            if name in done:
                result = done[name]
                for key in row.path:
                    result = result[key]
                return result
        return None

    return [value(row) for row in rows]


# ----------------------------------------------------------------- the two tables
def model_tables(model, rows, data, toolkit_version, blender_version):
    """(rows of study_data.csv, row of study_files.csv) for one model.
    data=None: the file could not be measured; it keeps its rows, empty."""
    key = [model.case, model.timepoint, model.repeat]
    versions = [toolkit_version, blender_version]
    values = row_values(rows, data)
    data_rows = [key + [row.measurement, row.jaw, row.side, row.tooth,
                        "" if value is None else value, row.unit] + versions
                 for row, value in zip(rows, values)]
    missing = [row.name() for row, value in zip(rows, values) if value is None]
    meta = data["meta"] if data else {}
    file_row = key + ["ok" if data else "failed", meta.get("alignment", ""),
                      "; ".join(meta.get("units_warnings", [])), len(missing),
                      "; ".join(missing)] + versions + [meta.get("exported", "")]
    return data_rows, file_row


def write_table(path, columns, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)
