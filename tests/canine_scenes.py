# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The made-up case of known_movement.py as four stage files and a case file,
for tests/blender/test_canine_movement.py and scripts/validate_methods.py.
Needs Blender.

Each file is a different "scan" of the same made-up palate: moved and turned a
little, with the vertices in other places."""
import json
import math
import os

import bpy
from mathutils import Matrix, Vector

import known_movement as known
from blender_scenes import add_empty, make_stage_file, palate_z

STAGES = ("T0", *known.STAGES)
# About 0.2 mm between vertices, like a scan.
VERTICES = 150
# Where each later scan lies, compared with the first one.
SCANS = {
    "T0": (Matrix.Identity(4), 0.0),
    "T1": (Matrix.Translation((1.5, -1.0, 0.7))
           @ Matrix.Rotation(math.radians(3), 4, Vector((0.2, 0.1, 1)).normalized()), 0.37),
    "T2": (Matrix.Translation((-0.8, 1.2, -0.5))
           @ Matrix.Rotation(math.radians(2), 4, Vector((1, 0.3, -0.5)).normalized()), 0.61),
    "T3": (Matrix.Translation((0.4, 0.9, 1.1))
           @ Matrix.Rotation(math.radians(2.5), 4, Vector((-0.4, 1, 0.6)).normalized()), 0.18),
}
PALATE = {"raphe.anterior": (0, 18), "raphe.posterior": (0, 2),
          "rugae.first.right.medial": (3, 25), "rugae.first.left.medial": (-3, 25),
          "incisive_papilla": (0, 26)}


def make_stages(folder):
    """Write T0.blend ... T3.blend in `folder`. Returns {label: path}."""
    paths = {}
    for label in STAGES:
        paths[label] = os.path.join(folder, label + ".blend")
        move, offset = SCANS[label]
        make_stage_file(paths[label], move, grid_offset=offset, n=VERTICES)
        base = bpy.data.objects["UpperBase"]
        for name in [o.name for o in bpy.data.objects if o.name.startswith("UR6_mesio")]:
            bpy.data.objects.remove(bpy.data.objects[name])
        points = dict(known.tooth_landmarks(label), **known.OCCLUSAL_PLANE)
        points.update({name: (x, y, palate_z(x, y)) for name, (x, y) in PALATE.items()})
        for name, p in points.items():
            add_empty(name, Vector(p), parent=base)
        bpy.ops.wm.save_as_mainfile(filepath=paths[label])
    return paths


def new_case(folder, paths, name="case"):
    """An empty case file with the stages linked. The toolkit must be registered."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, name + ".blend"))
    for label, path in paths.items():
        assert bpy.ops.ortho.link_stage('EXEC_DEFAULT', filepath=path, label=label) == {'FINISHED'}
    return bpy.context.scene


def small_angle(matrix):
    """The rotation in `matrix`, in degrees. rotation_angle() of the toolkit
    can't see less than about 0.04 degrees (single precision), this can."""
    m = matrix
    twice_sine = math.hypot(m[2][1] - m[1][2], m[0][2] - m[2][0], m[1][0] - m[0][1])
    return math.degrees(math.atan2(twice_sine, m[0][0] + m[1][1] + m[2][2] - 1))


def superimpose_all(scene, area, points=(), start_from_points=False):
    """Press Superimpose for every later stage. Returns {label: how far it is
    from the true place: (degrees, mm at the canine cusp tip, the larger side)}."""
    s = scene.ortho_case
    s.rugae_area, s.start_from_points, s.palatal_points = area, start_from_points, set(points)
    s.fixed_stage = "T0"
    left = {}
    for label in STAGES[1:]:
        s.moving_stage = label
        assert bpy.ops.ortho.superimpose_stages() == {'FINISHED'}
        error = bpy.data.objects[label].matrix_world @ SCANS[label][0]
        tips = [known.mirrored(known.CANINE["cusp_tip"], side) for side in "RL"]
        left[label] = (small_angle(error),
                       max((error @ tip - tip).length for tip in tips))
    return left


def choose(scene, name, **chosen):
    """Tick an analysis in the case file, with these choices as if they had been
    ticked in every stage file (test_comparisons.py reads them from the files).
    Nothing chosen = the analysis is not ticked anywhere."""
    from ortho_study_model.blender import case_stages
    for instance in case_stages.stage_instances().values():
        kept = json.loads(instance[case_stages.CHOICES])
        kept["analyses"] = [n for n in kept["analyses"] if n != name] + ([name] if chosen else [])
        kept["choices"][name] = chosen
        instance[case_stages.CHOICES] = json.dumps(kept)
    setattr(scene.ortho_comparisons, name, bool(chosen))


def by_method(data, choices, at="T0->T1"):
    """The canine numbers of a report in the shape of measure(), so that
    known.result() finds them: {method: {tooth: result, or {point: result}}}."""
    from ortho_study_model.core.analyses.canine_retraction import RESULTS
    from ortho_study_model.core.model.canine_movement import METHODS
    values, found = data["comparisons"]["canine_retraction"]["values"], {}
    for method in choices["methods"]:
        options = METHODS[method].options
        chosen = [choices[option] for option in options if option != "canine_point"]
        points = {"both": ("cusp_tip", "cervical_midpoint")}.get(
            choices["canine_point"], (choices["canine_point"],)) if "canine_point" in options else (None,)
        key = known.RESULT[method]
        for tooth, side in (("UR3", "right"), ("UL3", "left")):
            for point in points:
                name = "_".join([method if method.startswith("canine") else f"canine_{method}",
                                 *chosen, *([point] if point else []), RESULTS[method][key][0]])
                entry = values.get(f"upper {side} {tooth} {name}", {})
                if entry.get(at) is not None:
                    place = found.setdefault(method, {}).setdefault(tooth, {})
                    (place.setdefault(point, {}) if point else place)[key] = entry[at]
    return found
