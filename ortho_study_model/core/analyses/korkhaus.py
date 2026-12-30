# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Korkhaus: palatal height index and anterior arch length. No bpy.

Source: Korkhaus 1939 (docs/methods.md)."""
from . import shared

NAME = "korkhaus"

PALATAL_HEIGHT_INDEX_NORM = 42      # %


def _length_inference(available, standard, arch):
    if available > standard:
        return f"Increased {arch} anterior arch length"
    if available < standard:
        return f"Decreased {arch} anterior arch length"
    return f"Standard {arch} anterior arch length"


def calculate(v):
    palatal_height = v.value("upper", "Palatal height")
    posterior_arch_width = v.value("upper", "Posterior arch width")
    index = palatal_height / posterior_arch_width * 100
    if index > PALATAL_HEIGHT_INDEX_NORM:
        palatal = "Increased palatal height index"
    elif index < PALATAL_HEIGHT_INDEX_NORM:
        palatal = "Decreased palatal height index"
    else:
        palatal = "Average palatal height index"

    available_upper = v.value("upper", "Available anterior arch length")
    available_lower = v.value("lower", "Available anterior arch length")
    si = shared.sum_upper_incisors(v)
    standard_upper = (si * 100) / 160
    standard_lower = standard_upper - 2

    return {
        "palatal_height": palatal_height, "posterior_arch_width": posterior_arch_width,
        "palatal_height_index": index, "palatal_inference": palatal,
        "SI": si,
        "available_upper": available_upper, "available_lower": available_lower,
        "standard_upper": standard_upper, "standard_lower": standard_lower,
        "upper_inference": _length_inference(available_upper, standard_upper, "upper"),
        "lower_inference": _length_inference(available_lower, standard_lower, "lower"),
    }
