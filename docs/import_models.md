# Import Models

The first step of a case (tab **Setup**, top panel). Brings the upper and lower scans into
the file with their original names, in the collection `Models`.
The measurement points go in their own collections (see
[Measurements](measurements.md#points-new-file)).

**New Empty File** (top of the panel) starts a completely empty Blender file: no cube,
camera or light, already set to 1 unit = 1 mm and with **Face** as the snap target. If the
current file has unsaved changes, Blender asks first, as with File > New.

**Steps:** choose the **Upper Model** and **Lower Model** files (STL, PLY or OBJ; one of them
is enough) and press **Import Models**. The object is called after the file name (for
example `case01 upper.stl` gives `case01 upper`). A PLY's colours are kept (colour attribute
`Col`, see [Color](color.md)).

The imported casts are also filled in as the [Base](abo_base.md) tool's Maxilla / Mandible and
the Points' Upper / Lower Cast, if those are still empty, and the first one as the
[Trim Models](trim_models.md) panel's Model. The Base tool then makes
`UpperBase` and `LowerBase` in the collection `Models with Bases`; the original scans stay
as they are (hidden).

A file whose name is already an object in the file is not imported again (delete the object
first).

Next step: [Trim Models](trim_models.md).
