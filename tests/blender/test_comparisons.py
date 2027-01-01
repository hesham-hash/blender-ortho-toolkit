# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: comparing timepoints, the whole way: the analyses and their
choices are ticked in the timepoint files, the case file lists them, names what
is missing and in which file, and exports a report, a table and pictures.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_comparisons.py
"""
import csv
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402
import yaml  # noqa: E402

from blender_harness import Layout, load_new, pdf_text, run_tests  # noqa: E402
from blender_scenes import add_empty  # noqa: E402
from canine_scenes import make_stages, new_case  # noqa: E402

TMP = tempfile.mkdtemp()
MADE = make_stages(TMP)
bpy.ops.wm.read_factory_settings(use_empty=True)
load_new()
from ortho_study_model.blender import case_stages  # noqa: E402
from ortho_study_model.blender.placed_points import mark_suggested  # noqa: E402
from ortho_study_model.core import study  # noqa: E402
from ortho_study_model.core.model.canine_movement import METHODS, RAPHE  # noqa: E402
from ortho_study_model.tools import case as case_tool, comparison_views, measurements  # noqa: E402

SEEN = []
for tool in (case_tool, comparison_views):
    tool.report = lambda op, level, text: SEEN.append(text)

# Overjet and overbite: the points of T0, and what is another place in T1 and T2.
OVERJET = {"overjet.upper": (1, 31, -1), "overjet.lower": (1, 27, -1), "overbite.lower": (1, 27, 1.5),
           "LR1_incisal_tip": (1, 27, 1.5), "LR1_facial": (1, 28, -7)}
CHANGED = {"T0": {}, "T1": {"overjet.upper": (1, 30.123456, -1)},
           "T2": {"overjet.upper": (1, 29, -1), "overbite.lower": (1, 27, 0.7)}}


def messages():
    found, SEEN[:] = list(SEEN), []
    return " | ".join(found)


def ops(name, *args, **kwargs):
    try:
        return getattr(bpy.ops.ortho, name)(*args, **kwargs)
    except RuntimeError:
        return {'CANCELLED'}


def untick():
    ticks = bpy.context.scene.ortho_analyses
    for name in ticks.bl_rna.properties.keys():
        if name not in ("rna_type", "name") and "__" not in name:
            setattr(ticks, name, False)
    return ticks


def timepoint_files():
    """{label: path}: canine retraction and overjet ticked and
    their points placed, as the user leaves them. The raphe is not in the files:
    it belongs in the case file."""
    paths = {}
    for label in ("T0", "T1", "T2"):
        bpy.ops.wm.open_mainfile(filepath=MADE[label])
        base = bpy.data.objects["UpperBase"]
        for name, place in {**OVERJET, **CHANGED[label]}.items():
            add_empty(name, place)
        for name in RAPHE:
            bpy.data.objects.remove(bpy.data.objects[name])
        for tooth, side in (("UR3", 1), ("UL3", -1)):
            add_empty(f"{tooth}_facial", (side * 19, 24, 2), base)
        ticks = untick()
        ticks.overjet_overbite = ticks.canine_retraction = True
        ticks.canine_retraction__methods = {"along_raphe", "canine_to_molar"}
        ticks.canine_retraction__canine_point = "cusp_tip"
        paths[label] = os.path.join(TMP, "files", label + ".blend")
        os.makedirs(os.path.dirname(paths[label]), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=paths[label])
    return paths


FILES = timepoint_files()


def case(*ticked, files=None, labels=("T0", "T1", "T2")):
    paths = files or FILES
    scene = new_case(TMP, {label: paths[label] for label in labels})
    for name in ticked:
        setattr(scene.ortho_comparisons, name, True)
    messages()
    return scene


def copy_of_files():
    folder = tempfile.mkdtemp()
    return {label: shutil.copy(path, folder) for label, path in FILES.items()}


def edit(path, change):
    """Change a timepoint file and save it. The case file is closed."""
    bpy.ops.wm.open_mainfile(filepath=path)
    change()
    bpy.ops.wm.save_mainfile()


def export():
    assert ops("export_comparison") == {'FINISHED'}, messages()
    with open(bpy.path.abspath("//case_comparison.yaml")) as f:
        return yaml.safe_load(f)


def table():
    with open(bpy.path.abspath("//case_comparison.csv"), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def panel():
    shown = []
    case_tool.VIEW3D_PT_OrthoCase.draw(SimpleNamespace(layout=Layout(shown)), bpy.context)
    return shown


def superimpose(scene):
    scene.ortho_case.rugae_area = "A"
    for label in ("T1", "T2"):
        scene.ortho_case.fixed_stage, scene.ortho_case.moving_stage = "T0", label
        assert ops("superimpose_stages") == {'FINISHED'}, messages()


def place_the_raphe():
    assert ops("add_case_points", label="T0", reference=True) == {'FINISHED'}
    for name, place in (("raphe.anterior", (0, 18, 8)), ("raphe.posterior", (0, 2, 13))):
        bpy.data.objects[f"T0 {name}"].location = place
    bpy.context.view_layer.update()


# ----------------------------------------------------------------- values
def test_values_are_those_of_each_file_and_their_changes():
    own = {}
    for label, path in FILES.items():                  # Export in the timepoint file itself
        bpy.ops.wm.open_mainfile(filepath=path)
        assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
        with open(os.path.splitext(path)[0] + "_measurements.yaml") as f:
            own[label] = yaml.safe_load(f)["lower"]
    case("overjet_overbite")
    data = export()
    assert set(data["comparisons"]) == {"overjet_overbite"} and "T0->T1" not in data
    values = data["comparisons"]["overjet_overbite"]["values"]
    for name, there in (("overjet", "overjet"), ("overbite", "overbite"),
                        ("Lower incisor height", "lower Lower_incisor_height")):
        row = values[there]
        assert row["unit"] == "mm"
        for label in own:
            assert row[label] == own[label][name], (name, label)
    assert values["overjet"]["T0->T1"] == -0.88 and values["overjet"]["T0->T2"] == -2.0
    assert values["overbite"]["T0->T2"] == -0.8
    percent = values["overbite_percent"]
    assert percent["unit"] == "%" and abs(percent["T0"] - 250 / own["T0"]["Lower incisor height"]) < 0.1
    assert data["comparisons"]["overjet_overbite"]["not_measured"] == []
    assert "nference" not in open(bpy.path.abspath("//case_comparison.yaml")).read()
    text = pdf_text(bpy.path.abspath("//case_comparison.pdf"))
    assert "Overjet and overbite" in text and "Canine retraction" not in text
    assert "Increased overjet" not in text and "Normal overjet" not in text


def test_values_need_no_superimposition():
    scene = case("overjet_overbite")
    assert case_tool.steps_left(scene) == []
    shown = panel()
    assert not [text for text in shown if "uperimposition, needed" in text or "[ortho.superimpose" in text]
    assert "1. Superimpose T1" not in shown
    text = messages() + str(export()["meta"].get("take_care"))
    assert "superimposed" not in text.lower()
    scene.ortho_comparisons.canine_retraction = True
    assert "Superimposition, needed for:" in panel()


def test_the_table_of_one_patient():
    scene = case("overjet_overbite", "canine_retraction")
    superimpose(scene)
    place_the_raphe()
    export()
    rows = table()
    assert list(rows[0]) == list(study.DATA_COLUMNS)
    assert {row["case"] for row in rows} == {""}                # case.blend in a folder without a code
    at = [row["timepoint"] for row in rows]
    assert list(dict.fromkeys(at)) == ["T0", "T1", "T2", "T0->T1", "T0->T2"]
    units = {row["measurement"]: row["unit"] for row in rows}
    assert units["overjet"] == "mm" and units["overbite_percent"] == "%"
    moved = [float(row["value"]) for row in rows if row["timepoint"] == "T0->T1"
             and row["measurement"] == "canine_along_raphe_cusp_tip_distal_movement"]
    assert len(moved) == 2 and all(abs(value - 3.0) < 0.06 for value in moved), moved
    # the same columns as the table of a timepoint file
    with open(os.path.splitext(FILES["T0"])[0] + "_measurements.csv", encoding="utf-8-sig") as f:
        assert next(csv.reader(f)) == list(rows[0])


# ----------------------------------------------------------------- the list and what is missing
def test_the_panel_lists_what_is_ticked_in_the_files():
    scene = case()
    ticks = scene.ortho_comparisons
    assert not any((ticks.overjet_overbite, ticks.canine_retraction, ticks.every_tooth))
    from ortho_study_model.blender import case_comparisons
    assert case_comparisons.listed() == ["overjet_overbite", "canine_retraction", "every_tooth"]
    ticks.canine_retraction = True
    shown = panel()
    first = shown.index("Methods: Along the raphe,")
    assert " ".join(text.strip() for text in shown[first:first + 3]) == \
        "Methods: Along the raphe, superimposed; Canine to first molar", shown
    assert "    Canine retraction" in shown                     # the superimposition is needed for it
    assert "1. T1: place the points to superimpose" not in shown        # the areas are in these files
    assert any(text.endswith("T0: place the reference points") for text in shown), shown


def test_missing_points_are_named_with_their_file():
    files = copy_of_files()

    def change():
        bpy.data.objects.remove(bpy.data.objects["UR3_cusp_tip"])
        mark_suggested(bpy.data.objects["overjet.upper"])
    edit(files["T1"], change)
    case("overjet_overbite", "canine_retraction", files=files)
    shown = panel()
    first = shown.index("In T1's own file, 1 not placed yet:")
    assert shown[first + 1].strip() == "overjet.upper"
    first = shown.index("In T1's own file, 1 missing:")
    assert shown[first + 1].strip() == "UR3_cusp_tip"
    assert not [text for text in shown if text.startswith(("In T0's own", "In T2's own"))]
    comparison = export()["comparisons"]
    overjet = comparison["overjet_overbite"]
    assert overjet["values"]["overjet"]["T1"] is None
    assert overjet["values"]["overjet"]["T0->T1"] is None
    assert overjet["values"]["overjet"]["T0->T2"] == -2.0
    assert "T1: missing lower overjet, points not placed yet" in overjet["not_measured"]
    canine = comparison["canine_retraction"]
    right, left = (canine["values"][f"upper {side} canine_to_molar_shortening"]["T0->T1"]
                   for side in ("right UR3", "left UL3"))
    assert right is None and left == 3.42
    assert "T0->T1 canine_to_molar UR3: UR3_cusp_tip is missing in T1" in canine["not_measured"]
    assert "overjet.upper" in messages()


def test_other_choices_in_another_file_are_said():
    files = copy_of_files()

    def change():
        bpy.context.scene.ortho_analyses.canine_retraction__methods = {"tipping"}
    edit(files["T2"], change)
    case("canine_retraction", files=files)
    assert {"T2 has other choices;", "those of T0 are used"} <= set(panel())
    data = export()
    assert "Canine retraction: T2 has other choices than T0. Those of T0 are used." in data["meta"]["take_care"]
    assert set(data["comparisons"]["canine_retraction"]["definitions"]) == {"along_raphe", "canine_to_molar"}


def test_a_choice_changed_later_comes_with_update_stages():
    files = copy_of_files()
    case("canine_retraction", files=files)
    bpy.ops.wm.save_mainfile()
    path = bpy.data.filepath

    def change():
        ticks = bpy.context.scene.ortho_analyses
        ticks.canine_retraction__methods = {"straight_line"}
        ticks.overjet_overbite = False
    for file in files.values():
        edit(file, change)
    bpy.ops.wm.open_mainfile(filepath=path)
    messages()
    export()
    assert "T0 is not up to date: other analyses or choices are ticked in its file now" in messages()
    assert ops("update_stages") == {'FINISHED'}
    from ortho_study_model.blender import case_comparisons
    assert "overjet_overbite" not in case_comparisons.listed()
    assert case_comparisons.choices_of("canine_retraction")[0]["methods"] == ("straight_line",)


def test_nothing_chosen_inside_an_analysis():
    files = copy_of_files()
    for file in files.values():
        edit(file, lambda: setattr(bpy.context.scene.ortho_analyses, "canine_retraction__methods", set()))
    case("canine_retraction", files=files)
    assert {"Nothing chosen in Methods:", "choose it in a timepoint file"} <= set(panel())


def test_a_case_file_from_before_asks_to_update():
    case()
    for instance in case_stages.stage_instances().values():
        del instance[case_stages.CHOICES]
    assert {"T0, T1, T2: not read yet", "Press Update Stages"} <= set(panel())
    assert ops("update_stages") == {'FINISHED'}
    assert not [text for text in panel() if "not read yet" in text]


# ----------------------------------------------------------------- positions
def test_a_timepoint_file_with_only_positions_writes_no_pdf():
    path = copy_of_files()["T0"]
    edit(path, lambda: setattr(bpy.context.scene.ortho_analyses, "overjet_overbite", False))
    assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
    folder = os.path.dirname(path)
    assert sorted(f for f in os.listdir(folder) if not f.endswith((".blend", ".blend1"))) == [
        "T0_measurements.yaml"]                  # nothing for a table or a report of one model
    with open(os.path.join(folder, "T0_measurements.yaml")) as f:
        meta = yaml.safe_load(f)["meta"]
    assert meta["choices"]["canine_retraction"]["methods"] == ["along_raphe", "canine_to_molar"], meta


# ----------------------------------------------------------------- the pictures
def small_pictures(scene):
    bpy.ops.dental.add_cameras_lights()                      # sets EEVEE, which needs a graphics card
    scene.render.engine, scene.cycles.samples, scene.cycles.device = 'CYCLES', 4, 'CPU'
    scene.render.resolution_x, scene.render.resolution_y = 340, 300


def linked_objects():
    return sorted((o.name, o.library.name, tuple(o.color), [s.material for s in o.material_slots])
                  for o in bpy.data.objects if o.library)


def colours(path):
    """How many pixels have a green model and how many a yellow one."""
    image = bpy.data.images.load(path)
    values = list(image.pixels)
    pixels = [values[i:i + 4] for i in range(0, len(values), 4)]
    bpy.data.images.remove(image)
    return (sum(1 for r, g, b, a in pixels if a > 0.5 and g - r > 0.08 and g - b > 0.08),
            sum(1 for r, g, b, a in pixels if a > 0.5 and r - b > 0.08 and g - b > 0.08))


def test_pictures_of_what_is_ticked():
    files = copy_of_files()
    for file in files.values():
        edit(file, lambda: setattr(bpy.context.scene.ortho_analyses, "canine_retraction__methods",
                                   {"along_raphe", "canine_to_molar", "tipping"}))
    scene = case("overjet_overbite", "canine_retraction", files=files, labels=("T0", "T1"))
    scene.ortho_case.fixed_stage, scene.ortho_case.moving_stage = "T0", "T1"
    assert ops("superimpose_stages") == {'FINISHED'}
    place_the_raphe()
    small_pictures(scene)
    before, objects = linked_objects(), sorted(o.name for o in bpy.data.objects)
    materials, override = len(bpy.data.materials), bpy.context.view_layer.material_override
    matrix = bpy.data.objects["T1"].matrix_world.copy()
    view = scene.view_settings.view_transform
    messages()
    assert ops("save_comparison_views") == {'FINISHED'}, messages()
    folder = bpy.path.abspath("//case_comparison_views")
    text = messages()
    # The pictures of overjet show the lower models, and there are none in these files.
    assert sorted(os.listdir(folder)) == [
        "T0_overbite_right.png", "T0_overjet_right.png", "T1_overbite_right.png", "T1_overjet_right.png",
        "canine_retraction_T0_T1_left.png", "canine_retraction_T0_T1_movement.png",
        "canine_retraction_T0_T1_right.png", "canine_retraction_T0_left.png", "canine_retraction_T0_occlusal.png",
        "canine_retraction_T0_right.png", "canine_retraction_T1_left.png", "canine_retraction_T1_occlusal.png",
        "canine_retraction_T1_right.png"], text
    green, yellow = colours(os.path.join(folder, "canine_retraction_T0_T1_movement.png"))
    assert green > 100 and yellow > 100, (green, yellow)
    # one timepoint alone has only its own colour, except the measured lines
    green, yellow = colours(os.path.join(folder, "canine_retraction_T0_occlusal.png"))
    assert green > 5 * max(yellow, 1), (green, yellow)
    green, yellow = colours(os.path.join(folder, "canine_retraction_T1_occlusal.png"))
    assert yellow > 5 * max(green, 1), (green, yellow)
    # and nothing is left behind or changed
    assert linked_objects() == before and sorted(o.name for o in bpy.data.objects) == objects
    assert len(bpy.data.materials) == materials
    assert bpy.context.view_layer.material_override == override
    assert bpy.data.objects["T1"].matrix_world == matrix
    assert scene.view_settings.view_transform == view


def test_pictures_without_the_superimposition_are_named_and_not_made():
    scene = case("canine_retraction", labels=("T0", "T1"))
    small_pictures(scene)
    shutil.rmtree(bpy.path.abspath("//case_comparison_views"), ignore_errors=True)
    assert ops("save_comparison_views") == {'FINISHED'}
    text = messages()
    assert "Not made: canine_retraction_T0_T1_movement.png (not superimposed on T0: T1)" in text
    # those of each model alone need no superimposition
    assert sorted(os.listdir(bpy.path.abspath("//case_comparison_views"))) == [
        "canine_retraction_T0_occlusal.png", "canine_retraction_T1_occlusal.png"]


# ----------------------------------------------------------------- the keys
def test_the_keys_work_in_a_case_file_too():
    """Shift+N, Shift+P and Shift+Enter call these buttons in every file."""
    case("canine_retraction", labels=("T0", "T1"))
    bpy.context.scene.ortho_case.fixed_stage, bpy.context.scene.ortho_case.moving_stage = "T0", "T1"
    assert ops("superimpose_stages") == {'FINISHED'} and ops("confirm_fit") == {'FINISHED'}
    assert ops("add_case_points", label="T0", reference=True) == {'FINISHED'}
    assert bpy.context.active_object.name == f"T0 {RAPHE[0]}"
    assert ops("landmark_step", direction=1) == {'FINISHED'}
    assert bpy.context.active_object.name == f"T0 {RAPHE[1]}"
    assert ops("landmark_step", direction=-1) == {'FINISHED'}
    assert bpy.context.active_object.name == f"T0 {RAPHE[0]}"
    assert ops("confirm_point") == {'FINISHED'}
    assert bpy.context.active_object.name == f"T0 {RAPHE[1]}"
    assert case_stages.missing_points("T0", RAPHE) == ([], [RAPHE[1]])


run_tests(globals())
