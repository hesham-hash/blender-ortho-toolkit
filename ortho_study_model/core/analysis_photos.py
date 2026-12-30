# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The photos of each analysis: which view, which lines, which colours. No bpy.

Every analysis gets one or more rendered photos with only ITS lines and
values on them (Render panel > Also Save Analysis Photos). What a photo shows is
in the file of its analysis (PHOTOS and LINE_KINDS in core/analyses/<name>.py).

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
from .analyses import REPORT_ORDER, collect
from .analyses.parts import BLUE, ORANGE, PALE_BLUE, Photo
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
    "upper_right": _view("Right", "UpperBase"),
    "upper_left": _view("Left", "UpperBase"),
    "upper_front": _view("Frontal", "UpperBase"),
    "upper_back": _view("Back", "UpperBase"),
}

# ---------------------------------------------------------------- colours
# kind of line -> (name in the colour key, colour, thickness)
KINDS = {
    "section": ("Section of the model at these points", PALE_BLUE, 0.6),
    # Symmetry grid. Blue unless another colour stands out more on the model
    # (core/grids.most_visible_color). No name = not in the colour key.
    "grid_1": ("", (*BLUE[:3], 0.4), 0.3),
    "grid_5": ("", (*BLUE[:3], 0.7), 0.5),
    "grid_10": ("Grid lines every 1, 5 and 10 mm", BLUE, 0.8),
    "midline": ("Midline", ORANGE, 1.2),
}
for _module in REPORT_ORDER:
    for _kind, _look in _module.LINE_KINDS.items():
        if KINDS.setdefault(_kind, _look) != _look:
            raise ValueError(f"core/analyses/{_module.NAME}.py: LINE_KINDS has another {_kind!r} "
                             "than an analysis before it. Give it another name.")
GRID_KINDS = {"grid_1": 1, "grid_5": 5, "grid_10": 10}      # kind -> spacing in mm
GRID_SIZE = (100, 80)       # mm, left-right and front-back: covers the whole picture

LEVEL_MARGIN = 6.0          # mm a level line goes past the points of its photo, front and back

SYMMETRY = "symmetry"       # stands in for the analysis name of the symmetry photos


PHOTOS = (
    Photo("arch_symmetry_upper.png", SYMMETRY, "upper"),
    Photo("arch_symmetry_lower.png", SYMMETRY, "lower"),
    *collect("PHOTOS", lambda photo: photo.filename),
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


def _guides(source, measurement, line):
    """[(kind, segments)] and [(kind, point)] that show what the value is
    measured from, for the guides the photo asks for."""
    if not line.guides:
        return [], []
    guides, points = overlay._guides(source, measurement)
    strokes, dots = [], []
    for style, kind in line.guides:
        segments = guides.get(style, [])
        if style == "reference":
            segments = segments + guides.get("dashed", [])
        else:
            dots += [(kind, point) for point in points]
        strokes.append((kind, segments))
    return strokes, dots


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
    entries = {m.label: m for m in overlay._entries()}
    result = Drawing([], [], [])
    measured = []
    level_points = [source.location(name) for name, _ in photo.levels]
    for (_, kind), point, line in zip(photo.levels, level_points, level_lines(level_points)):
        result.strokes.append((kind, [line]))
        result.dots.append((kind, point))
    for line in photo.lines:
        measurement = entries[line.measurement]
        segments = overlay._segments(source, measurement)
        if not segments:
            raise KeyError(line.measurement)
        strokes, dots = _guides(source, measurement, line)
        result.strokes += strokes
        result.dots += dots
        measured.append((line.kind, segments))
        # small dots at both ends show where one tooth ends and the next begins
        result.dots += [(line.kind, segments[0][0]), (line.kind, segments[-1][1])]
        text = f"{measurement.fn(source, *measurement.args):.2f}"
        anchor = overlay.label_anchor(segments)
        if measurement.unit == "deg":
            text += "\N{DEGREE SIGN}"
            anchor = overlay.label_anchor(segments, measurement.label)      # at the corner
        result.labels.append(Label(f"{line.text} {text}".strip(), line.kind, anchor, line.side))
    result.strokes += measured
    return result


def key_kinds(result, known=KINDS):
    """The kinds of line on a photo, each once, in the order of the colour key:
    measured lines first, then the guides."""
    kinds = []
    for kind in [label.kind for label in result.labels] + [kind for kind, _ in result.strokes]:
        if known[kind][0] and kind not in kinds:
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
