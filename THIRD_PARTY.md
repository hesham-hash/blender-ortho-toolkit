# Third-party software

OrthoStudyModel itself is under the GNU General Public License, version 3 or later
([LICENSE](LICENSE)). The extension also contains these Python packages, unchanged, as the wheels
published on [PyPI](https://pypi.org), in `ortho_study_model/wheels/`:

| Package | Version | Used for | Licence | Copyright | Source |
|---|---|---|---|---|---|
| PyYAML | 6.0.5 | writing the YAML reports | MIT | Kirill Simonov, Ingy döt Net | [github.com/yaml/pyyaml](https://github.com/yaml/pyyaml) |
| fpdf2 | 2.9.0 | writing the PDF report | LGPL-3.0-only | Olivier Plathey, Lucas Cimon and contributors | [github.com/py-pdf/fpdf2](https://github.com/py-pdf/fpdf2) |
| fontTools | 4.69.1 | needed by fpdf2 | MIT | Just van Rossum and contributors | [github.com/fonttools/fonttools](https://github.com/fonttools/fonttools) |

A wheel is a zip file. The full licence text of each package is inside its wheel, in the folder
`<package>.dist-info/licenses/`. fpdf2 also contains the sRGB2014 colour profile of the
International Color Consortium, which may be copied and distributed without restriction (its terms
are next to it in the wheel).

To use another version of a package, replace its wheel in `ortho_study_model/wheels/`, change its name in
`ortho_study_model/blender_manifest.toml`, and install the extension again.

Blender, with the Python, NumPy and mathutils that come with it, is not part of this repository.
