# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: superimposition points placed in the case file. The result
must equal the one from areas saved in the stage files (the method before),
and a stage that was aligned or trimmed later must not give numbers.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_case_points.py
"""
import math
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
import yaml  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from blender_harness import Layout, load_new, run_tests  # noqa: E402
from canine_scenes import STAGES, by_method, choose, make_stages, new_case, superimpose_all  # noqa: E402

TMP = tempfile.mkdtemp()
SAVED = make_stages(TMP)                    # stage files as the older version leaves them
bpy.ops.wm.read_factory_settings(use_empty=True)
load_new()
from ortho_study_model.blender import case_points, case_stages  # noqa: E402
from ortho_study_model.blender.placed_points import is_placed, mark_suggested  # noqa: E402
from ortho_study_model.core.model.canine_movement import METHODS, RAPHE  # noqa: E402
from ortho_study_model.core.model.rugae_area import MOLAR_GROOVES, RUGAE_LANDMARKS  # noqa: E402
from ortho_study_model.core.superimposition_points import DESCRIPTIONS  # noqa: E402
from ortho_study_model.tools import case as case_tool  # noqa: E402

SEEN = []
case_tool.report = lambda op, level, text: SEEN.append(text)


def messages():
    found, SEEN[:] = list(SEEN), []
    return " | ".join(found)


def bare_stages():
    """The same stages without anything for a superimposition in their files.
    Returns ({label: path}, {label: {point: its true place in that file}})."""
    folder = os.path.join(TMP, "bare")
    os.makedirs(folder, exist_ok=True)
    paths, places = {}, {}
    for label, path in SAVED.items():
        bpy.ops.wm.open_mainfile(filepath=path)
        bpy.context.view_layer.update()
        places[label] = {}
        for name in DESCRIPTIONS:
            obj = bpy.data.objects.get(name)
            if obj is not None:
                places[label][name] = obj.matrix_world.translation.copy()
                bpy.data.objects.remove(obj)
        bpy.data.objects["UpperBase"].vertex_groups.clear()
        paths[label] = os.path.join(folder, label + ".blend")
        bpy.ops.wm.save_as_mainfile(filepath=paths[label])
    return paths, places


BARE, TRUE = bare_stages()


def place(label, names=None):
    """Move the stage's points to their true places, as the user does."""
    instance = bpy.data.objects[label]
    for name, obj in case_points.points_of(instance).items():
        if names is None or name in names:
            obj.location = TRUE[label][name]
    bpy.context.view_layer.update()


def ops(name, *args, **kwargs):
    """Run a button. Returns its answer, also when it reports an error."""
    try:
        return getattr(bpy.ops.ortho, name)(*args, **kwargs)
    except RuntimeError:
        return {'CANCELLED'}


def pair(scene, moving, area, fixed="T0"):
    s = scene.ortho_case
    s.fixed_stage, s.moving_stage, s.rugae_area = fixed, moving, area
    return s


CHOICES = {"canine_point": "cusp_tip", "rugae_line": "same_side", "rotation_points": "contact_points"}


def tick(*methods):
    choose(bpy.context.scene, "canine_retraction", methods=methods, **CHOICES)


def exported():
    """The report of everything that is ticked, and of the movement of every tooth."""
    bpy.context.scene.ortho_comparisons.every_tooth = True
    assert ops("export_comparison") == {'FINISHED'}, messages()
    with open(bpy.path.abspath(f"//{bpy.path.display_name_from_filepath(bpy.data.filepath)}_comparison.yaml")) as f:
        return yaml.safe_load(f)


def canine(data, method, tooth="UR3", at="T0->T1"):
    """One canine number of a report."""
    values = by_method(data, dict(CHOICES, methods=(method,)), at)[method][tooth]
    return values["cusp_tip"]["distance"] if method == "straight_line" else values["change"]


def far(a, b):
    return max(abs(a[i][j] - b[i][j]) for i in range(4) for j in range(4))


def case_of_all_teeth(paths, name="points"):
    """A case file where the movement of every tooth is ticked, so that the
    panel asks for the superimposition."""
    scene = new_case(TMP, paths, name)
    scene.ortho_comparisons.every_tooth = True
    return scene


