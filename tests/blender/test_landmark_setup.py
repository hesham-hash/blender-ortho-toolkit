# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Set Up Measurement Points (v0.12.1).

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_landmark_setup.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import add_landmarks, make_arch_cast

load_new()

from ortho_study_model.blender.placed_points import confirm, not_placed  # noqa: E402
from ortho_study_model.tools.landmark_setup import walk_order  # noqa: E402
from ortho_study_model.tools.measurements import gather_scene_measurements  # noqa: E402

ALIGN = {   # in the aligned frame, on the synthetic arch (crest radius 22 x 32)
    "occlusalplane.anterior": (0.0, 22.0, 0.0),
    "occlusalplane.right.posterior": (21.0, -6.0, 0.0),
    "occlusalplane.left.posterior": (-21.0, -6.0, 0.0),
    "occlusalplane.superior": (0.0, 5.0, 12.0),
}


def scene_with_casts():
    empty_scene()
    make_arch_cast("UpperBase", upper=True)
    make_arch_cast("LowerBase", upper=False, seed=1)
    add_landmarks(ALIGN)
    bpy.context.view_layer.update()


def place_all():
    """As if the user had confirmed every suggested point."""
    for obj in not_placed():
        confirm(obj)


def distance_to(obj_name, point):
    obj = bpy.data.objects[obj_name]
    tree = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())
    nearest = tree.find_nearest(obj.matrix_world.inverted() @ point)[0]
    return ((obj.matrix_world @ nearest) - point).length


def test_adds_everything_the_measurements_need():
    scene_with_casts()
    assert bpy.ops.ortho.add_landmarks() == {'FINISHED'}
    place_all()
    _, errors = gather_scene_measurements()
    # v0.12.1: only the Lundström segments wait for the last step
    assert len(errors) == 12 and all("[Lundstrom.S" in e for e in errors), errors
    assert bpy.ops.ortho.add_contact_points() == {'FINISHED'}
    place_all()
    _, errors = gather_scene_measurements()
    assert errors == [], errors
    from ortho_study_model.core.analysis_points import names_at_first
    for name, _ in walk_order("MEASURE", names_at_first()):
        assert bpy.data.objects.get(name) is not None, name


def test_contact_points_start_between_the_placed_tooth_points():
    # v0.12.1: from the user's tooth points, after they were moved
    scene_with_casts()
    bpy.ops.ortho.add_landmarks()
    place_all()
    moved = bpy.data.objects["UR4_distal"]
    moved.location.x += 1.5                     # the user moves a tooth point first
    bpy.context.view_layer.update()
    bpy.ops.ortho.add_contact_points()
    def at(name):
        return bpy.data.objects[name].matrix_world.translation.copy()
    middle = (at("UR5_mesial") + at("UR4_distal")) / 2
    contact = at("upper.contact.r5r4")
    assert (contact - middle).length < 1.0                 # the middle, put on the cast
    assert distance_to("UpperBase", contact) < 1e-4
    assert distance_to("LowerBase", at("lower.contact.midline")) < 1e-4
    assert bpy.data.objects["upper.contact.r5r4"].users_collection[0].name == "Lundstrom Upper"
    assert bpy.data.objects["lower.contact.l4l5"].users_collection[0].name == "Lundstrom Lower"
    # pressing it again never moves a contact point
    bpy.data.objects["upper.contact.r5r4"].location.z += 3
    bpy.context.view_layer.update()
    before = at("upper.contact.r5r4")
    bpy.ops.ortho.add_contact_points()
    assert (at("upper.contact.r5r4") - before).length < 1e-6


def test_contact_points_skip_missing_tooth_points():
    scene_with_casts()
    bpy.ops.ortho.add_landmarks()
    place_all()
    bpy.data.objects.remove(bpy.data.objects["LL6_distal"])
    assert bpy.ops.ortho.add_contact_points() == {'FINISHED'}
    assert bpy.data.objects.get("lower.contact.l6distal") is None
    assert bpy.data.objects.get("lower.contact.l4l5") is not None


def test_lundstrom_collections_wait_for_the_contact_points():
    scene_with_casts()
    bpy.ops.ortho.add_landmarks()
    assert bpy.data.collections.get("Lundstrom Upper") is None


