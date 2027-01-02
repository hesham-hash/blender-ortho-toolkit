# Batch work: a whole folder of cases

Two scripts in the `scripts/` folder of the repository run Blender without its window,
open every `.blend` in a folder, and do what the buttons do. The `.blend` files are never
changed (they are not saved).

Run them from the folder of the repository. On Windows, write the full path of Blender, e.g.
`"C:\Program Files\Blender Foundation\Blender 5.0\blender.exe"`, instead of `blender`.

## Measure into one table (CSV)

    blender -b --factory-startup --python scripts/batch_measure.py -- D:\cases --recursive

- One row per file: file, `blend_path` (empty, see below), status, the report's `meta` fields, number of missing values,
  then every measurement (always the same 60 columns, e.g. `upper.teeth.right.6.md`,
  `lower.overjet`; empty cell = not measured), then the missing list and landmarks used.
- Written to `measurements.csv` in the folder, or `--out other.csv`.
- Full precision (the values exactly as calculated); `--decimals 2` rounds like the YAML.
- A file that can't be opened gets a "failed" row; the others go on.
- Each case's YAML report is also written, exactly as the Export button would (the file's
  Output Folder, or by default `T0_measurements.yaml` next to `T0.blend`); an existing one is replaced.
  If two cases write the same file (the same name in one shared folder), the second replaces
  the first one's and a warning is printed. The CSV always has both.
  The `yaml` column says where. `--no-yaml` turns this off. The PDF reports are not written.
- No folder names are written, because they can hold a patient's name: `file` and `yaml` start
  from the folder you give, and `blend_path` is empty. `--full-paths` writes the full paths.
  Sub-folder names are in `file` with `--recursive`, so give those a code, not a name.
- `--settings settings.yaml` uses [your own settings file](preferences.md#your-own-settings-file): its folder and
  file name for the YAML reports, its `full_path_in_reports`, and its `extra_report` for each case.

## Data for a study

    blender -b --factory-startup --python scripts/batch_measure.py -- D:\study --study

Measures every model in the folder and its sub-folders, and writes two tables for the statistics,
with codes instead of names. Tables of an earlier run in the same place are replaced.

**`study_data.csv`**: one row per case, time point, repeat and measurement ("long format").

| Column | Example | Meaning |
|---|---|---|
| `case` | C01 | the code of the patient |
| `timepoint` | T0 | |
| `repeat` | 1 | 2 for a second measurement of the same model, for the examiner error |
| `measurement` | md_width | what was measured |
| `jaw`, `side`, `tooth` | upper, right, UR3 | empty where they do not apply |
| `value` | 7.5617 | not rounded; empty = could not be measured |
| `unit` | mm | mm, deg or % |
| `toolkit_version`, `blender_version` | | what produced the value |

Every model has the same 96 rows: the 60 measurements of the [YAML report](measurements.md#what-is-measured)
and 36 values calculated from them by the [analyses](methods.md#analyses). The written conclusions
are left out. A calculated value is empty when its analysis lacks any measurement: arch perimeter,
for example, needs both jaws, as in the PDF report.

**`study_files.csv`**: one row per model, to check before the statistics: `status` (ok or failed),
`alignment` (overjet, overbite and the contacts of Little's index are only right in an aligned scene),
`units_warnings`, the rows without a value, and the time of the measurement.

### How to name the files

- `C01/T0.blend` or `C01_T0.blend`. A second measurement: `C01/T0_r2.blend` or `C01_T0_r2.blend`.
- The code is 1 to 3 letters and a number of up to 4 digits, the time point T0 to T9.
- If one name does not fit, or two files are the same case, time point and repeat, nothing is
  measured or written, and the files are listed on the screen.
- `case.blend` and `C01_case.blend` ([Stages](case.md)) are left out.

### Blinding

Only the code, time point and repeat are taken from the names. The tables hold no path, folder or file name,
and there is no column for the group: join the allocation list by `case` afterwards. The toolkit
cannot see that a short name with a number (ALI01) is not a code, or that the codes show the group
(P01 and L01), so use the same neutral letters for every case.
The screen and the [log file](preferences.md#the-log-file) can still show full paths.

### Options

- `--analyses little` or `--analyses little,bolton`: only the measurements these analyses need, and
  the values they give. The names are `arch_perimeter`, `lundstrom`, `bolton`, `ashley_howe`, `pont`,
  `linder_harth`, `korkhaus`, `little`, `peck`, `overjet_overbite` and `curve_of_spee`. Which analyses
  are ticked in each .blend file makes no difference.
- `--out D:\results`: the folder for the two tables (it must exist).
- `--full-paths`, `--settings` and `--decimals` cannot be used with it. No YAML reports are written.

Good to know:

- All models are measured again from their saved landmarks, so one run gives every time point the
  same toolkit version.
- The PDF report calculates from the values rounded to 2 decimals, this table from the unrounded
  ones, so a calculated value can differ slightly between the two.
- `Posterior_arch_width` and `MMV` are the same distance, so count them as one measurement.

## Render the views

    blender -b --factory-startup --python scripts/batch_render.py -- D:\cases --recursive --board

- The 5 main views by default. `--views ticked` renders the views ticked in each file's Render
  panel; or give a list such as `--views frontal,upper,lower`.
- The [photos of each analysis](render.md#photos-of-each-analysis) are saved too, if **Also Save
  Analysis Photos** is ticked in the file (it is by default).
- The images go to each file's Output Folder (empty field = the `render_folder` of
  `--settings settings.yaml`, or else the built-in default `//`, the folder of the .blend file), or with `--out D:\renders` to
  `D:\renders\<case name>\`.
- `--board` also makes `board.png` for each case.

With `--factory-startup` Blender starts without your preferences, so the folders set in
Preferences are not used by these scripts; give them your settings file with `--settings`. Errors are also written to the log file
(in the system temp folder, `ortho_study_model_logs`).