def superimposed_case(area="B", labels=("T0", "T1"), paths=None):
    """A saved case with points placed in it and every later stage superimposed."""
    scene = case_of_all_teeth({label: (paths or BARE)[label] for label in labels})
    for label in labels[1:]:
        pair(scene, label, area)
        assert ops("add_case_points", label=label) == {'FINISHED'}
        place(label)
        assert ops("superimpose_stages") == {'FINISHED'}, messages()
    bpy.ops.wm.save_mainfile()
    messages()
    return scene


# ----------------------------------------------------------------- the result
def test_same_result_as_with_the_areas_saved_in_the_stage_files():
    for area in ("A", "B"):
        scene = new_case(TMP, SAVED, "saved")
        superimpose_all(scene, area)
        tick(*METHODS)
        before = {label: (bpy.data.objects[label].matrix_world.copy(),
                          case_stages.area_of_stage(label, area)[1]) for label in STAGES[1:]}
        old = exported()

        scene = superimposed_case(area, STAGES)
        for label, (matrix, vertices) in before.items():
            assert case_stages.area_of_stage(label, area)[1] == vertices, (area, label)
            assert far(bpy.data.objects[label].matrix_world, matrix) < 1e-5, (area, label)
        tick(*METHODS)
        for label in STAGES:                        # what the methods still need
            assert ops("add_case_points", label=label, reference=True) == {'FINISHED'}
            place(label)
        new = exported()
        assert new["comparisons"]["canine_retraction"]["not_measured"] == []
        assert new["comparisons"]["canine_retraction"] == old["comparisons"]["canine_retraction"], area
        for label in STAGES[1:]:
            assert new["meta"]["stages"][label]["superimposition_rms_mm"] == \
                old["meta"]["stages"][label]["superimposition_rms_mm"]
        # The whole-tooth report: the same teeth and values, but the rugae and grooves are gone.
        assert new["T0->T1"]["UR3"] == old["T0->T1"]["UR3"]


def test_points_only_with_points_in_the_case_file():
    three = ("rugae.third.right.medial", "rugae.third.left.medial", "incisive_papilla")
    scene = new_case(TMP, SAVED, "saved")
    superimpose_all(scene, "POINTS", three)
    before = bpy.data.objects["T1"].matrix_world.copy()
    scene = new_case(TMP, BARE, "points")
    pair(scene, "T1", "POINTS").palatal_points = set(three)
    for label in ("T0", "T1"):
        assert ops("add_case_points", label=label) == {'FINISHED'}
        place(label)
    assert ops("superimpose_stages") == {'FINISHED'}, messages()
    assert far(bpy.data.objects["T1"].matrix_world, before) < 1e-5


def test_points_that_are_still_in_the_stage_files_are_used():
    """An older file with the points but without the areas, and one with both."""
    paths = {}
    for label in ("T0", "T1"):
        bpy.ops.wm.open_mainfile(filepath=SAVED[label])
        for name in ("rugae_A", "rugae_B"):
            groups = bpy.data.objects["UpperBase"].vertex_groups
            groups.remove(groups[name])
        paths[label] = os.path.join(TMP, "older_" + label + ".blend")
        bpy.ops.wm.save_as_mainfile(filepath=paths[label])
    places = []
    for files in (paths, SAVED):
        scene = case_of_all_teeth({label: files[label] for label in ("T0", "T1")}, "older")
        pair(scene, "T1", "B")
        assert [kind for kind, _, _ in case_tool.steps_left(scene)] == ["SUPERIMPOSE", "CHECK"]
        assert ops("superimpose_stages") == {'FINISHED'}, messages()
        places.append(bpy.data.objects["T1"].matrix_world.copy())
    assert far(*places) < 1e-5


