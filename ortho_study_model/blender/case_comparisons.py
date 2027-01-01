# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""What can be compared in a case file, what is missing for it and where, and
the comparisons themselves. Uses bpy.

Which analyses there are, and what is chosen inside them (methods, teeth), is
read from the timepoint files; nothing is chosen a second time here. The
calculations are in core/compare.py.
"""
from dataclasses import dataclass, field

import bpy

from . import case_points, case_stages
from .placed_points import is_placed
from ..core import compare
from ..core.analyses import compares_positions
from ..core.analysis_choices import asked_by, first_choices, nothing_chosen
from ..core.analysis_points import MODULES, choice_names
from ..core.measurements import gather_measurements
from ..core.model.anatomy import split_landmark_name


def names_and_labels():
    """[(name, label)] of everything that can be in the list, in its order."""
    return [(name, MODULES[name].LABEL) for name in choice_names()] + [
        (compare.EVERY_TOOTH, compare.EVERY_TOOTH_LABEL)]


def not_read():
    """The stages whose choices were never read (an older case file)."""
    return [label for label in case_stages.stage_instances()
            if case_stages.stage_choices(label) is None]


def listed():
    """The names to show in the panel: every analysis that is ticked in a
    timepoint file, and the movement of every tooth."""
    ticked = set()
    for label in case_stages.stage_instances():
        ticked.update((case_stages.stage_choices(label) or ([], {}))[0])
    return [name for name in choice_names() if name in ticked] + [compare.EVERY_TOOTH]


def ticked(scene):
    """The names the user wants to compare, of those in the list."""
    return [name for name in listed() if getattr(scene.ortho_comparisons, name)]


def choices_of(name):
    """(choices inside an analysis, the stage they come from, the stages whose
    file has other choices). The first timepoint that has a choice decides."""
    module = MODULES[name]
    used, source, others = first_choices(module), "", []
    for label in case_stages.stage_instances() if module.OPTIONS else ():
        names, choices = case_stages.stage_choices(label) or ([], {})
        if name not in names or nothing_chosen(module, choices.get(name) or first_choices(module)):
            continue
        if not source:
            used, source = choices[name], label
        elif choices[name] != used:
            others.append(label)
    return used, source, others


def needs_superimposition(name):
    if name == compare.EVERY_TOOTH:
        return True
    return bool(MODULES[name].superimposed(choices_of(name)[0]))


def points_in_file(name):
    """The points an analysis needs in each timepoint file."""
    return [] if name == compare.EVERY_TOOTH else MODULES[name].needed(choices_of(name)[0])


def points_in_case(names, label):
    """The points these analyses need here, on one stage, for the reference."""
    first = label == next(iter(case_stages.stage_instances()))
    points = []
    for name in names:
        if name != compare.EVERY_TOOTH:
            points += MODULES[name].case_points(choices_of(name)[0], first)
    return [point for point in case_stages.DESCRIPTIONS if point in points]


def what_points_are_for(names, label):
    """{point: [what it is for]} of points_in_case(names, label)."""
    first = label == next(iter(case_stages.stage_instances()))
    reasons = {}
    for name in names:
        if name != compare.EVERY_TOOTH:
            for point, found in asked_by(MODULES[name], choices_of(name)[0], first).items():
                reasons.setdefault(point, []).extend(found)
    return reasons


@dataclass
class Lacking:
    """What one comparison still needs."""
    nothing_chosen: str = ""                     # the label of the choice that is still open
    in_file: list = field(default_factory=list)  # [(stage, [not there], [not placed yet])]
    here: list = field(default_factory=list)     # the same, for the points of this case file
    not_superimposed: list = field(default_factory=list)     # stages

    def any(self):
        return bool(self.nothing_chosen or self.in_file or self.here or self.not_superimposed)


def lacking(name, states=None):
    """The Lacking of one comparison. Only reads, so the panel can ask it.
    states: {stage: point_states()}, when it is asked for many comparisons."""
    states = states or {label: case_stages.point_states(label) for label in case_stages.stage_instances()}
    result = Lacking()
    if name != compare.EVERY_TOOTH:
        result.nothing_chosen = nothing_chosen(MODULES[name], choices_of(name)[0])
        if result.nothing_chosen:
            return result
    in_file = points_in_file(name)
    for label, state in states.items():
        for found, points in ((result.in_file, in_file), (result.here, points_in_case([name], label))):
            absent, waiting = case_stages.missing_points(label, points, state)
            if absent or waiting:
                found.append((label, absent, waiting))
    if needs_superimposition(name):
        result.not_superimposed = not_superimposed()
    return result


def not_superimposed():
    """The later stages that do not lie on the first one."""
    instances = case_stages.stage_instances()
    first = next(iter(instances), "")
    return [label for label, instance in instances.items()
            if label != first and instance.get("ortho_superimposed_on") != first]


def every_point(names):
    """All points these comparisons use. The movement of every tooth uses the
    points of all teeth."""
    points = {point for name in names for point in points_in_file(name)}
    points.update(point for label in case_stages.stage_instances()
                  for point in points_in_case(names, label))
    if compare.EVERY_TOOTH in names:
        points.update(point for label in case_stages.stage_instances()
                      for point in case_stages.point_states(label) if split_landmark_name(point))
    return points


def stage_reports():
    """{stage: what Export measures in its own file, not rounded}."""
    case_stages.refresh_stages()
    reports = {}
    for label in case_stages.stage_instances():
        waiting = [obj.name for obj in case_stages.stage_objects(label)
                   if not obj.is_missing and not is_placed(obj)]
        reports[label], _ = gather_measurements(case_stages.StageSource(label), label,
                                                {"not_placed": waiting})
    return reports


def run(names):
    """(the Comparisons of these names, in their order; the general movement
    report or {}; {stage: where its occlusal plane comes from})."""
    modules = [MODULES[name] for name in names if name != compare.EVERY_TOOTH]
    positions = [module for module in modules if compares_positions(module)]
    reports = stage_reports() if len(positions) < len(modules) else {}
    stages, planes, movement, done = [], {}, {}, []
    if positions:
        points = [p.name for module in positions for p in (*module.POINTS, *module.CASE_POINTS)]
        stages, planes = case_stages.read_compared_stages(points)
    for module in modules:
        done.append(compare.compare(module, reports, stages, choices_of(module.NAME)[0]))
    if compare.EVERY_TOOTH in names:
        case, _ = case_stages.read_case(bpy.path.display_name_from_filepath(bpy.data.filepath))
        movement, general = compare.every_tooth(case)
        done.append(general)
    return done, movement, planes


def is_case_point(obj):
    """The stage of a point that was placed in this case file, or ""."""
    if obj is None or obj.library is not None or obj.parent is None:
        return ""
    instance = case_stages.stage_instances().get(obj.parent.name)
    if instance is None or obj not in case_points.points_of(instance).values():
        return ""
    return instance.name
