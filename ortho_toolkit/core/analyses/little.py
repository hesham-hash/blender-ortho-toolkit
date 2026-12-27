# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Little's irregularity index: sum of the five contact-point
displacements of the lower anterior teeth. No bpy.

Source: Little 1975 (docs/methods.md)."""

NAME = "little"

# The names of the five displacements in the measurements report.
CONTACTS = ("L3-L2", "L2-L1", "L1-R1", "R1-R2", "R2-R3")


def _inference(index):
    if index < 1:
        return "Perfect alignment"
    if index <= 3.5:
        return "Minimal irregularity"
    if index <= 6.5:
        return "Moderate irregularity"
    if index <= 9.5:
        return "Severe irregularity"
    return "Very severe irregularity"


def calculate(v):
    contacts = {key: v.value("lower", key) for key in CONTACTS}
    index = 0
    for key in CONTACTS:
        index += contacts[key]
    return {"contacts": contacts, "index": index, "inference": _inference(index)}
