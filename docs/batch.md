# Batch work: a whole folder of cases

Two scripts in the `scripts/` folder of the repository run Blender without its window,
open every `.blend` in a folder, and do what the buttons do. The `.blend` files are never
changed (they are not saved).

Run them from the folder of the repository. On Windows, write the full path of Blender, e.g.
`"C:\Program Files\Blender Foundation\Blender 5.0\blender.exe"`, instead of `blender`.

## Measure into one table (CSV)

    blender -b --factory-startup --python scripts/batch_measure.py -- D:\cases --recursive

- One row per file: file, `blend_path` (empty, see below), status, the report's `meta` fields, number of missing values,
  then every measurement (always the same 48 columns, e.g. `upper.teeth.right.6.md`,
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
(in the system temp folder, `ortho_toolkit_logs`).
