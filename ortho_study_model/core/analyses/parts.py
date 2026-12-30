# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The parts an analysis file is made of. No bpy.

What an analysis file holds is described in docs/developer/analyses.md;
little.py is a short example to copy.
"""
from dataclasses import dataclass

from ..measuring import ANGLES


# ---------------------------------------------------------------- points
@dataclass(frozen=True)
class Point:
    """A landmark the user places."""
    name: str               # e.g. "palatalvault"
    jaw: str                # the cast it goes on: "upper" or "lower"
    text: str               # what it marks, shown while the user places it
    place: object = None    # suggested place: a function of the standard arch
                            # (core/arch_form.ArchForm) that gives (x, y, z)
    collection: str = ""    # empty = "<LABEL> Upper" or "<LABEL> Lower"
    between: tuple = ()     # only for the Lundström contact points: added later, in the
                            # middle of these points of the user


@dataclass(frozen=True)
class Curve:
    """A curve the user draws. `place` gives a list of (x, y, z)."""
    name: str
    jaw: str
    text: str
    place: object
    collection: str = ""


# ---------------------------------------------------------------- measurements
@dataclass
class Measurement:
    """One value Blender measures. It becomes a line in the YAML file, a
    column of the CSV table and a line in the viewport overlay.

        Measurement("upper", "PMD", distance_3d, ("ur4.pmd", "ul4.pmd"))

    fn and args: a function of core/measuring.py and what it needs besides
    the source. calculate() reads the value with v.value("upper", "PMD")."""
    jaw: str                # "upper" or "lower": where it is in the YAML file
    name: str               # its name there
    fn: object
    args: tuple
    unit: str = ""          # empty = "deg" for the angles of core/measuring.py, else "mm"
    label: str = ""         # its name on screen and in PHOTOS; empty = "<jaw> <name>"
    group: str = ""         # its tick box in the overlay (core/overlay.GROUPS);
                            # empty = "Upper arch" or "Lower arch"
    curve: tuple = ()       # points to draw a smooth curve through, from back to
                            # front (drawing only, e.g. the curve of Spee)

    def __post_init__(self):
        self.unit = self.unit or ("deg" if self.fn in ANGLES else "mm")
        self.label = self.label or f"{self.jaw} {self.name}"
        self.group = self.group or f"{self.jaw}_arch"


@dataclass(frozen=True)
class Value:
    """One number of the result of calculate(), for the tables and for
    comparing timepoints.

        Value("Little_index", "lower", "mm", ("index",))"""
    name: str               # its name in the tables: no spaces
    jaw: str                # "upper", "lower" or "" (both)
    unit: str               # "mm", "%" or "deg"
    path: tuple             # where it is in the result, e.g. ("upper", "total")
    side: str = ""          # "right", "left" or ""
    tooth: str = ""         # e.g. "LR2"


# ---------------------------------------------------------------- photos
YELLOW = (1.0, 0.85, 0.1, 1.0)
CYAN = (0.2, 0.9, 1.0, 1.0)
PINK = (1.0, 0.25, 0.75, 1.0)
ORANGE = (1.0, 0.5, 0.1, 1.0)
GREEN = (0.45, 1.0, 0.35, 1.0)
PALE_BLUE = (0.7, 0.85, 1.0, 1.0)
BLUE = (0.0, 0.0, 1.0, 1.0)


@dataclass(frozen=True)
class Line:
    """One measured line on a photo."""
    measurement: str        # the label of the measurement, e.g. "lower R2-R3";
                            # tooth widths: "UR6 md", "LR1 fl"
    kind: str               # key of LINE_KINDS: its colour and its name in the colour key
    text: str = ""          # written before the value, e.g. "PMD"
    side: str = "out"       # value on the outer or inner side of the arch: "out", "in"
    guides: tuple = ()      # ((style, kind), ...): also draw what the value is measured from;
                            # style = "reference" (the line or plane) or "curve"


@dataclass(frozen=True)
class Photo:
    filename: str
    analysis: str           # NAME of the analysis, or analysis_photos.SYMMETRY
    view: str               # key of analysis_photos.VIEWS, e.g. "upper", "lower", "right"
    lines: tuple = ()
    close_up: float = 0.0   # width of the picture in mm; 0 = the whole model
    levels: tuple = ()      # ((landmark, kind), ...): a horizontal line at the height of each
    section: tuple = ()     # 3 landmarks: the model is cut there and only the front part shown


# ---------------------------------------------------------------- comparing timepoints
@dataclass(frozen=True)
class Compare:
    """How the analysis is compared between timepoints.

    "value"      the change of its MEASUREMENTS and VALUES, e.g. a width.
                 The models need no superimposition.
    "position"   the movement of `points` against a reference that does not
                 move. The models must be superimposed first."""
    how: str = "value"
    points: tuple = ()      # names of the points, for "position"

    @property
    def needs_superimposition(self):
        return self.how == "position"
