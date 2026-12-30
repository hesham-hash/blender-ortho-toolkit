# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: what the tools do with suggested points that are not placed
yet: they are named, never measured. (The mark itself: test_placed_points.py.)

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_points_not_placed.py
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
import yaml  # noqa: E402
from mathutils import Euler, Matrix  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests  # noqa: E402
from blender_scenes import (  # noqa: E402
    ALIGNED_OCCLUSAL_LANDMARKS, add_empty, add_landmarks, make_arch_cast)

load_new()

from ortho_study_model.blender.alignment import ALIGNED, NOT_ALIGNED, UNKNOWN, alignment_status  # noqa: E402
from ortho_study_model.blender.model_io import read_study_model  # noqa: E402
from ortho_study_model.blender.placed_points import confirm, is_placed, not_placed  # noqa: E402
from ortho_study_model.core.analysis_points import choice_names, names_at_first, points_for  # noqa: E402
from ortho_study_model.blender.chosen_analyses import all_choices  # noqa: E402
from ortho_study_model.tools import overlay  # noqa: E402
from ortho_study_model.tools.landmark_setup import chosen_analyses  # noqa: E402
from ortho_study_model.tools.measurements import (  # noqa: E402
    gather_scene_measurements, missing_points_message)

ALIGN = list(ALIGNED_OCCLUSAL_LANDMARKS)


def choose(*names):
    ticks = bpy.context.scene.ortho_analyses
    for name in choice_names():
        setattr(ticks, name, name in names)
    ticks.canine_retraction__methods = {"rugae_line", "canine_to_molar", "tipping", "rotation"}
    ticks.tooth_position__teeth = {"UR3", "UL1"}


def casts():
    empty_scene()
    return [make_arch_cast("UpperBase", upper=True), make_arch_cast("LowerBase", upper=False, seed=1)]


def scene(*analyses):
    """An aligned case with its suggested points just added."""
    made = casts()
    add_landmarks(ALIGNED_OCCLUSAL_LANDMARKS)
    bpy.context.view_layer.update()
    choose(*analyses)
    assert bpy.ops.ortho.add_landmarks() == {'FINISHED'}
    return made


def move(name, x=0.5):
    bpy.data.objects[name].location.x += x
    bpy.context.view_layer.update()


def select(*objects):
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def error_of(operator, **kwargs):
    try:
        operator(**kwargs)
    except RuntimeError as e:
        return str(e)
    raise AssertionError("expected an error")


def names_waiting():
    return {obj.name for obj in not_placed()}


# ----------------------------------------------------------------- measuring
def test_new_points_are_not_measured():
    scene(*choice_names())
    data, errors = gather_scene_measurements()
    assert data["meta"]["landmarks_used"] == []
    assert data["upper"]["teeth"] == {"right": {}, "left": {}}
    assert "Space available" not in data["upper"] and "overjet" not in data["lower"]
    assert any("Not placed yet: 'UR1_distal'" in e for e in errors)
    assert any("Not placed yet: 'upperarchperimeter'" in e for e in errors)
    # the points given by hand are placed
    assert not names_waiting() & set(ALIGN)


def test_a_value_needs_both_its_points():
    scene("bolton")
    move("UR1_mesial")
    assert 1 not in gather_scene_measurements()[0]["upper"]["teeth"]["right"]
    confirm(bpy.data.objects["UR1_distal"])
    data, _ = gather_scene_measurements()
    points = [bpy.data.objects[n].matrix_world.translation for n in ("UR1_distal", "UR1_mesial")]
    assert data["upper"]["teeth"]["right"][1]["md"] == (points[0] - points[1]).length
    assert data["meta"]["landmarks_used"] == ["UR1_distal", "UR1_mesial"]


def test_an_old_name_does_not_replace_a_point_not_placed():
    scene("bolton")
    add_landmarks({"ur1m": (0, 0, 0), "ur1d": (3, 4, 0)})
    assert 1 not in gather_scene_measurements()[0]["upper"]["teeth"]["right"]
    assert not [label for label, *_ in overlay.current_lines() if label == "UR1 md"]


