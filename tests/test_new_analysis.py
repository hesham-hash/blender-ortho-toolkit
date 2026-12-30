# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Adding an analysis = adding one file to core/analyses/. A copy of the
package gets one made-up file; everything else must follow by itself.

Run from the repo root:  python -m pytest tests/test_new_analysis.py
"""
import json
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from made_up_analyses import MADE_UP, MADE_UP_POSITION, copy_with  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

POSITION_CHECK = '''
import json, sys
from mathutils import Vector
from core import analysis_points, compare, comparison_photos, superimposition_points
from core.analysis_choices import first_choices, from_settings, nothing_chosen, words
from core.model import Frame, StudyModel
from core.model.canine_movement import Stage

module = analysis_points.MODULES["made_up_position"]
first_ones = first_choices(module)
choices = from_settings(module, {"sides": ["left"], "axis": "y"})
places = superimposition_points.suggested_places()

def stage(label, y):
    model = StudyModel(label)
    model.points = {"moving.left": Vector((-15, y, 0)), "fixed.back": Vector(places["fixed.back"])}
    return Stage(label, model, Frame.world(), "" if label == "T0" else "T0")

stages = [stage("T0", 20), stage("T4", 17)]
result = compare.compare(module, {}, stages, choices)
drawing = comparison_photos.position_drawing(stages, module.needed(choices), (), "upper")
print(json.dumps({
    "ticked at first": "made_up_position" in analysis_points.names_at_first(),
    "first": [first_ones, nothing_chosen(module, first_ones), nothing_chosen(module, choices)],
    "points": analysis_points.points_for(["made_up_position"], {"made_up_position": choices}),
    "case points": [module.case_points(choices, True), module.case_points(choices, False)],
    "words": words(module, choices),
    "table": [[at, row.name(), value] for at, row, value in compare.table_values([result], ["T0", "T4"])],
    "pictures": [p.filename for p in comparison_photos.pictures_for(["made_up_position"], ["T0", "T4"])],
    "drawn": len(drawing.dots),
}))
'''

# Runs in its own Python, with the copy of the package.
CHECK = '''
import json, sys
from mathutils import Vector
from core import analysis_photos, analysis_points, batch, landmark_setup, overlay
from core.analyses import run_all
from core.analyses.pdf import write_pdf
from core.analyses.pdf_sections import sections, summary_rows
from core.measurements import gather_measurements, rounded

places = {name: place for name, _, _, place in landmark_setup.default_landmarks()}

class Source:
    def location(self, name):
        if not name.startswith("madeup."):
            raise KeyError(name)
        return Vector(places[name])
    def curve_edges(self, name):
        raise KeyError(name)

report = rounded(gather_measurements(Source())[0])
report["meta"]["analyses"] = ["made_up"]
results = run_all(report)
write_pdf(results, sys.argv[1])
photo, = [p for p in analysis_photos.photos_for(["made_up"]) if p.analysis == "made_up"]
drawing = analysis_photos.drawing(Source(), photo)
print(json.dumps({
    "choices": analysis_points.choice_names(), "label": analysis_points.label("made_up"),
    "points": analysis_points.points_for(["made_up"]),
    "walk": landmark_setup.walk_names("MEASURE"),
    "collection": landmark_setup.collection_of("madeup.back"),
    "groups": [group[0] for group in landmark_setup.GROUPS],
    "report": report["upper"], "columns": batch.measurement_columns(),
    "sections": sections(results), "summary": summary_rows(results),
    "overlay": [label for label, _, _ in overlay.overlay_lines(Source())],
    "photos": [p.filename for p in analysis_photos.PHOTOS],
    "photo texts": [label.text for label in drawing.labels],
    "corner": [list(drawing.labels[1].anchor), list(places["madeup.back"])],
    "colour key": [analysis_photos.KINDS[kind][0] for kind in analysis_photos.key_kinds(drawing)],
}))
'''


def run(package, code, *args):
    return subprocess.run([sys.executable, "-c", code, *args], cwd=package, capture_output=True,
                          text=True, encoding="utf-8")


def test_one_new_file_is_all_it_takes(tmp_path):
    from core import analysis_photos, analysis_points, batch, landmark_setup
    pdf = tmp_path / "report.pdf"
    done = run(copy_with(tmp_path, {"made_up.py": MADE_UP}), CHECK, str(pdf))
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)

    # after the analyses that were there, whose order has not changed
    assert got["choices"] == analysis_points.choice_names() + ["made_up"]
    assert got["label"] == "Made up"
    points = ["madeup.right", "madeup.left", "madeup.back"]
    assert got["points"] == points
    assert got["walk"] == landmark_setup.walk_names("MEASURE") + points
    assert got["collection"] == ["Made up Upper", "Upper"]
    assert got["groups"] == [group[0] for group in landmark_setup.GROUPS] + ["Made up Upper"]
    assert got["photos"] == [p.filename for p in analysis_photos.PHOTOS] + ["made_up_upper.png"]

    width, angle = got["report"]["Made-up width"], got["report"]["Made-up angle"]
    assert width > 10 and 0 < angle < 180
    new_columns = ["upper.Made-up width", "upper.Made-up angle"]
    assert [c for c in got["columns"] if c not in new_columns] == batch.measurement_columns()
    assert [c for c in got["columns"] if c in new_columns] == new_columns

    (title, _), = got["sections"]
    (label, ((value, _),)), = got["summary"]
    assert title == "Made-up analysis" and label == "Made up" and value == f"{width / 2} mm"
    assert pdf.stat().st_size > 1000
    assert got["overlay"] == ["upper Made-up width", "upper Made-up angle"]
    assert got["photo texts"] == [f"{width:.2f}", f"{angle:.2f}\N{DEGREE SIGN}"]
    assert got["corner"][0] == pytest.approx(got["corner"][1], abs=1e-5)
    assert got["colour key"] == ["Made-up width", "Made-up angle"]


def test_a_made_up_analysis_is_compared_too(tmp_path):
    code = """
