# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/overlay.py: lines and values the viewport
overlay draws. Run from the repo root (Linux):  python -m pytest tests
"""
import random

from mathutils import Vector

from core import measurements as m
from core.batch import flatten
from core.overlay import overlay_lines
from test_measurements import PLANE, DictSource, curve_of_spee_right


class RandomSource:
    """Every landmark exists, at a random place (seeded)."""

    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.points = {}

    def location(self, name):
        if name not in self.points:
            self.points[name] = Vector([self.rng.uniform(-30, 30) for _ in range(3)])
        return self.points[name].copy()

    def curve_edges(self, name):
        return [(Vector((0, 0, 0)), Vector((1, 0, 0)))]


def test_every_line_is_as_long_as_its_value():
    for seed in range(20):
        lines = overlay_lines(RandomSource(seed))
        assert len(lines) == 48 + 12                  # every report value (+ Lundström, v0.12.1)
        for label, segments, value in lines:
            drawn = sum((end - start).length for start, end in segments)
            assert abs(drawn - abs(value)) < 1e-3, (seed, label)


def test_values_are_the_report_values():
    source = RandomSource(7)
    report = flatten(m.gather_measurements(source)[0])
    values = sorted(round(v, 6) for _, _, v in overlay_lines(source))
    expected = sorted(round(v, 6) for k, v in report.items() if isinstance(v, float))
    assert values == expected


def test_overjet_line_is_front_back_only():
    src = DictSource({"overjet.upper": (1, 5.25, 1), "overjet.lower": (0, 2.0, -1)})
    (label, [(start, end)], value), = [line for line in overlay_lines(src) if "overjet" in line[0]]
    assert label == "overjet" and value == 3.25
    assert tuple(start) == (0, 2.0, -1) and tuple(end) == (0, 5.25, -1)


def test_curve_of_spee_line_goes_from_deepest_cusp_to_plane():
    src = DictSource(dict(PLANE, lr4o=(10, 0, -1), lr5o=(12, -5, -2), lr6o=(15, -10, -0.5)))
    (label, [(start, end)], value), = overlay_lines(src, {"spee_right"})
    assert label == "curve of Spee right"
    assert value == 2.0
    assert tuple(start) == (12, -5, -2) and tuple(end) == (12, -5, 0)


def test_missing_landmarks_draw_nothing():
    assert overlay_lines(DictSource({})) == []


# --- Groups (v0.9.0) ----------------------------------------------------------
def test_every_measurement_is_in_exactly_one_known_group():
    from core.overlay import GROUPS, _entries
    seen = [m.group for m in _entries()]
    assert set(seen) == set(GROUPS) - {"symmetry"}          # a grid, not a measurement
    assert len(seen) == 48 + 12


def test_groups_filter_the_lines():
    from core.overlay import GROUPS
    source = RandomSource(3)
    every = overlay_lines(source)
    parts = {g: overlay_lines(source, {g}) for g in GROUPS}
    assert sum(len(p) for p in parts.values()) == len(every)
    assert {label for label, *_ in parts["occlusion"]} == {"overjet", "overbite"}
    assert [label for label, *_ in parts["spee_right"]] == ["curve of Spee right"]
    assert [label for label, *_ in parts["spee_left"]] == ["curve of Spee left"]
    assert len(parts["upper_teeth"]) == 12 and len(parts["lower_teeth"]) == 12 + 4 + 1
    assert [label for label, *_ in parts["upper_perimeter"]] == ["upper Space available"]
    assert [label for label, *_ in parts["lower_perimeter"]] == ["lower Space available"]
    assert [label for label, *_ in parts["upper_segments"]] == [f"upper S{k}" for k in range(1, 7)]
    assert [label for label, *_ in parts["lower_segments"]] == [f"lower S{k}" for k in range(1, 7)]
    assert overlay_lines(source, set()) == []


def test_arch_perimeter_draws_every_edge_of_the_curve():
    # v0.9.1: the curve's edges, whose lengths add up to Space available.
    points = [(0, 0, 0), (3, 4, 0), (8, 4, 0), (8, 10, 0)]
    src = DictSource({}, curves={"lowerarchperimeter": points})
    (label, segments, value), = overlay_lines(src, {"lower_perimeter"})
    assert label == "lower Space available" and value == 5 + 5 + 6
    assert [(tuple(a), tuple(b)) for a, b in segments] == [
        ((0, 0, 0), (3, 4, 0)), ((3, 4, 0), (8, 4, 0)), ((8, 4, 0), (8, 10, 0))]
    from core.overlay import label_anchor
    assert tuple(label_anchor(segments)) == (5.5, 4, 0)        # middle of the middle edge


# --- Guides (v0.12.1): what a value is measured from --------------------------
from core.overlay import dashes, guide_lines, smooth_curve  # noqa: E402

SPEE_RIGHT = dict(PLANE, lr4o=(10, 0, -1), lr5o=(12, -5, -2), lr6o=(15, -10, -0.5))


def _on(point, segments, tol=1e-6):
    """True if `point` is an end of one of the segments."""
    return any((Vector(point) - p).length < tol for s in segments for p in s)


def test_spee_curve_goes_posterior_through_3_2_1_to_anterior():
    src = DictSource(SPEE_RIGHT)
    guides = guide_lines(src, {"spee_right"})
    curve = guides["curve"]
    assert tuple(curve[0][0]) == (20, -20, 0)             # occlusalplane.right.posterior
    assert tuple(curve[-1][1]) == (0, 20, 0)              # occlusalplane.anterior
    for p in [(15, -10, -0.5), (12, -5, -2), (10, 0, -1)]:   # .3, .2, .1 (lr6o, lr5o, lr4o)
        assert _on(p, curve)
    # in order: the curve meets .3 before .2 before .1
    ends = [tuple(round(c, 9) for c in a) for a, _ in curve]
    assert ends.index((15, -10, -0.5)) < ends.index((12, -5, -2)) < ends.index((10, 0, -1))
    # pieces join up
    assert all((a[1] - b[0]).length < 1e-9 for a, b in zip(curve[:-1], curve[1:]))
    assert [tuple(p) for p in guides["dots"]] == [
        (20, -20, 0), (15, -10, -0.5), (12, -5, -2), (10, 0, -1), (0, 20, 0)]
    assert [(tuple(a), tuple(b)) for a, b in guides["reference"]] == [((20, -20, 0), (0, 20, 0))]
    assert guides["dashed"] == []


def test_spee_guides_do_not_change_the_value_or_the_depth_line():
    src = DictSource(SPEE_RIGHT)
    (label, [(start, end)], value), = overlay_lines(src, {"spee_right"})
    assert value == curve_of_spee_right(src) == 2.0
    assert tuple(start) == (12, -5, -2) and tuple(end) == (12, -5, 0)


def test_spee_left_uses_left_posterior_point():
    src = DictSource(dict(PLANE, **{"curveofspee.left.1": (-10, 0, -1),
                                   "curveofspee.left.2": (-12, -5, -2),
                                   "curveofspee.left.3": (-15, -10, -0.5)}))
    guides = guide_lines(src, {"spee_left"})
    assert tuple(guides["curve"][0][0]) == (-20, -20, 0)
    assert guide_lines(src, {"spee_right"})["curve"] == []     # right points missing


def test_smooth_curve_skips_repeated_points_and_handles_two():
    a, b = Vector((0, 0, 0)), Vector((4, 0, 0))
    curve = smooth_curve([a, a, b])
    assert tuple(curve[0][0]) == (0, 0, 0) and tuple(curve[-1][1]) == (4, 0, 0)
    assert abs(sum((q - p).length for p, q in curve) - 4.0) < 1e-5    # straight
    assert smooth_curve([a, a]) == []


def test_anterior_arch_length_draws_reference_line():
    src = DictSource({"lower.anteriorarchlength.anterior": (0, 8, 0),
                      "lower.anteriorarchlength.right": (10, 0, 0),
                      "lower.anteriorarchlength.left": (-10, 0, 0)})
    (label, [(start, end)], value), = [line for line in overlay_lines(src)
                                        if line[0] == "lower Available anterior arch length"]
    assert value == 8.0 and tuple(end) == (0, 0, 0)
    guides = guide_lines(src)
    assert [(tuple(a), tuple(b)) for a, b in guides["reference"]] == [((10, 0, 0), (-10, 0, 0))]
    assert guides["dashed"] == [] and guides["curve"] == [] and guides["dots"] == []


def test_foot_outside_the_reference_line_is_reached_by_dashes():
    src = DictSource({"palatalvault": (15, 5, 3),
                      "posteriorarchwidth.right": (10, 0, 0),
                      "posteriorarchwidth.left": (-10, 0, 0)})
    guides = guide_lines(src, {"upper_arch"})
    assert [(tuple(a), tuple(b)) for a, b in guides["reference"]] == [((10, 0, 0), (-10, 0, 0))]
    dashed = guides["dashed"]
    assert tuple(dashed[0][0]) == (10, 0, 0)                  # from the right end
    assert (dashed[-1][1] - Vector((15, 0, 0))).length < 1e-5  # to the foot
    assert all(abs(a.y) < 1e-12 and abs(a.z) < 1e-12 for s in dashed for a in s)


def test_dashes():
    pieces = dashes(Vector((0, 0, 0)), Vector((4, 0, 0)), dash=1.0, gap=0.5)
    assert [(round(a.x, 6), round(b.x, 6)) for a, b in pieces] == [(0, 1), (1.5, 2.5), (3, 4)]
    assert dashes(Vector((1, 1, 1)), Vector((1, 1, 1))) == []


def test_guides_only_for_shown_groups_and_present_landmarks():
    assert guide_lines(DictSource({})) == {"curve": [], "reference": [], "dashed": [], "dots": []}
    src = RandomSource(5)
    assert guide_lines(src, {"upper_teeth", "occlusion"}) == {
        "curve": [], "reference": [], "dashed": [], "dots": []}
    every = guide_lines(src)
    assert len(every["reference"]) == 3 + 2       # 3 point-to-line + 2 Spee
    assert len(every["dots"]) == 10
