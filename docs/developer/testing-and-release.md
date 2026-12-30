# Tests and releases

## Two kinds of tests

| Folder | What | Needs |
|---|---|---|
| `tests/test_*.py` | core maths (pytest) | Python with `pytest numpy mathutils` (Linux), or Blender's Python with pytest |
| `tests/blender/test_*.py` | the tools inside Blender | Blender 5.0 |

All tests use synthetic data: scenes built from fixed numbers, and one made-up case
(`tests/data/synthetic/`). Never add a scan or values of a patient.

## Run everything with one command

    python scripts/run_tests.py
    python scripts/run_tests.py --blender "C:\Program Files\Blender Foundation\Blender 5.0\blender.exe"

It prints one summary line per file and a total; exit code 0 = all passed. Options:
`-k measurements` (only matching Blender files), `-v` (all output), `--no-pytest`,
`--no-blender`, `--strict` (a skipped step counts as a failure), `--bpy` (use the `bpy`
module from PyPI instead of the Blender program). The full output of the last run is in
`tests/last_run.log`.

For the core tests on Linux: `python -m pip install -r tests/requirements.txt` (in a virtual
environment). On Windows, mathutils can't be installed with pip, so pytest is run inside Blender's own
Python. Install pytest there once:

    "C:\Program Files\Blender Foundation\Blender 5.0\5.0\python\bin\python.exe" -m pip install pytest

(If it says there is no pip, run the same python with `-m ensurepip` first.)

## The validation page

[Validation](../validation.md) is written by a script, never by hand:

    blender -b --factory-startup --python scripts/validate_methods.py

`tests/blender/test_validation_page.py` calculates its numbers again and fails if one differs by more
than 0.005 mm or degrees. Then find out why before you write the page again. Also run the script
before a release, so the page names the new version.

## The checks on GitHub

`.github/workflows/tests.yml` runs on every push to `main` and every pull request: the core tests, the
Blender tests (with Blender 5.0 as a Python module), the commit check over every file, and a scan
of the whole history for passwords and keys (gitleaks). The results are in the Actions tab.

The commit check (`scripts/hooks/pre-commit`) also runs on your computer before each commit, once you
switch it on: see [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Make a release

    python scripts/release.py 1.2.0 --blender <path to blender>
    python scripts/release.py 1.2.0 --dry-run      (checks and tests only)

It stops if git has uncommitted changes or the version is not higher, runs every test
(strict), writes the version into the manifest and `CITATION.cff`, dates the
`## v1.2.0 (in progress)` section of `CHANGELOG.md`, builds
`dist/v1.2.0/ortho_study_model_install.zip` (with `LICENSE` and `THIRD_PARTY.md` inside), validates it
with Blender, commits "Release v1.2.0" with tag `v1.2.0`, and builds
`dist/v1.2.0/ortho_study_model_full_with_tests.zip`. Nothing is uploaded.

After the release is published on GitHub, Zenodo gives it a DOI. Then update "How to cite" in the
README: the DOI of the version, and the version and year in the Vancouver citation.

## Before switching to a new Blender version

Run `scripts/run_tests.py --blender <new blender>` first, and read the Python API changes
of that release (developer.blender.org release notes).
