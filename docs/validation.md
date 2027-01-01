# Validation: known movements

<!-- Written by scripts/validate_methods.py. Do not edit by hand: run the script again. -->

The [canine movement methods](case.md#canine-retraction) and the superimposition choices were tested on
a made-up case whose movements are known. Made with version 0.14.0 on 2027-01-01.

**This page is about made-up models only.** The made-up palate is smoother than a real one, does not
change between the scans, and its landmarks have no placement error. The toolkit has not yet been
compared with other software, or with a measuring instrument, on real models. Check your own error
on your own models before you rely on a value.

## The case

Four .blend files, T0 to T3, hold the same palate, each moved by 1.5 to 1.9 mm and turned
by 2 to 3 degrees as separate scans would be, with the vertices in other places (about 0.2 mm apart). In every
later model the cusp tips of both upper canines are 3.00 mm further distally and
0.50 mm nearer to the midline, and the first molars 1.00 mm further mesially.

| Model | What was moved |
|---|---|
| T1 | canine moved without turning |
| T2 | canine also rotated 10 degrees, mesial end away from the midline |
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
| Area A | T1 | 0.037 | 0.015 | 0.013 | 0.038 |
| Area A | T2 | 0.037 | 0.015 | 0.011 | 0.036 |
| Area A | T3 | 0.010 | 0.004 | 0.003 | 0.009 |
| Area B | T1 | 0.007 | 0.004 | 0.003 | 0.006 |
| Area B | T2 | 0.017 | 0.008 | 0.004 | 0.010 |
| Area B | T3 | 0.005 | 0.002 | 0.001 | 0.002 |
| Manual area | T1 | 0.004 | 0.001 | 0.001 | 0.002 |
| Manual area | T2 | 0.011 | 0.004 | 0.001 | 0.004 |
| Manual area | T3 | 0.001 | 0.001 | 0.001 | 0.001 |
| Points only | T1 | 0.000 | 0.000 | 0.000 | 0.000 |
| Points only | T2 | 0.000 | 0.000 | 0.000 | 0.000 |
| Points only | T3 | 0.000 | 0.000 | 0.000 | 0.000 |
| Points, then area B | T1 | 0.007 | 0.004 | 0.003 | 0.006 |
| Points, then area B | T2 | 0.016 | 0.008 | 0.003 | 0.010 |
| Points, then area B | T3 | 0.005 | 0.002 | 0.001 | 0.002 |

"Points only" looks perfect here because the made-up points have no placement error. See
[below](#what-a-small-error-does).

## Measurements

Superimposed on Area A. The difference is the larger one of the two sides.

| Model | Method | Unit | Expected | Right | Left | Difference |
|---|---|---|---|---|---|---|
| T1 | Along the raphe, superimposed, cusp tip | mm | 3.000 | 2.992 | 2.987 | 0.013 |
| T1 | Along the raphe, superimposed, cervical midpoint | mm | 3.000 | 2.996 | 2.991 | 0.009 |
| T1 | Rugae line on each model, cusp tip | mm | 3.000 | 3.000 | 3.000 | 0.000 |
| T1 | Rugae line on each model, cervical midpoint | mm | 3.000 | 3.000 | 3.000 | 0.000 |
| T1 | Straight line, superimposed, cusp tip | mm | 3.041 | 3.033 | 3.029 | 0.013 |
| T1 | Straight line, superimposed, cervical midpoint | mm | 3.041 | 3.037 | 3.032 | 0.009 |
| T1 | Canine to first molar | mm | 3.423 | 3.423 | 3.423 | 0.000 |
| T1 | Rotation, superimposed | degrees | 0.000 | -0.009 | 0.009 | 0.009 |
| T1 | Rotation, own raphe on each model | degrees | 0.000 | 0.000 | 0.000 | 0.000 |
| T1 | Crown tipping, superimposed, at right angles to the canine | degrees | 0.000 | 0.033 | 0.029 | 0.033 |
| T1 | Crown tipping, superimposed, at right angles to the raphe | degrees | 0.000 | 0.038 | 0.034 | 0.038 |
| T2 | Along the raphe, superimposed, cusp tip | mm | 3.000 | 2.995 | 2.989 | 0.011 |
| T2 | Along the raphe, superimposed, cervical midpoint | mm | 3.260 | 3.260 | 3.252 | 0.008 |
| T2 | Rugae line on each model, cusp tip | mm | 3.000 | 3.000 | 3.000 | 0.000 |
| T2 | Rugae line on each model, cervical midpoint | mm | 3.260 | 3.260 | 3.260 | 0.000 |
| T2 | Straight line, superimposed, cusp tip | mm | 3.041 | 3.036 | 3.031 | 0.011 |
| T2 | Straight line, superimposed, cervical midpoint | mm | 3.302 | 3.301 | 3.295 | 0.007 |
| T2 | Canine to first molar | mm | 3.423 | 3.423 | 3.423 | 0.000 |
| T2 | Rotation, superimposed | degrees | -10.000 | -10.011 | -9.989 | 0.011 |
| T2 | Rotation, own raphe on each model | degrees | -10.000 | -10.000 | -10.000 | 0.000 |
| T2 | Crown tipping, superimposed, at right angles to the canine | degrees | 0.000 | 0.035 | 0.027 | 0.035 |
| T2 | Crown tipping, superimposed, at right angles to the raphe | degrees | 2.486 | 2.522 | 2.516 | 0.036 |
| T3 | Along the raphe, superimposed, cusp tip | mm | 3.000 | 2.998 | 2.997 | 0.003 |
| T3 | Along the raphe, superimposed, cervical midpoint | mm | 2.165 | 2.163 | 2.162 | 0.003 |
| T3 | Rugae line on each model, cusp tip | mm | 3.000 | 3.000 | 3.000 | 0.000 |
| T3 | Rugae line on each model, cervical midpoint | mm | 2.165 | 2.165 | 2.165 | 0.000 |
| T3 | Straight line, superimposed, cusp tip | mm | 3.041 | 3.039 | 3.038 | 0.003 |
| T3 | Straight line, superimposed, cervical midpoint | mm | 2.223 | 2.221 | 2.220 | 0.003 |
| T3 | Canine to first molar | mm | 3.423 | 3.423 | 3.423 | 0.000 |
| T3 | Rotation, superimposed | degrees | 0.242 | 0.240 | 0.243 | 0.002 |
| T3 | Rotation, own raphe on each model | degrees | 0.242 | 0.242 | 0.242 | 0.000 |
| T3 | Crown tipping, superimposed, at right angles to the canine | degrees | -6.816 | -6.806 | -6.811 | 0.009 |
| T3 | Crown tipping, superimposed, at right angles to the raphe | degrees | -8.000 | -7.992 | -7.992 | 0.008 |

The movement of the cusp tip is the same in all three models, and still it is 3.00, 3.04 or 3.42 mm,
depending on the method. That is not an error: the methods measure different things, so values from
different methods must not be compared or mixed.

The angles are seen from occlusal or from the side, as in a drawing. So a canine that is only rotated (T2)
also shows a small tipping when it is seen at right angles to the raphe. Seen at right angles to the canine
itself it shows none. A canine that is tipped also shows a small rotation.

## What a small error does

- **Points only.** If every point is placed with a random error of 0.2 mm (standard deviation, in each
  direction, on both models), the front-back place of the canine cusp tip has an error with this
  standard deviation (5000 repeats):

| Points | Error at the canine (mm) |
|---|---|
| Medial ends of both third rugae, incisive papilla | 0.94 |
| Medial and lateral ends of both third rugae | 0.44 |
| All five | 0.37 |

- **Rugae line on each model.** The rugae are much higher than the cusp tip, so this method depends on
  the occlusal plane of each model. If the plane of the later model is tilted 1 degree front to back,
  the distal movement changes by 0.25 mm.

## Repeat it

    blender -b --factory-startup --python scripts/validate_methods.py

writes this page again. An automatic test does the same on every change of the toolkit and fails if
a number on this page is no longer right.
