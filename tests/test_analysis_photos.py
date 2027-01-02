# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""PYTEST (core, no Blender): core/analysis_photos.py, which photo shows
which lines in which colours.

Run from the repo root (Linux):  python -m pytest tests/test_analysis_photos.py
"""
import pytest

from core import analysis_photos as ap
from core.analyses import ANALYSES, WITH_BOX
from core.overlay import overlay_lines
from test_measurements import DictSource
from test_overlay import RandomSource

ALL = [module.NAME for module in ANALYSES]
MEASURED = [photo for photo in ap.PHOTOS if photo.analysis != ap.SYMMETRY]
WITHOUT_PHOTO = {"tanaka_johnston"}         # calculated from other widths, no line of its own


def filenames(photos):
    return [photo.filename for photo in photos]


def test_every_analysis_has_a_photo():
    assert {photo.analysis for photo in MEASURED} == set(ALL) - WITHOUT_PHOTO


def test_file_names_are_unique_and_camera_views_known():
    assert len(set(filenames(ap.PHOTOS))) == len(ap.PHOTOS) == 29
    compared = {view for module in WITH_BOX for view in module.COMPARE.views}
    compared |= {"upper_right", "upper_left"}           # compare_photos() of canine retraction
    assert {photo.view for photo in ap.PHOTOS} | compared == set(ap.VIEWS)


def test_photos_that_were_asked_for():
    def of(analysis):
        return [(p.filename, p.view) for p in ap.PHOTOS if p.analysis == analysis]
    assert of("curve_of_spee") == [("curve_of_spee_right.png", "lower_right"),
                                   ("curve_of_spee_left.png", "lower_left")]
    assert of("little") == [("little_lower.png", "lower")]
    assert of("peck") == [("peck_lower.png", "lower")]
    assert of("korkhaus") == [("korkhaus_upper.png", "upper"), ("korkhaus_lower.png", "lower"),
                              ("korkhaus_back.png", "upper_back")]
    assert of("overjet_overbite") == [("overjet_right.png", "right"), ("overbite_right.png", "right")]


def test_only_the_chosen_analyses_and_always_the_symmetry():
    symmetry = ["arch_symmetry_upper.png", "arch_symmetry_lower.png"]
    assert filenames(ap.photos_for([])) == symmetry
    assert filenames(ap.photos_for(["peck", "little"])) == symmetry + ["little_lower.png", "peck_lower.png"]
    assert ap.photos_for(ALL) == list(ap.PHOTOS)


@pytest.mark.parametrize("photo", MEASURED, ids=filenames(MEASURED))
def test_values_are_the_report_values(photo):
    source = RandomSource(3)
    report = {label: value for label, _, value in overlay_lines(source)}
    result = ap.drawing(source, photo)
    assert len(result.labels) == len(photo.lines) > 0
    for line, label in zip(photo.lines, result.labels):
        # overlay_lines renames a few labels (OVERLAY_LABELS), so look for the value
        assert label.kind == line.kind
        assert label.text.split()[-1] in {f"{value:.2f}" for value in report.values()}


@pytest.mark.parametrize("photo", ap.PHOTOS, ids=filenames(ap.PHOTOS))
def test_different_lines_have_different_colours(photo):
    # asked for: "teeth widths and arch perimeter should be different"
    kinds = ap.key_kinds(ap.drawing(RandomSource(3), photo))
    colors = [ap.KINDS[kind][1] for kind in kinds]
    assert len(set(colors)) == len(colors) >= 1


def test_widths_cover_the_right_teeth():
    def teeth(filename):
        photo, = [p for p in ap.PHOTOS if p.filename == filename]
        return sorted(line.measurement for line in photo.lines if line.measurement.endswith(" md"))
    assert len(teeth("arch_perimeter_upper.png")) == 10 and "UR6 md" not in teeth("arch_perimeter_upper.png")
    for name in ("arch_perimeter", "lundstrom"):        # alone, and together with the other lines
        assert teeth(f"{name}_upper_widths.png") == teeth(f"{name}_upper.png")
    assert teeth("arch_perimeter_upper_arch.png") == teeth("lundstrom_lower_segments.png") == []
    assert len(teeth("lundstrom_lower.png")) == 12
    assert len(teeth("bolton_lower.png")) == 12 and len(teeth("ashley_howe_upper.png")) == 12
    assert teeth("pont_upper.png") == ["UL1 md", "UL2 md", "UR1 md", "UR2 md"]
    assert teeth("peck_lower.png") == ["LL1 md", "LL2 md", "LR1 md", "LR2 md"]


class MissingPoint(RandomSource):
    def __init__(self, missing):
        super().__init__(3)
        self.missing = missing

    def location(self, name):
        if name == self.missing:
            raise KeyError(name)
        return super().location(name)


def test_one_missing_landmark_skips_the_photo():
    peck, = [p for p in ap.PHOTOS if p.filename == "peck_lower.png"]
    source = RandomSource(3)
    ap.drawing(source, peck)
    for name in list(source.points):
        with pytest.raises(KeyError):
            ap.drawing(MissingPoint(name), peck)


def photo_named(filename):
    return next(photo for photo in ap.PHOTOS if photo.filename == filename)


def test_overbite_has_a_horizontal_line_at_each_incisal_edge():
    source = DictSource({"overjet.upper": (4, 27, -5), "overjet.lower": (1, 24.5, -5),
                         "overbite.lower": (1, 23, 0)})
    result = ap.drawing(source, photo_named("overbite_right.png"))
    strokes = dict(result.strokes)
    (start, end), = strokes["upper_level"]
    assert start.z == end.z == -5 and start.x == end.x == 4             # height of overjet.upper
    (start, end), = strokes["lower_level"]
    assert start.z == end.z == 0                                        # height of overbite.lower
    assert (start.y, end.y) == (23 - ap.LEVEL_MARGIN, 27 + ap.LEVEL_MARGIN)
    # the measured line goes from one level to the other
    assert sorted(p.z for p in strokes["overbite"][0]) == [-5, 0]
    assert [label.text for label in result.labels] == ["5.00"]


def test_overjet_photo_has_only_the_overjet():
    source = DictSource({"overjet.upper": (4, 27, -5), "overjet.lower": (1, 24.5, -5)})
    result = ap.drawing(source, photo_named("overjet_right.png"))
    assert [kind for kind, _ in result.strokes] == ["overjet"]
    assert [label.text for label in result.labels] == ["2.50"]


def test_section_goes_through_the_palatal_height_and_the_arch_width():
    photo = photo_named("korkhaus_back.png")
    source = DictSource({"palatalvault": (1, 2, 18), "posteriorarchwidth.right": (25, -3, 0.5),
                         "posteriorarchwidth.left": (-24, -4, 0)})
    point, normal = ap.section_plane(source, photo)
    assert abs(normal.length - 1) < 1e-6 and normal.y < 0               # the back part is cut away
    ends = [p for _, segments in ap.drawing(source, photo).strokes for s in segments for p in s]
    assert len(ends) >= 4 and all(abs((p - point).dot(normal)) < 1e-4 for p in ends)
    assert [p.filename for p in ap.PHOTOS if p.section] == [photo.filename]


def test_section_of_points_on_one_line_is_straight_down():
    source = DictSource({"palatalvault": (0, 0, 0), "posteriorarchwidth.right": (25, 0, 0),
                         "posteriorarchwidth.left": (-25, 0, 0)})
    _, normal = ap.section_plane(source, photo_named("korkhaus_back.png"))
    assert tuple(normal) == (0, -1, 0)


def test_symmetry_grid():
    strokes = dict(ap.symmetry_strokes())
    # 100 x 80 mm: one line more than the number of spaces, both ways
    assert [len(strokes[kind]) for kind in ("grid_1", "grid_5", "grid_10")] == [101 + 81, 21 + 17, 11 + 9]
    (start, end), = strokes["midline"]
    assert tuple(start) == (0, -40, 0) and tuple(end) == (0, 40, 0)
    # the midline is one of the 10 mm lines, so both sides can be counted
    assert any(a.x == b.x == 0 for a, b in strokes["grid_10"])


def test_finished_text():
    assert ap.finished_text(5, 0, []) == "Rendering complete: 5 view(s)."
    assert ap.finished_text(5, 21, []) == "Rendering complete: 5 view(s), 21 analysis photo(s)."
    assert ap.finished_text(0, 2, []) == "Rendering complete: 2 analysis photo(s)."
    text = ap.finished_text(1, 1, [("a.png", ap.NO_LANDMARKS), ("b.png", ap.NO_CAMERA),
                                   ("c.png", ap.NO_LANDMARKS)])
    assert text == ("Rendering complete: 1 view(s), 1 analysis photo(s). "
                    "Skipped (landmarks not placed): a.png, c.png. "
                    "Skipped (camera missing, press Add Missing): b.png.")
    assert "not placed yet" in ap.finished_text(1, 0, [("a.png", ap.NO_LANDMARKS)])
