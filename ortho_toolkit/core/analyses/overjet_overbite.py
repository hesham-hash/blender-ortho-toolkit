# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Overjet and overbite. No bpy.
Overbite % = overbite / lower incisor height x 100; deep above one third.
Overjet: > 4 mm increased, < 0 reverse.

See docs/methods.md."""

NAME = "overjet_overbite"


def calculate(v):
    overjet = v.value("lower", "overjet")
    overbite = v.value("lower", "overbite")
    incisor_height = v.value("lower", "Lower incisor height")
    percent = overbite / incisor_height * 100
    if percent > (1 / 3 * 100):
        overbite_inference = "Deep bite"
    elif overbite >= 2:
        overbite_inference = "Normal bite"
    elif overbite < 0:
        overbite_inference = "Open bite"
    else:
        overbite_inference = "Shallow bite"

    if overjet > 4:
        overjet_inference = "Increased overjet"
    elif overjet < 0:
        overjet_inference = "Reverse overjet"
    else:
        overjet_inference = "Normal overjet"
    return {"overjet": overjet, "overbite": overbite, "incisor_height": incisor_height,
            "overbite_percent": percent,
            "overbite_inference": overbite_inference, "overjet_inference": overjet_inference}
