# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The user manual (docs/) has no broken links and a page for every tool
panel. Run from the repo root:  python -m pytest tests
"""
import os
import re

from core.model.canine_movement import METHODS

DOCS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
LINK = re.compile(r"\]\(([^)#\s]+)(#[^)]*)?\)")


def pages():
    for root, _, files in os.walk(DOCS):
        for name in files:
            if name.endswith(".md"):
                yield os.path.join(root, name)


def test_relative_links_point_to_existing_pages():
    broken = []
    for page in pages():
        for target, _ in LINK.findall(open(page, encoding="utf-8").read()):
            if target.startswith("http"):
                continue
            if not os.path.exists(os.path.join(os.path.dirname(page), target)):
                broken.append(f"{os.path.relpath(page, DOCS)} -> {target}")
    assert not broken, broken


def test_every_tool_in_the_sidebar_order_has_a_page():
    # the panel order table in blender/ui.py names every tool
    text = open(os.path.join(DOCS, "..", "ortho_study_model", "blender", "ui.py")).read()
    tools = re.findall(r'^\s+"(\w+)": \d+,', text, re.MULTILINE)
    assert tools
    missing = [t for t in tools if not os.path.exists(os.path.join(DOCS, t + ".md"))]
    assert not missing, missing


def test_every_canine_movement_method_is_in_the_manual():
    text = {name: open(os.path.join(DOCS, name + ".md"), encoding="utf-8").read()
            for name in ("case", "validation", "preferences")}
    for name, method in METHODS.items():
        assert method.label in text["case"], method.label
        assert method.label in text["validation"], method.label
        assert f"`{name}`" in text["preferences"], name
