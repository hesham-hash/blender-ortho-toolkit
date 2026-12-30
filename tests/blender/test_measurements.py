# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""BLENDER TEST: Study Model Measurements.

Run:  blender -b --factory-startup --python-exit-code 1 --python tests/blender/test_measurements.py
(needs PyYAML inside Blender for the export test)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import bpy  # noqa: E402  (bpy first: with the PyPI bpy module, bmesh/mathutils need it)

import tempfile

from blender_harness import empty_scene, load_new, run_tests
from blender_scenes import add_cube, add_landmarks

load_new()
from ortho_study_model.tools.measurements import gather_scene_measurements  # noqa: E402


def known_scene():
    empty_scene()
    add_landmarks({
        "ur1d": (0, 0, 0), "ur1m": (3, 4, 0),              # 3-4-5 triangle -> md 5.0
        "overjet.upper": (0, 5.25, 1), "overjet.lower": (0, 2.0, -1),   # overjet 3.25
        "overbite.lower": (0, 2.0, 1.5),                     # overbite 2.5
        "lr3m": (10, 0, 0), "lr2d": (7, 4, 9),               # R2-R3 in XY: 5.0
    })


def test_known_values():
    known_scene()
    data, errors = gather_scene_measurements()
    assert data["upper"]["teeth"]["right"][1]["md"] == 5.0
    assert data["lower"]["overjet"] == 3.25
    assert data["lower"]["overbite"] == 2.5
    assert data["lower"]["R2-R3"] == 5.0
    assert data["meta"]["units"] == "mm"
    assert any("UL1_distal" in e or "UL1_mesial" in e for e in errors)


def test_parented_landmarks_use_world_position():
    # Fix 2 (v0.5.0): a landmark parented to a scaled cast is read in world
    # coordinates. Local 3-4-5 triangle, parent scale 2 -> world md 10.0.
    empty_scene()
    cast = add_cube("Cast", 10, (5, 5, 5))
    cast.scale = (2, 2, 2)
    add_landmarks({"ur1d": (0, 0, 0), "ur1m": (3, 4, 0)}, parent=cast)
    data, _ = gather_scene_measurements()
    assert data["upper"]["teeth"]["right"][1]["md"] == 10.0


