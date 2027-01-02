# OrthoStudyModel

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25697626.svg)](https://doi.org/10.5281/zenodo.25697626)

A free [Blender](https://www.blender.org) extension for digital orthodontic study models. It takes a
case from the raw scans to the measurements, the model analyses and the printed base. It was called
Ortho Toolkit up to version 0.13.0.

- **Setup**: import the scans, trim them, align them to the occlusal plane.
- **Base**: ABO-style bases, export for 3D printing.
- **Render**: standard cameras and lights, five standard views, photos of each analysis with
  its lines and values, one board image.
- **Analysis**: tooth widths, arch widths and lengths, overjet, overbite and curve of Spee from
  landmarks you place; the usual study-model analyses in a PDF report.
- **Stages**: T0, T1, ... of one case compared: the change of any analysis, and on models superimposed
  on the palate the movement of the teeth; a study of canine retraction, with numbers on its pictures.

It is a tool for research and teaching. It is not a certified medical device, and its results do not
replace clinical judgement.

## Install

You need Blender 5.0 or later, on Linux or Windows (64-bit).

1. Download `ortho_study_model_install.zip` from the
   [Releases](https://github.com/hesham-hash/ortho-study-model/releases) page. Do not unzip it.
2. In Blender: Edit > Preferences > Get Extensions > the arrow menu at the top right > **Install from
   Disk**, and pick the zip.
3. In the 3D Viewport press **N**. The tools are in the tabs Setup, Base, Render, Analysis and Stages.

Nothing else has to be installed.

## Quick start

1. Setup > Import Models > **New Empty File**, and save it.
2. **Import Models**: the upper and the lower scan (STL, PLY or OBJ).
3. Setup > **Align**: add the four occlusal plane points, move them to their places, press **Align
   Selected to Occlusal Plane**.
4. Analysis > **Measurements** > Points: tick the analyses you want, press **Add Measurement
   Points**, and move each point to its place (Shift+N goes to the next point). If a point is already
   right, confirm it (Shift+Enter): a point you neither moved nor confirmed is not measured.
5. **Export Dental Measurements** writes the measurements (YAML), the table (CSV) and the report (PDF)
   next to the .blend file.
6. To compare timepoints: do this in one .blend file per timepoint, with the same analyses ticked. Then make a
   case file, Stages > **Link Stage** for each one, tick what to compare, and **Export Comparison**.

The [user manual](docs/README.md) has a page for every tool.

## Method

The occlusal plane is the plane through three landmarks, and the midline is set by a fourth. The
casts are moved so that these become the axes of the scene. Every measurement is a distance or an
angle between landmarks the operator placed, and the analyses are calculated from the measurements
with published formulas. Stages are superimposed on an area of the palate with an iterative closest
point fit, and tooth movement is the rigid movement of each tooth's landmarks after that.

[Methods](docs/methods.md) has every definition, formula and limit, with its published source.
[Validation](docs/validation.md) compares the superimposition and the canine retraction methods with
known movements on a made-up case.

## How to cite

If you use OrthoStudyModel in your work, please cite it, with the version you used. **Cite this
repository**, on the right of the GitHub page, gives the citation in APA and BibTeX format (from
[CITATION.cff](CITATION.cff)), with the DOI of all versions. The version you used is written in every
report the toolkit makes (`toolkit_version`).

Every version is archived on Zenodo with its own DOI. To let others repeat your measurements, put
the DOI of the version you used in the citation:

- version 0.14.0: [10.5281/zenodo.25896821](https://doi.org/10.5281/zenodo.25896821)
- version 0.13.0, called Ortho Toolkit: [10.5281/zenodo.25697627](https://doi.org/10.5281/zenodo.25697627)
- all versions: [10.5281/zenodo.25697626](https://doi.org/10.5281/zenodo.25697626), which leads to
  the newest one and lists the others

In Vancouver style, for version 0.14.0:

```text
Al-Qamhawy H. OrthoStudyModel: orthodontic study model analyses for Blender. Version 0.14.0 [software]. Zenodo; 2027.
```

## Patient privacy

- The toolkit works on your computer only. It sends nothing over the internet.
- Reports and images hold the **name** of the .blend file, not its folder. Name your files with a
  code, never with a patient's name. The toolkit never asks for a name or a treatment group.
- An intraoral scan can identify a patient. Never attach a scan, a .blend file or a screenshot of a
  real patient to an issue here.

## Tests

`python scripts/run_tests.py` runs all tests. They use synthetic data only
([more](docs/developer/testing-and-release.md)).

## Contributing, licence, AI use

- [CONTRIBUTING.md](CONTRIBUTING.md): how to report a problem or suggest a change.
- Licence: GNU General Public License, version 3 or later ([LICENSE](LICENSE)). The bundled packages
  have their own licences ([THIRD_PARTY.md](THIRD_PARTY.md)).
- [AI_USAGE.md](AI_USAGE.md): how AI tools were used to build this software.
- [CHANGELOG.md](CHANGELOG.md): what changed in each version.
