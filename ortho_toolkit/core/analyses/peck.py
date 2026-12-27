# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Peck and Peck ratio of the lower incisors: MD / FL x 100. No bpy.
Normal: central incisors 88-92 %, lateral incisors 90-95 %.

Source: Peck and Peck 1972 (docs/methods.md)."""

NAME = "peck"

# tooth -> (low, high) normal range in %
NORMS = {1: (88, 92), 2: (90, 95)}


def _inference(index, position):
    low, high = NORMS[position]
    if index > high:
        return "Increased ratio so stripping is possible"
    if index < low:
        return "Decreased ratio so stripping is NOT possible"
    return "Normal ratio"


def _tooth(v, name):
    md, fl = v.md(name), v.fl(name)
    index = md / fl * 100
    return {"md": md, "fl": fl, "index": index, "inference": _inference(index, int(name[2]))}


def calculate(v):
    return {name: _tooth(v, name) for name in ("LR2", "LR1", "LL1", "LL2")}