def test_messages_and_yaml_name_them():
    scene("overjet_overbite")
    bpy.data.objects.remove(bpy.data.objects["overbite.lower"])
    move("overjet.upper")
    message = missing_points_message(bpy.context.scene)
    assert message == (
        "1 point(s) missing for the chosen analyses: overbite.lower; "
        "3 point(s) not placed yet (move or confirm them): overjet.lower, LR1_incisal_tip, LR1_facial")
    assert bpy.ops.object.check_dental_setup() == {'FINISHED'}

    def exported_meta():
        path = os.path.join(tempfile.mkdtemp(), "out.yaml")
        bpy.context.scene.dental_export_settings.output_path = path
        assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
        return yaml.safe_load(open(path))["meta"]
    assert exported_meta()["not_placed"] == ["overjet.lower", "LR1_incisal_tip", "LR1_facial"]
    for obj in not_placed():
        confirm(obj)
    assert "not_placed" not in exported_meta()             # nothing new in a finished case


def test_overlay_draws_only_placed_points():
    scene("bolton", "arch_perimeter", "curve_of_spee")
    assert overlay.current_lines() == []
    move("LL2_mesial")
    move("LL2_distal")
    assert [label for label, *_ in overlay.current_lines()] == ["LL2 md"]


def test_rings_are_drawn_around_them():
    scene("arch_perimeter")
    points, segments = overlay.waiting_points()
    assert len(points) == 40 + 2 * 5 and segments           # 40 contact points, 2 curves of 5
    move("UR1_mesial")
    bpy.data.objects["UR1_distal"].hide_set(True)
    assert len(overlay.waiting_points()[0]) == 48
    for name in ("upperarchperimeter", "lowerarchperimeter"):
        confirm(bpy.data.objects[name])
    points, segments = overlay.waiting_points()
    assert len(points) == 38 and segments == []


def test_the_curve_being_edited_keeps_its_own_line():
    scene("arch_perimeter")
    curve = bpy.data.objects["upperarchperimeter"]
    select(curve)
    assert overlay.arch_line_segments(bpy.context)
    before = len(overlay.waiting_points()[0])
    bpy.ops.object.mode_set(mode='EDIT')
    assert overlay.arch_line_segments(bpy.context)
    assert len(overlay.waiting_points()[0]) == before - 5
    bpy.ops.object.mode_set(mode='OBJECT')


def test_the_case_file_reader_leaves_them_out():
    scene("bolton", "arch_perimeter")
    move("UR1_mesial")
    model, report = read_study_model()
    assert list(model.upper.tooth("UR1").landmarks) == ["mesial"]
    assert model.upper.perimeter_edges == []
    assert "UR1_distal" in report.not_placed and "upperarchperimeter" in report.not_placed
    assert "UR1_mesial" not in report.not_placed


def test_canine_points_wait_too():
    scene("canine_retraction")
    choices = all_choices(bpy.context.scene)
    added = points_for(["canine_retraction"], choices)
    assert "UR6_mesiobuccal_cusp" in added and "UR3_cervical_midpoint" in added
    assert names_waiting() == set(added)
    assert not [name for name in added if name.startswith(("raphe", "rugae"))]   # in the case file


# ----------------------------------------------------------------- contact points
def test_contact_points_come_from_placed_points_and_wait_themselves():
    scene("lundstrom")
    bpy.ops.ortho.add_contact_points()
    assert bpy.data.objects.get("upper.contact.midline") is None
    move("UR1_mesial")
    confirm(bpy.data.objects["UL1_mesial"])
    bpy.ops.ortho.add_contact_points()
    assert not is_placed(bpy.data.objects["upper.contact.midline"])
    assert [o.name for o in bpy.data.objects if ".contact." in o.name] == ["upper.contact.midline"]


# ----------------------------------------------------------------- Align
def tilt(*objects):
    bpy.context.view_layer.update()
    matrix = Matrix.Translation((12, -7, 30)) @ Euler((0.4, -0.3, 1.1)).to_matrix().to_4x4()
    for obj in objects:
        obj.matrix_world = matrix @ obj.matrix_world
    bpy.context.view_layer.update()


