# Analyses (core/analyses): how they work and how to add one

One analysis is one file in `ortho_study_model/core/analyses/`. **To add an analysis, add one file
there. Nothing else changes**: no tab, panel or list. The plugin finds the file when it starts, and
makes from it the tick box, the points, the measurements (YAML file, CSV columns, viewport
overlay), the report section, the summary row and the photos.

    landmarks in Blender -> measurements -> YAML file -> calculate() -> report

Everything in the file is plain Python: lists of points and measurements, and three functions. No bpy.

## The parts of the file

`little.py` is the shortest complete example. Copy it and change it. The classes are in
`parts.py`, with every field explained.

| Name | What it is | Needed |
|---|---|---|
| `NAME` | the name of the file, without `.py`; also the name in the settings | yes |
| `LABEL` | the text of the tick box | yes |
| `TITLE` | the heading in the report | yes |
| `SUMMARY_NAME` | the name in the summary table | only if it differs from `LABEL` |
| `SOURCE` | the published source, in short; the full reference goes in [Methods](../methods.md) | yes |
| `OPTIONS` | choices inside the analysis: `Option(name, label, values)` (below) | if it has any |
| `POINTS` | every point it reads: `Point(name, jaw, what it marks, suggested place)` | yes |
| `CURVES` | curves the user draws: `Curve(...)`, like a point, with a list of places | if it has any |
| `MEASUREMENTS` | what Blender measures: `Measurement(jaw, name, function, points)` | if it has any of its own |
| `calculate(v)` | the calculations and the inference: a dict of numbers (not rounded) and sentences | yes |
| `VALUES` | the calculated numbers for the tables and for comparing timepoints: `Value(name, jaw, unit, where it is in the result)` | if it has any |
| `section(r, values)` | its section of the report; `r` is the result of `calculate` | yes |
| `summary(r)` | its rows in the summary table: a list of (value, conclusion) | yes |
| `LINE_KINDS` | the kinds of line on its photos: name in the colour key, colour, thickness | if it has photos |
| `PHOTOS` | its photos: `Photo(file name, NAME, view, lines)` | yes |
| `COMPARE` | how timepoints are compared (below) | no: `Compare("value")` |

An analysis that compares positions (below) needs only `NAME`, `LABEL`, `TITLE`, `SOURCE`, `POINTS`, `COMPARE` and
`compare()`. It has no report of one model, so no `calculate`, `section`, `summary` or `PHOTOS`.

If a needed part is missing, or a name is already used for something else, the plugin does not start
and the message says which file and what is wrong.

An analysis without `section` is calculated but not shown (Tanaka-Johnston).

### Points and their suggested places

    Point("palatalvault", "upper", "Deepest point in the palate",
          lambda arch: (0.0, arch.centre_y, arch.z0 + 15.0))

The suggested place is on a standard arch that is sized by the three occlusal plane points. Write it
after `lambda arch:`

| Place | Gives |
|---|---|
| `arch.mesial("UR6")`, `arch.distal("UR6")` | a contact point |
| `arch.centre("UR4", inward=2, up=1)` | the middle of the tooth, 2 mm to the palatal side, 1 mm up |
| `arch.on_tooth("UR6", 0.3)` | 30 % of the way from mesial to distal |
| `(x, y, z)` | any place: +X patient's right, +Y anterior, +Z up; `arch.z0` = the occlusal plane |

The plugin then moves the point onto the nearest surface of the model. New points go in a collection
named after the analysis, and Previous / Next visit them after all the older ones.

**Points and measurements that exist are not written again.** Tooth contact points come from
`shared.contacts("upper", (1, 2))` or `shared.tooth_points("LR3_mesial", ...)`. The widths of the
teeth are always measured: read them with `v.md("UR1")` and `v.fl("LR2")`. For something that
belongs to one other analysis, import it from there (Linder-Harth takes its points from `pont.py`).

### Measurements

