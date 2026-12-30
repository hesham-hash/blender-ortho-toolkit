# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Canine retraction: how far the upper canines moved, turned and tipped between
two timepoints, by the methods the user chooses. No bpy.

The methods and their calculations are in core/model/canine_movement.py. None
is chosen at first: they give different numbers for the same movement.
"""
from ..model import canine_movement as canine
from . import shared
from .parts import Compare, Number, Option

NAME = "canine_retraction"
LABEL = "Canine retraction"
TITLE = "Canine retraction"
SOURCE = "Nahidh and Yassir 2023 (review); each method has its own source"  # docs/methods.md
SETTING = "canine_movement"         # the line of the settings file with the user's usual choices

COMPARE = Compare("position", views=("upper", "upper_right", "upper_left"),
                  reference=(canine.RAPHE,))


def _uses(option):
    """The option is shown while a chosen method uses it."""
    return lambda choices: any(option in canine.METHODS[name].options for name in choices["methods"])


WORDS = {"canine_point": "Canine Point", "rugae_line": "Rugae Line", "rotation_points": "Rotation Points"}
OPTIONS = (
    Option("methods", "Methods (they give different numbers)",
           tuple((name, method.label, f"{method.definition} [{method.source}]")
                 for name, method in canine.METHODS.items()), many=True),
    *(Option(name, WORDS[name], tuple((value, words, "") for value, words in values.items()),
             shown=_uses(name))
      for name, values in canine.OPTIONS.items()),
)

_TOOTH = [f"{tooth}_{end}" for tooth in canine.CANINES
          for end in ("mesial", "distal", "cusp_tip", "cervical_midpoint", "mesial_marginal_ridge",
                      "distal_marginal_ridge")] + ["UR6_mesiobuccal_cusp", "UL6_mesiobuccal_cusp"]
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