import json
from core import analysis_points, compare, comparison_photos
module = analysis_points.MODULES["made_up"]
reports = {label: {"upper": {"Made-up width": width, "Made-up angle": angle}, "meta": {}}
           for label, width, angle in (("T0", 30.0, 60.0), ("T1", 31.0, 61.0), ("T4", 33.0, 58.0))}
result = compare.compare(module, reports, [], {})
print(json.dumps([[row.name(), row.unit, values] for row, values in result.rows]
                 + [[p.filename for p in comparison_photos.pictures_for(["made_up"], list(reports))]]))
"""
    done = run(copy_with(tmp_path, {"made_up.py": MADE_UP}), code)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [
        ["upper Made-up_width", "mm", {"T0": 30, "T1": 31, "T4": 33, "T0->T1": 1, "T0->T4": 3}],
        ["upper Made-up_angle", "deg", {"T0": 60, "T1": 61, "T4": 58, "T0->T1": 1, "T0->T4": -2}],
        ["upper Made_up_half", "mm", {"T0": 15, "T1": 15.5, "T4": 16.5, "T0->T1": 0.5, "T0->T4": 1.5}],
        ["T0_made_up_upper.png", "T1_made_up_upper.png", "T4_made_up_upper.png"]]


def test_an_analysis_of_positions_with_choices_is_one_file_too(tmp_path):
    done = run(copy_with(tmp_path, {"made_up_position.py": MADE_UP_POSITION}), POSITION_CHECK)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    assert got["ticked at first"] is False
    assert got["first"] == [{"sides": [], "axis": "x"}, "Sides", ""]
    assert got["points"] == ["moving.left"]
    assert got["case points"] == [["fixed.back"], []]
    assert got["words"] == [["Sides", "Left"], ["Direction", "Forward"]]
    assert [row[:2] for row in got["table"]] == [
        ["T0", "upper left made_up_distance"], ["T4", "upper left made_up_distance"],
        ["T0->T4", "upper left made_up_movement"]]
    assert got["table"][2][2] == pytest.approx(-3)
    assert got["pictures"] == ["made_up_position_upper.png"] and got["drawn"] == 2


@pytest.mark.parametrize("change, message", [
    (('NAME = "made_up"', 'NAME = "little"'), "NAME must be the name of the file, 'made_up'"),
    (('SOURCE = "nobody, only a test"', ""), "core/analyses/made_up.py has no SOURCE"),
    (("PHOTOS = ", "PICTURES = "), "core/analyses/made_up.py has no PHOTOS"),
    (('"Made-up angle", angle', '"PMD", angle'), "MEASUREMENTS has another ('upper', 'PMD')"),
    (('"made_up_width"', '"pmd"'), "LINE_KINDS has another 'pmd'"),
])
def test_a_mistake_in_the_file_is_named(tmp_path, change, message):
    package = copy_with(tmp_path, {"made_up.py": MADE_UP.replace(*change)})
    done = run(package, "from core import analysis_photos, measurements")
    assert done.returncode != 0 and message in done.stderr


# ---------------------------------------------------------------- the files that are there
def test_an_angle_on_screen_has_a_degree_sign(monkeypatch):
    from core import overlay
    assert overlay.label_text("UR1 md", 8.519) == "UR1 md: 8.52"
    monkeypatch.setitem(overlay.UNITS, "upper an angle", "deg")
    assert overlay.label_text("upper an angle", 60) == "upper an angle: 60.00\N{DEGREE SIGN}"


def test_every_photo_line_is_measured_and_drawn():
    from core.analyses import REPORT_ORDER
    from core.overlay import GROUPS, _entries, _segments
    from test_overlay import RandomSource
    entries = {m.label: m for m in _entries()}
    for module in REPORT_ORDER:
        assert module.COMPARE.how in ("value", "position"), module.NAME
        for photo in module.PHOTOS:
            assert photo.analysis == module.NAME
            for line in photo.lines:
                assert _segments(RandomSource(1), entries[line.measurement]), line
                assert line.kind in module.LINE_KINDS, line
    assert {m.group for m in entries.values()} <= set(GROUPS)


def test_values_are_the_calculated_rows_of_the_study_table():
    from core import study
    from core.analyses import collect
    values = collect("VALUES", lambda value: (value.name, value.jaw, value.side, value.tooth))
    rows = {(r.measurement, r.jaw, r.side, r.tooth, r.unit, r.path) for r in study._calculated_rows()}
    assert {(v.name, v.jaw, v.side, v.tooth, v.unit, v.path) for v in values} == rows
