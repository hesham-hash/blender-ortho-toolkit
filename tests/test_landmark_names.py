# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/landmark_names.py (fix 15, v0.5.0). Run: python -m pytest tests"""
from core.landmark_names import OLD_TO_NEW, new_name, old_name, renames_for


def test_examples():
    assert new_name("ur6m") == "UR6_mesial"
    assert new_name("ll3d") == "LL3_distal"
    assert new_name("lr1b") == "LR1_facial"
    assert new_name("ll2l") == "LL2_lingual"
    assert new_name("lr1o") == "LR1_incisal_tip"
    assert new_name("lr4o") == "curveofspee.right.1"
    assert new_name("ll5o") == "curveofspee.left.2"
    assert new_name("lr6o") == "curveofspee.right.3"


def test_other_landmarks_keep_their_names():
    for name in ("occlusalplane.anterior", "overjet.upper", "ur4.pmd", "pmbawr",
                 "palatalvault", "upperarchperimeter", "UR6_mesial"):
        assert new_name(name) == name


def test_round_trip_and_no_duplicates():
    assert len(set(OLD_TO_NEW.values())) == len(OLD_TO_NEW)
    for old, new in OLD_TO_NEW.items():
        assert old_name(new) == old


def test_renames_never_overwrite():
    # ur6m -> UR6_mesial is skipped because UR6_mesial already exists
    assert renames_for(["ur6m", "UR6_mesial", "ur6d", "Cube"]) == [("ur6d", "UR6_distal")]
