# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: docs/validation.md still says what the toolkit does.
Calculates every number on the page again (scripts/validate_methods.py).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_validation_page.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from blender_harness import REPO, load_new, run_tests  # noqa: E402

sys.path.insert(0, os.path.join(REPO, "scripts"))
load_new()
import validate_methods as validate  # noqa: E402

RESULT = validate.run()
TOLERANCE = 0.005 + 1e-9            # another computer may round differently


def is_number(text):
    try:
        float(text)
        return True
    except ValueError:
        return False


def differences(old, new):
    """The cells of two pages that differ, as text."""
    old, new = validate.table_rows(old), validate.table_rows(new)
    if len(old) != len(new):
        return [f"{len(old)} rows on the page, {len(new)} now"]
    found = []
    for a, b in zip(old, new):
        same = len(a) == len(b) and all(
            abs(float(x) - float(y)) <= TOLERANCE if is_number(x) and is_number(y) else x == y
            for x, y in zip(a, b))
        if not same:
            found.append(f"page: {a}  now: {b}")
    return found


def test_the_page_agrees_with_the_toolkit():
    with open(validate.PAGE, encoding="utf-8") as f:
        page = f.read()
    now = validate.page(RESULT, "1.2.3", "2026-01-01")
    found = differences(page, now)
    assert not found, "\n".join(["Find out why, then run scripts/validate_methods.py:"] + found)
    # the words around the tables, without the version and date and the numbers in them
    words = [[line for line in text.splitlines() if not any(c.isdigit() for c in line)]
             for text in (page, now)]
    assert words[0] == words[1]


def test_a_wrong_number_is_noticed():
    now = validate.page(RESULT, "1.2.3", "2026-01-01")
    assert "| 2.964 |" in now
    assert len(differences(now.replace("| 2.964 |", "| 2.974 |", 1), now)) == 1


def test_within_the_agreed_limits():
    """0.05 mm and 0.1 degrees, for every superimposition and method."""
    for name, rows in RESULT["rows"].items():
        assert validate.largest(rows, "mm") < 0.05, name
        assert validate.largest(rows, "degrees") < 0.1, name
        for degrees, mm in RESULT["left_over"][name].values():
            assert degrees < 0.1 and mm < 0.05, name


run_tests(globals())
