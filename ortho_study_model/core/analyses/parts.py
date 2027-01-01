# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The parts an analysis file is made of. No bpy.

What an analysis file holds is described in docs/developer/analyses.md;
little.py is a short example to copy.
"""
import math
from dataclasses import dataclass, field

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
LILAC = (0.80, 0.62, 1.0, 1.0)
WHITE = (1.0, 1.0, 1.0, 1.0)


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


@dataclass(frozen=True)
class Label:
    """A value written on a photo."""
    text: str
    kind: str               # key of LINE_KINDS: its colour
    anchor: object          # the 3D point it belongs to
    side: str = "out"       # on the outer or inner side of the arch: "out", "in"


@dataclass
class Drawing:
    """Everything drawn on one photo, in 3D."""
    strokes: list = field(default_factory=list)     # (kind, [(start, end), ...]), the first one lowest
    dots: list = field(default_factory=list)        # (kind, point)
    labels: list = field(default_factory=list)      # Label

    def moved(self, matrix):
        """The same drawing with every point moved by a matrix."""
        return Drawing([(kind, [(matrix @ a, matrix @ b) for a, b in lines]) for kind, lines in self.strokes],
                       [(kind, matrix @ point) for kind, point in self.dots],
                       [Label(x.text, x.kind, matrix @ x.anchor, x.side) for x in self.labels])


def arc(corner, a, b, radius, steps=16):
    """Short lines from the direction a to the direction b, to show an angle."""
    a, b = a.normalized(), b.normalized()
    angle = a.angle(b)
    if angle < 1e-4:
        return []
    points = [corner + radius * (a * math.sin((1 - t) * angle) + b * math.sin(t * angle)) / math.sin(angle)
              for t in (i / steps for i in range(steps + 1))]
    return list(zip(points, points[1:]))


def on_model(label):
    """The kind of the points and lines of one timepoint, in a light shade of its
    colour. They are not in the colour key: the timepoint is."""
    return f"{label} points"


# ---------------------------------------------------------------- choices inside an analysis
@dataclass(frozen=True)
class Option:
    """A choice inside an analysis, for example which teeth. It is drawn under
    the tick box of the analysis. What the user chose is given to the functions
    of the file as `choices`: {name: value}, or {name: (values)} with many=True.

        Option("teeth", "Teeth", (("UR3", "UR3", "Upper right canine"), ...), many=True)

    A new value goes at the end: .blend files remember the place in the list."""
    name: str
    label: str              # shown before the list
    values: tuple           # ((value, the words shown for it, explanation), ...)
    many: bool = False      # True: any number of values, none chosen at first;
                            # False: one value, the first one at first
    shown: object = None    # function(choices): False hides it while it has no meaning


# ---------------------------------------------------------------- comparing timepoints
@dataclass(frozen=True)
class Compare:
    """How the analysis is compared between timepoints.

    "value"      the change of its MEASUREMENTS and VALUES, e.g. a width.
                 The models need no superimposition.
    "position"   where points moved, against a reference that does not move.
                 The file calculates it itself, in compare().

    The other fields are for the pictures of a "position" analysis that has no
    compare_photos(): the superimposed models with their points, without numbers.
    Those of a "value" analysis are its PHOTOS, once for each timepoint."""
    how: str = "value"
    views: tuple = ("upper",)   # "upper", "upper_right", "lower", ...: keys of
                                # analysis_photos.VIEWS. From the side, only that side's teeth
    reference: tuple = ()       # ((point, point), ...): lines on the first timepoint

    @property
    def needs_superimposition(self):
        return self.how == "position"


@dataclass(frozen=True)
class ComparePhoto:
    """One picture that compare_photos() of a "position" analysis asks for."""
    filename: str
    labels: tuple               # the timepoints whose models are on it
    view: str                   # key of analysis_photos.VIEWS: "upper", "upper_right", ...
    draw: object                # function({timepoint: Stage}) that gives the Drawing
    turn: object = None         # function({timepoint: Stage}) that gives two directions,
                                # (forward, up): the models are turned so that these are forward
                                # and up in the view. None = as they are
    close_up: float = 0.0       # width of the picture in mm; 0 = the whole model
    superimposed: bool = True   # False: its numbers need no superimposition


@dataclass(frozen=True)
class Number:
    """One number that compare() of a "position" analysis gives.

        Number("canine_rotation_change", "upper", "deg", -9.8, "right", "UR3")"""
    name: str               # its name in the tables: no spaces
    jaw: str                # "upper", "lower" or ""
    unit: str               # "mm", "%" or "deg"
    value: object           # not rounded; None = could not be measured
    side: str = ""          # "right", "left" or ""
    tooth: str = ""         # e.g. "UR3"
    at: str = "change"      # what it says: "change" between the two timepoints, or
                            # where it is at the "first" or the "later" one