def test_points_sit_on_their_cast():
    scene_with_casts()
    bpy.ops.ortho.add_landmarks()
    for name, jaw in (("UR6_mesial", "UpperBase"), ("LL3_distal", "LowerBase"),
                      ("curveofspee.left.2", "LowerBase"), ("palatalvault", "UpperBase")):
        point = bpy.data.objects[name].matrix_world.translation
        assert distance_to(jaw, point) < 1e-4, name
    curve = bpy.data.objects["lowerarchperimeter"]
    for p in curve.data.splines[0].bezier_points:
        assert distance_to("LowerBase", curve.matrix_world @ p.co) < 1e-4


def test_existing_points_are_never_moved():
    scene_with_casts()
    bpy.ops.ortho.add_landmarks()
    obj = bpy.data.objects["UR3_mesial"]
    obj.location = (1.0, 2.0, 3.0)
    before = {o.name: o.location.copy() for o in bpy.data.objects}
    count = len(bpy.data.objects)
    bpy.ops.ortho.add_landmarks()
    assert len(bpy.data.objects) == count
    assert all(o.location == before[o.name] for o in bpy.data.objects)
    # the occlusal plane points given by hand are kept too
    assert tuple(bpy.data.objects["occlusalplane.anterior"].location) == ALIGN["occlusalplane.anterior"]


def test_only_align_adds_the_four_occlusal_plane_points():
    empty_scene()
    make_arch_cast("UpperBase", upper=True)
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
    assert bpy.ops.ortho.add_landmarks(only_align=True) == {'FINISHED'}
    names = sorted(o.name for o in bpy.data.objects if o.type == 'EMPTY')
    assert names == sorted(ALIGN)
    assert [c.name for c in bpy.data.objects["occlusalplane.superior"].users_collection] == [
        "Occlusal Plane"]


def test_without_casts_points_float_at_default_places():
    empty_scene()
    add_landmarks(ALIGN)
    assert bpy.ops.ortho.add_landmarks() == {'FINISHED'}
    assert bpy.data.objects["UR1_mesial"].location.y > 20.0


def snap_target():
    return bpy.context.scene.tool_settings.snap_elements


def reset_snapping(target):
    bpy.context.scene.ortho_landmark_setup.snap_target_set = False
    bpy.context.scene.tool_settings.snap_elements = target


def test_snap_target_becomes_face_once():
    # Snap to face by default; snapping itself is not switched on
    scene_with_casts()
    bpy.context.scene.tool_settings.use_snap = False
    reset_snapping({'INCREMENT'})                          # as in a new Blender file
    bpy.ops.ortho.add_landmarks(only_align=True)
    assert snap_target() == {'FACE'}
    assert not bpy.context.scene.tool_settings.use_snap
    bpy.context.scene.tool_settings.snap_elements = {'INCREMENT'}     # his own choice later
    bpy.ops.ortho.add_landmarks()
    bpy.ops.ortho.landmark_step(direction=1)
    assert snap_target() == {'INCREMENT'}                  # is kept


def test_a_chosen_snap_target_is_kept():
    scene_with_casts()
    reset_snapping({'VERTEX'})
    bpy.ops.ortho.add_landmarks()
    assert snap_target() == {'VERTEX'}


def test_next_sets_the_snap_target_in_an_older_case_file():
    scene_with_casts()                                     # its points exist already
    reset_snapping({'INCREMENT'})
    bpy.ops.ortho.landmark_step(direction=1)
    assert snap_target() == {'FACE'}


def test_next_and_previous_follow_the_anatomy():
    # v0.12.1: Setup walks the 4 alignment points; Measurements walk
    # from UR6 distal round to UL6 distal, then the lower arch, Spee and overjet last.
    scene_with_casts()
    bpy.ops.ortho.add_landmarks()
    settings = bpy.context.scene.ortho_landmark_setup
    settings.current_name = ""
    bpy.ops.ortho.landmark_step(direction=1, walk='ALIGN')
    assert settings.current_name == "occlusalplane.right.posterior"
    assert bpy.context.view_layer.objects.active.name == "occlusalplane.right.posterior"
    bpy.ops.ortho.landmark_step(direction=1, walk='ALIGN')
    assert settings.current_name == "occlusalplane.anterior"
    settings.current_name = ""
    bpy.ops.ortho.landmark_step(direction=1, walk='MEASURE')
    assert settings.current_name == "UR6_distal"
    bpy.ops.ortho.landmark_step(direction=1, walk='MEASURE')
    assert settings.current_name == "posteriorarchwidth.right"
    bpy.ops.ortho.landmark_step(direction=-1, walk='MEASURE')
    bpy.ops.ortho.landmark_step(direction=-1, walk='MEASURE')
    assert settings.current_name == "overbite.lower"                  # wraps round to the last


