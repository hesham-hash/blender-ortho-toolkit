# Changelog

This file starts with the first public version. Notes such as "(v0.12.1)" in the code refer to
earlier versions that were not published.

## v0.14.0 (in progress)

- Data for a study: `scripts/batch_measure.py --study` measures a folder of coded cases into one
  table for the statistics (one row per case, time point and measurement) and a table to check the
  models. No names, paths or groups; `--analyses` keeps only the analyses you name
  ([Batch work](docs/batch.md#data-for-a-study)). No value is calculated differently.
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