| Function (`core/measuring.py`) | Points | Gives |
|---|---|---|
| `distance_3d` | 2 | distance, mm |
| `distance_2d` | 2, and two axes | distance seen along the third axis: `"x", "y"` = from above |
| `distance_1d` | 2, and one axis | distance along that axis, with a sign |
| `get_perpendicular_distance` | point, and the 2 ends of a line | distance from the point to the line |
| `get_curve_length` | a curve | its length |
| `depth_below_occlusal_plane` | 1 or more | depth of the deepest one below the occlusal plane |
| `angle_at_point` | end, corner, end | angle at the corner, 0 to 180 degrees |
| `angle_between_lines` | start and end of line 1, start and end of line 2 | angle between their directions, 0 to 180 degrees |

`Measurement("upper", "PMD", distance_3d, ("ur4.pmd", "ul4.pmd"))` is written in the YAML file as
`upper: PMD`, and `calculate` reads it with `v.value("upper", "PMD")`. In a photo it is called
`"upper PMD"`. For an angle, put the word angle in the name: the YAML file has no units per value.
Do not use a dot in the name.

You can also write your own function in the analysis file: `function(source, *points)`. It is
measured and reported, but there is no line to draw for it.

### The report

`section` gives a list of blocks: `("label", text)`, `("lines", [texts])`, `("bullets", [texts])`,
`("table", {...})` or `("subheading", text)`. `fmt.py` has the rounding (`one`, `two`, `fixed_two`)
and signs such as `TIMES`. Only Latin-1 characters can be printed.

### Photos

    Photo("little_lower.png", NAME, "lower", (Line("lower R2-R3", "displacement"),), close_up=45)

Views: `upper`, `lower`, `right` (both models), `upper_front`, `upper_back`, `lower_right`,
`lower_left`. Give lines that mean different things different colours. Colours are in `parts.py`.

### Comparing timepoints

**`Compare("value")`** is what an analysis has if its file says nothing. Every measurement and every number in
`VALUES` is given at each timepoint, with its change. The models need no superimposition. The case file, the
report, the table and the pictures (its `PHOTOS`, once for each timepoint) follow by themselves.

**`Compare("position")`** is for the movement of points against something that does not move. The file calculates it
itself. `canine_retraction.py` is the example; a very small one is in `tests/test_new_analysis.py`:

| Name | What it is | Needed |
|---|---|---|
| `POINTS` | the points placed in each timepoint file | yes |
| `CASE_POINTS` | the points of the reference, placed in the case file | if it has any |
| `compare(first, later, choices)` | gives `([Number, ...], [what could not be measured, and why])` | yes |
| `needed(choices)` | the names of the `POINTS` these choices need | no: all |
| `case_points(choices, first)` | the names of the `CASE_POINTS` a model needs; `first` = it is the first timepoint | no: all, on the first |
| `superimposed(choices)` | False if these choices need no superimposition | no: True |
| `compare_photos(labels, choices)` | the pictures with their lines and numbers, a list of `ComparePhoto` (`parts.py`) | no: one picture for each view, without numbers |
| `about(choices)` | `{name: {"definition": ..., "source": ...}}` for the report | no |

`first` and `later` are two timepoints (`Stage` in `core/model/canine_movement.py`), superimposed:
`first.point("raphe.anterior")`, `later.tooth_point("UR3", "cusp_tip")`, and `first.occlusal`, the axes of the
occlusal plane. `later.superimposed_on` is the name of the timepoint it lies on, or empty. A point that is missing
or not placed raises an error that names it: put its text in the second list and give `None` as the value.

`Compare("position", views=("upper", "upper_right"), reference=(("raphe.anterior", "raphe.posterior"),))` also says
which views its pictures have and which lines are drawn as the reference, if the file has no `compare_photos`.

### Choices inside an analysis

    Option("teeth", "Teeth", (("UR3", "UR3", "Upper right canine"), ...), many=True)

