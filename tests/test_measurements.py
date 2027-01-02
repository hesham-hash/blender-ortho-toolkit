# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for core/measurements.py and core/report.py.

Run from the repo root (Linux):  python -m pytest tests
Needs the PyPI wheels:           pip install mathutils pyyaml pytest

Landmarks are given as a plain dict instead of a Blender scene.
Expected values are worked out by hand (3-4-5 triangles etc.).
"""
import pytest
import yaml
from mathutils import Vector

from core import measurements as m
from core.landmark_names import new_name
from core.report import write_yaml


class DictSource:
    """Stands in for the Blender scene: landmark name -> (x, y, z).
    Old short tooth names (ur6m) are converted to the new names (UR6_mesial),
    as the extension does when a file is opened (fix 15)."""

    def __init__(self, points, curves=None):
        self.points = {new_name(k): v for k, v in points.items()}
        self.curves = curves or {}

    def location(self, name):
        if name not in self.points:
            raise KeyError(f"Missing object: '{name}'")
        return Vector(self.points[name])

    def curve_edges(self, name):
        if name not in self.curves:
            raise KeyError(f"Missing curve object: '{name}'")
        pts = [Vector(p) for p in self.curves[name]]
        return list(zip(pts[:-1], pts[1:]))


# --- Distances ----------------------------------------------------------------
def test_distance_3d():
    src = DictSource({"a": (0, 0, 0), "b": (3, 4, 0)})
    assert m.distance_3d(src, "a", "b") == 5.0


def test_distance_2d_ignores_third_axis():
    src = DictSource({"a": (0, 0, 100), "b": (3, 4, -7)})
    assert m.distance_2d(src, "a", "b", "x", "y") == 5.0


def test_distance_1d_is_signed():
    # Fix 3 (v0.5.0): first point minus second point, sign kept.
    src = DictSource({"upper": (0, 2, 0), "lower": (0, 5, 0)})
    assert m.distance_1d(src, "upper", "lower", "y") == -3.0
    assert m.distance_1d(src, "lower", "upper", "y") == 3.0


def overjet_overbite(upper_y, lower_y, edge_z, level_z):
    """Run the real table entries for overjet and overbite."""
    src = DictSource({"overjet.upper": (0, upper_y, 0),
                      "overjet.lower": (0, lower_y, level_z),
                      "overbite.lower": (0, lower_y, edge_z)})
    overjet, overbite = m.LOWER_MEASUREMENTS["overjet"], m.LOWER_MEASUREMENTS["overbite"]
    return overjet.fn(src, *overjet.args), overbite.fn(src, *overbite.args)


def test_normal_overjet_and_overbite_are_positive():
    # upper incisor 3 mm in front; lower incisal edge 2 mm above the upper edge level
    assert overjet_overbite(5.0, 2.0, edge_z=1.0, level_z=-1.0) == (3.0, 2.0)


def test_reverse_overjet_is_negative():
    assert overjet_overbite(2.0, 4.5, edge_z=1.0, level_z=-1.0)[0] == -2.5


def test_open_bite_is_negative():
    # lower incisal edge 1.5 mm BELOW the upper incisal edge level
    assert overjet_overbite(5.0, 2.0, edge_z=-2.5, level_z=-1.0)[1] == -1.5


def test_bad_axis_raises():
    with pytest.raises(ValueError):
        m.get_axis_index("w")


def test_formulas_do_not_round():
    # Fix 7 (v0.5.0): full precision in the formulas ...
    src = DictSource({"a": (0, 0, 0), "b": (1.23456, 0, 0)})
    assert m.distance_3d(src, "a", "b") == pytest.approx(1.23456, abs=1e-6)


def test_report_rounds_to_two_decimals():
    # ... and rounding only when the report is written.
    data = {"meta": {"units": "mm", "blend_file": None},
            "upper": {"teeth": {"right": {1: {"md": 8.123456}}}, "PMD": 30.005001},
            "lower": {"curveofspee": {"r": -1.4449}}}
    assert m.rounded(data) == {"meta": {"units": "mm", "blend_file": None},
                               "upper": {"teeth": {"right": {1: {"md": 8.12}}}, "PMD": 30.01},
                               "lower": {"curveofspee": {"r": -1.44}}}


def test_perpendicular_distance():
    # Point (0, 5, 0) above the X axis line -> 5
    src = DictSource({"p": (0, 5, 0), "a": (-10, 0, 0), "b": (10, 0, 0)})
    assert m.get_perpendicular_distance(src, "p", "a", "b") == 5.0


def test_perpendicular_distance_same_line_points_raise():
    src = DictSource({"p": (0, 5, 0), "a": (1, 1, 1), "b": (1, 1, 1)})
    with pytest.raises(ZeroDivisionError):
        m.get_perpendicular_distance(src, "p", "a", "b")


def test_curve_length():
    # 3-4-5 then 5 more along X -> 10
    src = DictSource({}, curves={"arch": [(0, 0, 0), (3, 4, 0), (8, 4, 0)]})
    assert m.get_curve_length(src, "arch") == 10.0


# --- Angles --------------------------------------------------------------------
def test_angle_at_point():
    src = DictSource({"a": (5, 0, 0), "corner": (0, 0, 0), "b": (0, 0, 2), "c": (-1, 0, 0),
                      "d": (3, 3, 0)})
    assert m.angle_at_point(src, "a", "corner", "b") == pytest.approx(90)
    assert m.angle_at_point(src, "a", "corner", "c") == pytest.approx(180)
    assert m.angle_at_point(src, "a", "corner", "d") == pytest.approx(45)
    assert m.angle_at_point(src, "d", "corner", "a") == pytest.approx(45)
    with pytest.raises(ZeroDivisionError):                  # reported as missing, like the others
        m.angle_at_point(src, "a", "corner", "corner")


def test_angle_between_lines_that_do_not_meet():
    src = DictSource({"a": (0, 0, 0), "b": (4, 0, 0), "c": (0, 7, 9), "d": (1, 7, 10)})
    assert m.angle_between_lines(src, "a", "b", "c", "d") == pytest.approx(45)
    assert m.angle_between_lines(src, "a", "b", "d", "c") == pytest.approx(135)


# --- Curve of Spee ------------------------------------------------------------
PLANE = {
    "occlusalplane.anterior": (0, 20, 0),
    "occlusalplane.right.posterior": (20, -20, 0),
    "occlusalplane.left.posterior": (-20, -20, 0),
}


def curve_of_spee_right(source):
    """Run the real table entry."""
    spee = m.LOWER_MEASUREMENTS["curveofspee.r"]
    return spee.fn(source, *spee.args)


CUSPS = dict(lr4o=(10, 0, -1), lr5o=(12, -5, -2), lr6o=(15, -10, -0.5))


def test_curve_of_spee_deepest_cusp_positive_below():
    # Aligned scene: lr5o is 2 mm below the plane -> +2.0
    src = DictSource(dict(PLANE, **CUSPS))
    assert curve_of_spee_right(src) == 2.0


def test_curve_of_spee_cusp_above_plane_is_negative():
    src = DictSource(dict(PLANE, lr4o=(10, 0, 1), lr5o=(12, -5, 2), lr6o=(15, -10, 0.5)))
    assert curve_of_spee_right(src) == -0.5


def test_curve_of_spee_same_when_landmark_order_flips_normal():
    # Swapping right/left flips the raw cross product. The old code then
    # gave -2.0; the oriented plane (fix 4) still gives +2.0.
    flipped = dict(PLANE)
    flipped["occlusalplane.right.posterior"], flipped["occlusalplane.left.posterior"] = \
        PLANE["occlusalplane.left.posterior"], PLANE["occlusalplane.right.posterior"]
    assert curve_of_spee_right(DictSource(dict(flipped, **CUSPS))) == 2.0


def test_curve_of_spee_uses_superior_landmark_for_up():
    # Whole scene turned upside down (z -> -z), superior landmark above the
    # upper model in that frame: depth is still +2.0.
    pts = {k: (x, y, -z) for k, (x, y, z) in dict(PLANE, **CUSPS).items()}
    pts["occlusalplane.superior"] = (0, 0, -10)
    assert curve_of_spee_right(DictSource(pts)) == 2.0


def test_curve_of_spee_measured_perpendicular_to_tilted_plane():
    # Plane tilted 45 deg about X (z = y). Cusp A is lowest in world Z but
    # close to the plane; cusp B is farther from the plane -> B is picked.
    s2 = 2 ** 0.5
    plane = {"occlusalplane.anterior": (0, 20, 20),
             "occlusalplane.right.posterior": (20, -20, -20),
             "occlusalplane.left.posterior": (-20, -20, -20),
             "occlusalplane.superior": (0, -10, 10)}
    # unit 'up' normal = (0, -1, 1)/sqrt2 ; below = along (0, 1, -1)/sqrt2
    a = (5, -10 + 1 / s2, -10 - 1 / s2)       # 1 mm below, world z = -10.71
    b = (5, 3 / s2, -3 / s2)                  # 3 mm below, world z = -2.12
    c = (5, 0, 0)                             # on the plane
    src = DictSource(dict(plane, lr4o=a, lr5o=b, lr6o=c))
    assert curve_of_spee_right(src) == 3.0


# --- Tables and the full report --------------------------------------------
def test_missing_landmarks_are_collected_not_raised():
    data, errors = m.gather_measurements(DictSource({}), blend_file="x.blend")
    assert data["meta"]["blend_file"] == "x.blend"
    assert data["meta"]["units"] == "mm"
    assert data["upper"]["teeth"] == {"right": {}, "left": {}}
    # 12 upper teeth + 12 lower md + 4 lower fl + 8 upper named + 12 lower named
    # + 6 Lundström segments per arch (v0.12.1), listed last
    assert len(errors) == 12 + 12 + 4 + 8 + 12 + 12
    assert errors[0] == "upper right tooth 1 [md]: \"Missing object: 'UR1_distal'\""
    assert errors[-12].startswith("upper [Lundstrom.S1]: ")
    assert errors[-1].startswith("lower [Lundstrom.S6]: ")


def test_mmv_equals_posterior_arch_width():
    # Current rule: same landmarks. Guards against silent change.
    src = DictSource({"posteriorarchwidth.right": (20, 0, 0),
                      "posteriorarchwidth.left": (-20, 0, 0)})
    data, _ = m.gather_measurements(src)
    assert data["upper"]["MMV"] == data["upper"]["Posterior arch width"] == 40.0


def test_lower_incisors_have_faciolingual_width():
    src = DictSource({"lr1d": (0, 0, 0), "lr1m": (5, 0, 0),
                      "lr1b": (0, 0, 0), "lr1l": (0, 6, 0)})
    data, _ = m.gather_measurements(src)
    assert data["lower"]["teeth"]["right"][1] == {"md": 5.0, "fl": 6.0}


def test_curve_of_spee_is_nested():
    src = DictSource(dict(PLANE, lr4o=(10, 0, -1), lr5o=(12, -5, -2), lr6o=(15, -10, -0.5)))
    data, _ = m.gather_measurements(src)
    assert data["lower"]["curveofspee"] == {"r": 2.0}


def test_write_yaml_keeps_order(tmp_path):
    src = DictSource({"lr1d": (0, 0, 0), "lr1m": (5, 0, 0)})
    data, _ = m.gather_measurements(src)
    path = tmp_path / "sub" / "out.yaml"
    write_yaml(data, str(path))
    loaded = yaml.safe_load(path.read_text())
    assert list(loaded) == ["meta", "upper", "lower"]
    assert loaded["lower"]["teeth"]["right"][1]["md"] == 5.0


# --- Provenance (v0.6.0) ----------------------------------------
def test_meta_keeps_old_keys_first_and_adds_provenance():
    data, _ = m.gather_measurements(DictSource({}), blend_file="x.blend",
                                    provenance={"toolkit_version": "9.9.9"})
    assert list(data["meta"]) == ["units", "exported", "blend_file",
                                  "toolkit_version", "landmarks_used"]
    assert data["meta"]["toolkit_version"] == "9.9.9"
    assert data["meta"]["landmarks_used"] == []


def test_landmarks_used_lists_only_landmarks_of_successful_measurements():
    # UR1: both points -> md measured, both listed.
    # UR2: distal only -> md fails, UR2_distal is NOT listed.
    src = DictSource({"ur1d": (0, 0, 0), "ur1m": (5, 0, 0), "ur2d": (9, 0, 0)})
    data, _ = m.gather_measurements(src)
    assert data["meta"]["landmarks_used"] == ["UR1_distal", "UR1_mesial"]


def test_landmarks_used_includes_curves():
    points = [(0, 0, 0), (3, 4, 0)]
    data, _ = m.gather_measurements(DictSource({}, curves={"upperarchperimeter": points}))
    assert data["upper"]["Space available"] == 5.0
    assert data["meta"]["landmarks_used"] == ["upperarchperimeter"]


def test_recording_does_not_change_values():
    pts = dict(PLANE, lr4o=(10, 0, -1), lr5o=(12, -5, -2), lr6o=(15, -10, -0.5),
               lr1d=(0, 0, 0), lr1m=(5, 1, 0))
    plain = {"lower": curve_of_spee_right(DictSource(pts)),
             "md": m.distance_3d(DictSource(pts), "LR1_distal", "LR1_mesial")}
    data, _ = m.gather_measurements(DictSource(pts))
    assert data["lower"]["curveofspee"]["r"] == plain["lower"]
    assert data["lower"]["teeth"]["right"][1]["md"] == plain["md"]


def test_toolkit_version_is_read_from_manifest():
    from core.version import toolkit_version
    import re
    assert re.fullmatch(r"\d+\.\d+\.\d+", toolkit_version())


# --- Lundström segments (v0.12.1) ----------------------------------------------
def test_lundstrom_segment_is_the_straight_distance_between_its_contact_points():
    # contact points on a line 0, 3, 7, 12 ... mm along X (3D distance, like a divider)
    keys = ["r6distal", "r5r4", "r3r2", "midline", "l2l3", "l4l5", "l6distal"]
    xs = [0, 3, 7, 12, 18, 25, 33]
    pts = {f"upper.contact.{k}": (x, 0, 0) for k, x in zip(keys, xs)}
    pts["upper.contact.r5r4"] = (3, 4, 0)        # S1 = 5 (3-4-5), S2 = |(7,0)-(3,4)|
    data, errors = m.gather_measurements(DictSource(pts))
    seg = data["upper"]["Lundstrom"]
    assert list(seg) == ["S1", "S2", "S3", "S4", "S5", "S6"]
    assert seg["S1"] == 5.0
    assert abs(seg["S2"] - 32 ** 0.5) < 1e-6
    assert [seg[f"S{k}"] for k in range(3, 7)] == [5.0, 6.0, 7.0, 8.0]
    assert "Lundstrom" not in data["lower"]                   # no lower contact points
    assert not [e for e in errors if e.startswith("upper [Lundstrom")]
