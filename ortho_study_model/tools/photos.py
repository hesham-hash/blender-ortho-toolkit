# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Drawing the lines, values and colour key of an analysis photo on a
rendered picture. The Render tool (tools/render.py) calls this; which photo
shows what is in core/analysis_photos.py.

The rendered picture itself is not changed: the photo is a new file.
"""
import os

import blf
import bpy
import imbuf
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from ..core import overlay_image
from ..core.analysis_photos import GRID_KINDS, KINDS, key_kinds
from ..core.grids import most_visible_color
from ..core.photo_labels import corner_box, nearest_point, place_boxes

FONT = 0
OUTLINE = (0.0, 0.0, 0.0, 0.6)              # dark edge around the coloured lines
LABEL_BACKGROUND = (0.0, 0.0, 0.0, 0.65)
WHITE = (1.0, 1.0, 1.0, 1.0)
TEXT_SCALE = 1.2                            # text a little larger than the line sizes suggest
MODEL_NAMES = ("UpperBase", "LowerBase")
MAX_COLOR_SAMPLES = 5000


def model_colors(scene):
    """Up to MAX_COLOR_SAMPLES sRGB colours (0-1) from the colour attribute
    of UpperBase and LowerBase (the name set in the Color panel, else the
    active one). [] if there is none."""
    attr_name = getattr(scene, "dental_vc_attr_name", "Col")
    arrays = []
    for name in MODEL_NAMES:
        obj = bpy.data.objects.get(name)
        if obj is None or obj.type != 'MESH':
            continue
        attrs = obj.data.color_attributes
        attr = attrs.get(attr_name) or attrs.active_color
        if attr is None or len(attr.data) == 0:
            continue
        values = np.empty(len(attr.data) * 4, dtype=np.float32)
        attr.data.foreach_get("color_srgb", values)
        arrays.append(values.reshape(-1, 4)[:, :3])
    if not arrays:
        return []
    colours = np.concatenate(arrays)
    step = max(1, len(colours) // MAX_COLOR_SAMPLES)
    return [tuple(c) for c in colours[::step].tolist()]


def photo_colors(scene):
    """{kind of line: RGBA}. The grid gets the colour that stands out most
    on the model."""
    colors = {kind: color for kind, (_, color, _) in KINDS.items()}
    _, rgb = most_visible_color(model_colors(scene))
    for kind in GRID_KINDS:
        colors[kind] = (*rgb, colors[kind][3])
    return colors


def _pixel(scene, camera, point, width, height):
    """(x, y) in pixels of a 3D point in the camera's picture, from the
    bottom-left corner."""
    x, y, _ = world_to_camera_view(scene, camera, point)
    return x * width, y * height


def _read(path):
    """(pixels, width, height); pixels = array (height, width, 4), bottom row first."""
    image = bpy.data.images.load(path, check_existing=False)
    try:
        width, height = image.size
        pixels = np.empty(width * height * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
    finally:
        bpy.data.images.remove(image)
    return pixels.reshape(height, width, 4), width, height


def _write(pixels, path):
    height, width = pixels.shape[:2]
    image = bpy.data.images.new("ortho_photo", width, height, alpha=True)
    try:
        image.pixels.foreach_set(pixels.ravel())
        image.filepath_raw = path
        image.file_format = 'PNG'
        image.save()
    finally:
        bpy.data.images.remove(image)


def _write_texts(path, texts, size):
    """texts = [(x, y, text, RGBA), ...], written on the saved picture."""
    buffer = imbuf.load(path)
    with blf.bind_imbuf(FONT, buffer):
        blf.size(FONT, size)
        for x, y, text, color in texts:
            blf.color(FONT, *color)
            blf.position(FONT, x, y, 0)
            blf.draw_buffer(FONT, text)
    imbuf.write(buffer, filepath=path)


def save_photo(scene, camera, picture_path, photo_path, drawing, colors, looks=KINDS):
    """Draw `drawing` (core/analysis_photos.Drawing) on the picture rendered
    from `camera` and save it as `photo_path`. looks: {kind of line: (name in the
    colour key, colour, thickness)}."""
    pixels, width, height = _read(picture_path)
    size = overlay_image.sizes_for_height(height)
    line, pad, text_size = size["measured"], size["padding"], round(size["text"] * TEXT_SCALE)

    def to_pixel(point):
        return _pixel(scene, camera, point, width, height)

    strokes = [(kind, [(to_pixel(a), to_pixel(b)) for a, b in segments])
               for kind, segments in drawing.strokes]
    dots = [(kind, to_pixel(point)) for kind, point in drawing.dots]

    # Lines: first all dark edges, then the colours. The grid has no edges:
    # its lines are only 1 mm apart.
    covered = np.zeros((height, width, 4), dtype=np.float32)      # where lines are, for the labels
    for kind, segments in strokes:
        if kind in GRID_KINDS:
            continue
        for a, b in segments:
            overlay_image.draw_segment(pixels, a, b, OUTLINE, line * looks[kind][2] + 2)
            if kind != "section":       # goes all around the model: text may cover it
                overlay_image.draw_segment(covered, a, b, (1, 1, 1, 1), line * looks[kind][2] + 2)
    for kind, segments in strokes:
        for a, b in segments:
            overlay_image.draw_segment(pixels, a, b, colors[kind], line * looks[kind][2])
    for kind, xy in dots:
        overlay_image.draw_dot(pixels, xy, size["dot"] + 1, OUTLINE)
        overlay_image.draw_dot(pixels, xy, size["dot"], colors[kind])
    covered = covered[..., 3] > 0

    blf.size(FONT, text_size)
    text_height = blf.dimensions(FONT, "Ag")[1]
    texts = []

    # Colour key: a short line in the colour, then what it is
    kinds = key_kinds(drawing, looks)
    row, swatch = text_height + 3 * pad, 6 * pad
    key_width = max(blf.dimensions(FONT, looks[kind][0])[0] for kind in kinds) + swatch + 6 * pad
    key = corner_box((key_width, row * len(kinds) + 2 * pad), covered, 3 * pad)
    overlay_image.draw_rectangle(pixels, *key, LABEL_BACKGROUND)
    for i, kind in enumerate(kinds):
        x, y = key[0] + 2 * pad, key[3] - pad - row * (i + 1) + 1.5 * pad
        middle = y + text_height * 0.4
        ends = (x, middle), (x + swatch, middle)
        if max(colors[kind][:2]) < 0.5:         # a blue grid is hard to see on the dark key
            overlay_image.draw_segment(pixels, *ends, WHITE, line * looks[kind][2] + 4)
        overlay_image.draw_segment(pixels, *ends, colors[kind], line * looks[kind][2])
        texts.append((x + swatch + 2 * pad, y, looks[kind][0], WHITE))

    # Values: outside or inside the arch, seen from its middle (the origin of
    # the aligned scene), in the colour of their line
    middle = to_pixel(Vector((0.0, 0.0, 0.0)))
    anchors = [to_pixel(label.anchor) for label in drawing.labels]
    directions = []
    for (x, y), label in zip(anchors, drawing.labels):
        sign = -1 if label.side == "in" else 1
        directions.append(((x - middle[0]) * sign, (y - middle[1]) * sign))
    sizes = [(blf.dimensions(FONT, label.text)[0] + 2 * pad, text_height + 2 * pad)
             for label in drawing.labels]
    boxes = place_boxes(anchors, directions, sizes, covered, [key])
    for box, anchor, label in zip(boxes, anchors, drawing.labels):
        start = nearest_point(box, anchor)
        if np.hypot(start[0] - anchor[0], start[1] - anchor[1]) > 1.5 * text_height:
            overlay_image.draw_segment(pixels, start, anchor, colors[label.kind], line * 0.4)
        overlay_image.draw_rectangle(pixels, *box, LABEL_BACKGROUND)
        texts.append((box[0] + pad, box[1] + pad + text_height * 0.1, label.text, colors[label.kind]))

    os.makedirs(os.path.dirname(photo_path), exist_ok=True)
    _write(pixels, photo_path)
    _write_texts(photo_path, texts, text_size)