def test_keys_choose_the_walk_by_themselves():
    scene_with_casts()                       # only the 4 alignment points exist
    settings = bpy.context.scene.ortho_landmark_setup
    settings.current_name = ""
    bpy.ops.ortho.landmark_step(direction=1)              # AUTO, as the keys call it
    assert settings.current_name == "occlusalplane.right.posterior"
    bpy.ops.ortho.add_landmarks()                         # resets the current point
    assert settings.current_name == ""
    bpy.ops.ortho.landmark_step(direction=1)
    assert settings.current_name == "UR6_distal"


def test_shift_n_and_shift_p_are_registered():
    from ortho_study_model.tools import landmark_setup
    if bpy.context.window_manager.keyconfigs.addon is None:
        print("      (no add-on key configuration in this Blender: skipped)")
        return
    keys = sorted((item.type, item.shift, item.properties.direction)
                  for _, item in landmark_setup._keymap_items
                  if item.idname == "ortho.landmark_step")
    assert keys == [('N', True, 1), ('P', True, -1)]
    confirm_keys = [(item.type, item.shift) for _, item in landmark_setup._keymap_items
                    if item.idname == "ortho.confirm_point"]
    assert confirm_keys == [('RET', True)]
    assert all(km.name == "Object Mode" for km, _ in landmark_setup._keymap_items)


def test_points_are_grouped_in_collections():
    # v0.12.1: the collections of typical case files
    scene_with_casts()
    bpy.ops.ortho.add_landmarks()
    def where(obj_name):
        return bpy.data.objects[obj_name].users_collection[0].name
    assert [c.name for c in bpy.data.collections["Upper"].children] == [
        "Upper Teeth", "Korkhaus Upper", "Ashley Howe", "Pont"]
    assert [c.name for c in bpy.data.collections["Lower"].children] == [
        "Lower Teeth", "curveofspee", "Korkhaus Lower"]
    assert where("curveofspee.left.2") == "curveofspee"
    assert where("upperarchperimeter") == "Upper"
    assert where("overbite.lower") == "overjet"
    assert where("LR1_incisal_tip") == "Lower Teeth"
    assert "Models" in bpy.context.scene.collection.children


def test_arch_curves_are_smooth_bezier_curves():
    scene_with_casts()
    bpy.ops.ortho.add_landmarks()
    spline = bpy.data.objects["upperarchperimeter"].data.splines[0]
    assert spline.type == 'BEZIER' and len(spline.bezier_points) == 5

# ----------------------------------------------------------------- v0.13.0: chosen analyses
def choose(*names):
    """Tick only these analyses (none = untick all)."""
    bpy.ops.ortho.choose_analyses(tick=False)
    for name in names:
        setattr(bpy.context.scene.ortho_analyses, name, True)


def point_names():
    return {o.name for o in bpy.data.objects if o.type in ('EMPTY', 'CURVE')}


def test_all_analyses_are_ticked_by_default():
    # those that compare positions ask for a choice, so they are not
    from ortho_study_model.core.analysis_points import choice_names, names_at_first
    from ortho_study_model.tools.landmark_setup import chosen_analyses
    scene_with_casts()
    assert choice_names() == names_at_first() + ["tooth_position", "canine_retraction"]
    assert chosen_analyses(bpy.context.scene) == names_at_first()
    choose()
    assert chosen_analyses(bpy.context.scene) == []
    bpy.ops.ortho.choose_analyses(tick=True)
    assert chosen_analyses(bpy.context.scene) == names_at_first()


def test_only_the_chosen_analyses_points_are_added():
    from ortho_study_model.core.analysis_points import points_for
    scene_with_casts()
    choose("bolton")
    assert bpy.ops.ortho.add_landmarks() == {'FINISHED'}
    assert point_names() == set(points_for(["bolton"])) | set(ALIGN)
    assert bpy.data.collections.get("Korkhaus Upper") is None     # nothing chosen goes there
    assert bpy.data.collections.get("Upper Teeth") is not None
    choose("bolton")
    bpy.ops.ortho.choose_analyses(tick=True)