# ----------------------------------------------------------------- points not placed
def test_a_suggested_point_is_on_the_model_but_not_used():
    scene = new_case(TMP, BARE, "points")
    pair(scene, "T1", "B")
    assert ops("add_case_points", label="T1") == {'FINISHED'}
    here = case_points.points_of(bpy.data.objects["T1"])
    assert set(here) == set(RUGAE_LANDMARKS + MOLAR_GROOVES)
    model = case_stages.upper_model("T1")
    for name, obj in here.items():
        at = model.matrix_world.inverted() @ obj.matrix_world.translation
        assert (model.closest_point_on_mesh(at)[1] - at).length < 1e-4, name
        assert not is_placed(obj)
    messages()
    assert ops("superimpose_stages") == {'CANCELLED'}
    text = messages()
    assert "Not placed yet: " in text and "UL6_lingual_groove in T1" in text and "Missing" not in text
    place("T1", RUGAE_LANDMARKS)
    assert ops("superimpose_stages") == {'CANCELLED'}
    text = messages()
    assert "UL6_lingual_groove in T1" in text and "rugae" not in text
    # A point that is right where it was suggested: confirm.
    for name in MOLAR_GROOVES:
        here[name].location = TRUE["T1"][name]
        mark_suggested(here[name])
    bpy.context.view_layer.objects.active = here[MOLAR_GROOVES[0]]
    assert ops("confirm_case_point", label="T1") == {'FINISHED'}
    assert bpy.context.active_object == here[MOLAR_GROOVES[1]]          # and on to the next
    assert ops("confirm_case_point", label="T1") == {'FINISHED'}
    assert ops("superimpose_stages") == {'FINISHED'}, messages()


def test_adding_points_again_never_moves_one():
    scene = new_case(TMP, BARE, "points")
    pair(scene, "T1", "A")
    ops("add_case_points", label="T1")
    place("T1")
    pair(scene, "T1", "B")
    ops("add_case_points", label="T1")
    here = case_points.points_of(bpy.data.objects["T1"])
    assert len(here) == 6 and sum(is_placed(obj) for obj in here.values()) == 4
    assert here[RUGAE_LANDMARKS[0]].location == TRUE["T1"][RUGAE_LANDMARKS[0]]


def test_a_point_not_placed_in_a_stage_file_is_missing_here_too():
    path = os.path.join(TMP, "waiting_T1.blend")
    bpy.ops.wm.open_mainfile(filepath=SAVED["T1"])
    base = bpy.data.objects["UpperBase"]
    base.vertex_groups.clear()
    for name in ("rugae.third.left.medial", "UR3_cusp_tip"):
        mark_suggested(bpy.data.objects[name], base)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    scene = new_case(TMP, {"T0": SAVED["T0"], "T1": path}, "waiting")
    pair(scene, "T1", "A")
    assert ops("superimpose_stages") == {'CANCELLED'}
    assert "Not placed yet: rugae.third.left.medial in T1." in messages()
    assert ops("add_case_points", label="T1") == {'FINISHED'}           # only the one that lacks
    assert list(case_points.points_of(bpy.data.objects["T1"])) == ["rugae.third.left.medial"]
    place("T1")
    assert ops("superimpose_stages") == {'FINISHED'}, messages()
    tick("straight_line")
    messages()
    data = exported()
    assert "T0->T1 straight_line UR3: UR3_cusp_tip is missing in T1" \
        in data["comparisons"]["canine_retraction"]["not_measured"]
    assert canine(data, "straight_line", "UL3") > 0
    text = messages()
    assert "T1: 1 point(s) not placed yet, so not measured: UR3_cusp_tip" in text


# ----------------------------------------------------------------- a stage file changed later
def changed_copy(label, change):
    """{label: path} with a copy of this stage's file, changed by change(UpperBase)."""
    folder = os.path.join(TMP, "changing")
    os.makedirs(folder, exist_ok=True)
    paths = {name: shutil.copy(BARE[name], folder) for name in ("T0", "T1")}

    def later():
        case = bpy.data.filepath
        bpy.ops.wm.save_mainfile()
        bpy.ops.wm.open_mainfile(filepath=paths[label])
        change(bpy.data.objects["UpperBase"])
        bpy.ops.wm.save_mainfile()
        bpy.ops.wm.open_mainfile(filepath=case)
    return paths, later


def align_again(base):
    base.matrix_world = (Matrix.Translation((0.4, -0.3, 0.2)) @ Matrix.Rotation(math.radians(1), 4, "X")
                         @ base.matrix_world)


def trim(base):
    """Take away the last rows of the palate, far from the rugae."""
    import bmesh
    mesh = bmesh.new()
    mesh.from_mesh(base.data)
    gone = [v for v in mesh.verts if v.co.y < -4]
    assert gone
    bmesh.ops.delete(mesh, geom=gone, context='VERTS')
    mesh.to_mesh(base.data)
    mesh.free()


