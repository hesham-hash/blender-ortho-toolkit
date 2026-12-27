# Color

Shows the colours of a coloured scan (PLY with vertex colours) by giving the casts one
Principled BSDF material that reads the scan's colour attribute.

**Steps:** type the **Color Attribute** name exactly as in the imported scan (often `Col`),
the material name, roughness and specular, then press **Apply Principled Color Material**.
With **Only Selected** on, only the selected meshes get it.

Only meshes that have that colour attribute get the material (planes and other
objects are left alone), and a material with the same name that this tool did not make is
never overwritten.
