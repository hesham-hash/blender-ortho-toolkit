# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: canine movement, the whole way: link four made-up stages,
superimpose them with every choice, export the comparison of canine retraction,
and compare with the movement that was put in (tests/known_movement.py).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_canine_movement.py
"""
import contextlib
import csv
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
import yaml  # noqa: E402

import known_movement as known  # noqa: E402
from blender_harness import load_new, pdf_text, run_tests  # noqa: E402
from canine_scenes import STAGES, by_method, choose, make_stages, new_case, superimpose_all  # noqa: E402

TMP = tempfile.mkdtemp()
PATHS = make_stages(TMP)
bpy.ops.wm.read_factory_settings(use_empty=True)
load_new()
from ortho_study_model.blender import case_stages, preferences  # noqa: E402
from ortho_study_model.core.model.canine_movement import METHODS  # noqa: E402

THREE = ("rugae.third.right.medial", "rugae.third.left.medial", "incisive_papilla")
# The limits agreed for the area fits: 0.05 mm and 0.1 degrees. The report
# rounds to 2 decimals, so half of the last one is added.
MM, DEGREES = 0.055, 0.105
AT_THE_CANINE = 0.05


CHOICES = {"canine_point": "both", "rugae_line": "same_side", "rotation_points": "contact_points"}


def tick(*methods, **options):
    """Returns the choices, for numbers()."""
    chosen = {**CHOICES, **options, "methods": methods}
    choose(bpy.context.scene, "canine_retraction", **chosen)
    return chosen


def export():
    assert bpy.ops.ortho.export_comparison() == {'FINISHED'}
    with open(bpy.path.abspath("//case_comparison.yaml")) as f:
        return yaml.safe_load(f)


def check_all(data, chosen):
    for label in STAGES[1:]:
        found = by_method(data, chosen, f"T0->{label}")
        for (method, point), value in known.expected(label, chosen["rotation_points"]).items():
            for tooth in ("UR3", "UL3"):
                got = known.result(found, method, tooth, point)
                limit = MM if METHODS[method].unit == "mm" else DEGREES
                assert abs(got - value) <= limit, (label, method, point, tooth, got, value)


def check_superimposition(area, points=(), start=False):
    scene = new_case(TMP, PATHS)
    left = superimpose_all(scene, area, points, start)
    for label, (degrees, mm) in left.items():
        assert degrees < 0.1 and mm < AT_THE_CANINE, (area, label, degrees, mm)
    chosen = tick(*METHODS)
    data = export()
    assert data["comparisons"]["canine_retraction"]["not_measured"] == []
    check_all(data, chosen)
    return data


def test_area_a():
    data = check_superimposition("A")
    assert data["meta"]["stages"]["T1"]["superimposition_area"] == "A"
    assert "superimposition_points" not in data["meta"]["stages"]["T1"]
    assert data["meta"]["occlusal_plane_from"] == dict.fromkeys(STAGES, "points")
    method = data["comparisons"]["canine_retraction"]["definitions"]["straight_line"]
    assert method["source"] == "Younes 2025" and method["canine_point"] == "both"


def test_area_b():
    check_superimposition("B")


def test_manual_area():
    check_superimposition("MANUAL")


def test_points_only():
    data = check_superimposition("POINTS", THREE)
    stage = data["meta"]["stages"]["T2"]
    assert stage["superimposition_area"] == "POINTS"
    assert stage["superimposition_points"] == ", ".join(THREE)


def test_points_then_area():
    data = check_superimposition("B", THREE, start=True)
    stage = data["meta"]["stages"]["T2"]
    assert (stage["superimposition_area"], stage["superimposition_points"]) == ("B", ", ".join(THREE))


def test_none_puts_the_stage_back_and_the_other_methods_still_work():
    scene = new_case(TMP, PATHS)
    superimpose_all(scene, "A", THREE, True)
    superimpose_all_none(scene)
    for label in STAGES[1:]:
        stage = bpy.data.objects[label]
        assert all(abs(stage.matrix_world[i][j] - (i == j)) < 1e-9 for i in range(4) for j in range(4))
        assert not [key for key in stage.keys() if key.startswith("ortho_superimpos")]
    chosen = tick(*METHODS, rugae_line="midpoint", rotation_points="marginal_ridges")
    data = export()
    assert set(by_method(data, chosen)) == {"rugae_line", "canine_to_molar", "rotation_own_raphe"}
    assert "T0->T1 along_raphe: T1 is not superimposed on T0" \
        in data["comparisons"]["canine_retraction"]["not_measured"]
    for label in STAGES[1:]:
        answers = known.expected(label, "marginal_ridges")
        for method, point in (("rugae_line", "cusp_tip"), ("canine_to_molar", None),
                              ("rotation_own_raphe", None)):
            got = known.result(by_method(data, chosen, f"T0->{label}"), method, "UR3", point)
            assert abs(got - answers[method, point]) <= 0.0051 + 1e-6, (label, method, got)


def superimpose_all_none(scene):
    scene.ortho_case.rugae_area = 'NONE'
    for label in STAGES[1:]:
        scene.ortho_case.moving_stage = label
        assert bpy.ops.ortho.superimpose_stages() == {'FINISHED'}


def test_a_canine_export_holds_only_the_canines():
    """The movement of the other teeth is one more thing to tick, and has the same numbers then."""
    scene = new_case(TMP, PATHS)
    superimpose_all(scene, "A")
    ticks = scene.ortho_comparisons
    assert not any(getattr(ticks, name) for name in ticks.bl_rna.properties.keys()
                   if name not in ("rna_type", "name"))             # nothing is preselected
    refused(bpy.ops.ortho.export_comparison, "Nothing is ticked")
    tick(*METHODS)
    data = export()
    assert set(data) == {"meta", "comparisons"} and list(data["comparisons"]) == ["canine_retraction"]
    values = data["comparisons"]["canine_retraction"]["values"]
    assert {name.split()[2] for name in values} == {"UR3", "UL3"}
    with open(bpy.path.abspath("//case_comparison.csv"), encoding="utf-8-sig") as f:
        assert {row["tooth"] for row in csv.DictReader(f)} == {"UR3", "UL3"}
    text = pdf_text(bpy.path.abspath("//case_comparison.pdf"))
    assert "Canine retraction" in text and "Movement of every tooth" not in text

    ticks.every_tooth = True
    both = export()
    assert both["comparisons"]["canine_retraction"] == data["comparisons"]["canine_retraction"]
    case, _ = case_stages.read_case()
    motion = case.tooth_motion("UR3", "T0", "T2")
    assert both["T0->T2"]["UR3"]["anteroposterior"] == round(motion["movement"]["anteroposterior"], 2)


def refused(operator, words, **kwargs):
    try:
        result = operator(**kwargs)
    except RuntimeError as e:
        assert words in str(e), str(e)
        return
    assert result == {'CANCELLED'}


def test_points_missing_or_too_few_are_refused():
    scene = new_case(TMP, PATHS)
    s = scene.ortho_case
    s.fixed_stage, s.moving_stage, s.rugae_area = "T0", "T1", "POINTS"
    s.palatal_points = set(THREE[:2])
    refused(bpy.ops.ortho.superimpose_stages, "Tick at least 3")
    s.rugae_area, s.start_from_points = "A", True
    refused(bpy.ops.ortho.superimpose_stages, "Tick at least 3")
    try:
        case_stages.palatal_pairs("T0", "T1", THREE[:2] + ("no.such.point",))
        raise AssertionError("a missing point was accepted")
    except ValueError as e:
        assert "no.such.point in T1" in str(e) and "no.such.point in T0" in str(e)
    assert "ortho_superimposed_on" not in bpy.data.objects["T1"]


def test_without_occlusal_plane_points_the_axes_of_the_file_are_used():
    path = os.path.join(TMP, "bare.blend")
    bpy.ops.wm.open_mainfile(filepath=PATHS["T0"])
    for name in known.OCCLUSAL_PLANE:
        bpy.data.objects.remove(bpy.data.objects[name])
    bpy.ops.wm.save_as_mainfile(filepath=path)
    new_case(TMP, {"T0": path, "T1": PATHS["T1"]})
    stages, planes = case_stages.read_compared_stages()
    assert planes == {"T0": "file axes", "T1": "points"}
    assert (stages[0].occlusal.z - case_stages.Frame.world().z).length < 1e-6


# --- the settings file ---------------------------------------------------------------
@contextlib.contextmanager
def settings_file(text):
    path = os.path.join(TMP, "settings.yaml")
    with open(path, "w") as f:
        f.write(text)
    prefs = SimpleNamespace(settings_file=path, record_full_path=False)
    original = preferences.get_preferences
    preferences.get_preferences = lambda: prefs
    try:
        yield
    finally:
        preferences.get_preferences = original


def test_settings_file_is_used_until_something_is_ticked():
    """In a timepoint file: its line canine_movement gives the choices of canine retraction."""
    from ortho_study_model.blender.chosen_analyses import choices_in
    from ortho_study_model.core.analyses import canine_retraction
    from ortho_study_model.core.settings import SettingsError
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    with settings_file("canine_movement:\n  methods: [canine_to_molar]\n"):
        choices, from_file = choices_in(scene, canine_retraction)
        assert choices["methods"] == ("canine_to_molar",) and from_file
        scene.ortho_analyses.canine_retraction__methods = {"rugae_line"}
        choices, from_file = choices_in(scene, canine_retraction)
        assert choices["methods"] == ("rugae_line",) and not from_file
    scene.ortho_analyses.canine_retraction__methods = set()
    with settings_file("canine_movement:\n  methods: [best]\n# another size"):
        try:
            choices_in(scene, canine_retraction)
            raise AssertionError("a wrong method was accepted")
        except SettingsError as e:
            assert "unknown value 'best' in methods" in str(e)


run_tests(globals())
