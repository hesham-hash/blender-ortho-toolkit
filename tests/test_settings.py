# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The settings file (core/settings.py): what it accepts, and that a mistake
always gives a message with the line. Run from the repo root:  python -m pytest tests
"""
import os

import pytest

from core.settings import SETTINGS, SettingsError, read_settings

ALL = """# my settings
render_folder: "//../renders"
measurements_folder: "/data/reports/"
measurements_file: "case.yaml"
full_path_in_reports: true
extra_report: my_report.py
canine_movement:
  methods: [along_raphe, rotation]
  canine_point: both
"""


def write(folder, text, encoding="utf-8"):
    path = folder / "settings.yaml"
    path.write_bytes(text.encode(encoding))
    return str(path)


def test_every_setting(tmp_path):
    (tmp_path / "my_report.py").write_text("")
    settings = read_settings(write(tmp_path, ALL))
    assert settings == {
        "render_folder": "//../renders", "measurements_folder": "/data/reports/",
        "measurements_file": "case.yaml", "full_path_in_reports": True,
        "extra_report": os.path.join(str(tmp_path), "my_report.py"),
        "canine_movement": {"methods": ("along_raphe", "rotation"), "canine_point": "both",
                            "rugae_line": "same_side", "rotation_points": "contact_points"}}
    assert list(settings) == list(SETTINGS)


def test_every_line_is_optional(tmp_path):
    assert read_settings(write(tmp_path, "render_folder: //renders")) == {"render_folder": "//renders"}
    assert read_settings(write(tmp_path, "")) == {}
    assert read_settings(write(tmp_path, "# only a comment\n")) == {}


def test_windows_folders_and_notepad(tmp_path):
    text = "render_folder: 'D:\\cases\\renders'\r\nmeasurements_folder: \"D:/cases\"\r\n"
    assert read_settings(write(tmp_path, text, "utf-8-sig")) == {
        "render_folder": "D:\\cases\\renders", "measurements_folder": "D:/cases"}
    assert read_settings(write(tmp_path, r"render_folder: '\\server\cases'")) == {
        "render_folder": r"\\server\cases"}


@pytest.mark.parametrize("text, line, words", [
    ("\nrender_foldr: //x", 2, "unknown setting 'render_foldr' (known: render_folder,"),
    ("render_folder: //x\nrender_folder: //y", 2, "render_folder is written twice"),
    ("render_folder: renders", 1, "must start with //"),
    ("render_folder: ~/renders", 1, "must start with //"),
    ("render_folder:", 1, "render_folder must be a text"),
    ("render_folder: 5", 1, "render_folder must be a text"),
    ("render_folder: \"D:\\new\"", 1, "hidden character"),            # \n = a new line
    ("render_folder: \"D:\\cases\"", 1, "use 'single quotes'"),       # \c: not YAML
    ("measurements_file: case", 1, "ends in .yaml"),
    ("canine_movement: along_raphe", 1, "canine_movement must have lines below it"),
    ("canine_movement:\n  methods: [best]", 1, "canine_movement has an unknown value 'best' in methods"),
    ("measurements_file: //x/case.yaml", 1, "without a folder"),
    ("# a\n# b\nfull_path_in_reports: maybe", 3, "must be true or false"),
    ("full_path_in_reports: 1", 1, "must be true or false"),
    ("extra_report: other.py", 1, "there is no other.py next to the settings file"),
    ("extra_report: ../other.py", 1, "name of a .py file"),
    ("extra_report: report.txt", 1, "name of a .py file"),
    ("- render_folder", 1, "name: value"),
    ("render_folder //x", 1, "name: value"),
    ("render_folder: [//x", 1, "settings.yaml, line"),
])
def test_a_mistake_names_the_line(tmp_path, text, line, words):
    with pytest.raises(SettingsError) as e:
        read_settings(write(tmp_path, text))
    assert f"settings.yaml, line {line}: " in str(e.value) or words == "settings.yaml, line"
    assert words in str(e.value), str(e.value)


def test_file_that_cannot_be_read(tmp_path):
    with pytest.raises(SettingsError, match="cannot read .*nothing.yaml"):
        read_settings(str(tmp_path / "nothing.yaml"))
    with pytest.raises(SettingsError, match="not a text file"):
        read_settings(write(tmp_path, "render_folder: \u00e9", "latin-1"))
    with pytest.raises(SettingsError, match="settings.yaml: "):
        read_settings(write(tmp_path, "render_folder: \x00"))


def test_settings_never_reach_the_measurements():
    # Where and what is written, never how it is measured or judged.
    # canine_movement only ticks methods of the toolkit, and the report names them.
    assert list(SETTINGS) == ["render_folder", "measurements_folder", "measurements_file",
                              "full_path_in_reports", "extra_report", "canine_movement"]
