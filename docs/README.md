# OrthoStudyModel: user manual

For Blender 5.0 and later, on Linux and Windows. One page per tool, in the order of the sidebar
tabs. There are no screenshots yet.

## Install

1. Edit > Preferences > Get Extensions > the arrow menu at the top right > **Install from Disk**.
2. Pick `ortho_study_model_install.zip` (from the
   [Releases](https://github.com/hesham-hash/ortho-study-model/releases) page). It is enabled at once.
   Updating = installing the new zip the same way. If you have Ortho Toolkit, the old name of this
   plugin, remove it first ([how](#moving-from-ortho-toolkit)).
3. The tools are in the 3D Viewport's sidebar (press **N**), in five tabs, one per step of a
   case: **Setup**, **Base**, **Render**, **Analysis**, **Stages** (see the table below).

Everything the toolkit needs (including PyYAML for the report) is inside the zip.

## Units

Every tool works in **1 Blender unit = 1 mm**. The Measurements panel warns if the scene's
Unit Scale is not 0.001 or if the model is far too small or large for mm
(see [Measurements](measurements.md#units-warning)). The **Set Scene Units to mm** button at the
top of the Align panel sets the scene's units; it changes only how Blender shows lengths,
never a coordinate or a value.

## The tools, in workflow order

| Tab | Panel | Page | What it does |
|---|---|---|---|
| Setup | Import Models | [import_models.md](import_models.md) | The upper and lower scans, with their file names, into the Models collection |
| Setup | Trim Models | [trim_models.md](trim_models.md) | Removes loose pieces, keeps the inside of an outline clicked on the model, or cuts with a circle brush (through the model or only what you see) |
| Setup | Align | [align.md](align.md) | Units button, Convert Old Landmark Names, and puts the occlusal plane on the XY plane, anterior +Y, upper +Z |
| Setup | Occlusal Plane | [plane.md](plane.md) | A see-through disc through the occlusal plane landmarks |
| Base | Base (ABO) | [abo_base.md](abo_base.md) | Builds ABO-style printable bases under the casts (settings in the Shape, Back Text, Infill and Color sub-panels) |
| Base | Export Models | [export_models.md](export_models.md) | Saves UpperBase / LowerBase as STL or PLY |
| Render | Brightness | [brightness.md](brightness.md) | All lights brighter or darker by 5 % |
| Render | Color | [color.md](color.md) | Shows the scan's colours with one material |
| Render | Render | [render.md](render.md) | Renders the 5 standard views, photos of each analysis with its lines and values, and the board image |
| Analysis | Measurements | [measurements.md](measurements.md) | Tooth and arch measurements to a YAML file and a CSV table, analyses to a PDF report; viewport overlay |
| Stages | Case (Stages) | [case.md](case.md) | Timepoints of one patient compared: the values of any analysis, the canine retraction study with pictures; superimposition on the palate |

Sub-panels with settings you rarely change start closed; click their title to open them.

Other pages:

- [The reports](report.md): the measurements as a YAML file and the analyses (Bolton, Pont, ...)
  as a PDF report.
- [Methods](methods.md): every definition, formula and limit, with its published source.
- [Validation](validation.md): what the superimposition and the canine retraction study give on a
  made-up case with known movements.
- [Landmarks](landmarks.md): names of all landmarks and which tool uses which.
- [Batch work](batch.md): measure or render a whole folder of cases without opening them,
  and one blinded table with the data of a study.
- [Preferences and the log file](preferences.md): default folders, where errors are written.
- For developers: [How to add a tool](developer/adding-a-tool.md),
  [How to add an analysis](developer/analyses.md),
  [Dental object model](developer/object-model.md),
  [Tests and releases](developer/testing-and-release.md).

## When something goes wrong

1. Read the message at the bottom of the Blender window (it is also in the log file).
2. Open the log: Preferences > Add-ons > OrthoStudyModel > **Open Log Folder**, file
   `ortho_study_model.log`. Its lines about the error help when you report a problem; read them first and
   remove folder names. Never send a .blend file or a scan of a patient.

### Moving from Ortho Toolkit

OrthoStudyModel was called Ortho Toolkit up to version 0.13.0. Blender sees it as a different
extension, so installing it does not replace the old one, and the two cannot be enabled together:
they have the same buttons and settings.

1. Preferences > Add-ons > Ortho Toolkit > the arrow menu > **Uninstall**. If you had filled in its
   preferences, note them first.
2. Restart Blender, and install OrthoStudyModel ([Install](#install)).
3. Fill in the [Preferences](preferences.md) again.

Your .blend files stay as they are: their settings, landmarks, stages and materials keep working. The
measurements are calculated in the same way.

### Old add-ons

Only if you used the single-file add-ons that came before the toolkit (Align to Occlusal Plane,
Dental Measurement Exporter, Dental Vertex Color Renderer, ...): the toolkit uses the same setting
names, so old .blend files keep their settings. **Remove the old add-ons** (Preferences > Add-ons).
If one is disabled while the toolkit is running, it deletes the toolkit's settings and the
buttons stop working (for example: "'Scene' object has no attribute 'dental_vc_mat_name'").
Restarting Blender brings the settings back. The Align panel (Setup tab) shows a red box
naming any old add-on that is still enabled.