def test_align_refuses_suggested_points():
    upper, lower = casts()
    bpy.ops.ortho.add_landmarks(only_align=True)
    assert names_waiting() == set(ALIGN)
    assert alignment_status(bpy.context.scene) == UNKNOWN
    before = [obj.matrix_world.copy() for obj in bpy.data.objects]
    select(upper, lower)
    message = error_of(bpy.ops.object.align_to_occlusal_plane)
    assert "Not placed yet" in message and all(name in message for name in ALIGN)
    assert [obj.matrix_world for obj in bpy.data.objects] == before
    for name in ALIGN[:3]:
        confirm(bpy.data.objects[name])
    message = error_of(bpy.ops.object.align_to_occlusal_plane)
    assert ALIGN[3] in message and ALIGN[0] not in message
    for name, place in ALIGNED_OCCLUSAL_LANDMARKS.items():
        bpy.data.objects[name].location = place
    tilt(*bpy.data.objects)
    assert alignment_status(bpy.context.scene) == NOT_ALIGNED
    assert bpy.ops.object.align_to_occlusal_plane() == {'FINISHED'}
    assert alignment_status(bpy.context.scene) == ALIGNED


def test_align_does_not_count_as_moving():
    # with only the casts selected (the points stay behind), then with
    # everything selected, then with only the points selected
    upper, lower = scene("bolton", "arch_perimeter")
    move("UR1_mesial")
    waiting = names_waiting()
    everything = list(bpy.data.objects)
    points = [bpy.data.objects[name] for name in waiting]
    for chosen in ([upper, lower], everything, points):
        tilt(*[bpy.data.objects[name] for name in ALIGN], upper)
        if chosen is everything:
            tilt(lower, *points)
        waiting_before = names_waiting()
        select(*chosen)
        assert bpy.ops.object.align_to_occlusal_plane() == {'FINISHED'}
        assert names_waiting() == waiting_before == waiting
    assert is_placed(bpy.data.objects["UR1_mesial"])


# ----------------------------------------------------------------- walking and confirming
def test_confirm_and_next():
    scene("overjet_overbite")
    settings = bpy.context.scene.ortho_landmark_setup
    bpy.ops.ortho.landmark_step(direction=1)
    assert settings.current_name == "LR1_facial"
    move("LR1_incisal_tip")                                # the second one is placed
    assert bpy.ops.ortho.confirm_point() == {'FINISHED'}
    assert is_placed(bpy.data.objects["LR1_facial"])
    assert settings.current_name == "overjet.upper"        # passes over the placed one
    assert bpy.context.active_object.name == "overjet.upper"
    # the selected point counts, not the last one of the walk
    select(bpy.data.objects["overbite.lower"])
    bpy.ops.ortho.confirm_point()
    assert names_waiting() == {"overjet.upper", "overjet.lower"}
    assert settings.current_name == "overjet.upper"        # on from there, round the end
    bpy.ops.ortho.confirm_point()
    bpy.ops.ortho.confirm_point()
    assert names_waiting() == set()
    assert settings.current_name == "overjet.lower"
    assert not bpy.ops.ortho.confirm_point.poll()
    assert bpy.ops.ortho.landmark_step(only_not_placed=True) == {'CANCELLED'}
    assert missing_points_message(bpy.context.scene) == ""


def test_next_visits_every_point_as_before():
    scene("overjet_overbite")
    settings = bpy.context.scene.ortho_landmark_setup
    seen = []
    for direction in (1, 1, 1, -1, -1, -1):
        bpy.ops.ortho.landmark_step(direction=direction)
        seen.append(settings.current_name)
    assert seen == ["LR1_facial", "LR1_incisal_tip", "overjet.upper", "LR1_incisal_tip",
                    "LR1_facial", "overbite.lower"]


def test_confirm_works_for_the_align_points_and_other_points():
    casts()
    bpy.ops.ortho.add_landmarks(only_align=True)
    bpy.ops.ortho.landmark_step(direction=1)
    for _ in ALIGN:
        bpy.ops.ortho.confirm_point()
    assert names_waiting() == set()
    from ortho_study_model.tools.landmark_setup import add_empty as add_suggested
    extra = add_suggested(bpy.context.scene.collection, "raphe.point", (1, 2, 3))
    select(extra)
    assert bpy.ops.ortho.confirm_point() == {'FINISHED'}
    assert is_placed(extra)
    select(add_empty("by hand", (0, 0, 0)))
    assert not bpy.ops.ortho.confirm_point.poll()


