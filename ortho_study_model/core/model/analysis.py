# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The report built from the object model: tooth movement between the
stages of a case, and a check for copied points. No bpy.

Values are NOT rounded here (the tools round when writing the YAML).
A tooth that can't be measured (missing landmark or tooth) is left out of
the result and listed in `errors`, like the Measurements report.
"""


def _try(errors, label, fn, *args):
    try:
        return fn(*args)
    except (LookupError, ValueError) as e:
        # KeyError's text comes with quotes; strip them for a readable list.
        errors.append(f"{label}: {str(e).strip(chr(39))}")
        return None


def copied_points(first, later, tolerance=0.001):
    """Names of the points that lie in exactly the same places, relative to each
    other, on two models: copies, because points placed by hand on two scans
    always differ a little. first, later: {name: Vector (mm)}.

    Only distances between points are compared, so copies are also found when
    the whole model was moved. A point counts when its distances to at least 3
    other copied points are the same within `tolerance`; fewer could be chance."""
    names = [name for name in first if name in later]
    same = {a: {b for b in names if b != a
                and abs((first[a] - first[b]).length - (later[a] - later[b]).length) <= tolerance}
            for a in names}
    copied = set(names)
    while True:
        keep = {name for name in copied if len(same[name] & copied) >= 3}
        if keep == copied:
            return sorted(copied)
        copied = keep


def movement_report(case, start=None):
    """Tooth movement from stage `start` (default: the first) to every later
    stage. Returns (data, errors). data = {'T0->T1': {'UR6': {...}}, ...};
    per tooth: transverse, anteroposterior, vertical (mm, mirrored signs),
    rotation_change, tipping_change (degrees, when measurable),
    total_rotation (degrees), fit_residual (mm), landmarks_used."""
    labels = case.labels
    if not labels:
        return {}, ["The case has no stages."]
    start = start or labels[0]
    data, errors = {}, []
    first = case.stage(start)
    for label in labels:
        if label == start:
            continue
        section = {}
        later = case.stage(label)
        for tooth in first.all_teeth():
            if tooth.id not in later.arch(tooth.id.arch).teeth:
                errors.append(f"{start}->{label} {tooth.name}: not in stage {label}")
                continue
            r = _try(errors, f"{start}->{label} {tooth.name}", case.tooth_motion,
                     tooth.id, start, label)
            if r is None:
                continue
            entry = dict(r["movement"])
            for key in ("rotation_change", "tipping_change"):
                if r[key] is not None:
                    entry[key] = r[key]
            entry["total_rotation"] = r["rotation"]
            entry["fit_residual"] = r["residual"]
            entry["landmarks_used"] = list(r["landmarks"])
            section[tooth.name] = entry
        data[f"{start}->{label}"] = section
    return data, errors
