# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The pictures of a comparison: which ones, and what is drawn on them. No bpy.

  Compare("value")      the photos of the analysis (PHOTOS), once for each
                        timepoint, each model with its own lines and values
  Compare("position")   the superimposed models with the points of every
                        timepoint, a line from each point to where it went, and
                        the reference (Compare.views and Compare.reference)

Every timepoint has its own colour, the same on all pictures.
"""
from dataclasses import dataclass

from .analyses import compares_positions
from .analysis_photos import KINDS, VIEWS, Drawing
from .analysis_points import MODULES
from .compare import EVERY_TOOTH
from .model.anatomy import split_landmark_name
from .render_views import CAMERAS

# Colours that stay apart for colour-blind readers too (Okabe and Ito); the first
# two are those of Show in Two Colours. A sixth timepoint starts again.
TIMEPOINT_COLORS = ((0.10, 0.35, 0.75, 1.0), (1.0, 0.45, 0.05, 1.0), (0.0, 0.62, 0.45, 1.0),
                    (0.80, 0.47, 0.65, 1.0), (0.95, 0.90, 0.25, 1.0))
MODEL_TINT = 0.45            # how much white is mixed in for the model, so the points stand out
REFERENCE = "reference line"
REFERENCE_LOOK = ("Reference, on {first}", (1.0, 0.1, 0.6, 1.0), 1.0)
EVERY_TOOTH_VIEWS = ("upper", "lower")


def timepoint_colors(labels):
    return {label: TIMEPOINT_COLORS[i % len(TIMEPOINT_COLORS)] for i, label in enumerate(labels)}


def model_color(color):
    """The lighter colour of the model."""
    return (*(c + (1 - c) * MODEL_TINT for c in color[:3]), 1.0)


def looks(labels):
    """KINDS (core/analysis_photos.py) with a colour for each timepoint."""
    name, color, width = REFERENCE_LOOK
    return {**KINDS, REFERENCE: (name.format(first=labels[0]), color, width),
            **{label: (label, color, 0.8) for label, color in timepoint_colors(labels).items()}}


@dataclass(frozen=True)
class Picture:
    filename: str
    labels: tuple               # the timepoints on it
    view: str                   # key of VIEWS
    name: str = ""              # of the comparison; "" = only the models
    photo: object = None        # Photo of an analysis, for a comparison of values

    @property
    def superimposed(self):
        return self.photo is None


def pictures_for(names, labels, plain=False):
    """The Pictures of these comparisons. plain: also the five views of the
    superimposed models without anything on them."""
    pictures = []
    if plain:
        pictures += [Picture(f"superimposed_{filename}", tuple(labels), filename) for filename in CAMERAS]
    for name in names:
        module = MODULES.get(name)
        if module is not None and not compares_positions(module):
            pictures += [Picture(f"{label}_{photo.filename}", (label,), photo.view, name, photo)
                         for photo in module.PHOTOS for label in labels]
            continue
        views = EVERY_TOOTH_VIEWS if module is None else module.COMPARE.views
        pictures += [Picture(f"{name}_{view}.png", tuple(labels), view, name) for view in views]
    return pictures


def view_config(view):
    """The camera, lights and models of a view of a Picture."""
    return CAMERAS[view] if view in CAMERAS else VIEWS[view]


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
    drawing = Drawing([], [], [])
    first = stages[0]
    if not view.endswith(("right", "left")):
        lines = [(place(first, a), place(first, b)) for a, b in reference]
        if lines:
            drawing.strokes.append((REFERENCE, lines))
    names = [name for name in names if in_view(name, view)]
    if not names:
        raise NoPoints(view)
    drawing.strokes.append((first.label, []))           # in the colour key too
    for later in stages[1:]:
        drawing.strokes.append((later.label, [(place(first, n), place(later, n)) for n in names]))
    for stage in stages:
        drawing.dots += [(stage.label, place(stage, n)) for n in names]
    return drawing
