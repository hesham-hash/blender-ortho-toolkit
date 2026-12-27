# Base (ABO)

Builds a trimmed ABO-style base under an aligned open-shell cast, ready to print.
The base is a new object called `UpperBase` (maxilla) or `LowerBase` (mandible), whatever
the cast is called, in the collection `Models with Bases`; running it again replaces the
earlier one. The scan is hidden, not changed. (Render, Export and Case look for these
two names.)

**Needs:** an aligned scene (run Align first; it refuses a scene that is clearly not
aligned and warns if it can't check).

Tab **Base**. The casts and the buttons are at the top; the settings are in the sub-panels
**Shape**, **Back Text**, **Infill** and **Color** (closed at first, click a title to open it).

**Steps**

1. Choose **Maxillary** or **Mandibular**, and pick the **Maxilla** and **Mandible** casts
   (both, so the two bases share one back wall).
2. **Shape** sub-panel: Base height, margins (posterior, side, front), heel length, angles
   (buccal, front, heel), roundness, rim rise / rim follows border, seam smoothing.
3. Optional, **Back Text** sub-panel: **Back text** engraved on the back (size and depth in mm).
   The text is kept on the back wall, below the palate. If the wall is too short for the
   size you set (deep vault, low base), the text is made smaller and the status says so;
   raise Base height to keep it larger.
4. **Infill** sub-panel, **Inside**: Solid, Hollow (closed, two 3 mm drain holes, floor slope), Hollow open bottom (the default),
   or Honeycomb (cell size). Hollow types use the wall thickness; the text depth must be at
   least 0.5 mm less than the wall.
5. **Color** sub-panel, **Base color**: None (gypsum), Match scan border, or Custom.
6. **Preview** shows the outline as a wireframe; **Generate** builds the base;
   **Generate Both** builds upper and lower; **Repair Selected** fixes non-manifold edges.

Messages (warnings such as "Heels trim up to 1.2 mm of scan") stay under the buttons.

The base starts right at the scan border. Where the trimmed border folds over itself seen
from above (a thin flap of scan left by trimming, or a heel cut), the base is smoothed
around that spot only; trimming the flap away gives the cleanest result there.
