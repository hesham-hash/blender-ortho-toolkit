# Trim Models

Tab **Setup**, under [Import Models](import_models.md). Trims a scan right after importing
it. The three tools work on the scan in the **Model** field (Import Models fills in the first
scan it imports; choose the other one when you are done). Use them in any order.

Trimming changes the scan itself: no untrimmed copy is kept. **Ctrl+Z** undoes a trim, and
you can always import the file again. Trimming only removes scan surface; no landmark or
measurement changes.

**Best order: Import, then Trim, then [Align](align.md).** Align puts its origin at the
front-back middle of the casts, so trimming after aligning (and aligning again) can move
the origin a little. Distances between points don't change, but coordinates can.

## Remove Loose Pieces

One click: keeps only the largest connected part of the scan, so scanner debris and
floating bits are deleted.

## Outline

Draw a line on the model around the part you want to keep, by clicking points on it.

1. **Draw Outline**, then click points **on the model** around the part to keep (for example
   along the gingiva on both sides of the teeth). A click beside the model is ignored, with a
   short message. The line between two points runs **over the model's surface** (the shortest
   way along the scan), and you see it while you draw. A thin guide line goes from the last
   point to the mouse and back to the first point. **Backspace** (or Ctrl+Z) removes the last
   point. You can turn and zoom the view with the middle mouse button and the wheel.
2. **Enter** or **right-click** when done (or click outside the view). The last point is joined
   back to the first over the surface. The outline stays on screen; **Add Points** continues it.
3. **Keep Inside** cuts the scan along that line and keeps what it encloses. Everything beyond
   it is deleted, including walls and flaps that hang under the teeth. **Delete Inside** does
   the opposite (for a single bit to remove). **Clear** removes the outline without trimming.

The outline must go all the way round the part to keep. Its closing line may run along the
end of the scan (behind the last molar). The cut follows the scan's own edges, so it is not
perfectly smooth.

## Brush

Paint over what you want to cut, with a circle, without going into Edit Mode (the model
looks normal, with no black vertices).

1. **Brush Trim**. A circle follows the mouse.
2. **Left mouse** paints in red what to cut; drag to paint a band. **Ctrl + left mouse**
   erases paint. With **Through Model** on (the default) the brush paints **through the whole
   depth** of the model, front and back, like X-ray. Off, it paints **only the surface you
   see** under the circle. **X** switches between the two while painting.
3. **Middle mouse** turns the view and the **wheel** zooms, as usual, so you never switch
   modes. **Ctrl + wheel** (or **[** and **]**) makes the circle smaller or bigger; the panel's
   **Circle Size** keeps the last size.
4. **Backspace** (or Ctrl+Z) undoes the last stroke.
5. **Enter** cuts the painted part away. **Esc** stops without changing anything.

The cut follows the scan's own triangles and stays open, like the others.

All cuts are left **open** (not filled): the [Base](abo_base.md) tool needs the scan's open
border to join the base to it.
