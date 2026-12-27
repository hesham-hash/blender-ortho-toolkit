# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ashley Howe's analysis. No bpy.

TTM (total tooth material) = sum of the upper widths from first molar to
first molar. PMD = first premolar to first premolar (buccal cusp tips).
PMBAW = premolar basal arch width (canine fossa to canine fossa).

Source: Howes 1947 (docs/methods.md)."""
from . import shared

NAME = "ashley_howe"


def calculate(v):
    ttm = shared.sum_md(v, shared.UPPER_12)
    pmbaw = v.value("upper", "PMBAW")
    pmd = v.value("upper", "PMD")

    if pmbaw > pmd:
        expansion_sign, expansion = ">", "Expansion is possible"
    else:
        expansion_sign, expansion = "<", "Expansion is not possible"

    pmbaw_percent = (pmbaw / ttm) * 100
    if pmbaw_percent <= 37:
        extraction_sign, extraction = "<37", "Extraction is indicated"
    elif pmbaw_percent >= 44:
        extraction_sign, extraction = ">44", "Non extraction if other factors are favorable"
    else:
        extraction_sign, extraction = ">37 & <44", "Borderline case"

    return {"TTM": ttm, "PMBAW": pmbaw, "PMD": pmd, "PMBAW_percent": pmbaw_percent,
            "expansion_sign": expansion_sign, "expansion": expansion,
            "extraction_sign": extraction_sign, "extraction": extraction}
