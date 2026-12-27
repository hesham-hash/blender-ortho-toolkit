# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""PYTEST (core, no Blender): core/render_setup.py, the standard render
cameras and lights (v0.12.1).

Run from the repo root (Linux):  python -m pytest tests/test_render_setup.py
"""
import math

from core.render_setup import (
    CAMERA_COLLECTION,
    PARENT_COLLECTION,
    CAMERA_SETTINGS,
    LIGHT_SETTINGS,
    RESOLUTION,
    STANDARD_CAMERAS,
    STANDARD_LIGHTS,
    light_collection,
    missing_names,
    standard_collections,
    standard_names,
)
from core.analysis_photos import VIEWS
from core.render_views import CAMERAS


def test_every_camera_and_light_the_render_views_use_is_standard():
    names = set(standard_names())
    for config in [*CAMERAS.values(), *VIEWS.values()]:
        assert config["camera"] in names
        for obj in config["visible_objects"]:
            if obj.startswith("Light_"):
                assert obj in names


def test_six_cameras_eighteen_lights_no_duplicates():
    assert len(STANDARD_CAMERAS) == 6 and len(STANDARD_LIGHTS) == 18
    assert len(set(standard_names())) == 24


def test_back_view_is_the_frontal_view_turned_half_around():
    # behind the model, looking forward, with the same three lights around it
    cams = {name: (loc, rot) for name, loc, rot in STANDARD_CAMERAS}
    assert cams["Camera_Back"] == ((0.0, -100.0, 0.0), (1.570796, 0.0, 0.0))
    lights = {name: (loc, rot, w) for name, loc, rot, w in STANDARD_LIGHTS}
    for kind in ("key", "fill", "back"):
        (x, y, z), rot, watts = lights[f"Light_Frontal_{kind}"]
        (bx, by, bz), back_rot, back_watts = lights[f"Light_Back_{kind}"]
        assert (bx, by, bz) == (-x, -y, z) and back_watts == watts
        assert back_rot[:2] == rot[:2]
        turn = (back_rot[2] - rot[2]) % (2 * math.pi)
        assert math.isclose(turn, math.pi, abs_tol=1e-5), kind


def test_values_copied_from_the_reference_scene():
    # spot checks against the values exported from the reference scene
    cams = {name: (loc, rot) for name, loc, rot in STANDARD_CAMERAS}
    assert cams["Camera_Frontal"] == ((0.0, 100.0, 0.0), (1.570796, 0.0, 3.141593))
    # by design: exactly -pi (reference scene: -3.141584)
    assert cams["Camera_Lower"] == ((0.0, 0.0, 100.0), (0.0, 0.0, -math.pi))
    lights = {name: (loc, rot, w) for name, loc, rot, w in STANDARD_LIGHTS}
    assert lights["Light_Frontal_key"] == (
        (73.461166, 115.770844, 74.537186), (1.064352, 0.0, 2.55359), 289590.84375)
    assert lights["Light_Lower_back"][2] == 231672.578125
    assert CAMERA_SETTINGS["type"] == "ORTHO" and CAMERA_SETTINGS["ortho_scale"] == 100.0
    assert LIGHT_SETTINGS["type"] == "AREA" and LIGHT_SETTINGS["size"] == 100.0
    assert RESOLUTION == (1700, 1500)


def test_cameras_are_100_mm_from_the_centre():
    for _, loc, _ in STANDARD_CAMERAS:
        assert math.isclose(math.dist(loc, (0, 0, 0)), 100.0)


def test_collections():
    assert CAMERA_COLLECTION == "Cameras"
    assert light_collection("Light_Frontal_key") == "Frontal light"
    assert light_collection("Light_Lower_back") == "Lower light"
    assert PARENT_COLLECTION == "Cameras and Lights"
    assert standard_collections() == ["Cameras", "Frontal light", "Right light",
                                      "Left light", "Upper light", "Lower light", "Back light"]


def test_missing_names_keeps_table_order():
    assert missing_names(standard_names()) == []
    assert missing_names([]) == standard_names()
    assert missing_names([n for n in standard_names() if n != "Light_Left_fill"]) == ["Light_Left_fill"]
