# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Curve of Spee: depth below the occlusal plane, right and left. No bpy.
>= 2 mm steep, >= 0 flat, < 0 reverse. Space for leveling = mean + 0.5 mm
(only when the mean curve is steep)."""
from ..measuring import depth_below_occlusal_plane
from . import shared
from .fmt import IMPLIES, mm, two
from .parts import CYAN, PALE_BLUE, YELLOW, Compare, Line, Measurement, Photo, Point, Value

NAME = "curve_of_spee"
LABEL = "Curve of Spee"
TITLE = "Curve of Spee"
SUMMARY_NAME = "Curve of Spee"
SOURCE = "Spee 1890, Andrews 1972; the 2 mm limit is set by the author"  # docs/methods.md

RIGHT = ("curveofspee.right.1", "curveofspee.right.2", "curveofspee.right.3")
LEFT = ("curveofspee.left.1", "curveofspee.left.2", "curveofspee.left.3")


def _side_points(word, side):
    def point(i, tooth, usually):
        return Point(f"curveofspee.{word}.{i}", "lower",
                     f"Curve of Spee, {word} point {i} (usually the {usually} buccal cusp tip)",
                     lambda arch: arch.centre(tooth, up=2.0), "curveofspee")
    return (point(1, f"L{side}4", "first premolar"), point(2, f"L{side}5", "second premolar"),
            point(3, f"L{side}6", "first molar"))


POINTS = _side_points("right", "R") + _side_points("left", "L") + shared.OCCLUSAL_PLANE_POINTS[:3]

# In the YAML file: lower: curveofspee: r, l.
# curve = as drawn, from back to front: point .3 is the most posterior one
# (molar), .1 the most anterior (premolar); both sides end at the single
# occlusalplane.anterior.
MEASUREMENTS = (
    Measurement("lower", "curveofspee.r", depth_below_occlusal_plane, RIGHT,
                label="curve of Spee right", group="spee_right",
                curve=("occlusalplane.right.posterior", *reversed(RIGHT), "occlusalplane.anterior")),
    Measurement("lower", "curveofspee.l", depth_below_occlusal_plane, LEFT,
                label="curve of Spee left", group="spee_left",
                curve=("occlusalplane.left.posterior", *reversed(LEFT), "occlusalplane.anterior")),
)


def _side(depth):
    if depth >= 2:
        return "Steep curve"
    if depth >= 0:
        return "Flat curve"
    return "Reverse curve"


def calculate(v):
    right = v.value("lower", "curveofspee", "r")
    left = v.value("lower", "curveofspee", "l")
    mean = (right + left) / 2
    if mean >= 2:
        inference, leveling = "Steep curve of spee", mean + 0.5
    elif mean >= 0:
        inference, leveling = "Flat curve of spee", None
    else:
        inference, leveling = "Reverse curve of spee", None
    return {"right": right, "left": left, "mean": mean, "leveling": leveling,
            "inference": inference,
            "right_inference": _side(right), "left_inference": _side(left)}


VALUES = (Value("curve_of_spee_mean", "lower", "mm", ("mean",)),)


def section(r, values):
    return [("lines", [
        f"Right curve of Spee = {mm(two(r['right']))} {IMPLIES} {r['right_inference']}",
        f"Left curve of Spee = {mm(two(r['left']))} {IMPLIES} {r['left_inference']}",
    ])]


def summary(r):
    return [(f"R: {mm(two(r['right']))}", r["right_inference"]),
            (f"L: {mm(two(r['left']))}", r["left_inference"])]


LINE_KINDS = {
    "spee_depth": ("Depth", YELLOW, 1),
    "spee_curve": ("Curve of Spee", CYAN, 1),
    "spee_plane": ("Occlusal plane", PALE_BLUE, 0.6),
}


def _photo(side):
    return Photo(f"curve_of_spee_{side}.png", NAME, f"lower_{side}",
                 (Line(f"curve of Spee {side}", "spee_depth",
                       guides=(("reference", "spee_plane"), ("curve", "spee_curve"))),))


PHOTOS = (_photo("right"), _photo("left"))

COMPARE = Compare("value")
