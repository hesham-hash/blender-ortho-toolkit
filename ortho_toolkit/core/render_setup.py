# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Standard render cameras and lights.

The values below (except those of the back view) were exported from the
reference scene and copied as they are, rounded to 6 decimals by the export
script. The back view, added later for the palatal height photo, is the
frontal view turned half around. Lengths are in Blender units (1 unit = 1 mm
in the toolkit's files), angles in radians (rotation mode XYZ), light power
in watts. Scale is 1 and there is no parent.

The names are the ones core/render_views.CAMERAS and
core/analysis_photos.VIEWS look for.
No bpy here: tools/render.py builds the objects from these tables.
"""
import math

# Render settings of the reference scene.
RENDER_ENGINE = "BLENDER_EEVEE"
RESOLUTION = (1700, 1500)          # pixels, at 100 %

# All the camera and light collections go inside this one.
PARENT_COLLECTION = "Cameras and Lights"

# --- Cameras: all orthographic, same settings, in collection "Cameras" -------
CAMERA_COLLECTION = "Cameras"
CAMERA_SETTINGS = {
    "type": "ORTHO",
    "ortho_scale": 100.0,
    "lens": 50.0,
    "sensor_width": 36.0,
    "sensor_fit": "AUTO",
    "shift_x": 0.0,
    "shift_y": 0.0,
    "clip_start": 0.1,
    "clip_end": 1000.0,
}
# name, location (x, y, z), rotation (x, y, z)
STANDARD_CAMERAS = [
    ("Camera_Frontal", (0.0, 100.0, 0.0), (1.570796, 0.0, 3.141593)),
    ("Camera_Right", (100.0, 0.0, 0.0), (1.570796, 0.0, 1.570796)),
    ("Camera_Left", (-100.0, 0.0, 0.0), (1.570796, 0.0, -1.570796)),
    ("Camera_Upper", (0.0, 0.0, -100.0), (0.0, -3.141593, 0.0)),
    # Z rotation: exactly -pi (by design; the reference scene had
    # -3.141584, about 0.0005 degrees off).
    ("Camera_Lower", (0.0, 0.0, 100.0), (0.0, 0.0, -math.pi)),
    # Behind the upper arch, for the palatal height (core/analysis_photos.py).
    # Not in the reference scene: the frontal camera turned half around.
    ("Camera_Back", (0.0, -100.0, 0.0), (1.570796, 0.0, 0.0)),
]

# --- Lights: all square area lights, same settings except power --------------
LIGHT_SETTINGS = {
    "type": "AREA",
    "shape": "SQUARE",
    "size": 100.0,
    "size_y": 0.25,                # not used by a square light, kept as in the scene
    "color": (1.0, 1.0, 1.0),
    "use_shadow": True,
}
# name, location (x, y, z), rotation (x, y, z), power (W).
# Each light goes in the collection "<View> light", e.g. "Frontal light".
STANDARD_LIGHTS = [
    ("Light_Frontal_key", (73.461166, 115.770844, 74.537186), (1.064352, 0.0, 2.55359), 289590.84375),
    ("Light_Frontal_fill", (-80.232246, 104.999153, 3.075574), (1.487508, 0.008184, -2.556236), 202713.5625),
    ("Light_Frontal_back", (-95.130371, -110.329308, 34.63868), (1.373304, -0.192262, -0.792833), 144795.421875),
    ("Light_Right_key", (83.732338, 102.555557, 10.311183), (1.437739, -0.131895, 2.496933), 202713.5625),
    ("Light_Right_fill", (116.976593, -68.056664, -7.873761), (1.570796, 0.0, 1.004726), 115836.2890625),
    ("Light_Right_back", (-100.0, -100.0, 0.0), (1.570796, 0.0, -0.785398), 43438.6171875),
    ("Light_Left_key", (-93.469582, 93.469574, -0.661408), (1.53652, -0.076883, -2.296737), 202713.5625),
    ("Light_Left_fill", (-99.656296, -87.626579, 11.342301), (1.448705, -0.121192, -0.898291), 115836.2890625),
    ("Light_Left_back", (100.0, -100.0, 0.0), (1.570796, 0.0, 0.785398), 43438.6171875),
    ("Light_Upper_key", (100.0, 0.0, -100.0), (2.356194, 0.0, 1.570796), 347508.9375),
    ("Light_Upper_fill", (-125.658615, 4e-06, -66.584129), (2.356194, 0.0, -1.570796), 231672.578125),
    ("Light_Upper_back", (-100.0, 0.0, 100.0), (0.785398, 0.0, -1.570796), 231672.578125),
    ("Light_Lower_key", (100.0, 0.0, 100.0), (0.785398, 0.0, 1.570796), 347508.9375),
    ("Light_Lower_fill", (-122.684601, -1e-06, 90.51371), (0.785398, 0.0, -1.570796), 231672.578125),
    ("Light_Lower_back", (-124.540558, -2.6e-05, -91.75106), (2.34502, 0.0, -1.570796), 231672.578125),
    # The frontal lights turned half around, for Camera_Back.
    ("Light_Back_key", (-73.461166, -115.770844, 74.537186), (1.064352, 0.0, -0.588003), 289590.84375),
    ("Light_Back_fill", (80.232246, -104.999153, 3.075574), (1.487508, 0.008184, 0.585357), 202713.5625),
    ("Light_Back_back", (95.130371, 110.329308, 34.63868), (1.373304, -0.192262, 2.34876), 144795.421875),
]

# The camera made the scene's camera when the scene has none.
DEFAULT_ACTIVE_CAMERA = "Camera_Frontal"


def light_collection(light_name):
    """Collection of a standard light: "Light_Frontal_key" -> "Frontal light"."""
    view = light_name.split("_")[1]
    return f"{view} light"


def standard_collections():
    """The 7 collections that go inside PARENT_COLLECTION: "Cameras" and one
    "<View> light" per view, in table order."""
    names = [CAMERA_COLLECTION]
    for light in STANDARD_LIGHTS:
        collection = light_collection(light[0])
        if collection not in names:
            names.append(collection)
    return names


def standard_names():
    """Names of all 24 standard objects: cameras first, then lights."""
    return [c[0] for c in STANDARD_CAMERAS] + [l[0] for l in STANDARD_LIGHTS]


def missing_names(existing_names):
    """The standard objects not in `existing_names`, in table order."""
    existing = set(existing_names)
    return [name for name in standard_names() if name not in existing]
