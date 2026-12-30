# The reports: measurements (YAML) and analyses (PDF)

**Export Dental Measurements** (Measurements panel) writes three files:

| File | What it holds | Where |
|---|---|---|
| `case01_measurements.yaml` (for `case01.blend`) | every measurement, and how it was made (`meta`), see [Measurements](measurements.md) | the Output Folder (default: next to the .blend file) |
| `case01_report.pdf` (for `case01.blend`) | the study-model analyses, to read or print | next to the .blend file |
| `case01_measurements.csv` | the table of this model: every measurement and calculated value, one row each, not rounded, in the columns of the [study table](batch.md#data-for-a-study) | next to the YAML file |

Save the .blend file first. No other program is needed (the PDF is made by the fpdf2 library
bundled with the toolkit). The files are replaced on every export.

The PDF holds:

- a header with the file name, date and toolkit version;
- one section per analysis that could be calculated: measurements, calculations with the
  numbers filled in, norm, and conclusion;
- the summary table, on its own page;
- on a last page of its own, the analyses that could not be calculated and why
  ("Pont's analysis: missing upper MPV", with "points not placed yet" if its points are still
  at their suggested places), only when there are any.

It has no images yet. **Canine retraction** and **Tooth position** are not in it: they compare
timepoints, in the [case file](case.md). If only these are ticked, no PDF and no table are written.

## Your own report

If you need the results in another form, a small Python file of yours can write it after every
export. Name it in your [settings file](preferences.md#your-own-settings-file) (`extra_report`) and put
it next to that file. It has one function, `write_report`, which gets the results and returns the
paths of the files it wrote:

```python
import os


def write_report(results, yaml_path, version):
    """One line per analysis that has an overall ratio, in a text file next to the YAML."""
    lines = ["OrthoStudyModel " + version]
    for analysis, result in results.done:
        if "overall_ratio" in result:
            lines.append(f"{analysis.NAME}: {result['overall_ratio']:.1f} %")
    path = os.path.splitext(yaml_path)[0] + "_summary.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return [path]
```

- `results.done` holds an (analysis, result) pair for every analysis that ran; each result is
  a dictionary with the numbers and the conclusions, see the analysis's file in
  `ortho_study_model/core/analyses/`. `results.skipped_text()` says which were left out and why.
- The numbers come from the rounded values in the YAML, as in the PDF.
- If your file has a mistake, the YAML and the PDF are still written, and a message names the line.

## The analyses

Arch perimeter, Lundström segmental analysis, Bolton, Howes ("Ashley Howe"), Pont,
Linder-Harth, Korkhaus, Little's irregularity index, Peck and Peck, overjet and overbite,
curve of Spee (in this order in the PDF). Tanaka-Johnston is calculated too, but not shown in
the PDF yet. The formulas, limits and published sources are in [Methods](methods.md);
the code is in `ortho_study_model/core/analyses/`, one file per analysis.

## Lundström segmental analysis

Each arch is divided into 6 straight segments of two teeth, first molars included: S1 R6+R5, S2 R4+R3, S3 R2+R1, S4 L1+L2, S5 L3+L4, S6 L5+L6.

- Space required = the sum of the two M-D widths.
- Space available = the segment's straight length between its two contact points
  (`Lundstrom: S1 ... S6` in the YAML, see [Measurements](measurements.md) step 4).
- Difference = available - required (+ spacing, - crowding), for each segment.
- Discrepancy = the sum of the 6 differences, graded like the arch perimeter analysis
  (spacing; minimal down to -2.5 mm; moderate down to -5 mm; severe below).

It is a different measurement from the arch perimeter analysis (arch curve from 6 mesial to
6 mesial, 10 teeth), so the two discrepancies are not expected to be equal. It comes right
after the arch perimeter analysis, in the PDF report and in the summary table.

## A missing value skips only its analyses

If a landmark is missing, the analyses that need its value are left out and all the others
are written. Example: without `ur4.mpv` there is no MPV, so Pont and Linder-Harth are
skipped; their sections and summary rows are not in the PDF. The skipped analyses and why
are shown

- in the PDF report, on its last page;
- in Blender, after Export and after **Check Setup** ("Analyses ready: 9 of 11 chosen;
  skipped: pont (missing upper MPV), linder_harth (missing upper MPV)").

Only the analyses ticked in Measurements > Points are in the report. One you did
not tick is left out without being listed as skipped. The choice is written to the YAML as
`meta.analyses` (a list of names, e.g. `[bolton, little, peck]`).

A tooth width that is missing is printed as `--` in the arch perimeter table.
