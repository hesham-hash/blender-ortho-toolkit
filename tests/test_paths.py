# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
import os

from core.paths import (by_folder, is_yaml_file, name_only, path_inside, without_folder,
                        written_files, yaml_file_in)


def test_folder_with_double_slashes():
    assert yaml_file_in("//..//results//", "T0_measurements.yaml") == "//..//results//T0_measurements.yaml"


def test_folder_with_trailing_separator():
    assert yaml_file_in("/data/case12/", "T0_measurements.yaml") == "/data/case12/T0_measurements.yaml"
    assert yaml_file_in("C:\\cases\\case12\\", "T0_measurements.yaml") == "C:\\cases\\case12\\T0_measurements.yaml"


def test_folder_without_trailing_separator():
    assert yaml_file_in("/data/case12", "x.yaml") == "/data/case12/x.yaml"


def test_folder_with_dots_in_its_name_is_still_a_folder():
    assert yaml_file_in("//cases/", "x.yaml") == "//cases/x.yaml"


def test_yaml_file_is_kept():
    assert yaml_file_in("/tmp/x.yaml", "T0_measurements.yaml") == "/tmp/x.yaml"
    assert yaml_file_in("//a/B.YML", "T0_measurements.yaml") == "//a/B.YML"


def test_is_yaml_file():
    assert is_yaml_file("a.yaml") and is_yaml_file("A.YAML") and is_yaml_file("a.yml")
    assert not is_yaml_file("//results//") and not is_yaml_file("/data/x.yaml.d")


# --- no folder names in outputs (they can identify a patient) ---------------
def test_name_only_takes_linux_windows_and_blender_paths():
    assert name_only("/data/Smith/T0.blend") == "T0.blend"
    assert name_only("//..\\Smith\\T0.blend") == "T0.blend"
    assert name_only("//T0.blend") == "T0.blend"
    assert name_only("T0.blend") == "T0.blend"


def test_without_folder_cleans_error_messages():
    assert without_folder('Cannot read file "/data/Smith/T0.blend": broken', "/data/Smith") == \
        'Cannot read file "T0.blend": broken'
    windows = "C:\\cases\\Smith"
    for text in ("C:\\cases\\Smith\\T0.blend", "C:\\\\cases\\\\Smith\\\\T0.blend",
                 "C:/cases/Smith/T0.blend"):
        assert without_folder(text, windows) == "T0.blend"
    assert without_folder("md / fl of /x", "/") == "md / fl of /x"      # nothing to leave out


def test_path_inside_shows_only_the_part_below_the_folder():
    assert path_inside(os.path.join("/data", "study", "c1", "a.yaml"),
                       os.path.join("/data", "study")) == "c1/a.yaml"
    assert path_inside("/data/Smith/a.yaml", "/data/study") == "a.yaml"
    assert path_inside("/data/study2/a.yaml", "/data/study") == "a.yaml"


# --- the files of the last export, for the panel ----------------------------
# Full paths built with os.path so these tests pass on Linux and Windows.
CASES = os.path.abspath("cases")
RESULTS = os.path.abspath("results")
PDF = os.path.join(CASES, "a_report.pdf")
YAML = os.path.join(RESULTS, "a_measurements.yaml")


def test_written_files_leaves_out_a_failed_pdf():
    assert written_files(PDF, YAML) == [PDF, YAML]
    assert written_files(PDF, YAML, pdf_failed=True) == [YAML]
    assert written_files(None, YAML) == [YAML]


def test_written_files_lists_the_extra_report_last():
    extra = os.path.join(RESULTS, "a_summary.txt")
    assert written_files(PDF, YAML, extra_files=[extra]) == [PDF, YAML, extra]


def test_written_files_gives_full_paths():
    relative = os.path.join("..", "results", "a_measurements.yaml")
    assert written_files(None, relative) == [os.path.abspath(relative)]


def test_by_folder():
    other = os.path.join(CASES, "a_measurements.yaml")
    assert by_folder([PDF, YAML]) == [
        (CASES, ["a_report.pdf"]), (RESULTS, ["a_measurements.yaml"])]
    assert by_folder([PDF, other]) == [(CASES, ["a_report.pdf", "a_measurements.yaml"])]
