# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Canine retraction: how far the upper canines moved, turned and tipped between
two timepoints, by the methods the user chooses. No bpy.

The methods and their calculations are in core/model/canine_movement.py. None
is chosen at first: they give different numbers for the same movement.
"""
from mathutils import Vector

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
LABEL = "Canine retraction"
TITLE = "Canine retraction"
SOURCE = "Nahidh and Yassir 2023 (review); each method has its own source"  # docs/methods.md
SETTING = "canine_movement"         # the line of the settings file with the user's usual choices

COMPARE = Compare("position")          # its pictures: compare_photos() below


def _uses(option):
    """The option is shown while a chosen method uses it."""
    return lambda choices: any(option in canine.METHODS[name].options for name in choices["methods"])


WORDS = {"canine_point": "Canine Point", "rugae_line": "Rugae Line", "tipping_view": "Tipping Seen"}
OPTIONS = (
    Option("methods", "Methods (they give different numbers)",
           tuple((name, method.label, f"{method.definition} [{method.source}]")
                 for name, method in canine.METHODS.items()), many=True),
    *(Option(name, WORDS[name], tuple((value, words, "") for value, words in values.items()),
             shown=_uses(name))
      for name, values in canine.OPTIONS.items()),
)

_TOOTH = [f"{tooth}_{end}" for tooth in canine.CANINES
          for end in ("mesial", "distal", "cusp_tip", "cervical_midpoint")] + [
              "UR6_mesiobuccal_cusp", "UL6_mesiobuccal_cusp"]
POINTS = tuple({**shared.TOOTH_POINTS, **shared.CROWN_POINTS}[name] for name in _TOOTH)
CASE_POINTS = tuple(shared.PALATE_POINTS[name] for name in (
    *canine.RAPHE, "rugae.third.right.medial", "rugae.third.left.medial"))


def _points(choices, first, wanted):
    names = {point.name for point in wanted}
    return [name for name in canine.points_needed(canine.Choice(**choices), first) if name in names]


def needed(choices):
    return _points(choices, True, POINTS)


def case_points(choices, first):
    return _points(choices, first, CASE_POINTS)


def superimposed(choices):
    return any(canine.METHODS[name].superimposed for name in choices["methods"])


def about(choices):
    return canine.methods_used(canine.Choice(**choices))


# What each method gives: {the key in its result: (its name in the tables, what it says)}
def _on_each(name, change):
    return {"first": (name, "first"), "later": (name, "later"), change: (change, "change")}


RESULTS = {
    "along_raphe": {"distal_movement": ("distal_movement", "change")},
    "rugae_line": _on_each("position", "distal_movement"),
    "straight_line": {"distance": ("distance", "change")},
    "canine_to_molar": _on_each("distance", "shortening"),
    "rotation": _on_each("angle", "change"),
    "rotation_own_raphe": _on_each("angle", "change"),
    "tipping": _on_each("angle", "change"),
}


def compare(first, later, choices):
    """([Number], [what could not be measured, and why])."""
    choice = canine.Choice(**choices)
    values, problems = canine.measure(first, later, choice)
    numbers = []
    for name, method in canine.METHODS.items():
        if name not in choice.methods:
            continue
        # the choices are in the name: other choices give other numbers
        chosen = [getattr(choice, option) for option in method.options if option != "canine_point"]
        points = choice.canine_points() if "canine_point" in method.options else (None,)
        for tooth in canine.CANINES:
            for point in points:
                result = values.get(name, {}).get(tooth, {})
                result = result.get(point, {}) if point else result
                for key, (what, at) in RESULTS[name].items():
                    parts = [name if name.startswith("canine") else f"canine_{name}",
                             *chosen, *([point] if point else []), what]
                    numbers.append(Number(
                        "_".join(parts), "upper", "deg" if method.unit == "degrees" else method.unit,
                        result.get(key), "right" if tooth[1] == "R" else "left", tooth, at))
    return numbers, problems


# ---------------------------------------------------------------- the pictures
# In the case file: what each timepoint measures on its own model, and the movement
# on the superimposed models. The numbers come from the same functions as the table.
LINE_KINDS = {
    "canine_raphe": ("Raphe, and the rotation against it", PINK, 1.0),
    "canine_raphe_first": ("Raphe of the first model, and the rotation against it", LILAC, 1.0),
    "canine_ruga": ("Third ruga, at right angles to the raphe", PALE_BLUE, 0.6),
    "canine_to_ruga": ("Canine to ruga, along the raphe", CYAN, 1.0),
    "canine_to_molar": ("Canine to first molar", WHITE, 1.0),
    "canine_upright": ("At right angles to the occlusal plane", PALE_BLUE, 0.6),
    "canine_tipping": ("Crown tipping", PINK, 1.0),
    "canine_reference": ("Raphe of the first model", LILAC, 1.0),
    "canine_moved_back": ("Movement along the raphe", CYAN, 1.0),
    "canine_across": ("", PALE_BLUE, 0.4),
    "canine_moved": ("Movement, straight line", WHITE, 1.0),
    "canine_turned": ("Change of rotation", PINK, 1.0),
    "canine_tipped": ("Change of tipping", PINK, 1.0),
}
POINT_WORDS = {"cusp_tip": "cusp tip", "cervical_midpoint": "cervical"}
SIDES = {"UR3": "right", "UL3": "left"}
CLOSE_UP_MM = 40.0
ON_EACH = ("rugae_line", "canine_to_molar", "rotation", "rotation_own_raphe")


def _text(value, unit, words=""):
    """As in the tables: two decimals, and the sign of a negative value."""
    number = f"{round(value, 2) + 0.0:.2f}"
    return f"{words} {number}{unit}".strip()


def _value(method, first, stage, tooth, choice, key, point=None):
    return canine.METHODS[method].measure(first, stage, tooth, choice, point)[key]


def _raphe_line(stage):
    """The raphe, from 5 mm behind its back point to 5 mm in front of its front point."""
    front, back = (stage.point(name) for name in canine.RAPHE)
    along = (front - back).normalized() * 5
    return [(back - along, front + along)]


def _named(choice, point):
    """The point is only named when there are two of them."""
    return POINT_WORDS[point] if len(choice.canine_points()) > 1 else ""


def _draw_ruga_distance(drawing, first, stage, tooth, choice):
    axes = canine.raphe_frame(stage)
    sides = ("right", "left") if choice.rugae_line == "midpoint" else (SIDES[tooth],)
    ends = [stage.point(canine.RUGA.format(side=side)) for side in sides]
    line = sum(ends, Vector()) / len(ends)
    on_raphe = line - (line - axes.origin).dot(axes.x) * axes.x
    points = [stage.tooth_point(tooth, name) for name in choice.canine_points()]
    furthest = max((abs((p - on_raphe).dot(axes.x)) for p in points)) + 2
    outward = axes.x if tooth[1] == "R" else -axes.x
    drawing.strokes.append(("canine_ruga", [(on_raphe, on_raphe + outward * furthest)]))
    drawing.dots += [("canine_ruga", p) for p in ends]
    for name, p in zip(choice.canine_points(), points):
        foot = p - (p - line).dot(axes.y) * axes.y
        drawing.strokes.append(("canine_to_ruga", [(p, foot)]))
        value = _value("rugae_line", first, stage, tooth, choice, "later", name)
        drawing.labels.append(Label(_text(value, " mm", _named(choice, name)), "canine_to_ruga", (p + foot) / 2))


def _draw_molar_distance(drawing, first, stage, tooth, choice):
    a, b = stage.tooth_point(tooth, "cusp_tip"), stage.tooth_point(tooth[:2] + "6", "mesiobuccal_cusp")
    drawing.strokes.append(("canine_to_molar", [(a, b)]))
    drawing.dots.append((on_model(stage.label), b))
    value = _value("canine_to_molar", first, stage, tooth, choice, "later")
    drawing.labels.append(Label(_text(value, " mm"), "canine_to_molar", (a + b) / 2))


def _draw_angle(drawing, kind, corner, a, b, radius, text, kind_a=""):
    """An angle with its value: two lines from the corner, and the arc between them.
    kind_a: another kind for the line in the direction a."""
    a, b = a.normalized(), b.normalized()
    drawing.strokes += [(kind_a or kind, [(corner, corner + a * (radius + 2))]),
                        (kind, [(corner, corner + b * (radius + 2)), *arc(corner, a, b, radius)])]
    drawing.labels.append(Label(text, kind, corner + (a + b).normalized() * radius))


def _draw_rotation(drawing, method, kind, radius, first, stage, tooth, choice):
    axes = canine.raphe_frame(first if method == "rotation" else stage)
    _draw_angle(drawing, kind, stage.tooth_point(tooth, "distal"), axes.y,
                canine.mesiodistal_line(stage, tooth, axes.z), radius,
                _text(_value(method, first, stage, tooth, choice, "later"), "\N{DEGREE SIGN}"))


def _occlusal(first, stage, choice):
    """The distances and the rotation of both canines on one model."""
    drawing, chosen = Drawing(), set(choice.methods)
    against_first = "rotation" in chosen and not (stage is first and "rotation_own_raphe" in chosen)
    if against_first and stage is not first:
        drawing.strokes.append(("canine_raphe_first", _raphe_line(first)))
    if chosen & {"rugae_line", "rotation_own_raphe"} or (against_first and stage is first):
        drawing.strokes.append(("canine_raphe", _raphe_line(stage)))
    for tooth in canine.CANINES:
        if "rugae_line" in chosen:
            _draw_ruga_distance(drawing, first, stage, tooth, choice)
        if "canine_to_molar" in chosen:
            _draw_molar_distance(drawing, first, stage, tooth, choice)
        if "rotation_own_raphe" in chosen:
            _draw_rotation(drawing, "rotation_own_raphe", "canine_raphe", 10, first, stage, tooth, choice)
        if against_first:
            kind = "canine_raphe" if stage is first else "canine_raphe_first"
            _draw_rotation(drawing, "rotation", kind, 13, first, stage, tooth, choice)
        drawing.dots += _canine_dots(stage, tooth, choice, ON_EACH)
    return drawing


def _canine_dots(stage, tooth, choice, methods):
    """The points of a canine that these methods use, of those that are chosen."""
    chosen = canine.Choice(**{**vars(choice), "methods": tuple(m for m in choice.methods if m in methods)})
    return [(on_model(stage.label), stage.tooth_point(tooth, name.split("_", 1)[1]))
            for name in canine.points_needed(chosen) if name.startswith(tooth + "_")]


def _crown(stage, tooth):
    return stage.tooth_point(tooth, "cervical_midpoint"), stage.tooth_point(tooth, "cusp_tip")


def _side(first, stage, tooth, choice):
    """The tipping of one canine on one model."""
    drawing = Drawing(dots=_canine_dots(stage, tooth, choice, ("tipping",)))
    cervical, tip = _crown(stage, tooth)
    _, up = canine.tipping_directions(first, stage, tooth, choice)
    _draw_angle(drawing, "canine_tipping", cervical, -up, tip - cervical, (tip - cervical).length + 1,
                _text(_value("tipping", first, stage, tooth, choice, "later"), "\N{DEGREE SIGN}"),
                "canine_upright")
    return drawing


def _movement(first, later, choice):
    """How far both canines moved, on the superimposed models."""
    drawing, chosen = Drawing(), set(choice.methods)
    if "along_raphe" in chosen:
        drawing.strokes.append(("canine_reference", _raphe_line(first)))
    for tooth in canine.CANINES:
        for name in choice.canine_points():
            a, b = (stage.tooth_point(tooth, name) for stage in (first, later))
            words = _named(choice, name)
            if "along_raphe" in chosen:
                value = _value("along_raphe", first, later, tooth, choice, "distal_movement", name)
                back = a - value * canine.raphe_frame(first).y
                drawing.strokes += [("canine_across", [(back, b)]), ("canine_moved_back", [(a, back)])]
                drawing.labels.append(Label(_text(value, " mm", words), "canine_moved_back", (a + back) / 2))
            if "straight_line" in chosen:
                value = _value("straight_line", first, later, tooth, choice, "distance", name)
                drawing.strokes.append(("canine_moved", [(a, b)]))
                drawing.labels.append(Label(_text(value, " mm", words), "canine_moved", (a + b) / 2, "in"))
            drawing.dots += [(on_model(first.label), a), (on_model(later.label), b)]
    return drawing


def _turned(first, later, choice):
    """How both canines turned: the mesiodistal line on both models, and that of the
    first model again at the later one, with the angle between them."""
    drawing, up = Drawing([("canine_reference", _raphe_line(first))]), first.occlusal.z
    for tooth in canine.CANINES:
        for stage in (first, later):
            ends = [stage.tooth_point(tooth, end) for end in ("distal", "mesial")]
            drawing.strokes.append((on_model(stage.label), [tuple(ends)]))
            drawing.dots += [(on_model(stage.label), p) for p in ends]
        _draw_angle(drawing, "canine_turned", later.tooth_point(tooth, "distal"),
                    canine.mesiodistal_line(first, tooth, up), canine.mesiodistal_line(later, tooth, up), 12,
                    _text(_value("rotation", first, later, tooth, choice, "change"), "\N{DEGREE SIGN}"))
    return drawing


def _tipped(first, later, tooth, choice):
    """The crown axis of one canine on both models, and the change of its angle."""
    drawing = Drawing()
    up = first.occlusal.z
    for stage in (first, later):
        cervical, tip = _crown(stage, tooth)
        drawing.strokes += [("canine_upright", [(cervical, cervical - up * ((tip - cervical).length + 3))]),
                            (on_model(stage.label), [(cervical, tip)])]
        drawing.dots += [(on_model(stage.label), cervical), (on_model(stage.label), tip)]
    drawing.labels.append(Label(_text(_value("tipping", first, later, tooth, choice, "change"),
                                      "\N{DEGREE SIGN}"), "canine_tipped", tip))
    drawing.strokes.append(("canine_tipped", []))
    return drawing


def _side_photos(name, labels, first, seen_on, choice, draw):
    """One photo of each canine, seen as its tipping is measured on the model
    `seen_on`, so the angle on the photo is the number."""
    if "tipping" not in choice.methods:
        return []
    return [ComparePhoto(
        f"{name}_{side}.png", labels, f"upper_{side}",
        draw=lambda stages, tooth=tooth: draw(stages, tooth),
        turn=lambda stages, tooth=tooth: canine.tipping_directions(
            stages[first], stages[seen_on], tooth, choice),
        close_up=CLOSE_UP_MM) for tooth, side in SIDES.items()]


def compare_photos(labels, choices):
    """Each timepoint from occlusal, and each of its canines from the side; then
    every later timepoint on the first one, in the same views."""
    choice, first, photos = canine.Choice(**choices), labels[0], []
    chosen = set(choice.methods)
    for label in labels:
        name = f"{NAME}_{label}"
        if chosen & set(ON_EACH):
            photos.append(ComparePhoto(
                f"{name}_occlusal.png", (label,), "upper",
                lambda stages, label=label: _occlusal(stages[first], stages[label], choice),
                superimposed="rotation" in chosen))
        photos += _side_photos(
            name, (label,), first, label, choice,
            lambda stages, tooth, label=label: _side(stages[first], stages[label], tooth, choice))
    for later in labels[1:]:
        name = f"{NAME}_{first}_{later}"
        for ending, methods, draw in (("movement", {"along_raphe", "straight_line"}, _movement),
                                      ("rotation", {"rotation"}, _turned)):
            if chosen & methods:
                photos.append(ComparePhoto(
                    f"{name}_{ending}.png", (first, later), "upper",
                    lambda stages, later=later, draw=draw: draw(stages[first], stages[later], choice)))
        photos += _side_photos(
            name, (first, later), first, first, choice,
            lambda stages, tooth, later=later: _tipped(stages[first], stages[later], tooth, choice))
    return photos