The panel draws the choices under the tick box, they are saved in the timepoint file, copied by **Same Choices
as...**, read by the case file and written in the report. The functions of the file get them as `choices`, for example
`choices["teeth"] == ("UR3", "UL3")`. With `many=True` nothing is chosen at first, and the user has to choose.
`shown=lambda choices: ...` hides a choice while it has no meaning. A new value goes at the end of the
list, because .blend files remember its place. `SETTING = "canine_retraction"` lets the user write the choices in the
[settings file](../preferences.md#your-own-settings-file) under that name. Put a choice that changes a number
in the name of that number, so that two different numbers never share a name in a table.

## After adding a file

1. Add its landmarks to [Landmarks](../landmarks.md), its measurements and points to
   [Measurements](../measurements.md), its photos to [Render](../render.md), and its formula, limits
   and source to [Methods](../methods.md).
2. Add tests to `tests/test_analyses.py`: a known input with a result checked by hand, and the edges
   of every limit.
3. Run the tests. Several check every analysis file by themselves: it runs with exactly its `POINTS`
   and is skipped if one is missing, every line of its photos is measured, and every number of its
   result is in the report.

## The order

The first 11 analyses have a fixed order in the report, the summary table, the YAML file, the
collections and Previous / Next. Those lists are `REPORT_FIRST` and `CALCULATED_FIRST`
(`__init__.py`), `SUMMARY_FIRST` (`pdf_sections.py`), `UPPER_FIRST` and `LOWER_FIRST`
(`core/measurements.py`), `COLLECTIONS` and `MEASUREMENT_WALK` (`core/landmark_setup.py`). What is not
in a list comes after it, so change them only to move something to another place.

## The other files

| File | What |
|---|---|
| `core/analyses/__init__.py` | finds the analysis files; `run_all(report)` runs the chosen ones, and skips one that lacks a value, with the reason |
| `parts.py` | `Point`, `Curve`, `Measurement`, `Value`, `Line`, `Photo`, `Option`, `Compare`, `Number`, and the colours |
| `shared.py` | what several analyses use: tooth points, sums of widths, the occlusal plane points |
| `values.py` | `Values(report)`: `v.md("UR1")`, `v.fl("LR2")`, `v.value("upper", "MPV")`. A missing value raises `MissingValue("upper MPV")`, a non-number `BadValue` |
| `fmt.py` | numbers and small pieces of text for the report |
| `pdf_sections.py`, `pdf.py` | collect the sections and draw them with fpdf2 (bundled pure-Python wheel, imported from the `.whl` when the plugin runs from source) |
| `core/measuring.py` | the ways to measure |
| `core/analysis_choices.py` | the choices inside an analysis |
| `core/compare.py`, `compare_pdf.py`, `comparison_photos.py` | the comparison of timepoints, its PDF report and its pictures |
| `core/arch_form.py` | the standard arch for the suggested places |
| `core/measurements.py` | the tooth widths, and all measurements in the order of the YAML file |
| `core/landmark_setup.py`, `analysis_points.py`, `analysis_photos.py`, `overlay.py` | the points, the tick boxes, the photos and the viewport lines, made from the files |

## Tests

- `tests/test_new_analysis.py`: a made-up analysis in one new file appears everywhere, and mistakes
  in a file are named. `tests/blender/test_new_analysis_in_blender.py` takes two of them the whole way
  through the panels, a case file, its report and its pictures.
- `tests/test_compare.py`, `tests/blender/test_comparisons.py`: comparing timepoints.
- `tests/test_analyses.py`: known values, the synthetic case (`tests/data/synthetic/case.yaml`,
  made-up values, no patient): a few results checked by hand, and every result compared with
  `tests/data/synthetic/expected_results.yaml`; missing values.
- `tests/test_analysis_points.py`, `tests/test_analysis_photos.py`: the points and photos.
- `tests/test_pdf_report.py`: what the PDF report says.
- `tests/blender/test_measurements.py`: Export writes the YAML and the PDF.
