# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: the user's own settings file (blender/preferences.py).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_settings_file.py
"""
import contextlib
import csv
import os
import subprocess
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
import yaml  # noqa: E402

from blender_harness import REPO, empty_scene, load_new, run_tests  # noqa: E402
from blender_scenes import ALIGNED_OCCLUSAL_LANDMARKS, add_landmarks  # noqa: E402

load_new()
from ortho_study_model.blender import preferences  # noqa: E402
from ortho_study_model.tools import measurements  # noqa: E402

SETTINGS = """render_folder: "//../renders"
measurements_folder: "//../reports"
measurements_file: "case.yaml"
full_path_in_reports: true
extra_report: "my_report.py"
"""
SCRIPT = """def write_report(results, yaml_path, version):
    path = yaml_path + ".txt"
    with open(path, "w") as f:
        f.write(", ".join(module.NAME for module, _ in results.done))
    return [path]
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def saved_case(settings=SETTINGS, script=SCRIPT, output_path=""):
    """A folder with my/settings.yaml, my/my_report.py and scans/T0.blend (open)."""
    folder = os.path.realpath(tempfile.mkdtemp(prefix="settings_"))
    write(os.path.join(folder, "my", "my_report.py"), script)
    write(os.path.join(folder, "my", "settings.yaml"), settings)
    empty_scene()
    add_landmarks(dict(ALIGNED_OCCLUSAL_LANDMARKS, **{
        "overjet.upper": (0, 5.25, 1), "overjet.lower": (0, 2.0, -1)}))
    bpy.context.scene.dental_export_settings.output_path = output_path
    os.makedirs(os.path.join(folder, "scans"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, "scans", "T0.blend"))
    return folder


@contextlib.contextmanager
def chosen(path, **fields):
    """The Preferences, with `path` as the Settings File."""
    prefs = SimpleNamespace(**{"settings_file": path, "render_output_dir": "//",
                               "measurements_yaml_path": "//", "record_full_path": False, **fields})
    original = preferences.get_preferences
    preferences.get_preferences = lambda: prefs
    try:
        yield
    finally:
        preferences.get_preferences = original


def tree(folder):
    return sorted(os.path.relpath(os.path.join(root, name), folder).replace(os.sep, "/")
                  for root, _, names in os.walk(folder) for name in names if ".blend" not in name)


def error_of(operator):
    try:
        operator()
    except RuntimeError as e:
        return str(e)
    raise AssertionError("no error")


class FakeLayout:
    """Records what a draw() puts in the panel."""
    def __init__(self, lines=None):
        self.lines = [] if lines is None else lines
        self.enabled = True

    def row(self, **kwargs):
        return FakeLayout(self.lines)

    def label(self, text="", icon='NONE'):
        self.lines.append((text, icon, self.enabled))

    def prop(self, data, name, **kwargs):
        self.lines.append((name, 'PROP', self.enabled))

    def operator(self, *args, **kwargs):
        pass


def test_export_uses_the_settings_file():
    folder = saved_case()
    with chosen(os.path.join(folder, "my", "settings.yaml")):
        assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
        assert preferences.render_output_dir(bpy.context.scene) == "//../renders"
        assert measurements.last_export(bpy.context) == [
            os.path.join(folder, *parts) for parts in (
                ("scans", "T0_report.pdf"), ("reports", "case.yaml"), ("reports", "case.csv"),
                ("reports", "case.yaml.txt"))]
    assert tree(folder) == ["my/my_report.py", "my/settings.yaml", "reports/case.csv", "reports/case.yaml",
                            "reports/case.yaml.txt", "scans/T0_report.pdf"]
    with open(os.path.join(folder, "reports", "case.yaml")) as f:
        assert yaml.safe_load(f)["meta"]["blend_path"] == os.path.join(folder, "scans", "T0.blend")
    assert "overjet" not in open(os.path.join(folder, "reports", "case.yaml.txt")).read()   # no overbite point


def test_output_folder_of_the_file_is_used_first():
    folder = saved_case(output_path="//own/")
    bpy.context.scene.dental_output_dir = "//views/"
    with chosen(os.path.join(folder, "my", "settings.yaml")):
        assert preferences.measurements_yaml_path(bpy.context.scene) == "//own/case.yaml"
        assert preferences.render_output_dir(bpy.context.scene) == "//views/"


def test_a_line_that_is_not_there_leaves_the_preferences_field():
    folder = saved_case(settings="measurements_folder: //../reports\n")
    with chosen(os.path.join(folder, "my", "settings.yaml"), render_output_dir="//pictures",
                measurements_yaml_path="//unused", record_full_path=True):
        scene = bpy.context.scene
        assert preferences.measurements_yaml_path(scene) == "//../reports/T0_measurements.yaml"
        assert preferences.render_output_dir(scene) == "//pictures"
        assert preferences.record_full_path() is True


