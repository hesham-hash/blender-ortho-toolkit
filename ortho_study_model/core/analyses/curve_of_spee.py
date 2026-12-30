# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Curve of Spee: depth below the occlusal plane, right and left. No bpy.
>= 2 mm steep, >= 0 flat, < 0 reverse. Space for leveling = mean + 0.5 mm
(only when the mean curve is steep).

Source: Spee 1890, Andrews 1972 (docs/methods.md)."""

NAME = "curve_of_spee"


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
