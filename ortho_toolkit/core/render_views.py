# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The standard dental render views: which camera and which objects
are visible for each output image. No bpy here.

These are the five main views, without lines on them. The photos of the
analyses are in core/analysis_photos.py.
"""

# === CONFIGURATION ===
CAMERAS = {
    "frontal.png": {
        "camera": "Camera_Frontal",
        "visible_objects": ["UpperBase", "LowerBase", "Light_Frontal_key", "Light_Frontal_fill", "Light_Frontal_back"],
    },
    "rightside.png": {
        "camera": "Camera_Right",
        "visible_objects": ["UpperBase", "LowerBase", "Light_Right_key", "Light_Right_fill", "Light_Right_back"],
    },
    "leftside.png": {
        "camera": "Camera_Left",
        "visible_objects": ["UpperBase", "LowerBase", "Light_Left_key", "Light_Left_fill", "Light_Left_back"],
    },
    "upper.png": {
        "camera": "Camera_Upper",
        "visible_objects": ["UpperBase", "Light_Upper_key", "Light_Upper_fill", "Light_Upper_back"],
    },
    "lower.png": {
        "camera": "Camera_Lower",
        "visible_objects": ["LowerBase", "Light_Lower_key", "Light_Lower_fill", "Light_Lower_back"],
    },
}


def view_prop_name(filename):
    """Name of the Scene checkbox property for one view,
    e.g. "frontal.png" -> "dental_view_frontal_png".

    The old render.py wrote this f-string out 5 times (all identical)."""
    return f"dental_view_{filename.replace('.', '_').replace('-', '_')}"


# ----------------------------------------------------------------------------
# Camera framing and aspect ratio (fix 12, v0.5.0; Custom ratio v0.12.1)
# ----------------------------------------------------------------------------
# Aspect ratio choices for the render panel: key -> (label, width / height).
# None = keep the scene's own resolution (the old behaviour).
# "CUSTOM" = the width : height typed in the panel (v0.12.1;
# before v0.12.1 the setting was called "Image Shape").
ASPECT_RATIOS = {
    "SCENE": ("Scene setting", None),
    "3:2": ("3:2 (DSLR photo)", 3 / 2),
    "4:3": ("4:3", 4 / 3),
    "16:9": ("16:9", 16 / 9),
    "1:1": ("1:1 (square)", 1.0),
    "CUSTOM": ("Custom", None),
}
DEFAULT_ASPECT = "3:2"
DEFAULT_CUSTOM_ASPECT = (3.0, 2.0)     # width, height shown when Custom is picked
DEFAULT_MARGIN_PERCENT = 5.0


def resolution_for_aspect(resolution_x, resolution_y, aspect_key, custom=DEFAULT_CUSTOM_ASPECT):
    """(x, y) in pixels for the chosen aspect ratio. The width is kept;
    the height follows from the ratio. 'SCENE' keeps both. 'CUSTOM' uses
    custom = (width, height), e.g. (5, 4); both must be > 0."""
    if aspect_key == "CUSTOM":
        width, height = custom
        if width <= 0 or height <= 0:
            raise ValueError(f"Custom aspect ratio must be positive, got {width}:{height}")
        ratio = width / height
    else:
        ratio = ASPECT_RATIOS[aspect_key][1]
    if ratio is None:
        return resolution_x, resolution_y
    return resolution_x, max(1, round(resolution_x / ratio))


def expand_about_centre(points, margin_percent):
    """Points pushed away from their centre (bounding-box centre) by
    `margin_percent` %, so a camera fitted to them leaves a border.
    points: list of (x, y, z). Returns a list of (x, y, z) tuples."""
    if not points:
        return []
    lo = [min(p[i] for p in points) for i in range(3)]
    hi = [max(p[i] for p in points) for i in range(3)]
    centre = [(lo[i] + hi[i]) / 2 for i in range(3)]
    k = 1.0 + margin_percent / 100.0
    return [tuple(centre[i] + (p[i] - centre[i]) * k for i in range(3)) for p in points]


def ortho_fit(points_xy, resolution_x, resolution_y, sensor_fit="AUTO"):
    """Orthographic camera framing, in the camera's own X/Y (points_xy are
    already expressed along the camera's right and up directions).

    Returns (centre_x, centre_y, ortho_scale): put the camera at the centre
    and set ortho_scale so the points fit exactly. Blender's ortho_scale is
    the picture WIDTH for sensor fit 'HORIZONTAL', the HEIGHT for
    'VERTICAL', and the longer side for 'AUTO'."""
    xs = [p[0] for p in points_xy]
    ys = [p[1] for p in points_xy]
    width, height = max(xs) - min(xs), max(ys) - min(ys)
    centre = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2)
    wide = resolution_x / resolution_y          # picture width / height
    if sensor_fit == "AUTO":
        sensor_fit = "HORIZONTAL" if resolution_x >= resolution_y else "VERTICAL"
    if sensor_fit == "HORIZONTAL":
        scale = max(width, height * wide)
    else:
        scale = max(height, width / wide)
    return centre[0], centre[1], scale
