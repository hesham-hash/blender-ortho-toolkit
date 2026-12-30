# Align

Moves the casts so that the occlusal plane becomes the XY plane: anterior toward +Y,
the upper model toward +Z, and the origin on the midline, on the occlusal plane, halfway
between the front and the back of the selected casts. Many other tools (measurements that
read X/Y/Z, Base, Render cameras) expect an aligned scene.

**Needs:** the four landmarks `occlusalplane.anterior`, `.right.posterior`, `.left.posterior`
and `.superior` (or the names you type in the panel).

**Steps**

0. If the panel shows **Set Scene Units to mm**, press it once: Blender then shows 1 unit
   as 1 mm (Metric, Unit Scale 0.001, Millimeters). Only the display changes: nothing moves
   and no value changes. When it is set, the panel says "Scene units: 1 unit = 1 mm".
1. New file without landmarks: put the 3D cursor on the upper cast (Shift + right-click) and
   press **Add Occlusal Plane Points** (in the Landmark Objects box). The four points are
   added around the cursor and put on the upper cast (UpperBase, or the Upper Cast chosen
   in Measurements > Points). They are only suggestions: move each to its place, or select it
   and press **Confirm and Next** (**Shift+Enter**) if it is already right. A red ring marks the
   ones you have not placed yet. Existing points are never moved.
   **Previous / Next** under it (or **Shift+N** / **Shift+P**) step through the four:
   right posterior, anterior, left posterior, superior.
   Then select the casts (and anything else that must move with them).
2. Check the four landmark names in the **Landmark Objects** box.
3. Press **Align Selected to Occlusal Plane**.

The four landmarks move too. If no mesh is selected, the origin is placed from the
landmarks instead (with a warning). Running it again on an aligned scene changes nothing.

Points that you have not placed yet stay "not placed" after Align, whether they were selected or
not ([more](measurements.md#points-not-placed-yet)).

**Errors:** "Not aligned. Not placed yet: ..." = move or confirm these occlusal plane points
first; nothing was moved. "Missing object: ..." = a landmark name is wrong or missing; landmarks on one
line = no plane can be made; right/left swapped = a warning.
