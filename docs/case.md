# Case (Stages)

Shows several stages of one patient (T0, T1, aligner steps...) together, **superimposes
them on the palatal rugae** and reports **how each tooth moved**.

## How the files are organised

- Each stage stays its own normal .blend file (for example `T0.blend`, `T1.blend`), with
  the usual landmark names. Align, measure and render it as usual. **Edit tooth landmarks there.** The
  points of the superimposition and of the reference plane are placed in the case file.
- A separate **case file** (for example `case.blend`) shows the stages together. **Link
  Stage** links a stage file into it: nothing is copied, so the case file stays small. Every
  stage appears as one object named after the stage. Same landmark names in different stages
  don't clash.
- **After you change a stage file, save it and press Update Stages in the case file.** It brings in
  moved, new and deleted points, and keeps the superimposition. Opening the case file again only
  updates the points it already had: new points don't appear, and a deleted point stays behind at
  0, 0, 0 and would be measured there. **Export Tooth Movement** warns when a stage is not up to
  date.
- Only the stage's **models** are shown. Its **landmarks** (empties) and **other** objects
  (arch perimeter curves, occlusal plane disc) come along but are hidden; show them
  with the two buttons next to the stage name. Cameras and lights are not linked.
- In the panel, each stage has: the eye icon (whole stage), the landmarks and other
  buttons, and **X** = remove the stage from the case file (its own file is not changed).
  A stage deleted by hand in the Outliner can simply be linked again.

## Steps

The panel shows only the steps that are still to do for the chosen pair of stages, in order. The first
one has its buttons.

1. Align every stage in its own file (Align), and save it.
2. Make a new file for the case and save it (so paths can be stored relative to it).
3. **Link Stage** for every stage, in time order. The first one you link is the reference, usually T0; the
   panel lists the stages in this order. Stage name empty = the file name. (Case files made with version 0.13.0 or
   older keep their stages in alphabetical order. If that is not the time order, remove the stages and
   link them again.)
