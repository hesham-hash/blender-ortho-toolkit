# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Landmark names: old short names -> new UR6_mesial-style names.

Fix 15 (v0.5.0). Only TOOTH landmarks get the tooth style; landmarks that
are not one tooth (occlusalplane.*, overjet.*, arch widths, ...) keep their
names. The three curve of Spee points per side (old lr4o/lr5o/lr6o) are
free points, so they become curveofspee.right.1/2/3 and .left.1/2/3.
No bpy here; tools/landmarks.py renames the objects in old .blend files.

New style: <quadrant><tooth>_<point>
  quadrant  UR, UL, LR, LL       tooth  1-6
  point     mesial, distal, facial, lingual, incisal_tip (words from the
            old ortho_analysis_package)
"""

QUADRANTS = ("ur", "ul", "lr", "ll")


def _tooth_table():
    table = {}
    for q in QUADRANTS:
        for n in range(1, 7):
            table[f"{q}{n}m"] = f"{q.upper()}{n}_mesial"
            table[f"{q}{n}d"] = f"{q.upper()}{n}_distal"
    for q in ("lr", "ll"):
        for n in (1, 2):
            table[f"{q}{n}b"] = f"{q.upper()}{n}_facial"
            table[f"{q}{n}l"] = f"{q.upper()}{n}_lingual"
        # Curve of Spee: three points the user places where they best show
        # the curve (usually the 4/5 buccal and 6 mesiobuccal cusp tips,
        # but not always), so they get neutral, non-tooth names.
        side = "right" if q == "lr" else "left"
        for i, n in enumerate((4, 5, 6), start=1):
            table[f"{q}{n}o"] = f"curveofspee.{side}.{i}"
    table["lr1o"] = "LR1_incisal_tip"
    return table


OLD_TO_NEW = _tooth_table()
NEW_TO_OLD = {new: old for old, new in OLD_TO_NEW.items()}


def new_name(name):
    """The new name for `name` (unchanged if it is not an old tooth name)."""
    return OLD_TO_NEW.get(name, name)


def old_name(name):
    """The old short name for a new tooth name, or None."""
    return NEW_TO_OLD.get(name)


def renames_for(existing_names):
    """Which objects to rename in a file: [(old, new), ...] for every old
    tooth name present whose new name is NOT already taken (never
    overwrites). Sorted for a stable order."""
    existing = set(existing_names)
    return sorted((old, new) for old, new in OLD_TO_NEW.items()
                  if old in existing and new not in existing)
