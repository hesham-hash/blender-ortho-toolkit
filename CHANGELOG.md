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
- **Canine movement** (Stages tab): seven methods to measure how far the upper canines moved,
  rotated and tipped between two models. You choose the methods; none is ticked at first, and the
  report names each one with its source ([manual](docs/case.md#canine-movement)).
- **Superimpose**: new choices Points only, Start from Points and None. Area A is still the first
  choice, and the results of areas A, B and Manual are the same as before.
- [Validation](docs/validation.md): what the superimposition and the methods give on a made-up case
  with known movements. `scripts/validate_methods.py` repeats it.
- The settings file can choose your canine movement methods.
- **Update Stages** (Stages tab): brings points that were added, moved or deleted in the stage files
  into the case file, and keeps the superimposition. Before, points added after Link Stage never
  appeared there, and a point deleted in the stage file was measured at 0, 0, 0.
- **Export Tooth Movement** warns when a stage is not up to date, when no canine method is ticked, and
  when a later stage's points are exact copies of the first stage's.
- No existing value is calculated differently. The tooth movement of whole teeth does not use the new
  points `cervical_midpoint`, `mesial_marginal_ridge` and `distal_marginal_ridge`.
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
