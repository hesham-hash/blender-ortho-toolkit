# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Render board: the rendered views put together in one image
(v0.6.0).

A "Board" sub-panel under Render. "Make Board" reads the PNGs that Render
Selected Views wrote into the output folder (and the analysis photos in its
sub-folder) and saves board.png next to them. The layout (which picture goes
where) is a text field; the rules are in core/montage.py. Nothing is
rendered again and the pictures are not changed.
"""
import os

import bpy
import numpy as np

from ..blender.log import logged, report
from ..blender.preferences import SAVE_FIRST, render_output_dir, unsaved_relative
from ..core.analysis_photos import FOLDER as PHOTO_FOLDER
from ..core.montage import DEFAULT_GAP_PX, DEFAULT_LAYOUT, compose, layout_names, parse_layout

DEFAULT_BOARD_NAME = "board.png"


# ----------------------------
# Reading and writing PNGs with Blender (no extra Python packages needed)
# ----------------------------
def read_png(path):
    """PNG -> uint8 array (height, width, 4), first row = top."""
    image = bpy.data.images.load(path, check_existing=False)
    try:
        width, height = image.size
        pixels = np.empty(width * height * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
    finally:
        bpy.data.images.remove(image)
    # Blender stores the bottom row first.
    pixels = pixels.reshape(height, width, 4)[::-1]
    return np.round(pixels * 255.0).astype(np.uint8)


def write_png(array, path):
    """uint8 array (height, width, 4), first row = top -> PNG file."""
    height, width = array.shape[:2]
    image = bpy.data.images.new("ortho_board", width, height, alpha=True)
    try:
        image.pixels.foreach_set((array[::-1].astype(np.float32) / 255.0).ravel())
        image.filepath_raw = path
        image.file_format = 'PNG'
        image.save()
    finally:
        bpy.data.images.remove(image)


def make_board(output_dir, layout_text, gap, background, board_name=DEFAULT_BOARD_NAME):
    """Compose the views found in `output_dir` and save the board there.
    `background` is RGB(A) in 0..1. Returns (board path, missing view names).
    Raises ValueError (bad layout, nothing rendered)."""
    rows = parse_layout(layout_text)
    images = {}
    for name in layout_names(rows):
        # a main view, or else an analysis photo in its sub-folder
        for path in (os.path.join(output_dir, name), os.path.join(output_dir, PHOTO_FOLDER, name)):
            if os.path.isfile(path) and name not in images:
                images[name] = read_png(path)
    rgba = [round(c * 255) for c in background] + [255] * (4 - len(background))
    board, missing = compose(images, rows, gap, tuple(rgba))
    board_path = os.path.join(output_dir, board_name)
    write_png(board, board_path)
    return board_path, missing


# ----------------------------
# Operator and panel
# ----------------------------
class DENTAL_OT_MakeRenderBoard(bpy.types.Operator):
    bl_idname = "dental.make_render_board"
    bl_label = "Make Board"
    bl_description = ("Put the rendered views of the output folder together in one image "
                      "(board.png in the same folder)")
    bl_options = {'REGISTER'}

    @logged
    def execute(self, context):
        scene = context.scene
        if unsaved_relative(render_output_dir(scene)):
            report(self, {'ERROR'}, SAVE_FIRST)
            return {'CANCELLED'}
        output_dir = bpy.path.abspath(render_output_dir(scene))
        try:
            path, missing = make_board(output_dir, scene.dental_board_layout,
                                       scene.dental_board_gap, scene.dental_board_background)
        except ValueError as e:
            report(self, {'ERROR'}, f"{e} (folder: {output_dir})")
            return {'CANCELLED'}
        if missing:
            report(self, {'WARNING'}, "Not rendered yet, left empty: " + ", ".join(missing))
        report(self, {'INFO'}, f"Board saved: {path}")
        return {'FINISHED'}


class DENTAL_OT_ResetBoardLayout(bpy.types.Operator):
    bl_idname = "dental.reset_board_layout"
    bl_label = "Default Layout"
    bl_description = "Put the default board layout back"

    @logged
    def execute(self, context):
        context.scene.dental_board_layout = DEFAULT_LAYOUT
        return {'FINISHED'}


class DENTAL_PT_RenderBoardPanel(bpy.types.Panel):
    bl_label = "Board"
    bl_idname = "DENTAL_PT_render_board"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_parent_id = "DENTAL_PT_render_views"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        layout.label(text="Rows separated by /, '-' = empty cell:")
        layout.prop(scene, "dental_board_layout", text="")
        row = layout.row()
        row.prop(scene, "dental_board_gap")
        row.prop(scene, "dental_board_background", text="")
        row = layout.row()
        row.operator("dental.reset_board_layout", icon='LOOP_BACK')
        row.operator("dental.make_render_board", icon='IMAGE_DATA')


classes = (
    DENTAL_OT_MakeRenderBoard,
    DENTAL_OT_ResetBoardLayout,
    DENTAL_PT_RenderBoardPanel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.dental_board_layout = bpy.props.StringProperty(
        name="Board Layout",
        default=DEFAULT_LAYOUT,
        description="Which picture goes where: names of views and analysis photos (without .png) "
                    "separated by spaces, rows separated by '/', '-' for an empty cell",
    )
    bpy.types.Scene.dental_board_gap = bpy.props.IntProperty(
        name="Gap (px)",
        default=DEFAULT_GAP_PX, min=0, max=500,
        description="Space between the images and around the border, in pixels",
    )
    bpy.types.Scene.dental_board_background = bpy.props.FloatVectorProperty(
        name="Background",
        subtype='COLOR_GAMMA', size=3, min=0.0, max=1.0,
        default=(1.0, 1.0, 1.0),
        description="Colour of the board behind the images",
    )


def unregister():
    del bpy.types.Scene.dental_board_background
    del bpy.types.Scene.dental_board_gap
    del bpy.types.Scene.dental_board_layout
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
