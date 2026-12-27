# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for the helpers of scripts/release.py and the
summary parsing of scripts/run_tests.py. No Blender.

Run from the repo root:  python -m pytest tests
"""
import os
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

import release  # noqa: E402
import run_tests  # noqa: E402


def test_version_must_be_three_numbers():
    assert release.parse_version("0.10.2") == (0, 10, 2)
    assert release.parse_version("0.10.0") > release.parse_version("0.9.9")
    with pytest.raises(release.ReleaseError):
        release.parse_version("v0.6")


def test_changelog_in_progress_section_gets_the_date(tmp_path, monkeypatch):
    path = tmp_path / "CHANGELOG.md"
    path.write_text("# Changelog\n\n## v0.6.0 (in progress)\n\n- x\n\n## v0.5.0 (old)\n")
    monkeypatch.setattr(release, "CHANGELOG", str(path))
    assert release.update_changelog("0.6.0", "2026-12-16") is True
    assert path.read_text() == "# Changelog\n\n## v0.6.0 (2026-12-16)\n\n- x\n\n## v0.5.0 (old)\n"


def test_changelog_without_section_gets_one_to_fill_in(tmp_path, monkeypatch):
    path = tmp_path / "CHANGELOG.md"
    path.write_text("# Changelog\n\n## v0.5.0 (old)\n")
    monkeypatch.setattr(release, "CHANGELOG", str(path))
    assert release.update_changelog("0.6.0", "2026-12-16") is False
    assert "## v0.6.0 (2026-12-16)\n\n- (describe" in path.read_text()
    assert path.read_text().index("v0.6.0") < path.read_text().index("v0.5.0")


def test_manifest_version_is_replaced_only_on_the_version_line(tmp_path, monkeypatch):
    path = tmp_path / "blender_manifest.toml"
    path.write_text('schema_version = "1.0.0"\nversion = "0.5.0"\nblender_version_min = "5.0.0"\n')
    monkeypatch.setattr(release, "MANIFEST", str(path))
    release.set_manifest_version("0.6.0")
    assert release.current_version() == "0.6.0"
    assert 'schema_version = "1.0.0"' in path.read_text()
    assert 'blender_version_min = "5.0.0"' in path.read_text()


def test_zip_leaves_out_caches(tmp_path):
    folder = tmp_path / "pkg"
    (folder / "core" / "__pycache__").mkdir(parents=True)
    (folder / "core" / "a.py").write_text("x")
    (folder / "core" / "__pycache__" / "a.cpython-311.pyc").write_text("x")
    (folder / "b.pyc").write_text("x")
    zip_path = tmp_path / "out.zip"
    count = release.zip_folder(str(folder), str(zip_path), "top/", release.ALWAYS_EXCLUDE)
    assert count == 1
    assert zipfile.ZipFile(zip_path).namelist() == ["top/core/a.py"]


def test_zip_leaves_out_the_git_history_and_adds_the_licence(tmp_path):
    folder = tmp_path / "pkg"
    (folder / ".git").mkdir(parents=True)
    (folder / ".git" / "config").write_text("x")
    (folder / "a.py").write_text("x")
    licence = tmp_path / "LICENSE"
    licence.write_text("x")
    zip_path = tmp_path / "out.zip"
    assert release.zip_folder(str(folder), str(zip_path), "", release.ALWAYS_EXCLUDE,
                              extra=[str(licence)]) == 2
    assert zipfile.ZipFile(zip_path).namelist() == ["a.py", "LICENSE"]


def test_licence_files_for_the_install_zip_exist():
    for name in release.LICENCE_FILES:
        assert os.path.isfile(os.path.join(release.REPO, name)), name


def test_citation_gets_the_version_and_date(tmp_path, monkeypatch):
    path = tmp_path / "CITATION.cff"
    path.write_text("cff-version: 1.2.0\nversion: 0.5.0\ndate-released: 2026-01-01\n")
    monkeypatch.setattr(release, "CITATION", str(path))
    release.set_citation("0.6.0", "2026-12-16")
    assert path.read_text() == "cff-version: 1.2.0\nversion: 0.6.0\ndate-released: 2026-12-16\n"


def test_blanks_are_found_but_not_ordinary_brackets():
    assert release.BLANK.search("name: [" + "[FULL_NAME]]")   # split: this file has no blank
    assert release.BLANK.search("5 mm [" + "[CONFIRM: source]]")
    assert not release.BLANK.search("[[0, 1], [2, 3]] and [[label](page.md)]")


def test_install_zip_excludes_follow_the_manifest():
    assert "__pycache__/" in release.manifest_excludes()


def test_run_tests_reads_pytest_and_blender_summaries():
    assert run_tests.count_pytest("...\n68 passed, 1 failed, 1 error in 0.3s\n") == (68, 2)
    assert run_tests.count_pytest("70 passed in 0.33s") == (70, 0)
    assert run_tests.count_harness("PASS  a\nFAIL  b\n\n1 passed, 1 failed\n") == (1, 1)
