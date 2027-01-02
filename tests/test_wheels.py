# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""blender_manifest.toml: its short texts, and the bundled Python wheels (PyYAML) it lists.

Blender installs only the wheel that matches its system and its Python
version, so each platform needs one wheel per Python version:
Blender 5.0 = Python 3.11 (cp311), Blender 5.1 and later = Python 3.13 (cp313).
No Blender needed.

Run from the repo root:  python -m pytest tests/test_wheels.py
"""
import os
import tomllib

PACKAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ortho_study_model")

PYTHON_TAGS = ["cp311", "cp313"]
# Manifest platform -> the end of the wheel's platform tag.
PLATFORM_TAGS = {"linux-x64": "manylinux_2_28_x86_64", "windows-x64": "win_amd64"}


def read_manifest():
    with open(os.path.join(PACKAGE, "blender_manifest.toml"), "rb") as f:
        return tomllib.load(f)


def test_the_short_texts_are_not_longer_than_blender_allows():
    """Blender's extension check refuses longer ones."""
    manifest = read_manifest()
    for text in (manifest["tagline"], *manifest["permissions"].values()):
        assert len(text) <= 64 and text[-1] != ".", text


def test_every_listed_wheel_is_in_the_package():
    for wheel in read_manifest()["wheels"]:
        assert os.path.isfile(os.path.join(PACKAGE, wheel)), wheel


def test_every_wheel_in_the_folder_is_listed():
    listed = {os.path.basename(w) for w in read_manifest()["wheels"]}
    found = {n for n in os.listdir(os.path.join(PACKAGE, "wheels")) if n.endswith(".whl")}
    assert found == listed


def test_each_platform_has_one_wheel_per_blender_python():
    manifest = read_manifest()
    names = [os.path.basename(w)[:-len(".whl")] for w in manifest["wheels"]]
    for platform in manifest["platforms"]:
        for python_tag in PYTHON_TAGS:
            matches = [n for n in names
                       if n.split("-")[-3] == python_tag
                       and n.split("-")[-1].endswith(PLATFORM_TAGS[platform])]
            assert len(matches) == 1, (platform, python_tag, matches)
