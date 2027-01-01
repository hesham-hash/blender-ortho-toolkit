# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the superimposition choices and the canine movement methods against
known movements, and write the result to docs/validation.md.

    blender -b --factory-startup --python scripts/validate_methods.py
    python scripts/validate_methods.py            (with the bpy module from PyPI)

    ... --version 1.2.0     the version to write on the page (before a release;
                            otherwise the newest one in CHANGELOG.md)

With Blender, put the options after "--". It takes about 10 seconds.

The case is made up (tests/known_movement.py, tests/canine_scenes.py). It goes
the whole way: four .blend files, Link Stage, Superimpose, and the same
calculation as Export Comparison. The expected values are calculated by
hand, not with the toolkit. tests/blender/test_validation_page.py does this
again on every change and fails if the page no longer agrees.
"""
import argparse
import datetime
import math
import os
import re
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for folder in (REPO, os.path.join(REPO, "tests")):
    if folder not in sys.path:
        sys.path.insert(0, folder)
PAGE = os.path.join(REPO, "docs", "validation.md")

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import canine_scenes as scenes  # noqa: E402
import known_movement as known  # noqa: E402
from ortho_study_model.blender import case_stages  # noqa: E402
from ortho_study_model.core.model.canine_movement import METHODS, Choice, Stage, measure  # noqa: E402
from ortho_study_model.core.model.geometry import Frame  # noqa: E402
from ortho_study_model.core.model.registration import fit_points  # noqa: E402

RUGAE_3 = ("rugae.third.right.medial", "rugae.third.left.medial")
PAPILLA = RUGAE_3 + ("incisive_papilla",)
ENDS = RUGAE_3 + ("rugae.third.right.lateral", "rugae.third.left.lateral")
CHOICES = (                                    # (name, area, points, start from points)
    ("Area A", "A", (), False),
    ("Area B", "B", (), False),
    ("Manual area", "MANUAL", (), False),
    ("Points only", "POINTS", PAPILLA, False),
    ("Points, then area B", "B", PAPILLA, True),
)
TABLE_CHOICE = "Area A"                        # the one the table of methods is about
POINT_ERROR_MM = 0.2
REPEATS = 5000


# ----------------------------------------------------------------- the checks
def check_methods():
    """({choice: {stage: (degrees, mm at the canine)}},
        {choice: [(stage, method, point or tipping view, expected, right, left)]})"""
    folder = tempfile.mkdtemp()
    paths = scenes.make_stages(folder)
    every = Choice(tuple(METHODS), canine_point="both")
    to_raphe = Choice(("tipping",), tipping_view="to_raphe")
    left_over, rows = {}, {}
    for name, area, points, start in CHOICES:
        scene = scenes.new_case(folder, paths)
        left_over[name] = scenes.superimpose_all(scene, area, points, start)
        stages, _ = case_stages.read_compared_stages()
        rows[name] = []
        for later in stages[1:]:
            values, problems = measure(stages[0], later, every)
            assert not problems, problems
            for (method, point), value in known.expected(later.label).items():
                right, left = (known.result(values, method, tooth, point) for tooth in ("UR3", "UL3"))
                name_of = "to_canine" if method == "tipping" else point
                rows[name].append((later.label, method, name_of, value, right, left))
            values, _ = measure(stages[0], later, to_raphe)
            rows[name].append((later.label, "tipping", "to_raphe",
                               known.expected(later.label, "to_raphe")["tipping", None],
                               *(known.result(values, "tipping", tooth, None) for tooth in ("UR3", "UL3"))))
    return left_over, rows


def largest(rows, unit):
    """The largest difference from the expected value, in mm or degrees."""
    return max(abs(got - value) for _, method, _, value, *both in rows
               if METHODS[method].unit == unit for got in both)


def point_errors():
    """{points: standard deviation (mm) of the front-back place of the canine
    cusp tip} when every point has a random error on both models."""
    rng = np.random.default_rng(1)
    heights = {**scenes.PALATE, **scenes_rugae()}
    tip = Vector(known.CANINE["cusp_tip"])
    result = {}
    for names in (PAPILLA, ENDS, ENDS + ("incisive_papilla",)):
        true = np.array([(x, y, scenes.palate_z(x, y)) for x, y in (heights[n] for n in names)])
        moved = []
        for _ in range(REPEATS):
            fixed, moving = (true + rng.normal(0, POINT_ERROR_MM, true.shape) for _ in range(2))
            moved.append((fit_points(fixed.tolist(), moving.tolist()).matrix @ tip - tip).y)
        result[names] = float(np.std(moved))
    return result


def scenes_rugae():
    from blender_scenes import STAGE_RUGAE_POINTS
    return STAGE_RUGAE_POINTS


def tilt_error():
    """How much "Rugae line on each model" changes (mm) when the occlusal
    plane of the later model is tilted 1 degree, front to back."""
    stages, _ = case_stages.read_compared_stages()
    first = stages[0]
    turn = Matrix.Rotation(math.radians(1), 3, "X")
    o = first.occlusal
    tilted = Stage("tilted", first.model, Frame(o.origin, turn @ o.x, turn @ o.y, turn @ o.z))
    values, _ = measure(first, tilted, Choice(("rugae_line",)))
    return abs(values["rugae_line"]["UR3"]["cusp_tip"]["distal_movement"])


def run():
    left_over, rows = check_methods()
    return {"left_over": left_over, "rows": rows, "points": point_errors(), "tilt": tilt_error()}


# ----------------------------------------------------------------- the page
def number(value, decimals=3):
    text = f"{value:.{decimals}f}"
    return text[1:] if float(text) == 0 and text.startswith("-") else text


def newest_version():
    with open(os.path.join(REPO, "CHANGELOG.md"), encoding="utf-8") as f:
        return re.search(r"^## v([\d.]+)", f.read(), re.MULTILINE).group(1)


POINT_NAMES = {"cusp_tip": ", cusp tip", "cervical_midpoint": ", cervical midpoint", None: "",
               "to_canine": ", at right angles to the canine", "to_raphe": ", at right angles to the raphe"}


def page(result, version, date):
    out = [f"""# Validation: known movements