def test_scaled_arch_curve_uses_world_length():
    # Fix 6 (v0.5.0): a poly curve 10 mm long, object scaled x1.5 -> 15.0
    # (before: 10.0, the scale was ignored).
    empty_scene()
    curve = bpy.data.curves.new("upperarchperimeter", 'CURVE')
    curve.dimensions = '3D'
    spline = curve.splines.new('POLY')
    spline.points.add(2)
    for p, co in zip(spline.points, [(0, 0, 0, 1), (3, 4, 0, 1), (8, 4, 0, 1)]):
        p.co = co
    obj = bpy.data.objects.new("upperarchperimeter", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.scale = (1.5, 1.5, 1.5)
    obj.rotation_euler = (0.3, 0.2, 1.0)      # rotation must not change the length
    data, _ = gather_scene_measurements()
    assert round(data["upper"]["Space available"], 2) == 15.0


def test_alignment_warning():
    # Fix 8 (v0.5.0)
    from ortho_study_model.tools.measurements import alignment_message
    from blender_scenes import ALIGNED_OCCLUSAL_LANDMARKS
    known_scene()
    assert "could not be checked" in alignment_message(bpy.context.scene)
    add_landmarks(ALIGNED_OCCLUSAL_LANDMARKS)
    bpy.context.view_layer.update()
    assert alignment_message(bpy.context.scene) == ""
    bpy.data.objects["occlusalplane.anterior"].location.z += 2.0   # tilt the plane
    bpy.context.view_layer.update()
    assert "not aligned" in alignment_message(bpy.context.scene)


def test_world_location_is_current_right_after_a_move():
    # A landmark moved by a script is read at its NEW position at once
    # (matrix_world is refreshed before reading).
    from ortho_study_model.blender.scene import get_world_location
    empty_scene()
    add_landmarks({"p": (1, 2, 3)})
    bpy.context.view_layer.update()
    bpy.data.objects["p"].location = (7, 8, 9)
    assert tuple(get_world_location("p")) == (7, 8, 9)


def test_empty_output_path_uses_preferences_default():
    # Fix 16 (v0.5.0)
    from ortho_study_model.blender.preferences import measurements_yaml_path
    empty_scene()
    scene = bpy.context.scene
    assert scene.dental_export_settings.output_path == ""
    assert measurements_yaml_path(scene) == "//untitled_measurements.yaml"   # unsaved file
    scene.dental_export_settings.output_path = "/tmp/x.yaml"
    assert measurements_yaml_path(scene) == "/tmp/x.yaml"


def test_output_folder_gets_the_file_name():
    # v0.12.1: Output Folder is a folder picker; the file name is added.
    from ortho_study_model.blender.preferences import measurements_yaml_path
    empty_scene()
    scene = bpy.context.scene
    scene.dental_export_settings.output_path = "//reports/"
    assert measurements_yaml_path(scene) == "//reports/untitled_measurements.yaml"


def test_export_into_output_folder():
    known_scene()
    folder = tempfile.mkdtemp() + os.sep
    bpy.context.scene.dental_export_settings.output_path = folder
    assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
    assert os.path.isfile(os.path.join(folder, "untitled_measurements.yaml"))


def test_export_writes_yaml():
    known_scene()
    path = os.path.join(tempfile.mkdtemp(), "out.yaml")
    bpy.context.scene.dental_export_settings.output_path = path
    bpy.ops.object.export_dental_measurements()
    text = open(path).read()
    assert "units: mm" in text and "overjet: 3.25" in text


def test_check_setup_runs():
    known_scene()
    assert bpy.ops.object.check_dental_setup() == {'FINISHED'}


def test_units_warning_never_changes_values():
    # A3 (v0.6.0): warn when 1 unit is not 1 mm; values stay the same.
    from ortho_study_model.blender.units import units_warnings
    from blender_scenes import ALIGNED_OCCLUSAL_LANDMARKS
    scene = bpy.context.scene
    known_scene()
    add_landmarks(ALIGNED_OCCLUSAL_LANDMARKS)              # posterior width 40
    try:
        scene.unit_settings.system = 'METRIC'
        scene.unit_settings.scale_length = 1.0             # Blender's default
        default_data, _ = gather_scene_measurements()
        warnings = units_warnings(scene)
        assert len(warnings) == 1 and "Unit Scale is 1" in warnings[0], warnings

        scene.unit_settings.scale_length = 0.001           # 1 unit = 1 mm
        assert units_warnings(scene) == []
        mm_data, _ = gather_scene_measurements()
        for data in (default_data, mm_data):
            data.pop("meta")              # differs: exported time, units_check
        assert default_data == mm_data                     # warn only

        for name, co in ALIGNED_OCCLUSAL_LANDMARKS.items():   # scan in metres
            bpy.data.objects[name].location = [c * 0.001 for c in co]
        warnings = units_warnings(scene)
        assert len(warnings) == 1 and "0.04 units" in warnings[0], warnings
        assert bpy.ops.object.check_dental_setup() == {'FINISHED'}
    finally:
        scene.unit_settings.scale_length = 1.0


def test_report_has_provenance():
    # A4 (v0.6.0): fields added after the old meta keys; old keys unchanged.
    import yaml
    from ortho_study_model.core.version import toolkit_version
    known_scene()
    path = os.path.join(tempfile.mkdtemp(), "out.yaml")
    bpy.context.scene.dental_export_settings.output_path = path
    bpy.ops.object.export_dental_measurements()
    print(open(path).read()[:700])
    meta = yaml.safe_load(open(path))["meta"]
    assert list(meta) == ["units", "exported", "blend_file", "blend_path", "toolkit_version",
                          "blender_version", "alignment", "units_warnings", "analyses",
                          "landmarks_used"]
    from ortho_study_model.core.analysis_points import choice_names
    assert meta["analyses"] == choice_names()        # v0.13.0: all ticked by default
    assert meta["units"] == "mm" and meta["blend_file"] is None
    assert meta["blend_path"] is None                # unsaved file
    assert meta["toolkit_version"] == toolkit_version()
    assert meta["blender_version"] == bpy.app.version_string
    assert meta["alignment"] == "unknown"           # no align landmarks in this scene
    assert "LR3_mesial" in meta["landmarks_used"] and "UR1_distal" in meta["landmarks_used"]
    assert "UL1_distal" not in meta["landmarks_used"]        # missing in the scene


def full_scene(seed=3):
    """Every landmark the measurements use (random positions) and both arch
    perimeter curves, so every analysis can run."""
    import random
    from ortho_study_model.core.batch import _EveryLandmarkSource
    from ortho_study_model.core.measurements import gather_measurements
    empty_scene()
    data, _ = gather_measurements(_EveryLandmarkSource())
    curves = {"upperarchperimeter", "lowerarchperimeter"}
    rng = random.Random(seed)
    add_landmarks({name: (rng.uniform(-25, 25), rng.uniform(-25, 25), rng.uniform(-8, 8))
                   for name in data["meta"]["landmarks_used"] if name not in curves})
    for name in curves:
        curve = bpy.data.curves.new(name, 'CURVE')
        curve.dimensions = '3D'
        spline = curve.splines.new('POLY')
        spline.points.add(2)
        for p, co in zip(spline.points, [(-25, 0, 0, 1), (0, 35, 0, 1), (25, 0, 0, 1)]):
            p.co = co
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, curve))


