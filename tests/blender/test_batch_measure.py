# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: batch measurements (v0.6.0).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_batch_measure.py

Saves three small cases (new names, old names, and a broken file) in a temp
folder, runs scripts/batch_measure.py on it in a separate Blender, and checks
that the CSV holds the same numbers as measuring each file here.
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
from ortho_study_model.core.measurements import rounded  # noqa: E402
from ortho_study_model.core.batch import flatten  # noqa: E402
from ortho_study_model.tools.measurements import gather_scene_measurements  # noqa: E402

SCRIPT = os.path.join(REPO, "scripts", "batch_measure.py")

CASES = {
    "case_new_names.blend": {"UR1_distal": (0, 0, 0), "UR1_mesial": (3, 4, 0),
                             "overjet.upper": (0, 5.25, 1), "overjet.lower": (0, 2.0, -1)},
    "sub/case_old_names.blend": {"ur1d": (1, 1, 0), "ur1m": (1, 9.5, 0),
                                 "lr3m": (10, 0, 0), "lr2d": (7, 4, 9)},
}


def make_cases(folder):
    for name, points in CASES.items():
        empty_scene()
        add_landmarks(dict(ALIGNED_OCCLUSAL_LANDMARKS, **points))
        stem = os.path.basename(name)[:-len(".blend")]
        bpy.context.scene.dental_export_settings.output_path = f"//yaml/{stem}.yaml"
        path = os.path.join(folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    with open(os.path.join(folder, "broken.blend"), "wb") as f:
        f.write(b"this is not a blend file")


def run_batch(folder, *extra):
    if bpy.app.binary_path and "blender" in os.path.basename(bpy.app.binary_path).lower():
        command = [bpy.app.binary_path, "-b", "--factory-startup", "--python", SCRIPT]
    else:                                   # bpy module from PyPI
        command = [sys.executable, SCRIPT]
    result = subprocess.run(command + ["--", folder, *extra], capture_output=True, text=True)
    print(result.stdout[-1500:], result.stderr[-1500:])
    return result


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return {row["file"]: row for row in csv.DictReader(f)}


def expected_values(path):
    bpy.ops.wm.open_mainfile(filepath=path)
    data, _ = gather_scene_measurements()
    data.pop("meta")
    return flatten(data)            # full precision (v0.8.0)


def test_batch_csv_matches_measuring_each_file():
    folder = tempfile.mkdtemp(prefix="batch_")
    make_cases(folder)
    result = run_batch(folder, "--recursive")
    assert result.returncode == 0
    rows = read_csv(os.path.join(folder, "measurements.csv"))
    assert sorted(rows) == ["broken.blend", "case_new_names.blend", "sub/case_old_names.blend"]
    assert rows["broken.blend"]["status"].startswith("failed:")
    with open(os.path.join(folder, "measurements.csv"), encoding="utf-8") as f:
        assert os.path.basename(folder) not in f.read()      # no folder names (privacy)
    for name in CASES:
        row = rows[name]
        assert row["status"] == "ok", row["status"]
        assert row["alignment"] == "aligned"
        assert row["blend_path"] == ""            # only with --full-paths
        expected = expected_values(os.path.join(folder, name))
        assert expected, name
        for column, value in expected.items():
            assert float(row[column]) == value, (name, column, row[column], value)
        measured = [c for c in row if c.startswith(("upper.", "lower.")) and row[c] != ""]
        assert sorted(measured) == sorted(expected), name
    assert rows["sub/case_old_names.blend"]["upper.teeth.right.1.md"] == "8.5"


def test_files_are_not_changed():
    folder = tempfile.mkdtemp(prefix="batch_")
    make_cases(folder)
    path = os.path.join(folder, "sub", "case_old_names.blend")
    before = open(path, "rb").read()
    run_batch(folder, "--recursive", "--out", os.path.join(folder, "x.csv"))
    assert open(path, "rb").read() == before
    assert os.path.exists(os.path.join(folder, "x.csv"))


def test_not_recursive_skips_sub_folders():
    folder = tempfile.mkdtemp(prefix="batch_")
    make_cases(folder)
    run_batch(folder)
    assert sorted(read_csv(os.path.join(folder, "measurements.csv"))) == \
        ["broken.blend", "case_new_names.blend"]


def test_decimals_option_rounds_like_the_yaml():
    folder = tempfile.mkdtemp(prefix="batch_")
    make_cases(folder)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(folder, "case_new_names.blend"))
    bpy.data.objects["UR1_mesial"].location = (3.333, 4, 0)       # md 5.2066...
    bpy.ops.wm.save_mainfile()
    run_batch(folder, "--decimals", "2", "--out", os.path.join(folder, "r.csv"))
    run_batch(folder, "--out", os.path.join(folder, "f.csv"))
    full = read_csv(os.path.join(folder, "f.csv"))["case_new_names.blend"]
    two = read_csv(os.path.join(folder, "r.csv"))["case_new_names.blend"]
    md = expected_values(os.path.join(folder, "case_new_names.blend"))["upper.teeth.right.1.md"]
    assert float(full["upper.teeth.right.1.md"]) == md
    assert float(two["upper.teeth.right.1.md"]) == rounded({"x": md})["x"] == 5.21