def test_a_mistake_stops_every_export():
    folder = saved_case(settings="measurements_folder: //../reports\nrender_foldr: //x\n")
    bpy.context.scene.dental_output_dir = "//views/"
    before = tree(folder)
    with chosen(os.path.join(folder, "my", "settings.yaml")):
        for operator in (bpy.ops.object.export_dental_measurements,
                         bpy.ops.dental.render_selected_views, bpy.ops.dental.make_render_board):
            message = error_of(operator)
            assert "settings.yaml, line 2: unknown setting 'render_foldr'" in message, message
        layout = FakeLayout()
        preferences.draw_folder_used(layout, preferences.measurements_yaml_path, bpy.context.scene)
        assert layout.lines[0][0].startswith("settings.yaml, line 2") and layout.lines[0][1] == 'ERROR'
    assert tree(folder) == before


def test_a_corrected_file_is_read_again():
    folder = saved_case(settings="render_folder: wrong\n")
    path = os.path.join(folder, "my", "settings.yaml")
    with chosen(path):
        assert "line 1" in error_of(bpy.ops.object.export_dental_measurements)
        for name in ("//a", "//bb"):
            write(path, f"render_folder: {name}\n")
            assert preferences.render_output_dir(bpy.context.scene) == name
        os.remove(path)
        assert "cannot read" in error_of(bpy.ops.object.export_dental_measurements)


def test_a_failing_extra_report_keeps_the_yaml_and_pdf():
    folder = saved_case(script="def write_report(*args):\n    return 1 / 0\n")
    warnings = []
    original = measurements.report
    measurements.report = lambda op, kind, text: warnings.append(text)
    try:
        with chosen(os.path.join(folder, "my", "settings.yaml")):
            assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
    finally:
        measurements.report = original
    assert "Not written: the extra report (my_report.py, line 2: ZeroDivisionError: division by zero)" in warnings
    assert {"reports/case.yaml", "scans/T0_report.pdf"} <= set(tree(folder))


def test_preferences_show_what_the_file_decides():
    folder = saved_case(settings='render_folder: "//../renders"\nfull_path_in_reports: true\n')
    draw = preferences.OrthoStudyModelPreferences.draw
    names = preferences.OrthoStudyModelPreferences.bl_rna
    with chosen(os.path.join(folder, "my", "settings.yaml")):
        layout = FakeLayout()
        draw(SimpleNamespace(layout=layout, bl_rna=names), bpy.context)
    assert layout.lines[:4] == [
        ("settings_file", 'PROP', True),
        ("Render Output Folder: //../renders  (settings file)", 'NONE', False),
        ("measurements_yaml_path", 'PROP', True),
        ("Write the Full .blend Path in Reports: on  (settings file)", 'NONE', False)], layout.lines
    with chosen(""):
        layout = FakeLayout()
        draw(SimpleNamespace(layout=layout, bl_rna=names), bpy.context)
    assert [line[0] for line in layout.lines[:4]] == [
        "settings_file", "render_output_dir", "measurements_yaml_path", "record_full_path"]


def test_the_chosen_file_is_kept_as_a_full_path():
    # The file window can give a path relative to the open .blend file.
    folder = saved_case()
    prefs = SimpleNamespace(settings_file="//../my/settings.yaml")
    preferences._keep_full_path(prefs, bpy.context)
    assert os.path.samefile(prefs.settings_file, os.path.join(folder, "my", "settings.yaml"))
    assert not prefs.settings_file.startswith("//")


def run_batch(script, *arguments):
    script = os.path.join(REPO, "scripts", script)
    if bpy.app.binary_path and "blender" in os.path.basename(bpy.app.binary_path).lower():
        command = [bpy.app.binary_path, "-b", "--factory-startup", "--python", script]
    else:                                   # bpy module from PyPI
        command = [sys.executable, script]
    result = subprocess.run(command + ["--", *arguments], capture_output=True, text=True)
    print(result.stdout[-1500:], result.stderr[-1500:])
    return result


def test_batch_measure_with_a_settings_file():
    folder = saved_case()
    settings = os.path.join(folder, "my", "settings.yaml")
    run_batch("batch_measure.py", os.path.join(folder, "scans"), "--settings", settings)
    assert {"reports/case.yaml", "reports/case.yaml.txt", "scans/measurements.csv"} <= set(tree(folder))
    with open(os.path.join(folder, "scans", "measurements.csv"), newline="", encoding="utf-8") as f:
        row, = csv.DictReader(f)
    blend = os.path.join(folder, "scans", "T0.blend")
    assert row["blend_path"] == blend and row["yaml"] == os.path.join(folder, "reports", "case.yaml")

    # the same files as the Export button
    batch = {name: open(os.path.join(folder, name)).read() for name in ("reports/case.yaml", "reports/case.yaml.txt")}
    with chosen(settings):
        bpy.ops.object.export_dental_measurements()
    for name, text in batch.items():
        now = open(os.path.join(folder, name)).read()
        assert without_time(now) == without_time(text), name


def without_time(text):
    return [line for line in text.splitlines() if "export" not in line.partition(":")[0]]


def test_batch_scripts_stop_at_a_mistake():
    folder = saved_case(settings="render_folder: x\n")
    before = tree(folder)
    for script in ("batch_measure.py", "batch_render.py"):
        result = run_batch(script, os.path.join(folder, "scans"), "--settings",
                           os.path.join(folder, "my", "settings.yaml"))
        assert "settings.yaml, line 1: render_folder must start with //" in result.stdout, script
    assert tree(folder) == before


run_tests(globals())
