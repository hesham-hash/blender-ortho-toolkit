# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Canine retraction study: how far the upper canines went back, turned and tipped
between two timepoints, the anchorage loss of the first molars, and the closure of
the extraction space. No bpy.

The measurements are in core/model/canine_movement.py. The user chooses whose
palate is the reference, or both; nothing is chosen at first.
"""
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
    "study_molar": ("First molar to rugae line", CYAN, 1.0),
    "study_space": ("Extraction space", WHITE, 1.0),
    "study_rotation": ("Rotation, against the raphe", PINK, 1.0),
    "study_upright": ("At right angles to the occlusal plane", PALE_BLUE, 0.6),
    "study_tipping": ("Crown tipping", PINK, 1.0),
    "study_across": ("", PALE_BLUE, 0.4),
    "study_canine_back": ("Distal movement", CYAN, 1.0),
    "study_canine_moved": ("Movement, straight line", WHITE, 1.0),
    "study_molar_forward": ("Mesial movement (anchorage loss)", CYAN, 1.0),
    "study_turned": ("Change of rotation", PINK, 1.0),
    "study_tipped": ("Change of tipping", PINK, 1.0),
}
CLOSE_UP_MM = 40.0


def _text(value, unit):
    """As in the tables: two decimals, and the sign of a negative value."""
    return f"{round(value, 2) + 0.0:.2f}{unit}"


MM, DEGREES = " mm", "\N{DEGREE SIGN}"


def _value(name, way, first, stage, side):
    """A number of the table at one stage."""
    return canine.NUMBERS[f"{name}_{way}" if way else name].value(first, stage, side)


def _change(name, first, later, side):
    """The change of a superimposed number."""
    number = canine.NUMBERS.get(f"{name}_{canine.SUPERIMPOSED}") or canine.NUMBERS[name]
    return number.change(*(number.value(first, stage, side) for stage in (first, later)))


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


def _raphe_line(stage):
    """The raphe, from 5 mm behind its back point to 5 mm in front of its front point."""
    front, back = (stage.point(name) for name in canine.RAPHE)
    along = (front - back).normalized() * 5
    return [(back - along, front + along)]


def _reference(stage, reference, point):
    """The raphe and the rugae line, the line as far as this point of both sides."""
    axes, middle = canine.raphe_frame(reference), canine.rugae_middle(reference)
    ends = [stage.tooth_point(side + point[0], point[2:]) for side in canine.SIDES.values()]
    reach = [(p - middle).dot(axes.x) for p in ends]
    line = (middle + (min(reach) - 2) * axes.x, middle + (max(reach) + 2) * axes.x)
    end = "" if reference is stage else "_first"
    return Drawing([("study_raphe" + end, _raphe_line(reference)), ("study_rugae" + end, [line])],
                   [("study_rugae" + end, reference.point(name)) for name in canine.RUGAE])


def _to_rugae(name, kind, point, way, first, stage, reference, side):
    """The distance of a point to the rugae line, at right angles to it."""
    p = stage.tooth_point(side + point[0], point[2:])
    y = canine.raphe_frame(reference).y
    foot = p - (p - canine.rugae_middle(reference)).dot(y) * y
    return Drawing([(kind, [(p, foot)])], [(on_model(stage.label), p)],
                   [Label(_text(_value(name, way, first, stage, side), MM), kind, (p + foot) / 2)])


def _angle(kind, corner, a, b, radius, text, kind_a):
    """An angle with its value: two lines from the corner, and the arc between them."""
    a, b = a.normalized(), b.normalized()
    return Drawing([(kind_a, [(corner, corner + a * (radius + 2))]),
                    (kind, [(corner, corner + b * (radius + 2)), *arc(corner, a, b, radius)])], [],
                   [Label(text, kind, corner + (a + b).normalized() * radius)])


def _rotation(name, way, first, stage, reference, tooth):
    """The angle between the line of a tooth and the raphe."""
    axes, ends = canine.raphe_frame(reference), canine.TOOTH_LINES[tooth[2]]
    drawing = _angle("study_rotation", stage.tooth_point(tooth, ends[0]), axes.y,
                     canine.tooth_line(stage, tooth, axes.z), 10,
                     _text(_value(name, way, first, stage, tooth[:2]), DEGREES),
                     "study_raphe" if reference is stage else "study_raphe_first")
    drawing.dots += [(on_model(stage.label), stage.tooth_point(tooth, end)) for end in ends]
    return drawing


def _space(first, stage, side):
    a, b = stage.tooth_point(side + "3", "distal"), stage.tooth_point(side + "5", "mesial")
    return Drawing([("study_space", [(a, b)])], [(on_model(stage.label), p) for p in (a, b)],
                   [Label(_text(_value("extraction_space", "", first, stage, side), MM), "study_space",
                          (a + b) / 2)])


def _canines(first, stage, way):
    """Both canines of one model from occlusal: distance, rotation and extraction space."""
    reference = first if way == canine.SUPERIMPOSED else stage
    parts = [lambda: _reference(stage, reference, "3_cusp_tip")]
    for side in canine.SIDES.values():
        parts += [
            lambda side=side: _to_rugae("canine_to_rugae", "study_canine", "3_cusp_tip", way,
                                        first, stage, reference, side),
            lambda side=side: _space(first, stage, side),
            lambda side=side: _rotation("canine_rotation", way, first, stage, reference, side + "3")]
    return _each(parts)


def _molars(first, stage, way):
    """Both first molars of one model from occlusal: distance and rotation."""
    reference = first if way == canine.SUPERIMPOSED else stage
    parts = [lambda: _reference(stage, reference, "6_mesial")]
    for side in canine.SIDES.values():
        parts += [
            lambda side=side: _to_rugae("molar_to_rugae", "study_molar", "6_mesial", way,
                                        first, stage, reference, side),
            lambda side=side: _rotation("molar_rotation", way, first, stage, reference, side + "6")]
    return _each(parts)


def _crown(stage, tooth):
    return stage.tooth_point(tooth, "cervical_midpoint"), stage.tooth_point(tooth, "cusp_tip")


def _side(first, stage, side):
    """The tipping of one canine on one model."""
    cervical, tip = _crown(stage, side + "3")
    _, up = canine.tipping_directions(stage, first, side)
    drawing = _angle("study_tipping", cervical, -up, tip - cervical, (tip - cervical).length + 1,
                     _text(_value("canine_tipping", "", first, stage, side), DEGREES), "study_upright")
    drawing.dots += [(on_model(stage.label), stage.tooth_point(side + "3", name))
                     for name in ("cervical_midpoint", "cusp_tip", "mesial", "distal")]
    return drawing


def _along(name, kind, point, first, later, side):
    """The movement of a point along the raphe of the first model."""
    a, b = (stage.tooth_point(side + point[0], point[2:]) for stage in (first, later))
    y = canine.raphe_frame(first).y
    corner = a + (b - a).dot(y) * y
    return Drawing([("study_across", [(corner, b)]), (kind, [(a, corner)])],
                   [(on_model(first.label), a), (on_model(later.label), b)],
                   [Label(_text(_change(name, first, later, side), MM), kind, (a + corner) / 2)])


def _straight(first, later, side):
    a, b = (stage.tooth_point(side + "3", "cusp_tip") for stage in (first, later))
    return Drawing([("study_canine_moved", [(a, b)])], [],
                   [Label(_text(_change("canine_straight_line", first, later, side), MM),
                          "study_canine_moved", (a + b) / 2, "in")])


def _turned(name, first, later, tooth):
    """How a tooth turned: its line on both models, and that of the first model again
    at the later one, with the angle between them."""
    drawing, up = Drawing(), first.occlusal.z
    for stage in (first, later):
        ends = [stage.tooth_point(tooth, end) for end in canine.TOOTH_LINES[tooth[2]]]
        drawing.strokes.append((on_model(stage.label), [tuple(ends)]))
        drawing.dots += [(on_model(stage.label), p) for p in ends]
    angle = _angle("study_turned", ends[0], canine.tooth_line(first, tooth, up), canine.tooth_line(later, tooth, up),
                   12, _text(_change(name, first, later, tooth[:2]), DEGREES), "study_turned")
    return Drawing(drawing.strokes + angle.strokes, drawing.dots, angle.labels)


def _raphe(first):
    return Drawing([("study_raphe_first", _raphe_line(first))])


def _canines_moved(first, later):
    parts = [lambda: _raphe(first)]
    for side in canine.SIDES.values():
        parts += [lambda side=side: _along("canine_to_rugae", "study_canine_back", "3_cusp_tip", first, later, side),
                  lambda side=side: _straight(first, later, side)]
    return _each(parts)


def _canines_turned(first, later):
    return _each([lambda: _raphe(first), *(
        lambda side=side: _turned("canine_rotation", first, later, side + "3") for side in canine.SIDES.values())])


def _molars_moved(first, later):
    parts = [lambda: _raphe(first)]
    for side in canine.SIDES.values():
        parts += [lambda side=side: _along("molar_to_rugae", "study_molar_forward", "6_mesial", first, later, side),
                  lambda side=side: _turned("molar_rotation", first, later, side + "6")]
    return _each(parts)


def _tipped(first, later, side):
    """The crown axis of one canine on both models, and the change of its angle."""
    drawing, up = Drawing(), first.occlusal.z
    for stage in (first, later):
        cervical, tip = _crown(stage, side + "3")
        drawing.strokes += [("study_upright", [(cervical, cervical - up * ((tip - cervical).length + 3))]),
                            (on_model(stage.label), [(cervical, tip)])]
        drawing.dots += [(on_model(stage.label), cervical), (on_model(stage.label), tip)]
    drawing.labels.append(Label(_text(_change("canine_tipping", first, later, side), DEGREES), "study_tipped", tip))
    drawing.strokes.append(("study_tipped", []))
    return drawing


def _side_photos(name, labels, seen_on, draw):
    """One photo of each canine, seen as its tipping is measured on the model
    `seen_on`, so the angle on the photo is the number."""
    return [ComparePhoto(
        f"{name}_{word}.png", labels, f"upper_{word}",
        draw=lambda stages, side=side: draw(stages, side),
        turn=lambda stages, side=side: canine.tipping_directions(stages[seen_on], stages[labels[0]], side),
        close_up=CLOSE_UP_MM) for word, side in canine.SIDES.items()]


def compare_photos(labels, choices):
    """Each timepoint from occlusal, and each of its canines from the side; then
    every later timepoint on the first one, in the same views."""
    first, ways, photos = labels[0], choices["reference"], []
    for label in labels:
        # the first model is its own reference in both ways: the same pictures
        for way in ways[:1] if label == first else ways:
            end = "" if label == first else f"_{way}"
            for what, draw in (("canines", _canines), ("molars", _molars)):
                photos.append(ComparePhoto(
                    f"{NAME}_{label}_{what}{end}.png", (label,), "upper",
                    lambda stages, label=label, way=way, draw=draw: draw(stages[first], stages[label], way),
                    superimposed=way == canine.SUPERIMPOSED))
        if canine.SUPERIMPOSED in ways:
            photos += _side_photos(f"{NAME}_{label}", (label,), label,
                                   lambda stages, side, label=label: _side(stages[first], stages[label], side))
    for later in labels[1:] if canine.SUPERIMPOSED in ways else ():
        name = f"{NAME}_{first}_{later}"
        for what, draw in (("canines", _canines_moved), ("canines_rotation", _canines_turned),
                           ("molars", _molars_moved)):
            photos.append(ComparePhoto(
                f"{name}_{what}.png", (first, later), "upper",
                lambda stages, later=later, draw=draw: draw(stages[first], stages[later])))
        photos += _side_photos(name, (first, later), first,
                               lambda stages, side, later=later: _tipped(stages[first], stages[later], side))
    return photos
