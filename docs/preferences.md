# Preferences and the log file

Edit > Preferences > Add-ons > **OrthoStudyModel**:

- **Settings File** (empty by default): your own defaults in one text file, see
  [below](#your-own-settings-file).
- **Render Output Folder**: used when a file's Render > Output Folder is empty.
  Default `//` (the folder of the .blend file).
- **Measurements YAML Folder**: used when a file's Measurements > Output Folder is empty.
  The file is named after the .blend file: `T0.blend` gives `T0_measurements.yaml`. Default
  `//` (the folder of the .blend file). If you set one folder for all cases, give every
  .blend file a different name: files with the same name replace each other's YAML there.
- **Write the Full .blend Path in Reports** (off by default): see below.
- **Error log** and **Open Log Folder**.

## Your own settings file

Optional. If you always use the same folders, you can keep them in one small text file of your
own instead of in the fields above: easy to back up, to copy to another computer, and to use in
[batch work](batch.md). Keep it outside the toolkit's folder, name it for example
`settings.yaml`, and choose it once in **Settings File**. Blender remembers it, also after
an update of the toolkit.

```yaml
render_folder: "//renders"
measurements_folder: "//../reports"
measurements_file: "case.yaml"
full_path_in_reports: false
extra_report: "my_report.py"
canine_movement:
  methods: [straight_line, rotation]
```

| Line | What it sets |
|---|---|
| `render_folder` | the Render Output Folder |
| `measurements_folder` | the Measurements YAML Folder |
| `measurements_file` | one fixed name for the YAML, instead of `T0_measurements.yaml`. Cases that share a folder then replace each other's file |
| `full_path_in_reports` | `true` or `false`: Write the Full .blend Path in Reports |
| `extra_report` | a Python file next to the settings file that writes [your own report](report.md#your-own-report) after every export |
| `canine_movement` | your methods for [Canine retraction](case.md#canine-retraction), see [below](#canine-retraction) |

- Every line is optional. A line in the file is used instead of the field in the Preferences,
  which then turns grey. The Output Folder of a .blend file is still used before both.
- Folders start with `//` (the folder of the .blend file) or are written in full. On Windows
  write `D:/cases`, or `'D:\cases'` in single quotes.
- A mistake in the file stops the export with a message that names the line. The toolkit does
  not go on with another folder.
- Landmarks, formulas and limits cannot be set here: the same version of the toolkit gives
  everyone the same numbers.
- `extra_report` runs as a program on your computer. Choose only a settings file you wrote or
  trust.

### Canine retraction

Used in every timepoint file in which **Canine retraction** is ticked but no method is chosen. As soon as
you choose one there, the choices of that file are used instead. The report always names the methods.

```yaml
canine_movement:
  methods: [straight_line, rotation]     # one or more
  canine_point: cusp_tip                 # or cervical_midpoint, both
  rugae_line: same_side                  # or midpoint
  rotation_points: contact_points        # or marginal_ridges
```

The methods: `along_raphe`, `rugae_line`, `straight_line`, `canine_to_molar`, `rotation`,
`rotation_own_raphe`, `tipping`. Only `methods` is needed; the others start as shown here.

## No folder names in the outputs

The folders a .blend file is in can hold a patient's name (`D:\patients\name\T0.blend`).
So reports hold only the **file name** (`meta: blend_file`), and `meta: blend_path` stays empty:
the YAML files, the PDF reports and the CSV tables. Blender
itself also writes the full path, hidden, into every image it renders; Render Selected Views
leaves that out too. The file name is always written, so give .blend files a code, not a name.

With **Write the Full .blend Path in Reports** on, the full path is written to the YAML files
and the rendered images. The batch scripts do not read the Preferences; use `--full-paths`
or `--settings` ([Batch work](batch.md)).

The log file and the messages on the screen can still show full paths: check the log before
you send it to someone.

## The log file

`ortho_study_model.log` gets every error and warning message the tools show, and the full
details of any unexpected crash, with date, .blend file name and tool. Each Blender session
that logs something starts with a line giving the toolkit version, Blender version and
system. When the file reaches 1 MB it is renamed `.log.1` and a new one is started
(3 old ones are kept). Its lines about the error help when you report a problem.