def yaml_of(folder, name):
    stem = os.path.basename(name)[:-len(".blend")]
    return os.path.join(folder, os.path.dirname(name), "yaml", stem + ".yaml")


def test_each_case_gets_the_yaml_the_export_button_writes():
    # v0.8.0 (question 4)
    import yaml
    folder = tempfile.mkdtemp(prefix="batch_")
    make_cases(folder)
    old = yaml_of(folder, "case_new_names.blend")
    os.makedirs(os.path.dirname(old))
    with open(old, "w") as f:
        f.write("old: report\n")                          # is replaced
    run_batch(folder, "--recursive")
    rows = read_csv(os.path.join(folder, "measurements.csv"))
    for name in CASES:
        path = yaml_of(folder, name)
        assert rows[name]["yaml"] == os.path.relpath(path, folder).replace(os.sep, "/")
        batch = yaml.safe_load(open(path))
        bpy.ops.wm.open_mainfile(filepath=os.path.join(folder, name))
        button_path = os.path.join(tempfile.mkdtemp(), "button.yaml")
        bpy.context.scene.dental_export_settings.output_path = button_path
        bpy.ops.object.export_dental_measurements()
        button = yaml.safe_load(open(button_path))
        for report in (batch, button):
            report["meta"].pop("exported")
        assert batch == button, name
    assert rows["broken.blend"]["yaml"] == ""


def test_warning_when_two_cases_write_the_same_yaml():
    folder = tempfile.mkdtemp(prefix="batch_")
    make_cases(folder)
    for name in ("a.blend", "b.blend"):
        empty_scene()
        add_landmarks(CASES["case_new_names.blend"])
        bpy.context.scene.dental_export_settings.output_path = "//same.yaml"
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, name), copy=True)
    result = run_batch(folder)
    assert result.stdout.count("WARNING: same.yaml of a.blend was replaced") == 1


def test_yaml_is_named_after_the_blend_file_by_default():
    folder = tempfile.mkdtemp(prefix="batch_")
    for name in ("a.blend", "b.blend"):
        empty_scene()
        add_landmarks(CASES["case_new_names.blend"])
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, name), copy=True)
    result = run_batch(folder)
    assert "WARNING" not in result.stdout
    rows = read_csv(os.path.join(folder, "measurements.csv"))
    assert [rows[n]["yaml"] for n in ("a.blend", "b.blend")] == [
        "a_measurements.yaml", "b_measurements.yaml"]
    assert os.path.isfile(os.path.join(folder, "b_measurements.yaml"))


def test_no_yaml_option():
    folder = tempfile.mkdtemp(prefix="batch_")
    make_cases(folder)
    run_batch(folder, "--no-yaml")
    assert not os.path.exists(yaml_of(folder, "case_new_names.blend"))
    assert read_csv(os.path.join(folder, "measurements.csv"))["case_new_names.blend"]["yaml"] == ""


def test_full_paths_option():
    import yaml
    folder = tempfile.mkdtemp(prefix="batch_")
    make_cases(folder)
    run_batch(folder, "--full-paths")
    rows = read_csv(os.path.join(folder, "measurements.csv"))
    row, blend = rows["case_new_names.blend"], os.path.join(folder, "case_new_names.blend")
    assert os.path.samefile(row["blend_path"], blend)
    assert os.path.samefile(row["yaml"], yaml_of(folder, "case_new_names.blend"))
    with open(row["yaml"]) as f:
        assert os.path.samefile(yaml.safe_load(f)["meta"]["blend_path"], blend)
    assert folder in rows["broken.blend"]["status"]


run_tests(globals())
