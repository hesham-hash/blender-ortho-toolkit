# Case (Stages)

Shows several timepoints of one patient (T0, T1, aligner steps...) together and **compares** them:
the values of any analysis, such as an overjet or an arch width, and the positions of teeth. For
positions it first **superimposes the models on the palatal rugae**.

## How the files are organised

- Each stage stays its own normal .blend file (for example `T0.blend`, `T1.blend`), with
  the usual landmark names. Align, measure and render it as usual. **Tick the analyses, and place their
  points, there.** The points of the superimposition and of the reference plane are placed in the case file.
- A separate **case file** (for example `case.blend`) shows the stages together. **Link
  Stage** links a stage file into it: nothing is copied, so the case file stays small. Every
  stage appears as one object named after the stage. Same landmark names in different stages
  don't clash.
- **After you change a stage file, save it and press Update Stages in the case file.** It brings in
  moved, new and deleted points and the ticked analyses, and keeps the superimposition. Opening the case file again only
  updates the points it already had: new points don't appear, and a deleted point stays behind at
  0, 0, 0 and would be measured there. **Export Comparison** warns when a stage is not up to
  date.
- Only the stage's **models** are shown. Its **landmarks** (empties) and **other** objects
  (arch perimeter curves, occlusal plane disc) come along but are hidden; show them
  with the two buttons next to the stage name. Cameras and lights are not linked.
- In the panel, each stage has: the eye icon (whole stage), the landmarks and other
  buttons, and **X** = remove the stage from the case file (its own file is not changed).
  A stage deleted by hand in the Outliner can simply be linked again.

## What can be compared

