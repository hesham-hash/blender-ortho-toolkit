# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Study data: every model of a study in one blinded table for the statistics.
No bpy. Used by scripts/batch_measure.py --study (docs/batch.md).

    study_data.csv    one row per case x time point x repeat x measurement
    study_files.csv   one row per model: was it measured, aligned, what is missing

The Export buttons write the rows of one patient with the same columns
(patient_rows), so those files can be joined later without Blender.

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

from .analyses import REPORT_ORDER, WITH_BOX, collect, run_all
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


def patient(path):
    """(case, timepoint, repeat) for the table of one file, from its name. A file
    whose name is not a code is named by its file name; a T0.blend in a folder
    that is not a code has no case, because folder names are never written."""
    try:
        model = model_id(path)
        return model.case, model.timepoint, model.repeat
    except ValueError:
        pass
    stem = _stem(path)
    match = IN_FOLDER.fullmatch(stem)
    if match:
        return "", match["time"].upper(), int(match["repeat"] or 1)
    if is_stages_file(path):                       # C01_case.blend, C01/case.blend
        code = re.sub("_?case$", "", stem, flags=re.IGNORECASE)
        folder = os.path.basename(os.path.dirname(path))
        in_folder = re.fullmatch(CODE, folder) and not re.fullmatch(r"[Tt]\d", folder)
        return (code or (folder if in_folder else "")).upper(), "", 1
    return stem, "", 1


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


SEGMENT_SIDE = {"S1": "right", "S2": "right", "S3": "right", "S4": "left", "S5": "left", "S6": "left"}
CONTACT_SIDE = {"R2-R3": "right", "R1-R2": "right", "L1-R1": "", "L2-L1": "left", "L3-L2": "left"}


# The unit of each measurement, by its column in core/batch.py. Tooth widths: mm.
UNITS = {f"{m.jaw}.{m.name}": m.unit for m in collect("MEASUREMENTS", lambda m: (m.jaw, m.name))}


def direct_row(column):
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
        measurement = "_".join([name, *rest]).replace(" ", "_")
    return Row(measurement, jaw, side, tooth, UNITS.get(column, "mm"), column=column)


def calculated_row(value):
    """The Row of a Value of an analysis file."""
    analyses = tuple(module.NAME for module in WITH_BOX if value in module.VALUES)
    return Row(value.name, value.jaw, value.side, value.tooth, value.unit,
               analyses=analyses, path=value.path)


# The rows of these come per jaw: both analyses of the upper arch first.
BY_JAW = ("arch_perimeter", "lundstrom")


def _calculated_rows():
    rows = [calculated_row(value) for value in collect("VALUES", lambda v: (v.name, v.jaw, v.side, v.tooth))]
    by_jaw = [row for row in rows if set(row.analyses) & set(BY_JAW)]
    by_jaw.sort(key=lambda row: row.jaw == "lower")
    return by_jaw + [row for row in rows if row not in by_jaw]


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
    return [direct_row(c) for c in needed] + calculated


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
def _data_row(key, row, value, versions):
    return key + [row.measurement, row.jaw, row.side, row.tooth,
                  "" if value is None else value, row.unit] + versions


def patient_rows(path, values, versions):
    """Rows of the table of one patient (DATA_COLUMNS) from the file at `path`.

    values      [(timepoint, Row, value)]; timepoint "" = the one of the file name.
                A change has the timepoint "T0->T4"
    versions    [toolkit version, Blender version]"""
    case, own, repeat = patient(path)
    return [_data_row([case, timepoint or own, repeat], row, value, versions)
            for timepoint, row, value in values]


def model_tables(model, rows, data, toolkit_version, blender_version):
    """(rows of study_data.csv, row of study_files.csv) for one model.
    data=None: the file could not be measured; it keeps its rows, empty."""
    key = [model.case, model.timepoint, model.repeat]
    versions = [toolkit_version, blender_version]
    values = row_values(rows, data)
    data_rows = [_data_row(key, row, value, versions) for row, value in zip(rows, values)]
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
