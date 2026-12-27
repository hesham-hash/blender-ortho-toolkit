# Case (Stages)

Shows several stages of one patient (T0, T1, aligner steps...) together, **superimposes
them on the palatal rugae** and reports **how each tooth moved**.

## How the files are organised

- Each stage stays its own normal .blend file (for example `T0.blend`, `T1.blend`), with
  the usual landmark names. Align, measure and render it as usual. **Edit landmarks there.**
- A separate **case file** (for example `case.blend`) shows the stages together. **Link
  Stage** links a stage file into it: nothing is copied, so the case file stays small and
  always shows the latest version of each stage file. Every stage appears as one object
  named after the stage. Same landmark names in different stages don't clash.
- Only the stage's **models** are shown. Its **landmarks** (empties) and **other** objects
  (arch perimeter curves, occlusal plane disc) come along but are hidden; show them
  with the two buttons next to the stage name. Cameras and lights are not linked.
- In the panel, each stage has: the eye icon (whole stage), the landmarks and other
  buttons, and **X** = remove the stage from the case file (its own file is not changed).
  A stage deleted by hand in the Outliner can simply be linked again.

## Steps

1. In each stage file (aligned with Align), place the **rugae landmarks** on the upper model
   (see below), select the upper model and press **Make Rugae Areas**. It builds the two
   standard areas as vertex groups `rugae_A` and `rugae_B`. Save the file.
   (Manual alternative: select the area yourself in Edit Mode and save it as a vertex group
   called `rugae`.)
2. Make a new file for the case and save it (so paths can be stored relative to it).
3. **Link Stage** for every stage, in time order (first = the reference, usually T0).
   Stage name empty = the file name.
4. Choose **Fixed** (usually T0), **Moving** (e.g. T1) and the **Area** (A, B or Manual),
   and press **Superimpose on Rugae**. The moving stage's area is fitted onto the fixed
   stage's whole upper model, like CloudCompare's fine registration (ICP). The area and the
   fit error (RMS, mm) are shown next to the stage and written in the movement report.
   The stages must already be roughly in place (for example both aligned with Align).
5. **Export Tooth Movement** writes `<case file>_movement.yaml` next to the case file
   (or in **Output Folder**): for every tooth, its movement from the first stage to each later stage.

## The standard rugae areas

From Vasilakos et al. 2017 (Sci Rep 7:5838), which compared five palatal areas:

- **Area A**: the medial 2/3 of the third palatal rugae and a small area 5 mm behind them.
  The most accurate area in that study.
- **Area B**: area A plus a 6 mm stripe along the midpalatal suture, back to the line
  joining the lingual grooves of the first molars. Similar accuracy, larger area.

Landmarks to place in each stage file (Empties on the palate / teeth):

| Landmark | Where | Needed for |
|---|---|---|
| `rugae.third.right.medial`, `rugae.third.right.lateral` | medial and lateral ends of the right third ruga | A and B |
| `rugae.third.left.medial`, `rugae.third.left.lateral` | same, left | A and B |
| `UR6_lingual_groove`, `UL6_lingual_groove` | lingual groove of the upper first molars | B |

Simplifications: each ruga is taken as the straight line between its two ends (medial 2/3 =
from the medial end, two thirds of the way to the lateral end); "behind" is -Y of the
aligned scene. Only palate surface within 8 mm of the rugae height is used (not the back
of the cast). If the molar grooves are missing, only area A is made.

## What the movement report contains

Per tooth, from the first stage to each later stage (`T0->T1`, `T0->T2`, ...):

| Key | Meaning | Sign |
|---|---|---|
| `transverse` (mm) | movement of the centre of the tooth's landmarks | + = buccal (away from the midline) |
| `anteroposterior` (mm) | | + = anterior |
| `vertical` (mm) | | + = extrusion |
| `rotation_change` (degrees) | change of the tooth's rotation, seen from occlusal (`mesial` and `distal` points) | + = turned mesial-in |
| `tipping_change` (degrees) | change of the angle of the long axis, crown tip to `facial` point, in the tooth's mesiodistal plane | + = crown tipped mesially |
| `total_rotation` (degrees) | total rotation of the tooth, any direction | |
| `fit_residual` (mm) | how far the landmarks are from a rigid move; large = landmarks placed differently in the two stages | |
| `landmarks_used` | landmarks the tooth has in both stages (at least 3 needed) | |

A rotation or tipping change is left out when a landmark it needs is missing. Crown tip per tooth
type: molar `mesiobuccal_cusp`, premolar `buccal_cusp`, canine `cusp_tip`, incisor `incisal_tip`.
Right and left teeth are mirrored, so a value means the same on both sides.

`meta: stages` records each stage's file name, what it was superimposed on and the RMS.

Note: compare the result once with your CloudCompare superimposition on a real case
before relying on it.
