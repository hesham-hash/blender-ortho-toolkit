# Validation: known movements

<!-- Written by scripts/validate_methods.py. Do not edit by hand: run the script again. -->

The [canine retraction study](case.md#canine-retraction-study) and the superimposition choices were tested on
a made-up case whose movements are known. Made with version 0.14.0 on 2027-01-02.

**This page is about made-up models only.** The made-up palate is smoother than a real one, does not
change between the scans, and its landmarks have no placement error. The toolkit has not yet been
compared with other software, or with a measuring instrument, on real models. Check your own error
on your own models before you rely on a value.

## The case

Four .blend files, T0 to T3, hold the same palate, each moved by 1.5 to 1.9 mm and turned
by 2 to 3 degrees as separate scans would be, with the vertices in other places (about 0.2 mm apart). In every
later model the cusp tips of both upper canines are 3.00 mm further distally and
0.50 mm nearer to the midline, and the second premolars and first molars 1.00 mm further mesially.

| Model | What was moved |
|---|---|
| T1 | canine moved without turning |
| T2 | canine also rotated 10 degrees, mesial end away from the midline, and first molar 5 degrees, mesial end toward it |
| T3 | canine also tipped 8 degrees, crown distally |

The files are linked and superimposed with the buttons of the Case (Stages) panel, and measured as in
**Export Comparison**. The expected values are calculated by hand from the movements
(`tests/known_movement.py`).

## Superimposition

What is left between the true place of the scan and the place the superimposition gave it. The
distance is at the canine cusp tips, the larger of the two sides, because that is where an error
matters. The last two columns are the largest difference of any measurement of that model from its
expected value.

| Superimposition | Model | Rotation left (degrees) | Distance left (mm) | Largest difference (mm) | Largest difference (degrees) |
|---|---|---|---|---|---|
| Area A | T1 | 0.037 | 0.015 | 0.013 | 0.033 |
| Area A | T2 | 0.037 | 0.015 | 0.012 | 0.035 |
| Area A | T3 | 0.010 | 0.004 | 0.003 | 0.009 |
| Area B | T1 | 0.007 | 0.004 | 0.004 | 0.006 |
| Area B | T2 | 0.017 | 0.008 | 0.004 | 0.010 |
| Area B | T3 | 0.005 | 0.002 | 0.002 | 0.002 |
| Manual area | T1 | 0.004 | 0.001 | 0.001 | 0.002 |
| Manual area | T2 | 0.011 | 0.004 | 0.001 | 0.004 |
| Manual area | T3 | 0.001 | 0.001 | 0.001 | 0.001 |
| Points only | T1 | 0.000 | 0.000 | 0.000 | 0.000 |
| Points only | T2 | 0.000 | 0.000 | 0.000 | 0.000 |
| Points only | T3 | 0.000 | 0.000 | 0.000 | 0.000 |
| Points, then area B | T1 | 0.007 | 0.004 | 0.004 | 0.006 |
| Points, then area B | T2 | 0.016 | 0.008 | 0.004 | 0.010 |
| Points, then area B | T3 | 0.005 | 0.002 | 0.002 | 0.002 |

"Points only" looks perfect here because the made-up points have no placement error. See
[below](#what-a-small-error-does).

## Measurements

Superimposed on Area A. The difference is the larger one of the two sides.

| Model | Measurement | Unit | Expected | Right | Left | Difference |
|---|---|---|---|---|---|---|
| T1 | Canine to rugae line, superimposed | mm | 3.000 | 2.992 | 2.987 | 0.013 |
| T1 | Canine to rugae line, each model alone | mm | 3.000 | 3.000 | 3.000 | 0.000 |
| T1 | Canine rotation, superimposed | degrees | 0.000 | -0.009 | 0.009 | 0.009 |
| T1 | Canine rotation, each model alone | degrees | 0.000 | 0.000 | 0.000 | 0.000 |
| T1 | Canine crown tipping, superimposed | degrees | 0.000 | 0.033 | 0.029 | 0.033 |
| T1 | Canine straight line movement, superimposed | mm | 3.041 | 3.033 | 3.029 | 0.013 |
| T1 | Anchorage loss: first molar to rugae line, superimposed | mm | 1.000 | 1.006 | 1.013 | 0.013 |
| T1 | Anchorage loss: first molar to rugae line, each model alone | mm | 1.000 | 1.000 | 1.000 | 0.000 |
| T1 | Anchorage loss: first molar rotation, superimposed | degrees | 0.000 | -0.009 | 0.009 | 0.009 |
| T1 | Anchorage loss: first molar rotation, each model alone | degrees | 0.000 | 0.000 | 0.000 | 0.000 |
| T1 | Extraction space | mm | 2.964 | 2.964 | 2.964 | 0.000 |
| T2 | Canine to rugae line, superimposed | mm | 3.000 | 2.995 | 2.989 | 0.011 |
| T2 | Canine to rugae line, each model alone | mm | 3.000 | 3.000 | 3.000 | 0.000 |
| T2 | Canine rotation, superimposed | degrees | -10.000 | -10.011 | -9.989 | 0.011 |
| T2 | Canine rotation, each model alone | degrees | -10.000 | -10.000 | -10.000 | 0.000 |
| T2 | Canine crown tipping, superimposed | degrees | 0.000 | 0.035 | 0.027 | 0.035 |
| T2 | Canine straight line movement, superimposed | mm | 3.041 | 3.036 | 3.031 | 0.011 |
| T2 | Anchorage loss: first molar to rugae line, superimposed | mm | 1.000 | 1.003 | 1.012 | 0.012 |
| T2 | Anchorage loss: first molar to rugae line, each model alone | mm | 1.000 | 1.000 | 1.000 | 0.000 |
| T2 | Anchorage loss: first molar rotation, superimposed | degrees | 5.000 | 4.989 | 5.011 | 0.011 |
| T2 | Anchorage loss: first molar rotation, each model alone | degrees | 5.000 | 5.000 | 5.000 | 0.000 |
| T2 | Extraction space | mm | 2.479 | 2.479 | 2.479 | 0.000 |
| T3 | Canine to rugae line, superimposed | mm | 3.000 | 2.998 | 2.997 | 0.003 |
| T3 | Canine to rugae line, each model alone | mm | 3.000 | 3.000 | 3.000 | 0.000 |
| T3 | Canine rotation, superimposed | degrees | 0.242 | 0.240 | 0.243 | 0.002 |
| T3 | Canine rotation, each model alone | degrees | 0.242 | 0.242 | 0.242 | 0.000 |
| T3 | Canine crown tipping, superimposed | degrees | -6.816 | -6.806 | -6.811 | 0.009 |
| T3 | Canine straight line movement, superimposed | mm | 3.041 | 3.039 | 3.038 | 0.003 |
| T3 | Anchorage loss: first molar to rugae line, superimposed | mm | 1.000 | 1.002 | 1.003 | 0.003 |
| T3 | Anchorage loss: first molar to rugae line, each model alone | mm | 1.000 | 1.000 | 1.000 | 0.000 |
| T3 | Anchorage loss: first molar rotation, superimposed | degrees | 0.000 | -0.002 | 0.002 | 0.002 |
| T3 | Anchorage loss: first molar rotation, each model alone | degrees | 0.000 | 0.000 | 0.000 | 0.000 |
| T3 | Extraction space | mm | 2.620 | 2.620 | 2.620 | 0.000 |

The cusp tip moved the same way in all three models, and still its movement is 3.00 mm to the rugae line and
3.04 mm in a straight line. That is not an error: the straight line also holds the 0.50 mm toward the midline.

The angles are seen from occlusal or from the side, as in a drawing. So a canine that
is tipped (T3) also shows a small rotation. One that is only rotated (T2) shows no tipping, because the tipping is
seen at right angles to the canine itself.

## What a small error does

- **Points only.** If every point is placed with a random error of 0.2 mm (standard deviation, in each
  direction, on both models), the front-back place of the canine cusp tip has an error with this
  standard deviation (5000 repeats):

| Points | Error at the canine (mm) |
|---|---|
| Medial ends of both third rugae, incisive papilla | 0.94 |
| Medial and lateral ends of both third rugae | 0.44 |
| All five | 0.37 |

- **Each model alone.** The rugae are much higher than the cusp tip, so the distance to the rugae line depends on
  the occlusal plane of each model. If the plane of the later model is tilted 1 degree front to back,
  the distal movement changes by 0.25 mm.

## Repeat it

    blender -b --factory-startup --python scripts/validate_methods.py

writes this page again. An automatic test does the same on every change of the toolkit and fails if
a number on this page is no longer right.
