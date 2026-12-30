# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The photos of each analysis: which view, which lines, which colours. No bpy.

Every analysis gets one or more rendered photos with only ITS lines and
values on them (Render panel > Also Save Analysis Photos). PHOTOS is the
list; to change what a photo shows, change its row.

The lines and values come from the same functions as the report and the
viewport overlay (core/overlay.py), so a number on a photo is exactly the
number in the YAML file.

Lines that mean different things have different colours (KINDS), and each
photo has a colour key.

The two arch symmetry photos measure nothing: they show the model behind a
millimetre grid with the midline (the YZ plane of the aligned scene). They
are always made, whatever analyses are chosen.
"""
from dataclasses import dataclass

from mathutils import Vector

from . import overlay
from .grids import grid_lines
from .analyses import (arch_perimeter, ashley_howe, bolton, curve_of_spee, korkhaus,
                       linder_harth, little, lundstrom, overjet_overbite, peck, pont)
from .measurements import curve_of_spee_left, curve_of_spee_right, get_perpendicular_distance
from .render_views import CAMERAS

FOLDER = "measurements"           # sub-folder of the render folder

# ---------------------------------------------------------------- views
def _view(camera, model):
    """One model with the camera and the three lights of a view, written
    like the views in core/render_views.CAMERAS."""
    return {"camera": f"Camera_{camera}",
            "visible_objects": [model] + [f"Light_{camera}_{light}" for light in ("key", "fill", "back")]}


# These three are main views too, so a picture that was just rendered is used again.
MAIN_VIEW = {"upper": "upper.png", "lower": "lower.png", "right": "rightside.png"}
VIEWS = {
    **{view: CAMERAS[filename] for view, filename in MAIN_VIEW.items()},
    "lower_right": _view("Right", "LowerBase"),
    "lower_left": _view("Left", "LowerBase"),
    "upper_front": _view("Frontal", "UpperBase"),
    "upper_back": _view("Back", "UpperBase"),
}

# ---------------------------------------------------------------- colours
YELLOW = (1.0, 0.85, 0.1, 1.0)
CYAN = (0.2, 0.9, 1.0, 1.0)
PINK = (1.0, 0.25, 0.75, 1.0)
ORANGE = (1.0, 0.5, 0.1, 1.0)
GREEN = (0.45, 1.0, 0.35, 1.0)
PALE_BLUE = (0.7, 0.85, 1.0, 1.0)
BLUE = (0.0, 0.0, 1.0, 1.0)

# kind of line -> (name in the colour key, colour, thickness)
# Thickness 2 = twice as wide: the arch perimeter runs under the tooth
# widths, so it stays visible on both sides of them.
KINDS = {
    "width": ("Mesiodistal width", YELLOW, 1),
    "thickness": ("Faciolingual width", CYAN, 1),
    "front_teeth": ("Width, anterior 6 teeth", YELLOW, 1),
    "back_teeth": ("Width, other 6 teeth", CYAN, 1),
    "perimeter": ("Arch perimeter", PINK, 2),
    "segment_odd": ("Segments S1, S3, S5", YELLOW, 1),
    "segment_even": ("Segments S2, S4, S6", CYAN, 1),
    "pmd": ("PMD, premolar diameter", CYAN, 1),
    "pmbaw": ("PMBAW, premolar basal arch width", ORANGE, 1),
    "mpv": ("MPV, measured premolar value", CYAN, 1),
    "mmv": ("MMV, measured molar value", ORANGE, 1),
    "arch_length": ("Anterior arch length", YELLOW, 1),
    "arch_width": ("Posterior arch width", ORANGE, 1),
    "palatal_height": ("Palatal height", GREEN, 1),
    "displacement": ("Contact point displacement", YELLOW, 1),
    "overjet": ("Overjet", YELLOW, 1),
    "overbite": ("Overbite", CYAN, 1),
    "upper_level": ("Level of overjet.upper", PINK, 0.8),
    "lower_level": ("Level of overbite.lower", GREEN, 0.8),
    "spee_depth": ("Depth", YELLOW, 1),
    # Guides: what a value is measured from (overlay.guide_lines)
    "spee_curve": ("Curve of Spee", CYAN, 1),
    "spee_plane": ("Occlusal plane", PALE_BLUE, 0.6),
    "premolar_line": ("Line between the premolars", PALE_BLUE, 0.6),
    "section": ("Section of the model at these points", PALE_BLUE, 0.6),
    # Symmetry grid. Blue unless another colour stands out more on the model
    # (core/grids.most_visible_color). No name = not in the colour key.
    "grid_1": ("", (*BLUE[:3], 0.4), 0.3),
    "grid_5": ("", (*BLUE[:3], 0.7), 0.5),
    "grid_10": ("Grid lines every 1, 5 and 10 mm", BLUE, 0.8),
    "midline": ("Midline", ORANGE, 1.2),
}
GRID_KINDS = {"grid_1": 1, "grid_5": 5, "grid_10": 10}      # kind -> spacing in mm
GRID_SIZE = (100, 80)       # mm, left-right and front-back: covers the whole picture

LEVEL_MARGIN = 6.0          # mm a level line goes past the points of its photo, front and back

SYMMETRY = "symmetry"       # stands in for the analysis name of the symmetry photos


@dataclass(frozen=True)
class Line:
    """One measured line on a photo."""
    measurement: str        # its label in core/overlay.py, e.g. "UR6 md"
    kind: str               # key of KINDS
    text: str = ""          # written before the value, e.g. "PMD"
    side: str = "out"       # value on the outer or inner side of the arch: "out", "in"


@dataclass(frozen=True)
class Photo:
    filename: str
    analysis: str           # NAME of the analysis module, or SYMMETRY
    view: str               # key of VIEWS
    lines: tuple = ()
    close_up: float = 0.0   # width of the picture in mm; 0 = the whole model
    levels: tuple = ()      # ((landmark, kind), ...): a horizontal line at the height of each
    section: tuple = ()     # 3 landmarks: the model is cut there and only the front part shown


def _widths(jaw, teeth, kind="width"):
    """The mesiodistal widths, from the right side to the left."""
    names = [f"R{n}" for n in reversed(teeth)] + [f"L{n}" for n in teeth]
    return tuple(Line(f"{jaw}{name} md", kind) for name in names)


def _bolton(jaw):
    return _widths(jaw, (1, 2, 3), "front_teeth") + _widths(jaw, (4, 5, 6), "back_teeth")


def _segments(jaw):
    return tuple(Line(f"{jaw} S{n}", "segment_odd" if n % 2 else "segment_even", f"S{n}")
                 for n in range(1, 7))


def _pont():
    return (Line("upper MMV", "mmv", "MMV", "in"), Line("upper MPV", "mpv", "MPV", "in")
            ) + _widths("U", (1, 2))


PHOTOS = (
    Photo("arch_symmetry_upper.png", SYMMETRY, "upper"),
    Photo("arch_symmetry_lower.png", SYMMETRY, "lower"),
    Photo("arch_perimeter_upper.png", arch_perimeter.NAME, "upper",
          (Line("upper Space available", "perimeter", "Arch perimeter", "in"),)
          + _widths("U", (1, 2, 3, 4, 5))),
    Photo("arch_perimeter_lower.png", arch_perimeter.NAME, "lower",
          (Line("lower Space available", "perimeter", "Arch perimeter", "in"),)
          + _widths("L", (1, 2, 3, 4, 5))),
    Photo("lundstrom_upper.png", lundstrom.NAME, "upper", _segments("upper")),
    Photo("lundstrom_lower.png", lundstrom.NAME, "lower", _segments("lower")),
    Photo("bolton_upper.png", bolton.NAME, "upper", _bolton("U")),
    Photo("bolton_lower.png", bolton.NAME, "lower", _bolton("L")),
    Photo("ashley_howe_upper.png", ashley_howe.NAME, "upper",
          (Line("upper PMD", "pmd", "PMD", "in"),) + _widths("U", (1, 2, 3, 4, 5, 6))),
    Photo("ashley_howe_front.png", ashley_howe.NAME, "upper_front",
          (Line("upper PMBAW", "pmbaw", "PMBAW"),)),
    Photo("pont_upper.png", pont.NAME, "upper", _pont()),
    Photo("linder_harth_upper.png", linder_harth.NAME, "upper", _pont()),
    Photo("korkhaus_upper.png", korkhaus.NAME, "upper",
          (Line("upper Available anterior arch length", "arch_length", side="in"),)),
    Photo("korkhaus_lower.png", korkhaus.NAME, "lower",
          (Line("lower Available anterior arch length", "arch_length", side="in"),)),
    Photo("korkhaus_back.png", korkhaus.NAME, "upper_back",
          (Line("upper Posterior arch width", "arch_width"),
           Line("upper Palatal height", "palatal_height")),
          section=("palatalvault", "posteriorarchwidth.right", "posteriorarchwidth.left")),
    Photo("little_lower.png", little.NAME, "lower",
          tuple(Line(f"lower {name}", "displacement") for name in little.CONTACTS), 45.0),
    Photo("peck_lower.png", peck.NAME, "lower",
          _widths("L", (1, 2))
          + tuple(Line(f"L{name} fl", "thickness", side="in") for name in ("R2", "R1", "L1", "L2")),
          36.0),
    Photo("overjet_right.png", overjet_overbite.NAME, "right", (Line("overjet", "overjet"),), 45.0),
    Photo("overbite_right.png", overjet_overbite.NAME, "right", (Line("overbite", "overbite"),), 45.0,
          levels=(("overjet.upper", "upper_level"), ("overbite.lower", "lower_level"))),
    Photo("curve_of_spee_right.png", curve_of_spee.NAME, "lower_right",
          (Line("curve of Spee right", "spee_depth"),)),
    Photo("curve_of_spee_left.png", curve_of_spee.NAME, "lower_left",
          (Line("curve of Spee left", "spee_depth"),)),
)


def photos_for(analyses):
    """The photos of the named analyses and the symmetry photos, in the
    order of PHOTOS."""
    return [photo for photo in PHOTOS if photo.analysis == SYMMETRY or photo.analysis in analyses]


# ---------------------------------------------------------------- what to draw
@dataclass(frozen=True)
class Label:
    text: str
    kind: str
    anchor: object          # 3D point
    side: str


@dataclass
class Drawing:
    """Everything drawn on one photo, in world coordinates."""
    strokes: list           # (kind, [(start, end), ...]), the first one lowest
    dots: list              # (kind, point)
    labels: list            # Label


def symmetry_strokes():
    """The millimetre grid on the occlusal plane and the midline:
    [(kind, [(start, end), ...]), ...]."""
    strokes = [(kind, [(Vector(a), Vector(b)) for a, b in grid_lines(step, 0.0, *GRID_SIZE)])
               for kind, step in GRID_KINDS.items()]
    half = GRID_SIZE[1] / 2
    return strokes + [("midline", [(Vector((0, -half, 0)), Vector((0, half, 0)))])]


def _guides(source, fn, args):
    """[(kind, segments)] and [(kind, point)] that show what the value is
    measured from."""
    if fn in (curve_of_spee_right, curve_of_spee_left):
        guides, points = overlay._guides(source, fn, args)
        return ([("spee_plane", guides["reference"]), ("spee_curve", guides["curve"])],
                [("spee_curve", point) for point in points])
    if fn is get_perpendicular_distance and "anteriorarchlength" in args[0]:
        guides, _ = overlay._guides(source, fn, args)
        return [("premolar_line", guides["reference"] + guides.get("dashed", []))], []
    return [], []           # palatal height: measured from the posterior arch width line


def level_lines(points):
    """One horizontal line, front to back, through each point. All reach
    equally far, LEVEL_MARGIN past the first and the last point."""
    if not points:
        return []
    back = min(p.y for p in points) - LEVEL_MARGIN
    front = max(p.y for p in points) + LEVEL_MARGIN
    return [(Vector((p.x, back, p.z)), Vector((p.x, front, p.z))) for p in points]


def section_plane(source, photo):
    """(point, normal) of the plane through the three `section` landmarks of
    a photo, so the measured lines lie exactly on the cut. The normal points
    backwards, to the part that is cut away (anterior is +Y)."""
    top, right, left = (source.location(name) for name in photo.section)
    normal = (left - right).cross(top - right)
    if normal.length < 1e-6 or abs(normal.normalized().y) < 0.1:
        return right, Vector((0.0, -1.0, 0.0))      # points on one line: cut straight down
    normal.normalize()
    return right, normal if normal.y < 0 else -normal


def drawing(source, photo):
    """The Drawing of one photo. Raises KeyError if a landmark is missing:
    a photo with half of its lines would look complete."""
    if photo.analysis == SYMMETRY:
        return Drawing(symmetry_strokes(), [], [])
    entries = {label: (fn, args) for _, label, fn, args in overlay._entries()}
    result = Drawing([], [], [])
    measured = []
    level_points = [source.location(name) for name, _ in photo.levels]
    for (_, kind), point, line in zip(photo.levels, level_points, level_lines(level_points)):
        result.strokes.append((kind, [line]))
        result.dots.append((kind, point))
    for line in photo.lines:
        fn, args = entries[line.measurement]
        segments = overlay._segments(source, fn, args)
        if not segments:
            raise KeyError(line.measurement)
        strokes, dots = _guides(source, fn, args)
        result.strokes += strokes
        result.dots += dots
        measured.append((line.kind, segments))
        # small dots at both ends show where one tooth ends and the next begins
        result.dots += [(line.kind, segments[0][0]), (line.kind, segments[-1][1])]
        text = f"{fn(source, *args):.2f}"
        result.labels.append(Label(f"{line.text} {text}".strip(), line.kind,
                                   overlay.label_anchor(segments), line.side))
    result.strokes += measured
    return result


def key_kinds(result):
    """The kinds of line on a photo, each once, in the order of the colour key:
    measured lines first, then the guides."""
    kinds = []
    for kind in [label.kind for label in result.labels] + [kind for kind, _ in result.strokes]:
        if KINDS[kind][0] and kind not in kinds:
            kinds.append(kind)
    return kinds


# ---------------------------------------------------------------- photos that were skipped
NO_LANDMARKS = "landmarks not placed"
NO_CAMERA = "camera missing, press Add Missing"
FAILED = "failed, see the log file"


def finished_text(views, photos, skipped):
    """The message at the end of a rendering. views, photos = how many were
    saved; skipped = [(photo file name, reason), ...]."""
    counts = [f"{views} view(s)"] if views else []
    if photos or skipped:
        counts.append(f"{photos} analysis photo(s)")
    text = "Rendering complete: " + ", ".join(counts) + "."
    if skipped and not photos and all(reason == NO_LANDMARKS for _, reason in skipped):
        return text + " The measurement points of the chosen analyses are not placed yet."
    names = {}
    for filename, reason in skipped:
        names.setdefault(reason, []).append(filename)
    for reason, files in names.items():
        text += f" Skipped ({reason}): {', '.join(files)}."
    return text