def test_adding_an_analysis_adds_only_its_missing_points():
    from ortho_study_model.core.analysis_points import points_for
    scene_with_casts()
    choose("bolton")
    bpy.ops.ortho.add_landmarks()
    bpy.data.objects["LR1_mesial"].location = (1.0, 2.0, 3.0)    # moved by the user
    before = point_names()
    choose("bolton", "peck")
    bpy.ops.ortho.add_landmarks()
    added = point_names() - before
    assert added == {f"{q}{n}_{p}" for q in ("LR", "LL") for n in (1, 2)
                     for p in ("facial", "lingual")}
    assert tuple(bpy.data.objects["LR1_mesial"].location) == (1.0, 2.0, 3.0)
    assert point_names() == set(points_for(["bolton", "peck"])) | set(ALIGN)
    bpy.ops.ortho.choose_analyses(tick=True)


def test_nothing_ticked_adds_nothing():
    scene_with_casts()
    choose()
    before = point_names()
    assert bpy.ops.ortho.add_landmarks() == {'CANCELLED'}
    assert point_names() == before
    bpy.ops.ortho.choose_analyses(tick=True)


def test_arch_curves_only_for_arch_perimeter():
    scene_with_casts()
    choose("korkhaus")
    bpy.ops.ortho.add_landmarks()
    assert bpy.data.objects.get("upperarchperimeter") is None
    choose("arch_perimeter")
    bpy.ops.ortho.add_landmarks()
    assert bpy.data.objects["upperarchperimeter"].type == 'CURVE'
    bpy.ops.ortho.choose_analyses(tick=True)


def test_next_visits_only_the_chosen_analyses_points():
    scene_with_casts()
    bpy.ops.ortho.choose_analyses(tick=True)
    bpy.ops.ortho.add_landmarks()                   # every point exists
    choose("overjet_overbite")
    settings = bpy.context.scene.ortho_landmark_setup
    settings.current_name = ""
    seen = []
    for _ in range(5):
        bpy.ops.ortho.landmark_step(direction=1, walk='MEASURE')
        seen.append(settings.current_name)
    # anatomical order: LR1 points come with the lower arch, overjet last
    assert seen == ["LR1_facial", "LR1_incisal_tip", "overjet.upper", "overjet.lower",
                    "overbite.lower"]
    bpy.ops.ortho.landmark_step(direction=1, walk='MEASURE')
    assert settings.current_name == "LR1_facial"     # wraps round
    bpy.ops.ortho.choose_analyses(tick=True)


def test_export_shows_only_the_chosen_analyses():
    import tempfile
    import yaml
    scene_with_casts()
    choose("bolton", "peck", "little")
    bpy.ops.ortho.add_landmarks()
    place_all()
    path = os.path.join(tempfile.mkdtemp(), "out.yaml")
    bpy.context.scene.dental_export_settings.output_path = path
    assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
    meta = yaml.safe_load(open(path))["meta"]
    assert meta["analyses"] == ["bolton", "little", "peck"]          # report order
    from ortho_study_model.core.analyses import run_all
    from ortho_study_model.core.analyses.pdf_sections import sections, skipped_lines
    results = run_all(yaml.safe_load(open(path)))
    assert [title for title, _ in sections(results)] == [
        "Bolton analysis", "Little's irregularity index (LII)", "Peck & Peck ratio"]
    assert skipped_lines(results) == []              # the others were not chosen
    bpy.ops.ortho.choose_analyses(tick=True)


def test_check_setup_names_missing_points_of_chosen_analyses_only():
    from ortho_study_model.tools.measurements import missing_points_message
    scene_with_casts()
    choose("overjet_overbite")
    bpy.ops.ortho.add_landmarks()
    place_all()
    assert missing_points_message(bpy.context.scene) == ""
    bpy.data.objects.remove(bpy.data.objects["overbite.lower"])
    assert missing_points_message(bpy.context.scene) == (
        "1 point(s) missing for the chosen analyses: overbite.lower")
    assert bpy.ops.object.check_dental_setup() == {'FINISHED'}
    bpy.ops.ortho.choose_analyses(tick=True)


run_tests(globals())
