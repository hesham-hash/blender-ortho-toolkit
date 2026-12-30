# Measurements

Measures tooth widths, arch widths, arch length, overjet, overbite, curve of Spee and
more from the [landmarks](landmarks.md) and writes them to a YAML file; calculates the
study-model analyses and writes them to a PDF report.

## Steps

1. Run [Align](align.md) first: overjet, overbite and the lower incisor segment widths
   (R2-R3 ... L3-L2) read the X/Y/Z axes and are only right in an aligned scene.
   In a new file, set up the points first (see [Points](#points-new-file) below).
2. **Check Setup** lists the points the chosen analyses still need, and warnings, without
   writing anything.
3. **Export Dental Measurements** (save the .blend file first) writes
   `<file name>_measurements.yaml` to **Output Folder** (empty = the folder set in the [Preferences](preferences.md)), and the
   PDF report `<file name>_report.pdf` next to the .blend file: see [The reports](report.md).
   The table `<file name>_measurements.csv` goes next to the YAML file.
   Only the analyses ticked in **Points** are in the report (see below). Missing points, and
   points [not placed yet](#points-not-placed-yet), are not an error: those values are left out
   and the message lists the points the chosen analyses still need.
   After Export, **Last export** under the button lists every file written, with its full
   folder, and **Open Folder** opens that folder. The message at the bottom of the window
   gives the same full paths.
   **Check Setup** also says how many of the chosen analyses are ready and which would be
   skipped.

**Convert Old Landmark Names** (renames `ur6m`-style landmarks, usually done for you when the
file opens) is at the top of the Align panel in the Setup tab.

## Points (new file)

Measurements > **Points** adds the landmarks your analyses need, so you only move them:

1. Step 1 is in the Align panel: **Add Occlusal Plane Points**, move them, then Align.
2. **Analyses**: tick the analyses you want (**All** / **None**). The choice is
   saved in the .blend file; all analyses of one model are ticked in a new file. It decides which points the next
   step adds, which points Previous / Next visit, and which analyses are in the PDF report
   (and listed in the YAML's `meta.analyses`). An analysis you did not tick is simply not in the report; it is not listed as skipped.
   **Same Choices as...** ticks what is ticked in another .blend file, for example T0's when you
   start T4, with the choices inside them. It reads that file as it was last saved, and changes nothing in it.
   **Tooth position** and **Canine retraction** are for comparing timepoints. They are not ticked at first, and
   their choices (teeth, methods) open under them when you tick them. They only place points here: the
   comparison is made in the [case file](case.md).
3. Choose **Upper Cast** and **Lower Cast** (empty = UpperBase / LowerBase) and press
   **Add Measurement Points**. Only the points and curves the ticked analyses need are added
   (see the table below), and only the ones that are not there yet: a point that already
   exists is never moved. Tick another analysis later and press it again to add just its
   missing points. They are added on a standard arch sized from the three occlusal
   plane points (average tooth widths from the midline back), each put on the nearest
   surface of its cast. They are only suggestions: move each one to the right spot, or confirm
   it if it is already right (see [Points not placed yet](#points-not-placed-yet)).
4. **Previous / Next** (keys **Shift+N** / **Shift+P** in Object Mode) selects the points one
   by one and shows what each marks. The view does not move. Order: the
   upper arch from the UR6 distal contact round to the UL6 distal contact, each point at its
   tooth (e.g. UR6 distal, posteriorarchwidth.right, UR6 mesial), then palatalvault and the
   upper curve. Around the upper left first premolar: pmbawl, UL4 mesial,
   upper.anteriorarchlength.left, ul4.mpv, UL4 distal, ul4.pmd; on the right the mirror
   image (ur4.pmd first, pmbawr last). Then the lower arch the same way
   (LR6 distal to LL6 distal, anterior arch length ends between 4 and 3, then the lower curve); then the curve of Spee points (right .3
   to .1, left .1 to .3) and overjet.upper, overjet.lower, overbite.lower; last the
   Lundström contact points (step 5). Only the points of the ticked analyses are visited.
5. When Lundström is ticked and your tooth points are where you want them, press
   **Add Contact Points (Lundström)**. It adds 7 contact points per arch, the ends of the 6 Lundström segments
   (see [The reports](report.md)): `<jaw>.contact.r6distal`, `.r5r4`, `.r3r2`,
   `.midline`, `.l2l3`, `.l4l5`, `.l6distal`. Each starts at the middle of your two tooth
   points that meet there (e.g. `.r5r4` between UR5 mesial and UR4 distal; `.r6distal` on
   UR6 distal), put on the cast. Move them where you would put the divider, e.g. in a
   crowded or blocked-out segment, or confirm them. If a tooth point is missing or not placed
   yet, the contact points that need it are not added (the message names it). They are not moved if you move a tooth point
   later: delete a contact point and press the button again to place it anew.

### Points not placed yet

A point the plugin has just added is a suggestion. It is **not placed** until you move it or
confirm it, and a point not placed is treated as missing: Check Setup and Export name it, and no
measurement, line or photo uses it. The exported YAML file lists them as `meta.not_placed` (the
line is only there if there are any).

- **What you see:** a red ring around each one in the viewport, until it is placed. Blender's own
  overlays button hides the rings. The panel shows how many are left, with the first names.
- **To place it:** move it. If it is already right, select it and press **Confirm and Next**
  (**Shift+Enter** in Object Mode): it is confirmed, and the next point not placed yet is
  selected. **Next Not Placed** goes to the next one without confirming.
- **Arch perimeter curves:** move the curve, move one of its control points or handles, or
  confirm the curve. Moving one control point counts for the whole curve, so check all five.
- **What does not count as moving:** Align, moving the cast (alone, or together with its points),
  parenting, and Ctrl+A (Apply). Undo of your move makes the point not placed again.
- **Older files:** points made before this was added, and points you add yourself, count as placed,
  because the plugin cannot know otherwise. Look at them once if you are not sure.

### Points of each analysis

Points each analysis needs (`POINTS` in its file in `core/analyses/`; "mesial/distal" = both contact
points of those teeth, right and left; a point shared by several analyses is added once):

| Analysis | Points |
|---|---|
| Arch perimeter | both arch curves; mesial/distal of teeth 1-5, upper and lower |
| Lundström segments | mesial/distal of teeth 1-6, upper and lower; then the 14 contact points (step 5) |
| Bolton | mesial/distal of teeth 1-6, upper and lower |
| Ashley Howe | upper mesial/distal of 1-6; pmbawr, pmbawl, ur4.pmd, ul4.pmd |
| Pont, Linder-Harth | upper mesial/distal of 1-2; ur4.mpv, ul4.mpv, posteriorarchwidth.right/left |
| Korkhaus | upper mesial/distal of 1-2; palatalvault, posteriorarchwidth.right/left; upper and lower anteriorarchlength (.anterior, .right, .left) |
| Little | LR3 mesial, LR2 and LR1 mesial/distal, LL1 and LL2 mesial/distal, LL3 mesial |
| Peck and Peck | LR1, LR2, LL1, LL2: mesial, distal, facial, lingual |
| Overjet and overbite | overjet.upper, overjet.lower, overbite.lower, LR1_incisal_tip, LR1_facial |
| Curve of Spee | curveofspee.right/left .1-.3, and the 3 occlusal plane points (Setup) |
| Tooth position | mesial, distal, facial and crown tip of each chosen tooth |
| Canine retraction | what the chosen methods need: [Canine retraction points](landmarks.md#canine-retraction-points) |

Tanaka-Johnston is calculated too, but it is not in the PDF or the list yet.

The points go in these collections:

- `Occlusal Plane`: the 4 align points
- `Upper`: the curve `upperarchperimeter`, and the collections `Upper Teeth`, `Korkhaus Upper`,
  `Ashley Howe`, `Pont`
- `Lower`: the curve `lowerarchperimeter`, and `Lower Teeth`, `curveofspee`,
  `Korkhaus Lower`
- `overjet`: overjet.upper, overjet.lower, overbite.lower
- `Lundstrom Upper` (in `Upper`) and `Lundstrom Lower` (in `Lower`): the contact points of
  step 4

**Snapping:** the toolkit sets Blender's snap target to **Face** once per file (if it is
still Blender's default, Increment), so points moved with snapping land on the cast. It does
not switch snapping on: click the magnet button, or hold Ctrl while moving. If you choose
another target, it is kept.

The arch perimeter curves are smooth Bezier curves with five control points (6 mesial,
canine, midline, canine, 6 mesial); move them in Edit Mode. While a curve is selected or in
Edit Mode, a thick pink line is drawn along it so it is easy to see (on screen only; it is
hidden with Blender's own overlays button). In Edit Mode its control points are large round
blue dots with a black rim, yellow when selected. Do not give the curve a Bevel depth to make it thicker:
that changes Space available.

Only missing points are added: a point or curve that exists is never moved, so pressing it
again after deleting one point brings back only that point. No formula changes.

## What is measured

| Report key | Landmarks | How |
|---|---|---|
| `teeth: <side>: <n>: md` (upper and lower 1-6) | `<Q><n>_distal`, `<Q><n>_mesial` | 3D distance |
| `teeth: <side>: <n>: fl` (lower 1-2) | `<Q><n>_facial`, `<Q><n>_lingual` | 3D distance |
| `Space available` | curve `upperarchperimeter` / `lowerarchperimeter` | length of the curve, world coordinates |
| `Posterior arch width`, `MMV` | `posteriorarchwidth.right/.left` | 3D distance (same landmarks for both) |
| `PMD`, `MPV`, `PMBAW` | `ur4.pmd/ul4.pmd`, `ur4.mpv/ul4.mpv`, `pmbawr/pmbawl` | 3D distance |
| `Available anterior arch length` | `<jaw>.anteriorarchlength.anterior/.right/.left` | anterior point to the right-left line |
| `Palatal height` | `palatalvault`, posterior arch width points | point to the line |
| `R2-R3`, `R1-R2`, `L1-R1`, `L2-L1`, `L3-L2` | lower contact points | distance seen from above (X-Y) |
| `overjet` | `overjet.upper`, `overjet.lower` | front-back (Y); negative = reverse overjet |
| `overbite` | `overbite.lower`, `overjet.lower` | vertical (Z); negative = open bite |
| `Lower incisor height` | `LR1_incisal_tip`, `LR1_facial` | 3D distance |
| `curveofspee: r / l` | `occlusalplane.*`, `curveofspee.<side>.1-3` | deepest point below the occlusal plane, perpendicular to it; positive = below |
| `Lundstrom: S1 ... S6` (upper and lower) | `<jaw>.contact.*` (two consecutive ones per segment) | 3D distance, a straight line like a divider: S1 = r6distal to r5r4 (R6+R5), S2 = r5r4 to r3r2 (R4+R3), S3 = r3r2 to midline (R2+R1), S4 = midline to l2l3 (L1+L2), S5 = l2l3 to l4l5 (L3+L4), S6 = l4l5 to l6distal (L5+L6) |

All values in mm, rounded to 2 decimals in the report only. In an older file
the contact points can be missing: Export and Check Setup then list the 12 Lundström segments
as missing (after every other missing value), and the Lundström analysis is skipped.

## The report's `meta` section

`units`, `exported` (date and time), `blend_file` (file name), `blend_path` (empty, or the
full path with the option in the [Preferences](preferences.md)), `toolkit_version`,
`blender_version`, `alignment` (aligned / not aligned / unknown), `units_warnings` (empty
list = none), `analyses` (the analyses ticked in Points), `not_placed` (only if there are any:
the points the chosen analyses need that are not placed yet), `choices` (only if a ticked analysis has choices
inside it) and `landmarks_used` (the
landmarks the reported values were calculated from).

## Units warning

Shown by Check Setup and Export (and as a line in the panel) when:

- the scene's Unit Scale (Scene properties > Units) is not 0.001, so Blender does not show
  1 unit as 1 mm; or
- the distance between the right and left posterior Align landmarks is outside 10-200
  units, which means the scan is probably in metres, cm or micrometres.

It is only a warning: no value is changed. The **Set Scene Units to mm** button at the top
of the [Align](align.md) panel fixes the first case.

## Viewport overlay

**Viewport Overlay > Show Measurements in Viewport** draws every measurement that the
landmarks allow as a yellow line with its value, on screen only (no objects are added and
nothing is saved; for pictures with the lines of each analysis see
[Render](render.md#photos-of-each-analysis)). The values are the report's values. The line shows what
is measured: for overjet only the front-back part, for overbite only the vertical part,
for the X-Y widths the line seen from above, for perpendicular distances the line to the
closest point, for the curve of Spee the line from the deepest point to the occlusal plane.
For the arch perimeter (Space available) every edge of the arch curve is drawn, the
edges whose lengths are added up. Press again to hide it.

Some values are measured from a line or a curve, so that line is drawn too, in light blue
(it is not measured itself):

- **Anterior arch length** (upper and lower) and **Palatal height**: the reference line
  between the `.right` and `.left` points (for palatal height the two
  `posteriorarchwidth` points). The yellow line goes from `.anterior` (or `palatalvault`) to
  the closest point of that line; if that point is beyond one end, the reference line is
  continued to it as a dashed line.
- **Curve of Spee**: the curve itself, in cyan, smooth through
  `occlusalplane.<side>.posterior`, `curveofspee.<side>.3`, `.2`, `.1` and
  `occlusalplane.anterior`, with a dot on each point; the straight line from the posterior to
  the anterior occlusal plane point (the occlusal plane seen from the side); and the yellow
  depth line from the deepest point to the occlusal plane, with the value written under the
  deepest point. The depth is measured to the plane through all three occlusal plane points,
  so in a slanted view the top of the depth line can sit a little off the straight line;
  seen from the side they match.

All lines at once are busy, so the measurements are in groups, each with a checkbox:
**Upper tooth widths**, **Lower tooth widths** (md, fl and lower incisor height),
**Upper arch** (arch widths, PMD, MPV, PMBAW, MMV, anterior arch length, palatal height),
**Upper arch perimeter**, **Lower arch** (R2-R3 ... L3-L2, anterior arch length),
**Lower arch perimeter**, **Overjet / overbite**, **Curve of Spee, right**,
**Curve of Spee, left**, **Upper Lundström segments** and **Lower Lundström segments**
(the six straight segments, labelled S1 ... S6). **All** / **None** tick or untick them all, e.g.
None then one group to see it alone. The checkboxes belong to the Blender session, not to the file
(ticking them never changes the .blend), and are all ticked again when Blender restarts.

**Symmetry grid** is not a measurement: a grid of 1, 5 and 10 mm on the occlusal plane with the
midline, to compare the two sides of the arch (look from above or below). It covers the whole model,
so it starts unticked and **All** leaves it as it is.

To measure many cases into one table, see [Batch work](batch.md).
