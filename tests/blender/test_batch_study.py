# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: the study tables (scripts/batch_measure.py --study).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_batch_study.py

Saves small coded cases in a temp folder whose name stands for a patient's
name, runs the script on it in a separate Blender, and checks that the values
are those of the normal batch table and that the name is in neither table.
"""
import csv
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402

from blender_harness import REPO, empty_scene, load_new, run_tests  # noqa: E402
from blender_scenes import ALIGNED_OCCLUSAL_LANDMARKS, add_landmarks  # noqa: E402

load_new()
from ortho_study_model.core import study  # noqa: E402

SCRIPT = os.path.join(REPO, "scripts", "batch_measure.py")
NAME = "Smith"
POINTS = {"UR1_distal": (0, 0, 0), "UR1_mesial": (3.333, 4, 0),
          "overjet.upper": (0, 5.25, 1), "overjet.lower": (0, 2.0, -1),
          "overbite.lower": (0, 2.0, 1.1), "LR1_incisal_tip": (0, 2, 1.1), "LR1_facial": (0, 3, -7)}


def save_case(folder, name, points=POINTS):
    empty_scene()
    add_landmarks(dict(ALIGNED_OCCLUSAL_LANDMARKS, **points))
    path = os.path.join(folder, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    return path


def run_script(folder, *extra):
    if bpy.app.binary_path and "blender" in os.path.basename(bpy.app.binary_path).lower():
        command = [bpy.app.binary_path, "-b", "--factory-startup", "--python", SCRIPT]
    else:                                   # bpy module from PyPI
        command = [sys.executable, SCRIPT]
    result = subprocess.run(command + ["--", folder, *extra], capture_output=True, text=True)
    print(result.stdout[-1500:], result.stderr[-1500:])
    return result


def read(folder, name):
    with open(os.path.join(folder, name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def all_files(folder):
    return sorted(os.path.join(root, f) for root, _, files in os.walk(folder) for f in files)


def test_study_tables():
    folder = tempfile.mkdtemp(prefix=NAME)
    save_case(folder, "C01/T0.blend")
    save_case(folder, "C01/T4.blend", dict(POINTS, **{"overjet.upper": (0, 4.0, 1)}))
    save_case(folder, "C01/T0_r2.blend")
    save_case(folder, "C01/case.blend")
    broken = os.path.join(folder, "C02_T0.blend")
    with open(broken, "wb") as f:
        f.write(b"this is not a blend file")
    before = {path: open(path, "rb").read() for path in all_files(folder)}

    assert run_script(folder, "--study").returncode == 0
    data, files = read(folder, study.DATA_FILE), read(folder, study.FILES_FILE)
    assert [(r["case"], r["timepoint"], r["repeat"], r["status"]) for r in files] == [
        ("C01", "T0", "1", "ok"), ("C01", "T0", "2", "ok"), ("C01", "T4", "1", "ok"),
        ("C02", "T0", "1", "failed")]
    assert len(data) == 4 * 96
    # nothing else was written, and the .blend files are as they were
    tables = [os.path.join(folder, n) for n in (study.DATA_FILE, study.FILES_FILE)]
    assert set(all_files(folder)) == set(before) | set(tables)
    assert all(open(path, "rb").read() == content for path, content in before.items())
    # no patient name, folder or file name in the tables
    for path in tables:
        text = open(path, encoding="utf-8").read()
        assert NAME not in text and ".blend" not in text and "/" not in text

    # the same numbers as the normal batch table
    run_script(folder, "--recursive", "--no-yaml", "--out", os.path.join(folder, "wide.csv"))
    wide = {r["file"]: r for r in read(folder, "wide.csv")}
    column = {(r.measurement, r.jaw, r.side, r.tooth): r.column for r in study.study_rows()}
    compared = 0
    for file, key in (("C01/T0.blend", ("C01", "T0", "1")), ("C01/T4.blend", ("C01", "T4", "1"))):
        for r in data:
            name = column[(r["measurement"], r["jaw"], r["side"], r["tooth"])]
            if (r["case"], r["timepoint"], r["repeat"]) == key and name:
                assert r["value"] == wide[file][name], (file, name)
                compared += r["value"] != ""
    assert compared >= 8
    overjet = {r["timepoint"]: float(r["value"]) for r in data
               if r["measurement"] == "overjet" and r["case"] == "C01" and r["repeat"] == "1"}
    assert overjet == {"T0": 3.25, "T4": 2.0}


def test_a_name_stops_the_run_before_anything_is_written():
    folder = tempfile.mkdtemp(prefix="study_")
    save_case(folder, "C01/T0.blend")
    save_case(folder, f"{NAME}/T0.blend")
    before = all_files(folder)
    result = run_script(folder, "--study")
    assert "Stopped, nothing was written" in result.stdout and NAME in result.stdout
    assert all_files(folder) == before


def test_only_the_chosen_analyses_and_another_folder():
    folder, out = tempfile.mkdtemp(prefix="study_"), tempfile.mkdtemp(prefix="out_")
    save_case(folder, "C01_T0.blend")
    run_script(folder, "--study", "--analyses", "overjet_overbite", "--out", out)
    data = read(out, study.DATA_FILE)
    assert [r["measurement"] for r in data] == ["overjet", "overbite", "Lower_incisor_height",
                                                "overbite_percent"]
    assert all(r["value"] for r in data)
    result = run_script(folder, "--study", "--analyses", "litle")
    assert "Unknown analysis: litle" in result.stdout
    assert not os.path.exists(os.path.join(folder, study.DATA_FILE))


def test_options_that_would_break_the_blinding_are_refused():
    folder = tempfile.mkdtemp(prefix="study_")
    save_case(folder, "C01_T0.blend")
    result = run_script(folder, "--study", "--full-paths")
    assert "cannot be used with --study" in result.stderr
    assert not os.path.exists(os.path.join(folder, study.DATA_FILE))


run_tests(globals())
