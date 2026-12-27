# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/units.py. Warnings only, no values change.

Run from the repo root (Linux):  python -m pytest tests
"""
from core.units import model_size_problem, unit_problems, unit_settings_problem


def test_mm_unit_scale_is_fine():
    assert unit_settings_problem("METRIC", 0.001) == ""


def test_no_unit_system_is_not_flagged():
    assert unit_settings_problem("NONE", 1.0) == ""


def test_default_unit_scale_is_flagged():
    message = unit_settings_problem("METRIC", 1.0)
    assert "Unit Scale is 1" in message and "1000 mm" in message


def test_imperial_is_flagged():
    assert "Imperial" in unit_settings_problem("IMPERIAL", 1.0)


def test_typical_arch_width_is_fine():
    assert model_size_problem(45.0) == ""
    assert model_size_problem(None) == ""          # landmarks missing: nothing to check


def test_scan_in_metres_is_flagged():
    assert "0.045 units" in model_size_problem(0.045)


def test_scan_in_micrometres_is_flagged():
    assert model_size_problem(45000.0) != ""


def test_unit_problems_lists_both():
    assert len(unit_problems("METRIC", 1.0, 0.045)) == 2
    assert unit_problems("METRIC", 0.001, 45.0) == []
