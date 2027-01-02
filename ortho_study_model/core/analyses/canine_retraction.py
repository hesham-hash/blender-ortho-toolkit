# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Canine retraction study: how far the upper canines went back, turned and tipped
between two timepoints, the anchorage loss of the first molars, and the closure of
the extraction space. No bpy.

The measurements are in core/model/canine_movement.py. The user chooses whose
palate is the reference, or both; nothing is chosen at first.
"""
from mathutils import Matrix

from ..model import canine_movement as canine
from . import shared
from .parts import (
    CYAN,
    LILAC,
    PALE_BLUE,
    PINK,
    WHITE,
    Compare,
    ComparePhoto,
    Drawing,
    Label,
    Number,
    Option,
    arc,
    on_model,
)

NAME = "canine_retraction"
LABEL = "Canine retraction study"
TITLE = "Canine retraction study"
SOURCE = "Nahidh and Yassir 2023 (review); each measurement has its own source"  # docs/methods.md
SETTING = "canine_retraction"       # the line of the settings file with the user's usual choice

COMPARE = Compare("position")          # its pictures: compare_photos() below

OPTIONS = (
    Option("reference", "Reference", (
        (canine.SUPERIMPOSED, canine.WAYS[canine.SUPERIMPOSED],
         "The raphe and the rugae line of the first model, for every timepoint. The later models have to "
         "be superimposed on it. Tipping and the straight line movement are only measured this way"),
        (canine.EACH_MODEL, canine.WAYS[canine.EACH_MODEL],
         "Each model with its own raphe and rugae line. No superimposition is needed")), many=True),
)

_TOOTH = [side + point for side in canine.SIDES.values() for point in canine.TOOTH_POINTS]
POINTS = tuple({**shared.TOOTH_POINTS, **shared.CROWN_POINTS}[name] for name in _TOOTH)
CASE_POINTS = tuple(shared.PALATE_POINTS[name] for name in (*canine.RAPHE, *canine.RUGAE))


def _points(choices, first, wanted):
    names = {point.name for point in wanted}
    return [name for name in canine.points_needed(choices["reference"], first) if name in names]


def needed(choices):
    return _points(choices, True, POINTS)


def case_points(choices, first):
    return _points(choices, first, CASE_POINTS)


def superimposed(choices):
    return canine.SUPERIMPOSED in choices["reference"]


def about(choices):
    return canine.definitions(choices["reference"])


def compare(first, later, choices):
    """([Number], [what could not be measured, and why])."""
    values, problems = canine.measure(first, later, choices["reference"])
    numbers = []
    for number in canine.numbers_of(choices["reference"]):
        m = number.measurement
        at = {"change": number.changed}
        if not m.only_change:
            at = {"first": number.name, "later": number.name, **at}
        for side, teeth in canine.SIDES.items():
            result = values.get(number.name, {}).get(side, {})
            numbers += [Number(name, "upper", "deg" if m.unit == "degrees" else m.unit, result.get(key),
                               side, teeth + m.tooth if m.tooth else "", key) for key, name in at.items()]
    return numbers, problems


# ---------------------------------------------------------------- the pictures
# In the case file: what each timepoint measures on its own model, and the movement
# on the superimposed models. The numbers come from the same functions as the table.
LINE_KINDS = {
    "study_raphe": ("Raphe", LILAC, 1.0),
    "study_raphe_first": ("Raphe of the first model", LILAC, 1.0),
    "study_rugae": ("Rugae line", PALE_BLUE, 0.8),
    "study_rugae_first": ("Rugae line of the first model", PALE_BLUE, 0.8),
    "study_canine": ("Canine to rugae line", CYAN, 1.0),
    "study_molar": ("First molar to rugae line", WHITE, 1.0),
    "study_space": ("Extraction space", WHITE, 1.0),
    "study_rotation": ("Rotation, against the raphe", PINK, 1.0),
    "study_upright": ("At right angles to the occlusal plane", PALE_BLUE, 0.6),
    "study_tipping": ("Crown tipping", PINK, 1.0),
    "study_canine_moved": ("Movement, straight line", WHITE, 1.0),
}
CLOSE_UP_MM = 40.0
FAR_MM = 45.0                           # a molar line meets the raphe closer than this


def _text(value, unit):
    """As in the tables: two decimals, and the sign of a negative value."""
    return f"{round(value, 2) + 0.0:.2f}{unit}"


MM, DEGREES = " mm", "\N{DEGREE SIGN}"


def _value(name, way, first, stage, side):
    """A number of the table at one stage."""
    return canine.NUMBERS[f"{name}_{way}" if way else name].value(first, stage, side)


def _each(parts):
    """One Drawing of several parts, each a function without arguments. A part with a
    missing point is left out, like its number in the table; if nothing is left, the
    error says why."""
    drawing, problems = Drawing(), []
    for part in parts:
        try:
            one = part()
        except (LookupError, ValueError) as problem:
            problems.append(problem)
            continue
        drawing.strokes += one.strokes
        drawing.dots += one.dots
        drawing.labels += one.labels
    if not drawing.labels:
        raise problems[0]
    return drawing


def _raphe(reference, *stages):
    """The raphe as a stroke, from 5 mm behind its back point to 5 mm in front of its
    front point. The colour key says whose it is when other models are measured with it."""
    front, back = (reference.point(name) for name in canine.RAPHE)
    along = (front - back).normalized() * 5
    kind = "study_raphe" if all(stage is reference for stage in stages) else "study_raphe_first"
    return kind, [(back - along, front + along)]


DISTANCES = (("canine_to_rugae", "3_cusp_tip", "study_canine"), ("molar_to_rugae", "6_mesial", "study_molar"))


def _rugae_line(reference, stages):
    """The raphe and the rugae line of the reference, the line as far as the canines
    and molars of these models."""
    axes, middle = canine.raphe_frame(reference), canine.rugae_middle(reference)
    reach = [-5.0, 5.0]
    for stage in stages:
        for side in canine.SIDES.values():
            for _, point, _ in DISTANCES:
                try:
                    reach.append((stage.tooth_point(side + point[0], point[2:]) - middle).dot(axes.x))
                except LookupError:
                    pass                                # said where its distance is drawn
    line = (middle + (min(reach) - 2) * axes.x, middle + (max(reach) + 2) * axes.x)
    kind = "study_rugae" if stages[-1] is reference else "study_rugae_first"
    return Drawing([_raphe(reference, *stages), (kind, [line])],
                   [(kind, reference.point(name)) for name in canine.RUGAE])


def _to_rugae(name, point, kind, words, way, first, stage, side):
    """The distance of a point to the rugae line, at right angles to it."""
    reference = first if way == canine.SUPERIMPOSED else stage
    p = stage.tooth_point(side + point[0], point[2:])
    y = canine.raphe_frame(reference).y
    foot = p - (p - canine.rugae_middle(reference)).dot(y) * y
    text = f"{words} {_text(_value(name, way, first, stage, side), MM)}".strip()
    return Drawing([(kind, [(p, foot)])], [(on_model(stage.label), p)], [Label(text, kind, (p + foot) / 2)])


def _angle(kind, corner, a, b, radius, text, kind_a):
    """An angle with its value: two lines from the corner, and the arc between them."""
    a, b = a.normalized(), b.normalized()
    return Drawing([(kind_a, [(corner, corner + a * (radius + 2))]),
                    (kind, [(corner, corner + b * (radius + 2)), *arc(corner, a, b, radius)])], [],
                   [Label(text, kind, corner + (a + b).normalized() * radius)])


def _rotation(name, way, first, stage, tooth, raphe, kind="study_rotation", words="", radius=10):
    """The angle between the line of a tooth and the raphe. For a molar the line is drawn
    on to the raphe, with the angle where they meet; for a canine the angle is at the tooth."""
    reference = first if way == canine.SUPERIMPOSED else stage
    axes, ends = canine.raphe_frame(reference), canine.TOOTH_LINES[tooth[2]]
    line = canine.tooth_line(stage, tooth, axes.z)
    start = corner = stage.tooth_point(tooth, ends[0])
    a, b = axes.y, line
    if name == "molar_rotation":
        outward, across = (start - axes.origin).dot(axes.x), line.dot(axes.x)
        if abs(outward) < FAR_MM * abs(across):             # else they meet outside the picture
            corner = start - outward / across * line
            b = start - corner                              # the same angle, seen from the raphe
            a = axes.y if b.dot(line) > 0 else -axes.y
    text = f"{words} {_text(_value(name, way, first, stage, tooth[:2]), DEGREES)}".strip()
    drawing = _angle(kind, corner, a, b, radius, text, raphe)
    drawing.strokes.append((kind, [(start, corner)]))
    drawing.dots += [(on_model(stage.label), stage.tooth_point(tooth, end)) for end in ends]
    return drawing


def _distances(first, stage, way):
    """The canines and the first molars of one model to the rugae line."""
    reference = first if way == canine.SUPERIMPOSED else stage
    return _each([lambda: _rugae_line(reference, [stage]), *(
        lambda side=side, name=name, point=point, kind=kind: _to_rugae(
            name, point, kind, "", way, first, stage, side)
        for side in canine.SIDES.values() for name, point, kind in DISTANCES)])


def _rotations(name, tooth):
    """The rotation of both canines, or of both first molars, of one model."""
    def draw(first, stage, way):
        reference = first if way == canine.SUPERIMPOSED else stage
        return _each([lambda: Drawing([_raphe(reference, stage)]), *(
            lambda side=side: _rotation(name, way, first, stage, side + tooth, _raphe(reference, stage)[0])
            for side in canine.SIDES.values())])
    return draw


def _spaces(stage):
    """The extraction space of both sides of one model."""
    def space(side):
        a, b = stage.tooth_point(side + "3", "distal"), stage.tooth_point(side + "5", "mesial")
        return Drawing([("study_space", [(a, b)])], [(on_model(stage.label), p) for p in (a, b)],
                       [Label(_text(_value("extraction_space", "", stage, stage, side), MM), "study_space",
                              (a + b) / 2)])
    return _each([lambda side=side: space(side) for side in canine.SIDES.values()])


def _side(first, stage, side, kind="study_tipping", words=""):
    """The tipping of one canine on one model."""
    cervical, tip = (stage.tooth_point(side + "3", name) for name in ("cervical_midpoint", "cusp_tip"))
    _, up = canine.tipping_directions(stage, first, side)
    text = f"{words} {_text(_value('canine_tipping', '', first, stage, side), DEGREES)}".strip()
    drawing = _angle(kind, cervical, -up, tip - cervical, (tip - cervical).length + 1, text, "study_upright")
    drawing.dots += [(on_model(stage.label), stage.tooth_point(side + "3", name))
                     for name in ("cervical_midpoint", "cusp_tip", "mesial", "distal")]
    return drawing


def _straight(first, later, side):
    a, b = (stage.tooth_point(side + "3", "cusp_tip") for stage in (first, later))
    return Drawing([("study_canine_moved", [(a, b)])], [(on_model(first.label), a), (on_model(later.label), b)],
                   [Label(_text(_value("canine_straight_line", "", first, later, side), MM),
                          "study_canine_moved", (a + b) / 2)])


def _straight_lines(first, later):
    return _each([lambda side=side: _straight(first, later, side) for side in canine.SIDES.values()])


# On two superimposed models every distance and angle is drawn for the first model, for
# the later one, and for both together: in the colour of the model, with its name. The
# change of an angle is only in the table: on a picture it is easily misunderstood.
def _distances_of(first, later, stages):
    return _each([lambda: _rugae_line(first, [first, later]), *(
        lambda stage=stage, side=side, name=name, point=point: _to_rugae(
            name, point, on_model(stage.label), stage.label, canine.SUPERIMPOSED, first, stage, side)
        for stage in stages for side in canine.SIDES.values() for name, point, _ in DISTANCES)])


def _rotations_of(name, tooth):
    def draw(first, later, stages):
        return _each([lambda: Drawing([_raphe(first, later)]), *(
            lambda stage=stage, side=side: _rotation(
                name, canine.SUPERIMPOSED, first, stage, side + tooth, "study_raphe_first", on_model(stage.label),
                stage.label, 10 if stage is first else 14)               # two arcs at one corner stay apart
            for stage in stages for side in canine.SIDES.values())])
    return draw


def _tipping_of(first, stages, side):
    """The picture is seen from the direction of the first of `stages`. A canine that rotated
    was measured in another direction, so its angle would look smaller or larger than it is:
    it is turned to the picture, around the upright line through its cervical point."""
    def draw(stage):
        drawing = _side(first, stage, side, on_model(stage.label), stage.label)
        if stage is stages[0]:
            return drawing
        seen, own = (canine.tipping_directions(s, first, side)[0] for s in (stages[0], stage))
        corner = stage.tooth_point(side + "3", "cervical_midpoint")
        drawing.dots = drawing.dots[:2]                     # not the contact points, they stay on the model
        return drawing.moved(Matrix.Translation(corner) @ own.rotation_difference(seen).to_matrix().to_4x4()
                             @ Matrix.Translation(-corner))
    return _each([lambda stage=stage: draw(stage) for stage in stages])


def _side_photos(name, labels, seen_on, draw, end=""):
    """One photo of each canine, seen as its tipping is measured on the model
    `seen_on`, so the angle on the photo is the number."""
    return [ComparePhoto(
        f"{name}_{word}{end}.png", labels, f"upper_{word}",
        draw=lambda stages, side=side: draw(stages, side),
        turn=lambda stages, side=side: canine.tipping_directions(stages[seen_on], stages[labels[0]], side),
        close_up=CLOSE_UP_MM) for word, side in canine.SIDES.items()]


def compare_photos(labels, choices):
    """Each timepoint from occlusal, and each of its canines from the side; then
    every later timepoint on the first one, in the same views."""
    first, ways, photos = labels[0], choices["reference"], []
    for label in labels:
        name = f"{NAME}_{label}"
        for what, draw in (("distances", _distances), ("canine_rotation", _rotations("canine_rotation", "3")),
                           ("molar_rotation", _rotations("molar_rotation", "6"))):
            # the first model is its own reference in both ways: the same pictures
            for way in ways[:1] if label == first else ways:
                end = "" if label == first else f"_{way}"
                photos.append(ComparePhoto(
                    f"{name}_{what}{end}.png", (label,), "upper",
                    lambda stages, label=label, way=way, draw=draw: draw(stages[first], stages[label], way),
                    superimposed=way == canine.SUPERIMPOSED))
        if ways:
            photos.append(ComparePhoto(
                f"{name}_extraction_space.png", (label,), "upper",
                lambda stages, label=label: _spaces(stages[label]), superimposed=False))
        if canine.SUPERIMPOSED in ways:
            photos += _side_photos(name, (label,), label,
                                   lambda stages, side, label=label: _side(stages[first], stages[label], side))
    for later in labels[1:] if canine.SUPERIMPOSED in ways else ():
        pair, name = (first, later), f"{NAME}_{first}_{later}"
        photos.append(ComparePhoto(f"{name}_straight_line.png", pair, "upper",
                                   lambda stages, later=later: _straight_lines(stages[first], stages[later])))
        for measured, end in (((first,), f"_{first}"), ((later,), f"_{later}"), (pair, "")):
            for what, draw in (("distances", _distances_of), ("canine_rotation", _rotations_of("canine_rotation", "3")),
                               ("molar_rotation", _rotations_of("molar_rotation", "6"))):
                photos.append(ComparePhoto(
                    f"{name}_{what}{end}.png", pair, "upper",
                    lambda stages, later=later, measured=measured, draw=draw: draw(
                        stages[first], stages[later], [stages[label] for label in measured])))
            # seen as the tipping of the measured canine is measured; both: as that of the first
            photos += _side_photos(name, pair, measured[0],
                                   lambda stages, side, measured=measured: _tipping_of(
                                       stages[first], [stages[label] for label in measured], side), end)
    return photos
