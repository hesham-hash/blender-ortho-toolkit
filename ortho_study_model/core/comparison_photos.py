# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The pictures of a comparison: which ones, and what is drawn on them. No bpy.

  Compare("value")      the photos of the analysis (PHOTOS), once for each
                        timepoint, each model with its own lines and values
  Compare("position")   the pictures its file makes (compare_photos); without that,
                        the superimposed models with the points of every timepoint, a
                        line from each point to where it went, and the reference
                        (Compare.views and Compare.reference)

Every timepoint has its own colour, the same on all pictures.
"""
from dataclasses import dataclass

from mathutils import Matrix

from .analyses import compares_positions
from .analyses.parts import on_model
from .analysis_photos import KINDS, VIEWS, Drawing
from .analysis_points import MODULES
from .compare import EVERY_TOOTH
from .model.anatomy import split_landmark_name
from .render_views import CAMERAS

# The colour of each timepoint's model, as it looks on the screen (sRGB): dark, so that
# the lines stand out, and far apart from each other. A sixth timepoint starts again.
TIMEPOINT_COLORS = ((0.04, 0.36, 0.15, 1.0),        # dark green
                    (0.66, 0.53, 0.0, 1.0),        # dark yellow
                    (0.08, 0.24, 0.70, 1.0),        # dark blue
                    (0.68, 0.08, 0.10, 1.0),        # dark red
                    (0.42, 0.14, 0.58, 1.0))        # dark purple
# The same colours, light: for the points and lines of a timepoint.
POINT_COLORS = ((0.45, 1.00, 0.55, 1.0), (1.00, 0.90, 0.30, 1.0), (0.50, 0.75, 1.00, 1.0),
                (1.00, 0.60, 0.55, 1.0), (0.88, 0.65, 1.00, 1.0))
REFERENCE = "reference line"
REFERENCE_LOOK = ("Reference, on {first}", (1.0, 0.1, 0.6, 1.0), 1.0)
EVERY_TOOTH_VIEWS = ("upper", "lower")


def timepoint_colors(labels):
    return {label: TIMEPOINT_COLORS[i % len(TIMEPOINT_COLORS)] for i, label in enumerate(labels)}


def scene_color(color):
    """The colour Blender needs for an object, so that it looks like `color` on the
    screen: Blender calculates with linear values."""
    def linear(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (*(linear(c) for c in color[:3]), 1.0)


def looks(labels):
    """KINDS (core/analysis_photos.py) with a colour for each timepoint, and a
    light one for its points."""
    name, color, width = REFERENCE_LOOK
    light = {on_model(label): ("", POINT_COLORS[i % len(POINT_COLORS)], 0.8)
             for i, label in enumerate(labels)}
    return {**KINDS, REFERENCE: (name.format(first=labels[0]), color, width), **light,
            **{label: (label, color, 1.5) for label, color in timepoint_colors(labels).items()}}


@dataclass(frozen=True)
class Picture:
    filename: str
    labels: tuple               # the timepoints on it
    view: str                   # key of VIEWS
    name: str = ""              # of the comparison; "" = only the models
    photo: object = None        # Photo of an analysis, for a comparison of values
    own: object = None          # ComparePhoto of an analysis that makes its own pictures

    @property
    def in_case_file(self):
        """The models are where they are in the case file, not in their own files."""
        return self.photo is None

    @property
    def superimposed(self):
        """The models have to be superimposed for it."""
        return self.in_case_file and (self.own is None or self.own.superimposed)

    @property
    def close_up(self):
        return (self.photo or self.own).close_up if self.photo or self.own else 0.0


def pictures_for(names, labels, plain=False, choices=None):
    """The Pictures of these comparisons. plain: also the five views of the
    superimposed models without anything on them. choices: {name of an analysis:
    what is chosen in it}."""
    pictures = []
    if plain:
        pictures += [Picture(f"superimposed_{filename}", tuple(labels), filename) for filename in CAMERAS]
    for name in names:
        module = MODULES.get(name)
        if module is not None and not compares_positions(module):
            pictures += [Picture(f"{label}_{photo.filename}", (label,), photo.view, name, photo)
                         for photo in module.PHOTOS for label in labels]
            continue
        if hasattr(module, "compare_photos"):
            pictures += [Picture(own.filename, tuple(own.labels), own.view, name, own=own)
                         for own in module.compare_photos(labels, choices[name])]
            continue
        views = EVERY_TOOTH_VIEWS if module is None else module.COMPARE.views
        pictures += [Picture(f"{name}_{view}.png", tuple(labels), view, name) for view in views]
    return pictures


def view_config(view):
    """The camera, lights and models of a view of a Picture."""
    return CAMERAS[view] if view in CAMERAS else VIEWS[view]


def turned(forward, up):
    """The matrix that turns the models so that `forward` is the front (+Y) and `up` is
    up (+Z), as in an aligned file. The cameras and lights can then stay as they are."""
    side = forward.cross(up)
    return Matrix((side, forward, up)).to_4x4()


def place(stage, name):
    """Where a point is on a stage (canine_movement.Stage). Raises KeyError."""
    tooth = split_landmark_name(name)
    try:
        return stage.tooth_point(tooth[0].name, tooth[1]) if tooth else stage.point(name)
    except LookupError:
        raise KeyError(f"{name} in {stage.label}") from None


def in_view(name, view):
    """From the side only the teeth of that side, and never the lower ones on a
    view of the upper model."""
    tooth = split_landmark_name(name)
    if tooth is None:
        return not view.endswith(("right", "left"))
    tooth = tooth[0].name
    if view.endswith(("right", "left")) and tooth[1] != ("R" if view.endswith("right") else "L"):
        return False
    return tooth[0] == ("L" if view.startswith("lower") else "U")


def every_tooth_points(stages):
    """The tooth points that every stage has."""
    names = [{f"{tooth.id.name}_{point}" for tooth in stage.model.all_teeth() for point in tooth.landmarks}
             for stage in stages]
    return sorted(set.intersection(*names))


class NoPoints(KeyError):
    """No chosen tooth is seen in this view: there is no such picture."""


def position_drawing(stages, names, reference, view):
    """The Drawing of a comparison of positions. names: the points that moved;
    reference: ((point, point), ...) on the first stage. Raises KeyError for a
    point that is missing: a picture with half of its points looks complete."""
    drawing = Drawing()
    first = stages[0]
    if not view.endswith(("right", "left")):
        lines = [(place(first, a), place(first, b)) for a, b in reference]
        if lines:
            drawing.strokes.append((REFERENCE, lines))
    names = [name for name in names if in_view(name, view)]
    if not names:
        raise NoPoints(view)
    for later in stages[1:]:
        drawing.strokes.append((on_model(later.label), [(place(first, n), place(later, n)) for n in names]))
    for stage in stages:
        drawing.dots += [(on_model(stage.label), place(stage, n)) for n in names]
    return drawing
