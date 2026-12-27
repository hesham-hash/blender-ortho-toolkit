# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""PYTEST (core, no Blender): core/render_views.py.

Run from the repo root (Linux):  python -m pytest tests/test_render_views.py
"""
from core.render_views import CAMERAS, view_prop_name


def test_prop_name_examples():
    assert view_prop_name("frontal.png") == "dental_view_frontal_png"
    assert view_prop_name("right-side.png") == "dental_view_right_side_png"


def test_five_main_views():
    assert list(CAMERAS) == [
        "frontal.png", "rightside.png", "leftside.png", "upper.png", "lower.png",
    ]


def test_every_view_shows_its_own_three_lights():
    for config in CAMERAS.values():
        view = config["camera"].split("_")[1]
        for kind in ("key", "fill", "back"):
            assert f"Light_{view}_{kind}" in config["visible_objects"]


def test_prop_names_are_unique():
    names = [view_prop_name(f) for f in CAMERAS]
    assert len(set(names)) == len(names)


# --- Fix 12 (v0.5.0): image shape and camera margin ----------------------------
def test_resolution_for_aspect_keeps_width():
    from core.render_views import resolution_for_aspect
    assert resolution_for_aspect(1920, 1080, "SCENE") == (1920, 1080)
    assert resolution_for_aspect(1920, 1080, "3:2") == (1920, 1280)
    assert resolution_for_aspect(1920, 1080, "4:3") == (1920, 1440)
    assert resolution_for_aspect(1920, 1080, "1:1") == (1920, 1920)


def test_resolution_for_custom_aspect():
    # v0.12.1: ratio typed by hand (width : height)
    import pytest
    from core.render_views import resolution_for_aspect
    assert resolution_for_aspect(1920, 1080, "CUSTOM", (5, 4)) == (1920, 1536)
    assert resolution_for_aspect(1920, 1080, "CUSTOM", (3, 2)) == \
        resolution_for_aspect(1920, 1080, "3:2")
    assert resolution_for_aspect(1000, 1080, "CUSTOM", (1, 2.5)) == (1000, 2500)
    with pytest.raises(ValueError):
        resolution_for_aspect(1920, 1080, "CUSTOM", (0, 2))


def test_expand_about_centre():
    from core.render_views import expand_about_centre
    pts = [(0, 0, 0), (10, 20, 0)]
    assert expand_about_centre(pts, 10) == [(-0.5, -1.0, 0.0), (10.5, 21.0, 0.0)]
    assert expand_about_centre(pts, 0) == [(0.0, 0.0, 0.0), (10.0, 20.0, 0.0)]


def test_ortho_fit():
    from core.render_views import ortho_fit
    pts = [(-40, -30), (40, 30)]                       # 80 x 60
    assert ortho_fit(pts, 300, 200) == (0, 0, 90.0)     # height 60 needs width 90
    assert ortho_fit(pts, 400, 200) == (0, 0, 120.0)
    assert ortho_fit(pts, 200, 200) == (0, 0, 80.0)
    assert ortho_fit([(10, 0), (30, 10)], 200, 400) == (20, 5, 40.0)   # tall picture