def _save_blend(folder, name="case.blend"):
    path = os.path.join(folder, name)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    return path


def pdf_text(path):
    """The text of a PDF report (its compressed pages unpacked)."""
    import re
    import zlib
    with open(path, "rb") as f:
        data = f.read()
    streams = re.findall(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S)
    return b"".join(zlib.decompress(s) for s in streams if s[:1] == b"x").decode("latin-1")


def test_export_writes_yaml_and_pdf():
    # Every Export writes both: the measurements (YAML) and the analyses (PDF).
    import yaml
    from ortho_study_model.core.analyses import ANALYSES, run_all
    full_scene()
    folder = tempfile.mkdtemp()
    _save_blend(folder)
    assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
    assert sorted(os.listdir(folder)) == ["case.blend", "case_measurements.yaml", "case_report.pdf"]
    results = run_all(yaml.safe_load(open(os.path.join(folder, "case_measurements.yaml"))))
    assert len(results.done) == len(ANALYSES), results.skipped_text()
    text = pdf_text(os.path.join(folder, "case_report.pdf"))
    assert "Bolton analysis" in text and "Analyses not calculated" not in text


def test_yaml_goes_to_the_output_folder():
    full_scene()
    folder, other = tempfile.mkdtemp(), tempfile.mkdtemp()
    _save_blend(folder)
    bpy.context.scene.dental_export_settings.output_path = other
    assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
    assert os.listdir(other) == ["case_measurements.yaml"]
    assert sorted(os.listdir(folder)) == ["case.blend", "case_report.pdf"]


def test_files_in_one_folder_keep_their_own_reports():
    # T0.blend and T1.blend next to each other: nothing is replaced.
    import yaml
    folder = tempfile.mkdtemp()
    for seed, name in enumerate(("T0", "T1")):
        full_scene(seed)
        _save_blend(folder, name + ".blend")
        assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
    assert sorted(os.listdir(folder)) == [
        "T0.blend", "T0_measurements.yaml", "T0_report.pdf",
        "T1.blend", "T1_measurements.yaml", "T1_report.pdf"]
    for name in ("T0", "T1"):
        with open(os.path.join(folder, name + "_measurements.yaml")) as f:
            assert yaml.safe_load(f)["meta"]["blend_file"] == name + ".blend"


def test_export_skips_analyses_without_their_landmarks():
    full_scene()
    bpy.data.objects.remove(bpy.data.objects["ur4.mpv"])
    folder = tempfile.mkdtemp()
    _save_blend(folder)
    assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
    text = pdf_text(os.path.join(folder, "case_report.pdf"))
    assert "Pont's analysis: missing upper MPV" in text
    assert "Linder Harth's analysis: missing upper MPV" in text
    assert "Bolton analysis: missing" not in text
    assert bpy.ops.object.check_dental_setup() == {'FINISHED'}


def test_yaml_is_written_even_if_the_pdf_fails():
    full_scene()
    folder = tempfile.mkdtemp()
    _save_blend(folder)
    os.makedirs(os.path.join(folder, "case_report.pdf"))       # a folder is in the way
    assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
    assert os.path.isfile(os.path.join(folder, "case_measurements.yaml"))


def test_panel_lists_the_files_of_the_last_export():
    # v0.12.1: full paths of what Export wrote, for the panel's "Last export".
    from ortho_study_model.tools.measurements import last_export
    full_scene()
    folder = tempfile.mkdtemp()
    _save_blend(folder)
    yaml_folder = os.path.join(folder, "results")
    bpy.context.scene.dental_export_settings.output_path = yaml_folder + os.sep
    assert bpy.ops.object.export_dental_measurements() == {'FINISHED'}
    files = last_export(bpy.context)
    assert files == [os.path.join(folder, "case_report.pdf"),
                     os.path.join(yaml_folder, "case_measurements.yaml")]
    assert all(os.path.isfile(f) for f in files)
    _save_blend(folder, "other.blend")             # another file: nothing shown
    assert last_export(bpy.context) == []


def test_open_export_folder_refuses_a_missing_folder():
    try:
        bpy.ops.ortho.open_export_folder(folder="/no/such/folder/x")
    except RuntimeError:
        return                                     # reported as an error: good
    raise AssertionError("no error for a missing folder")


def test_unsaved_file_cannot_export_next_to_itself():
    bpy.ops.wm.read_homefile(use_empty=True)       # a new, unsaved file (toolkit stays loaded)
    assert bpy.data.filepath == ""
    full_scene()
    try:
        result = bpy.ops.object.export_dental_measurements()
    except RuntimeError as e:                       # an ERROR report raises in background
        result = {'CANCELLED'} if "Save the .blend file first" in str(e) else e
    assert result == {'CANCELLED'}


run_tests(globals())