The **Compare** list shows every analysis that is ticked in one of the timepoint files
([Points](measurements.md#points-new-file)). Tick what you want here; nothing is ticked at first.

| In the list | What is compared | Superimposition |
|---|---|---|
| Any analysis of a model (Overjet and overbite, Little, Bolton...) | its measurements and calculated values at each timepoint, and the change of each | not needed |
| [Canine retraction study](#canine-retraction-study) | movement, rotation and tipping of the upper canines, anchorage loss and extraction space | needed for the reference Superimposed |
| Movement of every tooth | the same for every tooth that has at least 3 points on both models, upper and lower | needed |

- The choices **inside** an analysis, such as the reference, are made in the timepoint files, not again here. If the files
  differ, the panel says so and the first timepoint with a choice counts. **Same Choices as...** in the later file
  copies the choices of the first one.
- Under a ticked analysis the panel names the **points that are missing or not placed yet, and in which
  file**. Place them there, save, and press **Update Stages**. What is missing is left out of the report and
  named in it. Nothing is estimated.
- A **change** is the later timepoint minus the first one, from values that are not rounded. A change
  gets no conclusion such as "normal": the limits of an analysis are for one model.

## Steps

1. In every timepoint file: Align, tick the analyses, place their points, and save.
2. Make a new file for the case and save it (so paths can be stored relative to it).
3. **Link Stage** for every stage, in time order. The first one you link is the reference, usually T0; the
   panel lists the stages in this order. Stage name empty = the file name. (Case files made with version 0.13.0 or
   older keep their stages in alphabetical order. If that is not the time order, remove the stages and
   link them again.)
4. **Compare**: tick what you want.
5. If something you ticked needs it, [superimpose](#superimpose) the models and place the reference
   points. The panel asks for this only then.
6. **Export Comparison** writes [the report and the table](#what-is-exported), and **Save Views**
   [the pictures](#pictures). Both hold only what you ticked.

## Superimpose

The panel shows only the steps that are still to do, in order. The first one has its buttons. To superimpose for
another reason, such as pictures, tick **Superimpose the Timepoints**.

1. Choose **Fixed** (usually T0), **Moving** (e.g. T1) and the **Area** (A, B or Manual;
   [other choices](#other-ways-to-superimpose)).
2. **Place the points.** **Add Points** puts the points the area needs at suggested places on the moving
   model, and shows only that model. Move each one to its place: `G`, and hold `Ctrl` so that it snaps to
   the model. **Next** (`Shift+N`) goes to the next point. If a suggested place is already right, press
   **Confirm and Next** (`Shift+Enter`). A point that is still where it was suggested has a red ring, counts as
   [not placed](measurements.md#points-not-placed-yet) and is not used. With area A, B or Manual the fixed
   model needs no points for this: the area is fitted onto its whole surface.
3. **Superimpose on Rugae.** The moving stage's area is fitted onto the fixed
   stage's whole upper model, like CloudCompare's fine registration (ICP). The area and the
   fit error (RMS, mm) are shown below the stage and written in the report.
   The stages must already be roughly in place (for example both aligned with Align).
4. **Check the fit by eye.** **Show in Two Colours** shows the fixed stage in dark green and the moving one in
   dark yellow. Where they fit well, both colours are mixed in small spots or thin streaks; a large area of one
   colour means that model lies in front there. Press **Fit Is Right**, or superimpose again.
5. Do the same for every other timepoint: choose it as **Moving**.
6. **Place the reference points**, if a ticked comparison needs them, for example the raphe and rugae points of the
   [canine retraction study](#canine-retraction-study): on the first stage only for Superimposed, on every stage for
   Each model alone. The occlusal plane comes from the Align of the stage. The panel says what each point is for.

**The points belong to their stage.** They are kept in the case file, move with their model, and are shown
or hidden with the third button next to the stage name. **X** (remove the stage) deletes them too.

**If you make a later stage file from a copy of the first one**, its tooth points are still the first
model's. Place every point again on the later model. Export Comparison warns when 4 or more
points lie in exactly the same places relative to each other on both models (within 0.001 mm), and
lists them in the report. Points placed by hand on two models practically always differ more than that.

## If a stage changes after it was superimposed

The case file remembers the shape of both upper models and where they were in their own files. If one of them
changes, the panel says so, and **Export Comparison and Save Views make
nothing** that needs the superimposition until it is right again:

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
| Area **None** | Puts the moving stage back where its own file has it. For comparisons that need no superimposition |

Points you can tick: the medial and lateral ends of the third rugae, the medial ends of the first
rugae, and the incisive papilla. Both stages need the ticked ones; **Add Points** adds them, one stage after
the other.

**Be careful with Points only.** The points lie close together, so a small error in placing them turns
the whole model, and the error grows on the way to the teeth. On a made-up palate, errors of 0.2 mm in
the points gave errors of 0.4 to 0.9 mm at the canine
([validation](validation.md#what-a-small-error-does)).

## What is exported

**Export Comparison** writes three files next to the case file, or in **Output Folder**:

| File | What it holds |
|---|---|
| `<case file>_comparison.pdf` | to read or print: a table for each comparison, what each number means, and what could not be measured |
| `<case file>_comparison.csv` | the table of this patient: every value at every timepoint, then the changes (`T0->T1`, `T0->T4`), one row each, not rounded. The columns are those of the [study table](batch.md#data-for-a-study), the same for every patient |
| `<case file>_comparison.yaml` | the same values, and how they were made (`meta`) |

In the YAML file, `comparisons` holds for each analysis its `choices`, the `definitions` of its numbers, its
`values` (with the unit) and `not_measured`: what is missing, and why.

`meta: stages` records each stage's file name, what it was superimposed on and the RMS, and
`copied_points` if there are any. `meta: take_care` lists the warnings of the export, such as a stage that is
not up to date. `meta: occlusal_plane_from` says where the occlusal plane of each model came from.

## Pictures

**Save Views** makes the pictures of what is ticked, in the folder `<case file>_comparison_views`, with the
cameras, lights and size of the [Render](render.md) panel. Each timepoint has its own colour, named in the colour
key: dark green and dark yellow, then dark blue, dark red and dark purple.

- **Values:** the photos of the analysis, once for each timepoint, with its measured lines.
- **Canine retraction study:** see [below](#pictures-of-the-study).
- **Movement of every tooth:** the superimposed models, with the points of every timepoint and a line from each
  point to its new place.
- **Also the Models without Points** adds the five standard views of the superimposed models.

A picture with a missing point, or a stage that is not superimposed, is not made, and the message says why. The
timepoint files are not changed: their models keep their own colours.

## Movement of every tooth

This is the general report of older versions, now one item in the list. In the YAML file it is also written as before,
per tooth, from the first stage to each later stage (`T0->T1`, `T0->T2`, ...):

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

The point `cervical_midpoint` of [Canine retraction study](#canine-retraction-study) is not used here.

Note: compare the result once with your CloudCompare superimposition on a real case
before relying on it.

## Canine retraction study

What studies of canine retraction usually measure, from the first stage to each later stage, on both
sides: how far the upper canines went back, turned and tipped, how much the first molars came forward
(anchorage loss), and how much of the extraction space is closed.

There is one choice, **Reference**. Tick one or both; nothing is ticked at first:

- **Superimposed**: the raphe and the rugae line of the **first model** are used for every stage. The later
  models have to be superimposed on it.
- **Each model alone**: each model has its own raphe and rugae line. No superimposition is needed.

Name the reference when you report a value. The two should be close when the superimposition and the points
are good, but they are not the same number.

| Measurement | What it is | Superimposed | Each model alone |
|---|---|---|---|
| Canine to rugae line | distance from the cusp tip to the rugae line | yes | yes |
| Canine rotation | angle between the line through the `mesial` and `distal` points and the raphe | yes | yes |
| Canine crown tipping | angle of the crown axis, cervical midpoint to cusp tip, against the perpendicular to the occlusal plane; the crown only, not the root | yes | |
| Canine straight line movement | shortest distance between the cusp tip on the two models; no direction, so no sign | yes | |
| Anchorage loss: first molar to rugae line | distance from the `mesial` point of the first molar to the rugae line | yes | yes |
| Anchorage loss: first molar rotation | angle between the line through the mesiopalatal and distobuccal cusp tips and the raphe | yes | yes |
| Extraction space | distance from the `distal` point of the canine to the `mesial` point of the second premolar | the same number in both | |

For example, a canine that moved 3.00 mm distally and 0.50 mm toward the midline, with a premolar and a first molar
that came 1.00 mm forward, gave: 3.00 mm of distal movement, 3.04 mm in a straight line, 1.00 mm of anchorage loss
and 2.96 mm of space closure. The closure is less than 3.00 + 1.00 mm because the two points are not exactly
one behind the other.

**The rugae line** is at right angles to the raphe and goes through the midpoint of the medial ends of the two third
rugae. The distances to it are at right angles to the line, and seen from occlusal. A canine behind the line has a
negative distance.

**Signs**, the same on the right and the left: + = distal movement of the canine, mesial movement of the molar, space
closed, mesial-in rotation, crown tipped mesially.

**The tipping** is seen straight at the tooth, across the line through its `mesial` and `distal` points on the
same model. So a canine that only rotated shows no tipping.

**The extraction space** also changes when the canine rotates, because its distal point moves.

The raphe and the angles are seen from occlusal, on the occlusal plane of the model. That plane goes
through the model's four occlusal plane points; without them the axes of its file are used, which is
right if the file was aligned. The report says which (`meta: occlusal_plane_from`).

**Each model alone** needs the same occlusal plane on both models: a plane tilted 1 degree
front to back changes the distance of the canine to the rugae line by about 0.25 mm.

A measurement with a missing point is left out, and the report says which point it is. The others are still made.

### Where the points go

1. In **every** timepoint file: tick **Canine retraction study**, choose the same reference, press **Add Measurement
   Points**, move every point to its place, and save.
2. In the case file: the two raphe points and the medial ends of the third rugae. They are needed on the first
   model for Superimposed, and on every model for Each model alone. Raphe and rugae points that
   are already in a timepoint file are used as long as this file has none.

The points are listed in [Landmarks](landmarks.md#canine-retraction-study-points). To have your reference
chosen in every new file, use the [settings file](preferences.md#canine-retraction-study).

### In the table

| Value at each timepoint | Its change |
|---|---|
| `canine_to_rugae_superimposed`, `canine_to_rugae_each_model` | `canine_distal_movement_superimposed`, `canine_distal_movement_each_model` |
| `canine_rotation_superimposed`, `canine_rotation_each_model` | `canine_rotation_change_superimposed`, `canine_rotation_change_each_model` |
| `canine_tipping` | `canine_tipping_change` |
| none (`canine_straight_line` in the definitions) | `canine_straight_line_movement` |
| `molar_to_rugae_superimposed`, `molar_to_rugae_each_model` | `molar_mesial_movement_superimposed`, `molar_mesial_movement_each_model` |
| `molar_rotation_superimposed`, `molar_rotation_each_model` | `molar_rotation_change_superimposed`, `molar_rotation_change_each_model` |
| `extraction_space` | `extraction_space_closure` |

The distal movement, the mesial movement and the closure are the first value minus the later one; the changes
of the angles are the later one minus the first.

### Pictures of the study

The numbers on them are those of the table. On the first model both references are the same, so its pictures are made
once. T4 stands for each later timepoint.

| Picture (`canine_retraction_...`) | What is on it |
|---|---|
| `T0_distances.png`, `T4_distances_superimposed.png`, `T4_distances_each_model.png` | canine cusp tips and first molars to the rugae line |
| `T0_canine_rotation.png`, `T4_canine_rotation_superimposed.png`, `T4_canine_rotation_each_model.png` | the rotation of the canines |
| `T0_molar_rotation.png`, `T4_molar_rotation_superimposed.png`, `T4_molar_rotation_each_model.png` | the rotation of the first molars |
| `T0_extraction_space.png`, `T4_extraction_space.png` | the extraction space (it needs no reference) |
| `T0_right.png`, `T0_left.png`, `T4_right.png`, `T4_left.png` | the tipping of each canine |
| `T0_T4_straight_line.png` | on the superimposed models: the straight line movement of the canines |
| `T0_T4_distances_T0.png`, `T0_T4_distances_T4.png`, `T0_T4_distances.png` | the distances to the rugae line of T0: those of T0, those of T4, and both |
| `T0_T4_canine_rotation_T0.png`, `..._T4.png`, `T0_T4_canine_rotation.png` | the rotation of the canines: at T0, at T4, and both |
| `T0_T4_molar_rotation_T0.png`, `..._T4.png`, `T0_T4_molar_rotation.png` | the rotation of the first molars: at T0, at T4, and both |
| `T0_T4_right_T0.png`, `..._T4.png`, `T0_T4_right.png`, and the same for `left` | the tipping of each canine: at T0, at T4, and both |

On the superimposed models each number has the name and the light colour of its model. The changes are only in the
table: the distal movement of the canines, the mesial movement of the molars and the changes of the angles.

The line of a molar is drawn on to the raphe, and its angle is written where the two meet. If they meet more than
45 mm away, the angle is drawn at the tooth.

The pictures of the tipping and those of two timepoints are only made for Superimposed. The side pictures of one
timepoint are taken at right angles to the canine, as its tipping is measured, so the angle on the picture is the
number. So are those on the superimposed models that show the tipping of one timepoint. The picture with both is taken
from the direction of the first one. The later canine was measured in its own direction, so its angle is turned to
the picture and looks as large as it is. The end of its line can then lie a little beside the cusp tip.
