# Analyses (core/analyses): how they work and how to add one

The study-model analyses of the PDF report are calculated in plain Python (no bpy) from the
measurements report, the same dict as the YAML file.

    Blender landmarks -> core/measurements.py -> YAML file
        -> core/analyses (one module per analysis) -> pdf_sections.py -> pdf.py -> PDF report

## Files

| File | What |
|---|---|
| `values.py` | `Values(report)`: `v.md("UR1")`, `v.fl("LR2")`, `v.value("upper", "MPV")`. A missing value raises `MissingValue("upper MPV")`; a non-number raises `BadValue` |
| `shared.py` | tooth lists and sums used by several analyses (SI, 6/10/12-tooth sums). Sums add the teeth in the order the report lists them, so the last digit is always the same |
| `<analysis>.py` | one analysis each (below) |
| `__init__.py` | `ANALYSES` (all of them), `REPORT_ORDER` (the ones in the PDF, in its order), `run_all(report)` |
| `fmt.py` | rounding for the PDF: `str(round(x, 1))`, `str(round(x, 2))`, signed |
| `pdf_sections.py` | what the PDF report says per analysis (`SECTIONS`, `SUMMARY`, `SUMMARY_ORDER`): plain-text lines, bullets and tables, Latin-1 only |
| `pdf.py` | `write_pdf(results, path)`: draws those blocks with fpdf2 (bundled pure-Python wheel, imported from the `.whl` when the toolkit runs from source) |

Each analysis module has `NAME` and `calculate(v)`, which returns unrounded numbers and the
conclusions as plain sentences: the PDF report prints them as they are.

`run_all` runs every chosen analysis; one that raises `MissingValue`, `BadValue` or
`ZeroDivisionError` is skipped with the reason and the others go on.

## Adding an analysis

1. **Measurement**, only if it is new: one row in the table of `core/measurements.py`
   (that adds a YAML key and a CSV column), plus its landmarks in docs/landmarks.md.
2. **Calculation**: `core/analyses/<name>.py` with the two parts above. Name the published
   source in its docstring. Use `shared.py` for sums; put a new sum used by more than one
   analysis there.
3. **Register**: add the module to `ANALYSES` and, to show it in the PDF, to `REPORT_ORDER`.
   An analysis in `REPORT_ORDER` also needs its entry in `CHOICES` of
   `core/analysis_points.py` (label and the points it reads): that gives it its tick box in
   Measurements > Points. `tests/test_analysis_points.py` then checks that it runs with
   exactly those points.
4. **PDF**: one entry in `SECTIONS` and one in `SUMMARY` (and `SUMMARY_ORDER`) of
   `pdf_sections.py`. `tests/test_pdf_report.py` checks that every number of its result is
   printed in its section.
5. **Tests** in `tests/test_analyses.py`: a known input with a hand-checked result, and the
   threshold edges of every inference.

## Example: Lundström

`lundstrom.py` is a small template to copy. Its measurement (`Lundstrom: S1 ... S6`) is a
separate table at the end of `core/measurements.py` (`UPPER_LUNDSTROM`, `LOWER_LUNDSTROM`), so
on an older case file its missing values are listed after all the others. Its landmarks are
added by a separate button (Add Contact Points, `contact_points()` in
`core/landmark_setup.py`). Its PDF section and summary row are `lundstrom_section` and the
`SUMMARY` entry in `pdf_sections.py`.

## Tests

- `tests/test_analyses.py`: known values, the synthetic case (`tests/data/synthetic/case.yaml`,
  made-up values, no patient): a few results checked by hand, and every result compared with
  `tests/data/synthetic/expected_results.yaml`; missing values.
- `tests/test_pdf_report.py`: what the PDF report says.
- `tests/blender/test_measurements.py`: Export writes the YAML and the PDF.
