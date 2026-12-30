# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
from core.canine_points import PALATAL_POINTS
from core.model.rugae_area import MOLAR_GROOVES, RUGAE_LANDMARKS
from core.superimposition_points import DESCRIPTIONS, points_needed, suggested_places

THREE = ["rugae.third.right.medial", "rugae.third.left.medial", "incisive_papilla"]


def test_an_area_needs_points_on_the_moving_model_only():
    assert set(points_needed("A")) == set(RUGAE_LANDMARKS)
    assert set(points_needed("B")) == set(RUGAE_LANDMARKS + MOLAR_GROOVES)
    assert points_needed("A", moving=False) == points_needed("B", moving=False) == []


def test_ticked_points_are_needed_on_both_models():
    assert points_needed("POINTS", THREE) == points_needed("POINTS", THREE, moving=False) == THREE
    assert points_needed("A", THREE, moving=False) == []                 # ticked but not used
    assert points_needed("A", THREE, True, moving=False) == THREE
    assert set(points_needed("A", THREE, True)) == set(RUGAE_LANDMARKS) | set(THREE)


def test_the_other_choices_need_no_points():
    assert points_needed("MANUAL", THREE) == points_needed("NONE", THREE, True) == []


def test_every_point_has_a_suggested_place_on_its_own_side():
    places = suggested_places()
    assert set(places) == set(DESCRIPTIONS)
    assert set(PALATAL_POINTS) | set(MOLAR_GROOVES) <= set(places)
    for name, (x, _, _) in places.items():
        if "right" in name or name.startswith("UR"):
            assert x > 0, name
        if "left" in name or name.startswith("UL"):
            assert x < 0, name


def test_the_grooves_are_suggested_behind_the_rugae():
    """Otherwise area B can't be made before the points are moved."""
    places = suggested_places((0, 30, 0), (25, -5, 0), (-25, -5, 0))
    for side, groove in (("right", "UR6_lingual_groove"), ("left", "UL6_lingual_groove")):
        assert places[groove][1] < places[f"rugae.third.{side}.medial"][1] - 5