def check_refused(words):
    messages()
    assert ops("export_comparison") == {'CANCELLED'}
    text = messages()
    assert "Nothing exported." in text and words in text, text


def test_a_stage_aligned_again_gives_no_numbers_until_superimposed_again():
    for label in ("T1", "T0"):
        paths, later = changed_copy(label, align_again)
        superimposed_case("B", paths=paths)
        tick("straight_line")
        before = exported()
        report = bpy.path.abspath("//points_comparison.yaml")
        os.remove(report)
        later()
        words = f"T1: {label} was aligned again or moved in its own file. Superimpose it again."
        check_refused(words)
        assert not os.path.exists(report)
        assert case_tool.problem_words("T1") == "Changed: superimpose again"
        assert ops("confirm_fit") == {'CANCELLED'}                    # looking is not enough
        assert ops("update_stages") == {'FINISHED'}
        text = messages()
        assert words in text
        assert ("its 6 point(s) here moved with it" in text) == (label == "T1")
        check_refused(words)
        steps = case_tool.steps_left(bpy.context.scene)
        assert [kind for kind, _, _ in steps] == ["SUPERIMPOSE", "CHECK"]
        assert ops("superimpose_stages") == {'FINISHED'}, messages()
        tick("straight_line")                   # Update Stages read the files again
        after = exported()
        for tooth in ("UR3", "UL3"):
            a, b = (canine(v, "straight_line", tooth) for v in (before, after))
            assert abs(a - b) <= 0.05, (label, tooth, a, b)


def test_superimposing_without_update_stages_brings_the_points_along():
    paths, later = changed_copy("T1", align_again)
    superimposed_case("A", paths=paths)
    vertices = case_stages.area_of_stage("T1", "A")[1]

    def on_the_model():
        """Every point in the coordinates of the model itself."""
        model = case_stages.upper_model("T1")
        return {name: case_points.file_matrix(model).inverted() @ case_points.own_place(obj)
                for name, obj in case_points.points_of(bpy.data.objects["T1"]).items()}
    before = on_the_model()
    later()
    assert max((p - before[name]).length for name, p in on_the_model().items()) > 0.3
    assert case_stages.points_left_behind("T1")
    assert ops("superimpose_stages") == {'FINISHED'}
    assert "4 point(s) here moved with it" in messages()
    assert not case_stages.points_left_behind("T1")
    assert max((p - before[name]).length for name, p in on_the_model().items()) < 1e-4
    assert all(is_placed(obj) for obj in case_points.points_of(bpy.data.objects["T1"]).values())
    # Nearly the same area: the file's axes, which give it its direction, turned by 1 degree.
    now = case_stages.area_of_stage("T1", "A")[1]
    assert len(set(vertices) & set(now)) > 0.95 * len(vertices)


def test_points_not_placed_stay_not_placed_when_they_move_along():
    paths, later = changed_copy("T1", align_again)
    scene = new_case(TMP, paths, "points")
    pair(scene, "T1", "A")
    ops("add_case_points", label="T1")
    later()
    assert ops("update_stages") == {'FINISHED'}
    assert not any(is_placed(obj) for obj in case_points.points_of(bpy.data.objects["T1"]).values())


def test_a_trimmed_stage_has_to_be_checked():
    paths, later = changed_copy("T1", trim)
    superimposed_case("A", paths=paths)
    later()
    words = "the upper model of T1 was changed (for example trimmed) in its own file. Check the fit"
    check_refused(words)
    assert case_tool.problem_words("T1") == "Changed: check the fit again"
    assert [kind for kind, _, _ in case_tool.steps_left(bpy.context.scene)] == ["CHECK"]
    assert ops("confirm_fit") == {'FINISHED'}
    exported()
    assert case_tool.steps_left(bpy.context.scene) == []


def test_a_change_that_keeps_the_number_of_vertices_is_noticed_too():
    def smooth(base):
        base.data.vertices[0].co.z += 0.5
    paths, later = changed_copy("T0", smooth)
    superimposed_case("A", paths=paths)
    later()
    check_refused("the upper model of T0 was changed")


