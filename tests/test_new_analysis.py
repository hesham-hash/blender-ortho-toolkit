# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Adding an analysis = adding one file to core/analyses/. A copy of the
package gets one made-up file; everything else must follow by itself.

Run from the repo root:  python -m pytest tests/test_new_analysis.py
"""
import json
import os
import shutil
import subprocess
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MADE_UP = '''
from ..measuring import angle_at_point, distance_3d
from .parts import CYAN, YELLOW, Line, Measurement, Photo, Point, Value

NAME = "made_up"
LABEL = "Made up"
TITLE = "Made-up analysis"
SOURCE = "nobody, only a test"

POINTS = (
    Point("madeup.right", "upper", "Right point", lambda arch: arch.centre("UR3")),
    Point("madeup.left", "upper", "Left point", lambda arch: arch.centre("UL3", inward=2.0)),
    Point("madeup.back", "upper", "Back point", lambda arch: (0.0, arch.centre_y, arch.z0)),
)
MEASUREMENTS = (
    Measurement("upper", "Made-up width", distance_3d, ("madeup.right", "madeup.left")),
    Measurement("upper", "Made-up angle", angle_at_point,
                ("madeup.right", "madeup.back", "madeup.left")),
)


def calculate(v):
    width, angle = v.value("upper", "Made-up width"), v.value("upper", "Made-up angle")
    return {"width": width, "angle": angle, "half": width / 2,
            "inference": "Wide" if width > 30 else "Narrow"}


VALUES = (Value("Made_up_half", "upper", "mm", ("half",)),)


def section(r, values):
    return [("lines", [f"Half of {r['width']} mm = {r['half']} mm => {r['inference']}"])]


def summary(r):
    return [(f"{r['half']} mm", r["inference"])]


LINE_KINDS = {"made_up_width": ("Made-up width", YELLOW, 1),
              "made_up_angle": ("Made-up angle", CYAN, 1)}
PHOTOS = (Photo("made_up_upper.png", NAME, "upper",
                (Line("upper Made-up width", "made_up_width"),
                 Line("upper Made-up angle", "made_up_angle"))),)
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


def copy_with(tmp_path, name, text):
    """A copy of the package with one more analysis file."""
    package = tmp_path / "ortho_study_model"
    shutil.copytree(os.path.join(REPO, "ortho_study_model"), package,
                    ignore=shutil.ignore_patterns("__pycache__"))
    (package / "core" / "analyses" / name).write_text(text, encoding="utf-8")
    return package


def run(package, code, *args):
    return subprocess.run([sys.executable, "-c", code, *args], cwd=package, capture_output=True,
                          text=True, encoding="utf-8")


def test_one_new_file_is_all_it_takes(tmp_path):
    from core import analysis_photos, analysis_points, batch, landmark_setup
    pdf = tmp_path / "report.pdf"
    done = run(copy_with(tmp_path, "made_up.py", MADE_UP), CHECK, str(pdf))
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


@pytest.mark.parametrize("change, message", [
    (('NAME = "made_up"', 'NAME = "little"'), "NAME must be the name of the file, 'made_up'"),
    (('SOURCE = "nobody, only a test"', ""), "core/analyses/made_up.py has no SOURCE"),
    (("PHOTOS = ", "PICTURES = "), "core/analyses/made_up.py has no PHOTOS"),
    (('"Made-up angle", angle', '"PMD", angle'), "MEASUREMENTS has another ('upper', 'PMD')"),
    (('"made_up_width"', '"pmd"'), "LINE_KINDS has another 'pmd'"),
])
def test_a_mistake_in_the_file_is_named(tmp_path, change, message):
    package = copy_with(tmp_path, "made_up.py", MADE_UP.replace(*change))
    done = run(package, "from core import analysis_photos, measurements")
    assert done.returncode != 0 and message in done.stderr


# ---------------------------------------------------------------- the files that are there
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