def test_panels_show_how_many_and_which():
    from types import SimpleNamespace
    from unittest.mock import MagicMock
    from ortho_study_model.tools import landmark_setup

    def shown(draw):
        layout = MagicMock()
        for part in ("box", "row", "column", "grid_flow"):
            getattr(layout, part).return_value = layout
        draw(layout)
        return ([c.kwargs["text"] for c in layout.label.call_args_list],
                [c.args[0] for c in layout.operator.call_args_list])

    def points_panel(layout):
        landmark_setup.VIEW3D_PT_LandmarkSetup.draw(SimpleNamespace(layout=layout), bpy.context)

    scene("bolton")
    labels, buttons = shown(points_panel)
    assert "Not placed yet: 48 (red rings)" in labels and "UR6_distal" in labels
    assert "... and 42 more" in labels
    assert "ortho.confirm_point" in buttons and "ortho.same_choices" in buttons
    bpy.ops.ortho.landmark_step(direction=1)
    assert "Not placed yet: move it, or confirm it" in shown(points_panel)[0]
    for obj in not_placed():
        confirm(obj)
    labels, buttons = shown(points_panel)
    assert not [text for text in labels if "ot placed" in text]
    assert "ortho.confirm_point" not in buttons
    labels, _ = shown(lambda layout: landmark_setup.draw_align_button(layout, bpy.context))
    assert not [text for text in labels if "ot placed" in text]


# ----------------------------------------------------------------- same choices
def test_same_choices_as_another_file():
    folder = tempfile.mkdtemp()
    first, older = os.path.join(folder, "T0.blend"), os.path.join(folder, "old.blend")
    casts()
    bpy.context.scene.property_unset("ortho_analyses")
    bpy.ops.wm.save_as_mainfile(filepath=older)
    choose("little", "bolton", "canine_retraction")
    bpy.context.scene.ortho_analyses.canine_retraction__canine_point = "both"
    wanted = all_choices(bpy.context.scene)
    bpy.ops.wm.save_as_mainfile(filepath=first)
    assert "the file that is open" in error_of(bpy.ops.ortho.same_choices, filepath=first)

    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    add_empty("UR1_mesial", (0, 0, 0))
    def content():
        return [len(d) for d in (bpy.data.objects, bpy.data.meshes, bpy.data.scenes,
                                 bpy.data.libraries, bpy.data.collections)]
    before = content()
    choose("peck")
    assert bpy.ops.ortho.same_choices(filepath=first) == {'FINISHED'}
    assert chosen_analyses(bpy.context.scene) == ["bolton", "little", "canine_retraction"]
    # the choices inside an analysis too: methods, canine point
    assert all_choices(bpy.context.scene) == wanted
    assert wanted["canine_retraction"]["methods"] == ("rugae_line", "canine_to_molar", "rotation", "tipping")
    assert wanted["canine_retraction"]["canine_point"] == "both"
    assert content() == before                             # nothing came along
    assert bpy.ops.ortho.same_choices(filepath=older) == {'FINISHED'}
    assert chosen_analyses(bpy.context.scene) == names_at_first()

    choose("peck")
    broken = os.path.join(folder, "broken.blend")
    with open(broken, "w") as f:
        f.write("not a blend file")
    assert "Could not read broken.blend" in error_of(bpy.ops.ortho.same_choices, filepath=broken)
    assert "Choose a .blend file" in error_of(bpy.ops.ortho.same_choices, filepath=folder)
    assert chosen_analyses(bpy.context.scene) == ["peck"]


def test_every_point_an_analysis_needs_can_be_waiting():
    scene(*choice_names())
    contacts = {n for n in points_for(choice_names()) if ".contact." in n}
    needed = points_for(choice_names(), all_choices(bpy.context.scene))
    assert names_waiting() == set(needed) - contacts - set(ALIGN)


run_tests(globals())