def test_aligned_and_trimmed_puts_the_points_back_to_not_placed():
    paths, later = changed_copy("T1", lambda base: (trim(base), align_again(base)))
    superimposed_case("A", paths=paths)
    later()
    messages()
    assert ops("update_stages") == {'FINISHED'}
    assert "count as not placed. Place them again" in messages()
    assert ops("superimpose_stages") == {'CANCELLED'}
    assert "Not placed yet" in messages()


def test_a_stage_moved_by_hand_in_the_case_file():
    superimposed_case("A")
    exported()
    bpy.data.objects["T1"].location.x += 1
    check_refused("T1 or T0 was moved in this case file. Superimpose it again.")


def test_reference_points_of_a_stage_aligned_again():
    """No superimposition here: the points in the case file alone are out of place."""
    paths, later = changed_copy("T0", align_again)
    new_case(TMP, paths, "points")
    tick("rotation_own_raphe")
    for label in ("T0", "T1"):
        assert ops("add_case_points", label=label, reference=True) == {'FINISHED'}
        assert set(case_points.points_of(bpy.data.objects[label])) == set(RAPHE)
        place(label)
    before = exported()
    later()
    check_refused("T0: it was aligned again after its points were placed in this file")
    assert ops("update_stages") == {'FINISHED'}
    tick("rotation_own_raphe")                  # Update Stages read the files again
    after = exported()
    a, b = (canine(v, "rotation_own_raphe") for v in (before, after))
    assert abs(a - b) <= 0.02


def test_a_hidden_stage_is_read_where_it_is():
    """Blender gives 0, 0, 0 for everything in a stage that was hidden when the case was opened."""
    superimposed_case("A")
    tick("straight_line", "canine_to_molar")
    before = exported()
    for hide in (lambda obj: setattr(obj, "hide_viewport", True), lambda obj: obj.hide_set(True)):
        for label in ("T0", "T1"):
            hide(bpy.data.objects[label])
            bpy.ops.wm.save_mainfile()
            bpy.ops.wm.open_mainfile(filepath=bpy.data.filepath)
            obj = bpy.data.objects[label]
            assert obj.hide_viewport or obj.hide_get()
            assert case_tool.problem_words(label) == ""
            assert exported() == before
            assert obj.hide_viewport or obj.hide_get()                 # still hidden
            obj.hide_viewport = False
            obj.hide_set(False)


def test_the_panel_warns_while_the_changed_stage_is_hidden():
    paths, later = changed_copy("T1", align_again)
    superimposed_case("A", paths=paths)
    bpy.data.objects["T1"].hide_viewport = True
    later()
    assert "Changed: superimpose again" in panel()


def test_a_case_from_before_still_exports():
    """A superimposition without the memory of its models, as version 0.13.0 leaves it."""
    scene = new_case(TMP, SAVED, "saved")
    superimpose_all(scene, "A")
    before = exported()
    for label in STAGES[1:]:
        for key in [key for key in bpy.data.objects[label].keys() if key.startswith("ortho_fit")]:
            del bpy.data.objects[label][key]
    assert exported() == before


# ----------------------------------------------------------------- the steps and the panel
def panel():
    """What the panel shows. Drawing must not change anything: Blender forbids
    it, but only in the window, so here every way to do it is closed."""
    def forbidden():
        raise AssertionError("the panel tried to change the scene while drawing")
    shown, original = [], case_stages.refresh_stages
    case_stages.refresh_stages = forbidden
    try:
        case_tool.VIEW3D_PT_OrthoCase.draw(SimpleNamespace(layout=Layout(shown)), bpy.context)
    finally:
        case_stages.refresh_stages = original
    return shown