<!-- Written by scripts/validate_methods.py. Do not edit by hand: run the script again. -->

The [canine movement methods](case.md#canine-retraction) and the superimposition choices were tested on
a made-up case whose movements are known. Made with version {version} on {date}.

**This page is about made-up models only.** The made-up palate is smoother than a real one, does not
change between the scans, and its landmarks have no placement error. The toolkit has not yet been
compared with other software, or with a measuring instrument, on real models. Check your own error
on your own models before you rely on a value.

## The case

Four .blend files, T0 to T3, hold the same palate, each moved by 1.5 to 1.9 mm and turned
by 2 to 3 degrees as separate scans would be, with the vertices in other places (about 0.2 mm apart). In every
later model the cusp tips of both upper canines are {known.DISTAL:.2f} mm further distally and
{known.TO_MIDLINE:.2f} mm nearer to the midline, and the first molars {known.MOLAR_MESIAL:.2f} mm further mesially.

| Model | What was moved |
|---|---|"""]
    out += [f"| {label} | {text} |" for label, text in known.STAGES.items()]
    out.append(f"""
The files are linked and superimposed with the buttons of the Case (Stages) panel, and measured as in
**Export Comparison**. The expected values are calculated by hand from the movements
(`tests/known_movement.py`).

## Superimposition

What is left between the true place of the scan and the place the superimposition gave it. The
distance is at the canine cusp tips, the larger of the two sides, because that is where an error
matters. The last two columns are the largest difference of any measurement of that model from its
expected value.

| Superimposition | Model | Rotation left (degrees) | Distance left (mm) | Largest difference (mm) | Largest difference (degrees) |
|---|---|---|---|---|---|""")
    for name, stages in result["left_over"].items():
        rows = result["rows"][name]
        for label, (degrees, mm) in stages.items():
            own = [row for row in rows if row[0] == label]
            out.append(f"| {name} | {label} | {number(degrees)} | {number(mm)} | "
                       f"{number(largest(own, 'mm'))} | {number(largest(own, 'degrees'))} |")
    out.append(f"""
"Points only" looks perfect here because the made-up points have no placement error. See
[below](#what-a-small-error-does).

## Measurements

Superimposed on {TABLE_CHOICE}. The difference is the larger one of the two sides.

| Model | Method | Unit | Expected | Right | Left | Difference |
|---|---|---|---|---|---|---|""")
    for label, method, point, value, right, left in result["rows"][TABLE_CHOICE]:
        difference = max(abs(right - value), abs(left - value))
        out.append(f"| {label} | {METHODS[method].label}{POINT_NAMES[point]} | {METHODS[method].unit} | "
                   f"{number(value)} | {number(right)} | {number(left)} | {number(difference)} |")
    out.append(f"""
The movement of the cusp tip is the same in all three models, and still it is 3.00, 3.04 or 3.42 mm,
depending on the method. That is not an error: the methods measure different things, so values from
different methods must not be compared or mixed.

The angles are seen from occlusal or from the side, as in a drawing. So a canine that is only rotated (T2)
also shows a small tipping when it is seen at right angles to the raphe. Seen at right angles to the canine
itself it shows none. A canine that is tipped also shows a small rotation.

## What a small error does

- **Points only.** If every point is placed with a random error of {POINT_ERROR_MM} mm (standard deviation, in each
  direction, on both models), the front-back place of the canine cusp tip has an error with this
  standard deviation ({REPEATS} repeats):

| Points | Error at the canine (mm) |
|---|---|""")
    names = {PAPILLA: "Medial ends of both third rugae, incisive papilla",
             ENDS: "Medial and lateral ends of both third rugae",
             ENDS + ("incisive_papilla",): "All five"}
    out += [f"| {names[points]} | {number(sd, 2)} |" for points, sd in result["points"].items()]
    out.append(f"""
- **Rugae line on each model.** The rugae are much higher than the cusp tip, so this method depends on
  the occlusal plane of each model. If the plane of the later model is tilted 1 degree front to back,
  the distal movement changes by {number(result['tilt'], 2)} mm.

## Repeat it

    blender -b --factory-startup --python scripts/validate_methods.py

writes this page again. An automatic test does the same on every change of the toolkit and fails if
a number on this page is no longer right.
""")
    return "\n".join(out)


def table_rows(text):
    """The rows of every table on the page, as lists of cells."""
    return [[cell.strip() for cell in line.strip("|").split("|")]
            for line in text.splitlines() if line.startswith("|")]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if bpy.app.background and "--" not in sys.argv and "--python" in sys.argv:
        argv = []                                        # Blender's own options
    parser = argparse.ArgumentParser(description="Write docs/validation.md")
    parser.add_argument("--version", default=newest_version())
    options = parser.parse_args(argv)
    from blender_harness import load_new
    load_new()
    text = page(run(), options.version, datetime.date.today().isoformat())
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"Written: {PAGE}")


if __name__ == "__main__":
    main()
