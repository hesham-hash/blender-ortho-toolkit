# Changelog

This file starts with the first public version. Notes such as "(v0.12.1)" in the code refer to
earlier versions that were not published.

## v0.14.0 (in progress)

- **New name: OrthoStudyModel.** The plugin was called Ortho Toolkit up to version 0.13.0. Uninstall
  Ortho Toolkit first, then install this version and fill in the preferences again
  ([how](docs/README.md#moving-from-ortho-toolkit)). .blend files keep working, and no value is
  calculated differently. The Align panel warns if Ortho Toolkit is still enabled.
- Data for a study: `scripts/batch_measure.py --study` measures a folder of coded cases into one
  table for the statistics (one row per case, time point and measurement) and a table to check the
  models. No names, paths or groups; `--analyses` keeps only the analyses you name
  ([Batch work](docs/batch.md#data-for-a-study)). No value is calculated differently.
- **An analysis is now one file.** Add a file to `core/analyses/` and it gets its tick box, points,
  measurements, report section, CSV rows, photos and comparison between timepoints; no other file
  changes ([how](docs/developer/analyses.md)). Analysis files can also measure angles; angles have a
  degree sign in the viewport and on photos.
- **Suggested points are not measured until you move or confirm them.** They have a red ring, and the
  panel counts them. **Confirm and Next** (Shift+Enter) is for a point that is already right. Check
  Setup, Export and the report name the points not placed yet. Align refuses while an occlusal plane
  point is not placed. Points in older files count as placed.
- **Same Choices as...** ticks the analyses, and the choices inside them, of another file.
- Export Dental Measurements also writes a table (CSV) of the model, in the columns of the study table.
- **Compare timepoints** (Stages tab): in the case file, tick any analysis to get its values at each
  timepoint and their changes. The panel names the points that are missing or not placed, and in which
  file, and asks for a superimposition only when a ticked comparison needs one
  ([manual](docs/case.md)).
- **Canine retraction study** is a new analysis: tick it in the timepoint files and choose the reference there.
  The reference is the palate of the first model after the superimposition, or that of each model alone, or
  both. It measures how far the upper canines went back, rotated and tipped, the anchorage loss of the first
  molars (movement and rotation) and the closure of the extraction space. The report names each measurement
  with its source. The settings file can choose the reference.
- **Export Comparison** replaces Export Tooth Movement. It writes only what is ticked, as YAML
  (`<case>_comparison.yaml`, was `<case>_movement.yaml`), PDF and CSV. The movement of every tooth is
  one item in the list, with the same values as before. It warns when a stage is not up to date, and
  when a later stage's points are exact copies of the first stage's.
- **Save Views** in the case file: pictures of each timepoint and of the superimposed models, each
  timepoint in its own colour (dark green, dark yellow, then dark blue, red and purple). For the
  canine retraction study the numbers are on the pictures: distances and rotation from occlusal, tipping
  from the side. On the superimposed models there is a picture with the values of the first model, one with
  those of the later model and one with both. Each picture shows one kind of measurement
  ([list](docs/case.md#pictures-of-the-study)).
- **Arch perimeter and Lundström have three photos per arch**: the arch curve (or the segments) alone,
  the tooth widths alone, and both together. `lundstrom_upper.png` and `lundstrom_lower.png` now show
  both; before they showed the segments alone.
- **Superimposition points are placed in the case file**, on each stage's model, and so are the
  reference points. The panel says what the points of each step are for. Areas A and B are worked out
  from them, with the same results as before. The Make Rugae Areas button is gone; areas and points in
  older stage files keep working.
- **Superimpose**: new choices Points only, Start from Points and None. The panel shows only the steps
  still to do. New: Show in Two Colours and Fit Is Right, to check the fit by eye. When a superimposed
  stage was aligned or trimmed later, nothing is measured from it until it is superimposed or checked
  again.
- **Update Stages**: brings points that were added, moved or deleted in the stage files into the case
  file, and keeps the superimposition. Before, points added after Link Stage never appeared there, and
  a point deleted in the stage file was measured at 0, 0, 0.
- Fixed: stages are used in the order you link them, not in alphabetical order. With names such as Pre
  and Post, the movement was measured backwards. T0, T1, T4 are not affected. In older case files,
  remove the stages and link them again if the order is wrong.
- Fixed: a stage that was hidden when the case file was opened was read at 0, 0, 0.
- [Validation](docs/validation.md): what the superimposition and the methods give on a made-up case
  with known movements. `scripts/validate_methods.py` repeats it.
- No formula, limit or unit has changed.
- README and citation file: the DOIs of the Zenodo archive.
- **Cite this repository** on GitHub now shows the DOI.

## v0.13.0 (2026-12-27)

First public version.

- **Setup**: import the scans, trim them, set the units to mm, align the casts to the occlusal
  plane, show the occlusal plane.
- **Base**: ABO-style printable bases; export as STL or PLY.
- **Render**: brightness and colour, standard cameras and lights, five standard views, photos of
  each analysis with its lines and values, arch symmetry photos with a millimetre grid, one board
  image.
- **Analysis**: measurements from landmarks to a YAML file; arch perimeter, Lundström, Bolton,
  Howes, Pont, Linder-Harth, Korkhaus, Little, Peck and Peck, overjet and overbite and curve of
  Spee to a PDF report.
  Arch perimeter and Lundström print 2 decimals, so their rows add up.
- **Stages**: several stages of one case, superimposed on the palatal rugae, with the movement
  of each tooth.
- Scripts to measure or render a whole folder of cases.
- Reports and images hold the name of the .blend file but not its folder.
- Optional settings file for your own folders, options and an extra report of your own.
