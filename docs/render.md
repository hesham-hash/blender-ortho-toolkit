# Render

Renders the five standard views of the models, each from its own camera with its own lights, and
photos of each analysis with its lines and values. All are saved as PNG files. A second button
puts them together in one board image.

## The views

| File | Camera | Shows |
|---|---|---|
| `frontal.png` | `Camera_Frontal` | both bases |
| `rightside.png` / `leftside.png` | `Camera_Right` / `Camera_Left` | both bases |
| `upper.png` / `lower.png` | `Camera_Upper` / `Camera_Lower` | one base |

`Camera_Back`, behind the upper model, is used only for [an analysis photo](#photos-of-each-analysis).
Each view uses the lights `Light_<View>_key`, `_fill` and `_back`. The models must be
called `UpperBase` and `LowerBase` (what the Base tool makes).

## Cameras and lights

At the top of the panel, **Cameras and Lights** makes the standard cameras and lights listed
above, with the positions, rotations and settings of the reference scene:

- 6 orthographic cameras (ortho scale 100, 100 mm from the centre) in a `Cameras` collection;
- 18 square area lights (size 100) in the collections `Frontal light`, `Right light`,
  `Left light`, `Upper light`, `Lower light` and `Back light`.

All seven collections are kept inside one collection, `Cameras and Lights`. Pressing either
button also moves these collections there if they are somewhere else (for example in an
older file); the objects inside them are not changed.

Two buttons:

- **Add Missing** makes only the cameras and lights that are not in the file. Ones you
  already have are not changed, even if you moved them. A file made before the back view was added
  needs it once.
- **Reset to Standard** (asks first) also puts every existing standard camera and light back
  to its standard position, rotation and settings.

Both set the render engine to EEVEE and the resolution to 1700 x 1500 (100 %), like the
reference scene; Add Missing does so only when it added something. If the scene has no active
camera, `Camera_Frontal` becomes it. An object with a standard name that is not a camera or
light (for example a mesh called `Light_Right_key`) is left alone and named in the message.
The values are in `ortho_study_model/core/render_setup.py`.

## Steps

1. **Output Folder**: where the images go. Empty = the folder in Preferences (shown under
   the field). `//` means "next to the .blend file".
2. **Aspect Ratio** (width : height): 3:2 (default), 4:3, 16:9, 1:1, the scene's own
   resolution, or **Custom**: type the width and height (e.g. 5 and 4 for 5:4). The width in
   pixels is kept.
3. **Fit Camera** (on by default) moves each camera, keeping its direction, so the models
   fill the picture with a **Margin %** border. Cameras are put back afterwards.
4. Tick the views (or **Select All Views**) and press **Render Selected Views**.

If a camera is missing nothing is rendered and the message says which one (press **Add Missing**). Object
visibility, the active camera and the output path are restored after rendering. The images do
not hold the folder of the .blend file ([why](preferences.md#no-folder-names-in-the-outputs)).

## Photos of each analysis

**Also Save Analysis Photos** (on by default) saves one or more photos for every analysis chosen
in the [Measurements](measurements.md) panel, in the sub-folder `measurements` of the output
folder. Each photo shows only the lines and values of its own analysis:

| Analysis | Photos | Drawn on them |
|---|---|---|
| Arch perimeter | `arch_perimeter_upper_arch.png`, `arch_perimeter_lower_arch.png` | the arch curve alone |
| | `arch_perimeter_upper_widths.png`, `arch_perimeter_lower_widths.png` | the widths of the 10 teeth alone |
| | `arch_perimeter_upper.png`, `arch_perimeter_lower.png` | both together |
| Lundström | `lundstrom_upper_segments.png`, `lundstrom_lower_segments.png` | the 6 segments, S1 to S6, alone |
| | `lundstrom_upper_widths.png`, `lundstrom_lower_widths.png` | the widths of the 12 teeth alone |
| | `lundstrom_upper.png`, `lundstrom_lower.png` | both together |
| Bolton | `bolton_upper.png`, `bolton_lower.png` | the 12 widths; the anterior 6 in their own colour |
| Ashley Howe | `ashley_howe_upper.png` | PMD and the 12 widths |
| | `ashley_howe_front.png` | PMBAW, on the upper model from the front |
| Pont | `pont_upper.png` | the 4 incisor widths, MPV and MMV |
| Linder-Harth | `linder_harth_upper.png` | the same lines as Pont |
| Korkhaus | `korkhaus_upper.png`, `korkhaus_lower.png` | anterior arch length |
| | `korkhaus_back.png` | palatal height and posterior arch width, on a section of the upper model seen from behind |
| Little | `little_lower.png` | the 5 contact point displacements (close-up) |
| Peck and Peck | `peck_lower.png` | mesiodistal and faciolingual widths of the 4 incisors (close-up) |
| Overjet, overbite | `overjet_right.png` | overjet (close-up) |
| | `overbite_right.png` | overbite, with a horizontal line at the height of `overjet.upper` and one at `overbite.lower` (close-up) |
| Curve of Spee | `curve_of_spee_right.png`, `curve_of_spee_left.png` | the curve, the occlusal plane and the depth, on the lower model |
| Arch symmetry (always made) | `arch_symmetry_upper.png`, `arch_symmetry_lower.png` | a grid of 1, 5 and 10 mm and the midline |

- The values are the values of the report, with 2 decimals.
- Lines that mean different things have different colours, and each photo has a colour key.
- The lines are drawn on top of the picture, so they are never hidden behind a tooth. Line width
  and text size follow the image size.
- The symmetry grid lies on the occlusal plane, with the midline on the middle of the aligned scene
  (the YZ plane). Compare the same tooth on both sides by counting the squares. It is blue, or
  another colour if that stands out more on the colours of the model.
- For `korkhaus_back.png` the upper model is cut through `palatalvault` and the two
  `posteriorarchwidth` points, so the measured lines lie exactly on the cut, and the part behind it
  is not shown. The cut surface of a model with a base is blue, and is filled as if the base were
  solid, also when it is hollow or honeycomb inside, so all cases look the same. A scan without a
  base is open, so only its outline is drawn. Your model is not changed: a temporary copy is cut.
- Overbite is measured from `overbite.lower` down to `overjet.lower`. If its line does not end on the
  `overjet.upper` line, `overjet.lower` is not at the height of `overjet.upper`: move it there.
- A photo is left out if one of its landmarks is not placed. The message at the end of the rendering
  names the photos that were left out and why.
- To get only the photos, press **Select None** and then **Render Selected Views**.

The setting is saved in the file, so [batch rendering](batch.md) does the same. Which photo shows
what is in the file of each analysis, `PHOTOS` in `ortho_study_model/core/analyses/`.

Pictures that compare timepoints are made in the case file: [Case (Stages)](case.md#pictures).

## Board (all views in one image)

Under Render, open **Board** and press **Make Board**. It reads the PNGs in the output folder
and its sub-folder `measurements`, and saves `board.png` next to them (nothing is rendered again).

- **Layout**: names of views and analysis photos (without `.png`) separated by spaces, rows separated by `/`,
  `-` for an empty cell. Default:
  `rightside frontal leftside / upper arch_symmetry_upper curve_of_spee_right / lower arch_symmetry_lower curve_of_spee_left`.
  **Default Layout** puts it back.
- **Gap (px)** between the images and around the border, and the **Background** colour.

Every cell is the size of the largest image; images are centred and never scaled. A picture
not rendered yet leaves its cell empty and the message lists it.

To render many cases at once, see [Batch work](batch.md).
