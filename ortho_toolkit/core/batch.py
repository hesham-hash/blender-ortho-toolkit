# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Batch measurements: turning many reports into one CSV table.
No bpy.

One row per .blend file. The columns are always the same and in the same
order (the order of the YAML report), whatever landmarks the first file
happens to have, so CSVs from different batches can be pasted together.

Column names are the YAML path joined with dots, e.g.
    upper.teeth.right.6.md      lower.overjet      lower.curveofspee.r
Values are at full precision by default (v0.8.0); --decimals N rounds them
like the YAML report.
An empty cell = that measurement could not be made (see the `missing` column).
"""
import csv
import os

from mathutils import Vector

from .measurements import gather_measurements, rounded

# Columns before the measurements (file and how it was measured).
INFO_COLUMNS = ["file", "blend_path", "status", "exported", "toolkit_version", "blender_version",
                "alignment", "units_warnings", "missing_count"]
# Columns after the measurements (long text).
TAIL_COLUMNS = ["yaml", "missing", "landmarks_used"]     # yaml: v0.8.0


def flatten(data, prefix=""):
    """{'lower': {'teeth': {'right': {1: {'md': 5.0}}}}} ->
    {'lower.teeth.right.1.md': 5.0}"""
    flat = {}
    for key, value in data.items():
        name = f"{prefix}{key}"
        if isinstance(value, dict):
            flat.update(flatten(value, name + "."))
        else:
            flat[name] = value
    return flat


class _EveryLandmarkSource:
    """A stand-in scene in which every landmark and curve exists, used only
    to list every measurement column. Landmark k sits at (k, k^2, k^3), so no
    three are on one line (no division by zero)."""

    def __init__(self):
        self.index = {}

    def location(self, name):
        k = self.index.setdefault(name, len(self.index) + 1)
        return Vector((k, k * k, k * k * k))

    def curve_edges(self, name):
        return [(Vector((0, 0, 0)), Vector((1, 0, 0)))]


def measurement_columns():
    """Every measurement column, in report order."""
    data, errors = gather_measurements(_EveryLandmarkSource())
    assert not errors, errors
    del data["meta"]
    return list(flatten(data))


def csv_row(file_name, data, errors, decimals=None):
    """One CSV row (a dict) from a measurements report and its errors.
    decimals=None (default since v0.8.0, question 3): full precision, the
    values exactly as calculated; a number rounds like the YAML report."""
    meta = data["meta"]
    measured = flatten({k: v for k, v in data.items() if k != "meta"})
    if decimals is not None:
        measured = rounded(measured, decimals)
    row = {
        "file": file_name,
        "blend_path": meta.get("blend_path"),
        "status": "ok",
        "exported": meta.get("exported"),
        "toolkit_version": meta.get("toolkit_version"),
        "blender_version": meta.get("blender_version"),
        "alignment": meta.get("alignment"),
        "units_warnings": "; ".join(meta.get("units_warnings", [])),
        "missing_count": len(errors),
        "missing": "; ".join(errors),
        "landmarks_used": " ".join(meta.get("landmarks_used", [])),
    }
    row.update(measured)
    return row


def failed_row(file_name, message):
    """Row for a file that could not be measured at all."""
    return {"file": file_name, "status": f"failed: {message}"}


def write_csv(rows, filepath):
    """Write the rows (dicts) with the fixed column order. Columns a row
    lacks are left empty. Returns the list of column names."""
    columns = INFO_COLUMNS + measurement_columns() + TAIL_COLUMNS
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, restval="", extrasaction="raise")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return columns


# ----------------------------------------------------------------------------
# Batch render (v0.7.0)
# ----------------------------------------------------------------------------
def case_output_dir(out_root, relative_blend):
    """Folder for one case's images when the batch is given --out:
    out_root/<the .blend's relative path without .blend>, e.g.
    ("D:/renders", "case01/T0.blend") -> "D:/renders/case01/T0"."""
    stem = relative_blend[:-len(".blend")] if relative_blend.endswith(".blend") else relative_blend
    return os.path.join(out_root, *stem.replace("\\", "/").split("/"))


def parse_views(text, all_views):
    """--views option -> list of view file names, or None for "the views
    ticked in each file". `all_views` is the list of known views.
    "ticked" -> None; "all" -> all_views; "frontal,upper" -> those.
    Raises ValueError for an unknown view."""
    text = text.strip()
    if text == "ticked":
        return None
    if text == "all":
        return list(all_views)
    views = []
    for name in text.replace(",", " ").split():
        name = name if name.endswith(".png") else name + ".png"
        if name not in all_views:
            raise ValueError(f"Unknown view {name!r}; known: "
                             + ", ".join(v[:-4] for v in all_views))
        views.append(name)
    return views