def test_the_panel_shows_the_steps_that_are_left():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert "1. Link the stages, one by one" in panel()
    scene = case_of_all_teeth({label: BARE[label] for label in ("T0", "T1")})
    s = scene.ortho_case
    assert (s.fixed_stage, s.moving_stage) == ("T0", "T1")           # chosen when T1 was linked
    tick("along_raphe")
    shown = panel()
    for words in ("1. T1: place the points to superimpose", "2. Superimpose T1",
                  "3. T1: check the fit by eye", "4. T0: place the reference points"):
        assert words in shown, shown
    assert "[ortho.add_case_points]" in shown and "[ortho.superimpose_stages]" not in shown
    assert "T0 needs none for this: the area of T1 is fitted onto the whole upper model of T0" in " ".join(shown)
    ops("add_case_points", label="T1")
    assert bpy.data.objects["T0"].hide_viewport                      # only T1 is in the way of T1
    assert "Not placed yet: 4 (red rings)" in panel()
    place("T1")
    shown = panel()
    assert "1. Superimpose T1" in shown and "[ortho.superimpose_stages]" in shown
    ops("superimpose_stages")
    assert not bpy.data.objects["T0"].hide_viewport
    assert "1. T1: check the fit by eye" in panel()
    assert ops("show_fit") == {'FINISHED'} and s.colors_before
    assert tuple(bpy.data.objects["T0"].color) != tuple(bpy.data.objects["T1"].color)
    assert ops("confirm_fit") == {'FINISHED'} and not s.colors_before
    assert "1. T0: place the reference points" in panel()
    ops("add_case_points", label="T0", reference=True)
    assert set(case_points.points_of(bpy.data.objects["T0"])) == set(RAPHE)
    place("T0")
    assert "T1 on T0: checked" in panel()
    s.rugae_area = 'B'                                               # another choice: to do again
    assert "1. T1: place the points to superimpose" in panel()
    s.rugae_area = 'NONE'
    assert "1. Put T1 back where its own file has it" in panel()
    ops("superimpose_stages")
    assert "Nothing left to do here" in panel()


def test_the_panel_says_what_the_reference_points_are_for():
    scene = new_case(TMP, {label: BARE[label] for label in ("T0", "T1")}, "points")
    medial = ["rugae.third.right.medial", "rugae.third.left.medial"]
    tick("rugae_line", "rotation_own_raphe")                         # no superimposition
    shown = panel()
    first = shown.index("1. T0: place the reference points") + 1
    assert [text.strip() for text in shown[first:first + 8]] == [
        *medial, "for Rugae line on each model",
        *RAPHE, "for Rugae line on each model", "for Rotation, own raphe on each", "model"], shown
    ops("add_case_points", label="T0", reference=True)
    place("T0", RAPHE)
    shown = panel()                                                  # only what is left
    first = shown.index("1. T0: place the reference points") + 1
    assert [text.strip() for text in shown[first:first + 3]] == [*medial, "for Rugae line on each model"]
    # points that are ticked are needed on both stages: then T0 is not said to need none
    tick("along_raphe")
    pair(scene, "T1", 'POINTS').palatal_points = {*medial, "incisive_papilla"}
    shown = panel()
    assert "1. T1: place the points to superimpose" in shown
    assert not any("needs none" in text for text in shown), shown


def test_previous_and_next_show_one_stage():
    scene = superimposed_case("A")
    s = scene.ortho_case
    seen = []
    for _ in range(5):
        assert ops("case_point_step", label="T1", direction=1) == {'FINISHED'}
        seen.append(s.current_point)
        assert bpy.context.active_object.name == s.current_point
        assert len(bpy.context.selected_objects) == 1
    assert len(set(seen)) == 4 and seen[0] == seen[4]
    assert bpy.data.objects["T0"].hide_viewport and not bpy.data.objects["T1"].hide_viewport


def test_points_are_kept_in_the_file_and_go_with_their_stage():
    superimposed_case("B")
    instance = bpy.data.objects["T1"]
    before = {name: case_points.own_place(obj) for name, obj in case_points.points_of(instance).items()}
    bpy.ops.wm.save_mainfile()
    bpy.ops.wm.open_mainfile(filepath=bpy.data.filepath)
    instance = bpy.data.objects["T1"]
    here = case_points.points_of(instance)
    case_stages.show_points("T1", True)
    bpy.context.view_layer.update()
    assert {name: case_points.own_place(obj) for name, obj in here.items()} == before
    for name, obj in here.items():                                   # they moved with the stage
        assert (obj.matrix_world.translation - instance.matrix_world @ Vector(before[name])).length < 1e-4
    assert ops("remove_stage", label="T1") == {'FINISHED'}
    assert not [o.name for o in bpy.data.objects if o.name.startswith("T1")]
    assert not [c.name for c in bpy.data.collections if c.name.startswith("T1")]


run_tests(globals())