4. Choose **Fixed** (usually T0), **Moving** (e.g. T1) and the **Area** (A, B or Manual;
   [other choices](#other-ways-to-superimpose)).
5. **Place the points.** **Add Points** puts the points the area needs at suggested places on the moving
   model, and shows only that model. Move each one to its place: `G`, and hold `Ctrl` so that it snaps to
   the model. **Next** goes to the next point. If a suggested place is already right, press **Already Right**. A
   point that is still where it was suggested counts as not placed and is not used.
6. **Superimpose on Rugae.** The moving stage's area is fitted onto the fixed
   stage's whole upper model, like CloudCompare's fine registration (ICP). The area and the
   fit error (RMS, mm) are shown below the stage and written in the movement report.
   The stages must already be roughly in place (for example both aligned with Align).
7. **Check the fit by eye.** **Show in Two Colours** shows the fixed stage in blue and the moving one in
   orange. Where they fit well, both colours are mixed in small spots or thin streaks; a large area of one
   colour means that model lies in front there. Press **Fit Is Right**, or superimpose again.
8. **Place the reference points**, if a ticked [canine movement](#canine-movement) method needs them:
   the two raphe points, on the first stage only. The occlusal plane comes from the Align of that stage. The
   methods with the raphe of each model ask for them on every stage.
9. **Export Tooth Movement** writes `<case file>_movement.yaml` next to the case file
   (or in **Output Folder**): for every tooth, its movement from the first stage to each later stage.

**The points belong to their stage.** They are kept in the case file, move with their model, and are shown
or hidden with the third button next to the stage name. **X** (remove the stage) deletes them too.

**If you make a later stage file from a copy of the first one**, its tooth points are still the first
model's. Place every point again on the later model. Export Tooth Movement warns when 4 or more
points lie in exactly the same places relative to each other on both models (within 0.001 mm), and
lists them in the report. Points placed by hand on two models practically always differ more than that.

## If a stage changes after it was superimposed

The case file remembers the shape of both upper models and where they were in their own files. If one of them
changes, the panel says so, and **Export Tooth Movement writes nothing** until it is right again:

| What happened | What to do |
|---|---|
| A stage was aligned again or moved in its own file | Superimpose again. Its points in the case file have moved with the model, so you don't place them again |
| A stage was trimmed, or its shape was changed in another way | Check the fit by eye and press **Fit Is Right**, or superimpose again |
| Both | Its points count as not placed again: go through them, then superimpose |
| A stage was moved by hand in the case file | Superimpose again |

The case file sees a change when you open it or press **Update Stages**. A case superimposed with an older
version has nothing to compare with, so it gives no such warning until you superimpose again or press **Fit Is Right**.

## The standard rugae areas

From Vasilakos et al. 2017 (Sci Rep 7:5838), which compared five palatal areas:

- **Area A**: the medial 2/3 of the third palatal rugae and a small area 5 mm behind them.
  The most accurate area in that study.
- **Area B**: area A plus a 6 mm stripe along the midpalatal suture, back to the line
  joining the lingual grooves of the first molars. Similar accuracy, larger area.

Points, placed in the case file on the moving stage:

| Point | Where | Needed for |
|---|---|---|
| `rugae.third.right.medial`, `rugae.third.right.lateral` | medial and lateral ends of the right third ruga | A and B |
| `rugae.third.left.medial`, `rugae.third.left.lateral` | same, left | A and B |
| `UR6_lingual_groove`, `UL6_lingual_groove` | lingual groove of the upper first molars | B |

Simplifications: each ruga is taken as the straight line between its two ends (medial 2/3 =
from the medial end, two thirds of the way to the lateral end); "behind" is -Y of the
aligned stage file. Only palate surface within 8 mm of the rugae height is used (not the back
of the cast). The area is worked out from the points each time you superimpose.

**Older stage files.** Areas that are already saved in a stage file (vertex groups `rugae_A` and `rugae_B`),
and rugae points placed there, are used as long as the case file has none of the area's points for that stage.
**Manual** always uses your own area: select it in Edit Mode in the moving stage's file and save it as
a vertex group called `rugae` (`Ctrl+G`).

The upper model is the one called `UpperBase`; otherwise the one with a saved area, or the only model.

## Other ways to superimpose

| Choice | What it does |
|---|---|
| Area **Points only** | No area. Fits the palatal points you tick, at least 3, placed on both stages. The RMS is then of the distances left between the points, so do not compare it with the RMS of an area |
| **Start from Points** (with area A, B or Manual) | First fits the ticked points, then the area. For stages that are far apart |
| Area **None** | Puts the moving stage back where its own file has it. For methods that need no superimposition |

Points you can tick: the medial and lateral ends of the third rugae, the medial ends of the first
rugae, and the incisive papilla. Both stages need the ticked ones; **Add Points** adds them, one stage after
the other.

**Be careful with Points only.** The points lie close together, so a small error in placing them turns
the whole model, and the error grows on the way to the teeth. On a made-up palate, errors of 0.2 mm in
the points gave errors of 0.4 to 0.9 mm at the canine
([validation](validation.md#what-a-small-error-does)).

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

`meta: stages` records each stage's file name, what it was superimposed on and the RMS, and
`copied_points` if there are any.

The points `cervical_midpoint`, `mesial_marginal_ridge` and `distal_marginal_ridge` of
[Canine Movement](#canine-movement) are not used here.

Note: compare the result once with your CloudCompare superimposition on a real case
before relying on it.

## Canine Movement

How far the upper canines moved, rotated and tipped from the first stage to each later stage, by the
methods you tick. **None is ticked at first, and the toolkit recommends none.** Choose the method that
fits your question before you measure, and name it when you report a value: the methods give
different numbers for the same movement. For example, a canine that moved 3.00 mm distally and 0.50 mm
toward the midline, with a first molar that came 1.00 mm forward, gave 3.00, 3.00, 3.04 and 3.42 mm
with the first four methods.

| Method | What it measures | Superimpose first |
|---|---|---|
| Along the raphe, superimposed | movement of the canine point along the mid-palatal raphe of the first model | yes |
| Rugae line on each model | distance along the raphe from the medial end of the third ruga to the canine point, first model minus later model | no |
| Straight line, superimposed | shortest distance between the canine point on the two models; no direction, so no sign | yes |
| Canine to first molar | shortening of the distance from the canine cusp tip to the mesiobuccal cusp tip of the first molar; it also contains the movement of the molar | no |
| Rotation, superimposed | angle between the mesiodistal line of the canine and the raphe of the first model | yes |
| Rotation, own raphe on each model | the same angle, each model with its own raphe | no |
| Crown tipping, superimposed | angle of the crown axis, cervical midpoint to cusp tip, seen from the side along the raphe of the first model; the crown only, not the root | yes |

**Signs**, the same on the right and the left: + = distal movement, mesial-in rotation, crown tipped
mesially.

**Choices inside the methods** (shown when a ticked method uses them):

- **Canine Point**: cusp tip, cervical midpoint, or both.
- **Rugae Line** (for Rugae line on each model): the ruga of the same side, or the midpoint of both.
  "Along the raphe, superimposed" has no such choice: a line at right angles to the raphe stays in
  place, so the movement is the same wherever it is drawn.
- **Rotation Points**: the contact points (`mesial`, `distal`) or the marginal ridges.

The raphe and the angles are seen from occlusal, on the occlusal plane of the model. That plane goes
through the model's four occlusal plane points; without them the axes of its file are used, which is
right if the file was aligned. The report says which (`occlusal_plane_from`).

**Rugae line on each model** needs the same occlusal plane on both models: a plane tilted 1 degree
front to back changes the result by about 0.25 mm.

### Steps

1. In the **first** stage file: open Canine Movement, tick the methods, press **First Model**. It adds
   the missing points, near their places. Move every one to its real place, and save.
2. In each **later** stage file: tick the same methods and press **Later Model**. With a
   superimposition the raphe is placed on the first model only.
3. In the case file: press **Update Stages** if the stages were already linked, and superimpose every
   later stage **on the first one**, if a method needs it. Raphe and rugae points that are not in the stage
   files can be placed here (step 8 above).
4. Tick the methods **in the case file too**, and press **Export Tooth Movement**. Only the ticks in the
   case file decide what is measured; those in a stage file decide which points its buttons add.

The points are listed in [Landmarks](landmarks.md#canine-movement-points). To have your methods
ticked in every new case, use the [settings file](preferences.md#canine-movement).

### In the report

`canine_movement` in the movement YAML file holds, for each method, its definition, source and
choices (`methods`), then the values per pair of stages, tooth and canine point: `distal_movement`,
`distance`, `shortening` or `change`, and where they exist the values on each model (`first`,
`later`).

`not_measured` lists what is missing and why: a point that was not placed, or a stage that was not
superimposed on the first one. Nothing is estimated.

