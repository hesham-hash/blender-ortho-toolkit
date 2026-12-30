# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The files a public, citable version needs: licence lines in every
Python file, a citation file, working links in the top-level pages, and a
third-party list that matches the bundled wheels. No Blender.

Run from the repo root:  python -m pytest tests
"""
import os
import re

import yaml

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
LICENCE_LINE = "# SPDX-License-Identifier: GPL-3.0-or-later"
LINK = re.compile(r"\]\(([^)#\s]+)(#[^)]*)?\)")


def read(*parts):
    with open(os.path.join(REPO, *parts), encoding="utf-8") as f:
        return f.read()


def python_files():
    for folder in ("ortho_study_model", "scripts", "tests"):
        for root, _, files in os.walk(os.path.join(REPO, folder)):
            for name in files:
                if name.endswith(".py"):
                    yield os.path.join(root, name)


def test_every_python_file_names_the_licence():
    without = []
    for path in python_files():
        lines = open(path, encoding="utf-8").read().splitlines()[:2]
        if len(lines) < 2 or not lines[0].startswith("# SPDX-FileCopyrightText: ") \
                or lines[1] != LICENCE_LINE:
            without.append(os.path.relpath(path, REPO))
    assert not without, without


def test_licence_is_the_same_everywhere():
    assert "GNU GENERAL PUBLIC LICENSE" in read("LICENSE")[:200]
    assert '"SPDX:GPL-3.0-or-later"' in read("ortho_study_model", "blender_manifest.toml")
    assert yaml.safe_load(read("CITATION.cff"))["license"] == "GPL-3.0-or-later"


def test_citation_file_has_what_github_and_zenodo_read_and_no_email():
    citation = yaml.safe_load(read("CITATION.cff"))
    for key in ("cff-version", "message", "title", "abstract", "type", "version",
                "date-released", "license", "repository-code", "keywords", "doi"):
        assert citation.get(key), key
    assert citation["authors"]
    for author in citation["authors"]:
        assert author["family-names"] and author["given-names"]
        assert "email" not in author


def test_links_in_the_top_level_pages_work():
    broken = []
    for page in ("README.md", "CONTRIBUTING.md", "CHANGELOG.md", "THIRD_PARTY.md", "AI_USAGE.md"):
        for target, _ in LINK.findall(read(page)):
            if not target.startswith("http") and not os.path.exists(os.path.join(REPO, target)):
                broken.append(f"{page} -> {target}")
    assert not broken, broken


def test_third_party_list_matches_the_bundled_wheels():
    text = read("THIRD_PARTY.md").lower()
    for name in os.listdir(os.path.join(REPO, "ortho_study_model", "wheels")):
        if name.endswith(".whl"):
            package, version = name.split("-")[:2]
            assert re.search(rf"\| {package} \| {re.escape(version)} \|", text), name


def test_every_analysis_is_on_the_methods_page():
    text = read("docs", "methods.md").lower()
    for name in os.listdir(os.path.join(REPO, "ortho_study_model", "core", "analyses")):
        source = read("ortho_study_model", "core", "analyses", name) if name.endswith(".py") else ""
        if "def calculate(v):" in source:
            assert "docs/methods.md" in source, name
    for number in re.findall(r"\[(\d+)\]", text):
        assert re.search(rf"^{number}\. ", text, re.MULTILINE), f"reference {number}"
