# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/landmark_setup.py (default landmarks for a new case, v0.12.1).

Run from the repo root:  python -m pytest tests/test_landmark_setup.py
"""
import math

import pytest
from mathutils import Vector

from core import arch_form
from core import landmark_setup as ls
from core import measurements as m
from core.analyses import lundstrom
from core.analyses.shared import CROWN_POINTS


class EverythingSource:
    """Every landmark and curve exists; remembers which names were read."""

    def __init__(self):
        self.points, self.curves = set(), set()

    def location(self, name):
        self.points.add(name)
        return Vector((len(name), len(name) % 7, 1.0))     # any non-degenerate value

    def curve_edges(self, name):
        self.curves.add(name)
        return [(Vector((0, 0, 0)), Vector((1, 0, 0)))]


def test_every_landmark_the_measurements_read_is_set_up():
    source = EverythingSource()
    _, errors = m.gather_measurements(source)
    assert errors == []
    names = {name for name, _, _, _ in ls.default_landmarks()}
    names |= {name for name, _, _, _ in ls.contact_point_specs()}      # v0.12.1, added last
    curves = {name for name, _, _, _ in ls.default_curves()}
    assert source.points - {"occlusalplane.superior"} <= names
    assert "occlusalplane.superior" in names                 # used by Align
    assert source.curves == curves


def test_names_are_unique_and_jaws_known():
    items = ls.default_landmarks()
    names = [name for name, _, _, _ in items]
    assert len(names) == len(set(names))
    assert {jaw for _, jaw, _, _ in items} == {"upper", "lower"}
    assert all(text for _, _, text, _ in items)


def test_right_is_plus_x_and_left_minus_x():
    points = {name: pos for name, _, _, pos in ls.default_landmarks()}
    for q in ("UR", "LR"):
        for n in range(1, 7):
            assert points[f"{q}{n}_mesial"][0] > 0 and points[f"{q}{n}_distal"][0] > 0
    for q in ("UL", "LL"):
        for n in range(1, 7):
            assert points[f"{q}{n}_mesial"][0] < 0 and points[f"{q}{n}_distal"][0] < 0
    assert points["curveofspee.right.1"][0] > 0 > points["curveofspee.left.1"][0]


def test_upper_above_lower_and_lower_behind_upper():
    points = {name: pos for name, _, _, pos in ls.default_landmarks()}
    assert points["UR1_mesial"][2] > 0 > points["LR1_mesial"][2]
    assert points["UR1_mesial"][1] > points["LR1_mesial"][1]


def test_existing_occlusal_plane_points_are_kept_and_size_the_arch():
    a, r, l = (0.0, 30.0, 0.0), (26.0, 2.0, 0.0), (-26.0, 2.0, 0.0)
    points = {name: pos for name, _, _, pos in ls.default_landmarks(a, r, l)}
    assert points["occlusalplane.anterior"] == a
    assert points["occlusalplane.right.posterior"] == r
    # the incisor contact starts at the anterior point
    assert abs(points["UR1_mesial"][1] - 30.0) < 0.1
    # a wider arch puts the molars further out
    wide = {name: pos for name, _, _, pos in
            ls.default_landmarks(a, (32.0, 2.0, 0.0), (-32.0, 2.0, 0.0))}
    assert wide["UR6_distal"][0] > points["UR6_distal"][0]


def test_contact_points_are_one_tooth_width_apart_along_the_arch():
    y_front, c = arch_form.fit_arch((0, 20, 0), (25, -8, 0), (-25, -8, 0))
    assert y_front == 20 and math.isclose(c, 28 / 625)
    # arc length 10 mm along y = 20 - c x^2, checked with a fine polyline
    x, y = arch_form.point_at_arc_length(y_front, c, 10.0, +1)
    xs = [x * i / 2000 for i in range(2001)]
    length = sum(math.hypot(xs[i + 1] - xs[i], c * (xs[i] ** 2 - xs[i + 1] ** 2))
                 for i in range(2000))
    assert abs(length - 10.0) < 0.01
    assert arch_form.point_at_arc_length(y_front, c, 10.0, -1) == (-x, y)


def test_bad_occlusal_plane_points_are_refused():
    with pytest.raises(ValueError):
        arch_form.fit_arch((0, 0, 0), (25, 5, 0), (-25, 5, 0))       # posterior in front


def test_curves_run_from_right_molar_to_left_molar():
    for name, jaw, _, pts in ls.default_curves():
        assert len(pts) == 5                       # five control points
        assert pts[0][0] > 0 > pts[-1][0]


def test_every_point_has_exactly_one_collection():
    from collections import Counter
    counts = Counter(n for _, _, names in ls.GROUPS for n in names)
    assert all(c == 1 for c in counts.values()), [n for n, c in counts.items() if c > 1]
    all_names = ({n for n, _, _, _ in ls.default_landmarks()} | {n for n, _, _, _ in ls.default_curves()}
                 | {n for n, _, _, _ in ls.contact_point_specs()})
    assert set(counts) == all_names


def test_collections_are_under_the_right_jaw():
    jaws = {name: jaw for name, jaw, _, _ in
            ls.default_landmarks() + ls.default_curves() + ls.contact_point_specs()}
    for collection, parent, names in ls.GROUPS:
        jaw_collection = parent or collection
        if jaw_collection in ("Upper", "Lower"):
            assert all(jaws[n] == jaw_collection.lower() for n in names), collection


def test_collection_names():
    assert [(c, p) for c, p, _ in ls.GROUPS] == [
        ("Occlusal Plane", None), ("Upper Teeth", "Upper"), ("Korkhaus Upper", "Upper"),
        ("Ashley Howe", "Upper"), ("Pont", "Upper"), ("Upper", None),
        ("Lower Teeth", "Lower"), ("curveofspee", "Lower"), ("Korkhaus Lower", "Lower"),
        ("Lower", None), ("overjet", None),
        ("Lundstrom Upper", "Upper"), ("Lundstrom Lower", "Lower")]


def test_walks_cover_every_point_once():
    align, measure = ls.walk_names("ALIGN"), ls.walk_names("MEASURE")
    everything = ({n for n, _, _, _ in ls.default_landmarks()} | {n for n, _, _, _ in ls.default_curves()}
                  | {n for n, _, _, _ in ls.contact_point_specs()})
    assert len(align + measure) == len(set(align + measure))
    assert set(align + measure) == everything


def test_align_walk_goes_right_to_left():
    assert ls.walk_names("ALIGN") == ["occlusalplane.right.posterior", "occlusalplane.anterior",
                                      "occlusalplane.left.posterior", "occlusalplane.superior"]


def test_measurement_walk_follows_the_arch():
    walk = ls.walk_names("MEASURE")
    # the points of the crown (canine retraction, tooth position) come between the contacts
    k = walk.index("UR3_distal")
    assert walk[k:k + 7] == ["UR3_distal", "UR3_distal_marginal_ridge", "UR3_cusp_tip", "UR3_facial",
                             "UR3_cervical_midpoint", "UR3_mesial_marginal_ridge", "UR3_mesial"]
    k = walk.index("UL6_mesial")
    assert walk[k:k + 3] == ["UL6_mesial", "UL6_mesiobuccal_cusp", "UL6_facial"]
    walk = [name for name in walk if name not in CROWN_POINTS]
    upper = walk[:walk.index("upperarchperimeter") + 1]
    assert upper[:3] == ["UR6_distal", "posteriorarchwidth.right", "UR6_mesial"]
    # around the upper first premolars; the left side is the mirror image
    assert upper[4:12] == ["UR5_mesial", "ur4.pmd", "UR4_distal", "ur4.mpv",
                           "upper.anteriorarchlength.right", "UR4_mesial", "pmbawr", "UR3_distal"]
    k = upper.index("UL3_distal")
    assert upper[k:k + 8] == ["UL3_distal", "pmbawl", "UL4_mesial", "upper.anteriorarchlength.left",
                              "ul4.mpv", "UL4_distal", "ul4.pmd", "UL5_mesial"]
    i = upper.index("upper.anteriorarchlength.anterior")
    assert upper[i - 1:i + 2] == ["UR1_mesial", "upper.anteriorarchlength.anterior", "UL1_mesial"]
    assert upper[-3:] == ["UL6_distal", "palatalvault", "upperarchperimeter"]
    lower = walk[len(upper):walk.index("lowerarchperimeter") + 1]
    assert lower[0] == "LR6_distal" and lower[-2:] == ["LL6_distal", "lowerarchperimeter"]
    r, l = lower.index("LR4_mesial"), lower.index("LL3_distal")       # between 4 and 3
    assert lower[r:r + 3] == ["LR4_mesial", "lower.anteriorarchlength.right", "LR3_distal"]
    assert lower[l:l + 3] == ["LL3_distal", "lower.anteriorarchlength.left", "LL4_mesial"]
    j = lower.index("LR1_distal")
    assert lower[j:j + 5] == ["LR1_distal", "LR1_facial", "LR1_lingual", "LR1_incisal_tip",
                              "LR1_mesial"]
    assert walk[-14:] == lundstrom.contact_names("upper") + lundstrom.contact_names("lower")   # v0.12.1: last
    walk = walk[:-14]
    assert walk[-9:] == ["curveofspee.right.3", "curveofspee.right.2", "curveofspee.right.1",
                         "curveofspee.left.1", "curveofspee.left.2", "curveofspee.left.3",
                         "overjet.upper", "overjet.lower", "overbite.lower"]


def test_default_points_start_at_the_defined_places():
    pts = {n: p for n, _, _, p in ls.default_landmarks()}
    # upper anterior arch length ends: middle of UR4 (between its two contacts)
    ur4 = (pts["UR4_mesial"][1] + pts["UR4_distal"][1]) / 2
    assert abs(pts["upper.anteriorarchlength.right"][1] - ur4) < 0.5
    # lower: at the distal of LR4
    assert abs(pts["lower.anteriorarchlength.right"][1] - pts["LR4_distal"][1]) < 1e-9
    # MPV (distal pit of 4) is behind the PMD (cusp tip, middle of 4)
    assert pts["ur4.mpv"][1] < pts["ur4.pmd"][1]


# --- Lundström contact points (v0.12.1) ----------------------------------------
def test_contact_points_start_between_the_tooth_points():
    pts = {n: p for n, _, _, p in ls.default_landmarks()}
    items, missing = ls.contact_points(pts)
    assert missing == []
    got = {name: pos for name, _, _, pos in items}
    assert list(got) == lundstrom.contact_names("upper") + lundstrom.contact_names("lower")
    def mid(a, b):
        return tuple((x + y) / 2 for x, y in zip(pts[a], pts[b]))
    assert got["upper.contact.r5r4"] == mid("UR5_mesial", "UR4_distal")
    assert got["upper.contact.midline"] == mid("UR1_mesial", "UL1_mesial")
    assert got["lower.contact.l2l3"] == mid("LL2_distal", "LL3_mesial")
    assert got["upper.contact.r6distal"] == pts["UR6_distal"]       # one tooth point
    assert got["lower.contact.l6distal"] == pts["LL6_distal"]


def test_contact_points_list_the_missing_tooth_points():
    pts = {n: p for n, _, _, p in ls.default_landmarks()}
    del pts["UR4_distal"], pts["LL6_distal"]
    items, missing = ls.contact_points(pts)
    assert missing == ["LL6_distal", "UR4_distal"]
    names = {name for name, _, _, _ in items}
    assert "upper.contact.r5r4" not in names and "lower.contact.l6distal" not in names
    assert len(names) == 12


def test_segments_run_between_consecutive_contact_points():
    ends = lundstrom.segment_ends("lower")
    assert ends[0] == ("S1", ("lower.contact.r6distal", "lower.contact.r5r4"))
    assert ends[3] == ("S4", ("lower.contact.midline", "lower.contact.l2l3"))
    assert ends[5] == ("S6", ("lower.contact.l4l5", "lower.contact.l6distal"))


def test_segment_teeth_lie_between_its_contact_points():
    starts = {p.name: p.between for p in lundstrom.POINTS if p.between}
    for (_, teeth), (_, (start, end)) in zip(lundstrom.SEGMENTS, lundstrom.segment_ends("upper")):
        assert starts[start][-1].startswith("U" + teeth[0]) and starts[end][0].startswith("U" + teeth[1])
