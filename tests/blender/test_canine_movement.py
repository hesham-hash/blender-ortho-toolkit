# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: canine movement, the whole way: link four made-up stages,
superimpose them with every choice, export, and compare with the movement that
was put in (tests/known_movement.py).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_canine_movement.py
"""
import contextlib
import os
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
import yaml  # noqa: E402

import known_movement as known  # noqa: E402
from blender_harness import load_new, run_tests  # noqa: E402
from canine_scenes import STAGES, make_stages, new_case, superimpose_all  # noqa: E402

TMP = tempfile.mkdtemp()
PATHS = make_stages(TMP)
bpy.ops.wm.read_factory_settings(use_empty=True)
load_new()
from ortho_study_model.blender import case_stages, preferences  # noqa: E402
from ortho_study_model.core.canine_points import PALATAL_POINTS, starting_places  # noqa: E402
from ortho_study_model.core.model.canine_movement import METHODS, OPTIONS, Choice, points_needed  # noqa: E402

THREE = ("rugae.third.right.medial", "rugae.third.left.medial", "incisive_papilla")
# The limits agreed for the area fits: 0.05 mm and 0.1 degrees. The report
# rounds to 2 decimals, so half of the last one is added.
MM, DEGREES = 0.055, 0.105
AT_THE_CANINE = 0.05


def tick(*methods, **options):
    s = bpy.context.scene.ortho_canine_movement
    for name in METHODS:
        setattr(s, name, name in methods)
    for option, value in options.items():
        setattr(s, f"option_{option}", value)


def export():
    assert bpy.ops.ortho.export_movement() == {'FINISHED'}
    with open(bpy.path.abspath("//case_movement.yaml")) as f:
        return yaml.safe_load(f)


def check_all(data, rotation_points="contact_points"):
    for label in STAGES[1:]:
        for (method, point), value in known.expected(label, rotation_points).items():
            for tooth in ("UR3", "UL3"):
                got = known.result(data["canine_movement"][f"T0->{label}"], method, tooth, point)
                limit = MM if METHODS[method].unit == "mm" else DEGREES
                assert abs(got - value) <= limit, (label, method, point, tooth, got, value)


def check_superimposition(area, points=(), start=False):
    scene = new_case(TMP, PATHS)
    left = superimpose_all(scene, area, points, start)
    for label, (degrees, mm) in left.items():
        assert degrees < 0.1 and mm < AT_THE_CANINE, (area, label, degrees, mm)
    tick(*METHODS, canine_point="both")
    data = export()
    assert data["canine_movement"]["not_measured"] == []
    check_all(data)
    return data


def test_area_a():
    data = check_superimposition("A")
    assert data["meta"]["stages"]["T1"]["superimposition_area"] == "A"
    assert "superimposition_points" not in data["meta"]["stages"]["T1"]
    assert data["canine_movement"]["occlusal_plane_from"] == dict.fromkeys(STAGES, "points")
    method = data["canine_movement"]["methods"]["straight_line"]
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
    tick(*METHODS, rugae_line="midpoint", rotation_points="marginal_ridges")
    data = export()["canine_movement"]
    assert set(data["T0->T1"]) == {"rugae_line", "canine_to_molar", "rotation_own_raphe"}
    assert "T0->T1 along_raphe: T1 is not superimposed on T0" in data["not_measured"]
    for label in STAGES[1:]:
        answers = known.expected(label, "marginal_ridges")
        for method, point in (("rugae_line", "cusp_tip"), ("canine_to_molar", None),
                              ("rotation_own_raphe", None)):
            got = known.result(data[f"T0->{label}"], method, "UR3", point)
            assert abs(got - answers[method, point]) <= 0.0051 + 1e-6, (label, method, got)


def superimpose_all_none(scene):
    scene.ortho_case.rugae_area = 'NONE'
    for label in STAGES[1:]:
        scene.ortho_case.moving_stage = label
        assert bpy.ops.ortho.superimpose_stages() == {'FINISHED'}


def test_nothing_ticked_leaves_the_report_as_it_was():
    scene = new_case(TMP, PATHS)
    superimpose_all(scene, "A")
    s = scene.ortho_canine_movement
    assert not any(getattr(s, name) for name in METHODS)            # nothing is preselected
    assert scene.ortho_case.rugae_area == "A" and not scene.ortho_case.start_from_points
    before = export()
    assert "canine_movement" not in before
    tick(*METHODS)
    after = export()
    assert "canine_movement" in after
    del after["canine_movement"]
    assert after == before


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
    stages, planes = case_stages.read_canine_stages()
    assert planes == {"T0": "file axes", "T1": "points"}
    assert (stages[0].occlusal.z - case_stages.Frame.world().z).length < 1e-6


# --- the points ---------------------------------------------------------------------
def test_add_points_adds_what_the_methods_need_and_never_moves_one():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    refused(bpy.ops.ortho.add_canine_points, "No method is ticked")
    tick("along_raphe", "tipping")
    bpy.context.scene.ortho_case.palatal_points = {"incisive_papilla"}
    mine = bpy.data.objects.new("UR3_cusp_tip", None)
    bpy.context.scene.collection.objects.link(mine)
    mine.location = (1, 2, 3)
    assert bpy.ops.ortho.add_canine_points(first_model=False) == {'FINISHED'}
    assert "raphe.anterior" not in bpy.data.objects and "incisive_papilla" in bpy.data.objects
    assert bpy.ops.ortho.add_canine_points(first_model=True) == {'FINISHED'}
    needed = points_needed(Choice(("along_raphe", "tipping")))
    assert set(needed) | {"incisive_papilla"} == {o.name for o in bpy.data.objects}
    assert tuple(mine.location) == (1, 2, 3)
    assert "raphe.anterior" in bpy.data.collections["Canine Movement"].objects


def test_every_point_has_a_starting_place_on_its_own_side():
    places = starting_places()
    for line in OPTIONS["rugae_line"]:
        for ridges in OPTIONS["rotation_points"]:
            assert set(points_needed(Choice(tuple(METHODS), "both", line, ridges))) <= set(places)
    assert set(PALATAL_POINTS) <= set(places)
    for name, (x, _, _) in places.items():
        if "right" in name or name.startswith("UR"):
            assert x > 0, name
        if "left" in name or name.startswith("UL"):
            assert x < 0, name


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
    new_case(TMP, PATHS)
    with settings_file("canine_movement:\n  methods: [canine_to_molar]\n"):
        assert list(export()["canine_movement"]["methods"]) == ["canine_to_molar"]
        tick("rugae_line")
        assert list(export()["canine_movement"]["methods"]) == ["rugae_line"]
    with settings_file("canine_movement:\n  methods: [best]\n# another size"):
        refused(bpy.ops.ortho.export_movement, "unknown method 'best'")


def test_panel_draws():
    """Every property and operator the panels name exists."""
    from ortho_study_model.tools.canine_movement import VIEW3D_PT_OrthoCanineMovement as Panel

    class Layout:
        def __getattr__(self, name):
            return lambda *a, **k: Layout()

        def prop(self, data, name, **kwargs):
            assert name in data.bl_rna.properties, name

        def operator(self, name, **kwargs):
            group, op = name.split(".")
            assert hasattr(getattr(bpy.ops, group), op)
            return SimpleNamespace()

        def label(self, text="", **kwargs):
            shown.append(text)

    shown = []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tick(*METHODS)
    Panel.draw(SimpleNamespace(layout=Layout()), bpy.context)
    assert "In each stage file, add the points:" in shown
    # In a case file: no buttons for points, and a note while nothing is ticked.
    new_case(TMP, PATHS)
    for ticked in ((), ("tipping",)):
        shown.clear()
        tick(*ticked)
        Panel.draw(SimpleNamespace(layout=Layout()), bpy.context)
        assert "In each stage file, add the points:" not in shown
        assert ("Tick here too, not only in the stage files" in shown) == (not ticked)


def test_export_warns_when_no_method_is_ticked():
    from ortho_study_model.tools import case as case_tool
    seen, original = [], case_tool.report
    case_tool.report = lambda op, level, text: seen.append(text)
    try:
        new_case(TMP, PATHS)
        export()
        assert any("no method is ticked in this case file" in text for text in seen)
        seen.clear()
        tick("canine_to_molar")
        export()
        assert not any("no method is ticked" in text for text in seen)
    finally:
        case_tool.report = original


run_tests(globals())
