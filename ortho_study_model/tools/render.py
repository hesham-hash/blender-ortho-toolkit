# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Dental Render Views.

Renders the standard dental views from named cameras, showing only the
named objects/lights for each view. The view table (CAMERAS) and the
property-name rule live in core/render_views.py.

Class names, bl_idname and property names are the same as the old
render.py, so existing .blend files keep their settings.
"""
import contextlib
import logging
import os
import tempfile
import traceback

import bpy

from mathutils import Euler, Matrix, Vector

from ..blender.preferences import (SAVE_FIRST, draw_folder_used, record_full_path,
                                   render_output_dir, unsaved_relative)

from ..core.render_views import (
    ASPECT_RATIOS,
    CAMERAS,
    DEFAULT_ASPECT,
    DEFAULT_CUSTOM_ASPECT,
    DEFAULT_MARGIN_PERCENT,
    expand_about_centre,
    ortho_fit,
    resolution_for_aspect,
    view_prop_name,
)
from ..core import render_setup
from ..blender.ui import ORDER, TAB
from ..blender.log import log, logged, report
from ..blender.section import cut_model, remove_cut_model
from ..core import analysis_photos
from ..blender.case_stages import stage_instances
from ..blender.chosen_analyses import chosen_analyses
from .landmark_setup import get_collection
from .measurements import SceneSource
from .photos import photo_colors, save_photo


def isolate_objects(visible_names):
    """Hide everything except the listed objects for rendering."""
    for obj in bpy.data.objects:
        obj.hide_render = (obj.name not in visible_names)


def restore_object_visibility(original_states):
    """Restore each object's original hide_render state."""
    for obj_name, state in original_states.items():
        obj = bpy.data.objects.get(obj_name)
        if obj is not None:
            obj.hide_render = state


def object_corners(object_names):
    """Corners of the listed objects' boxes in world coordinates. Lights,
    cameras and missing objects are ignored."""
    corners = []
    for name in object_names:
        obj = bpy.data.objects.get(name)
        if obj is not None and obj.type not in {'LIGHT', 'CAMERA'}:
            corners += [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return corners


def frame_camera(context, cam, object_names, margin_percent):
    """Move the camera sideways/back (keeping its direction) and, for an
    orthographic camera, set its scale so every listed object is fully in
    the picture with a `margin_percent` % border.
    Returns False if none of the objects exist (camera left as it is)."""
    corners = object_corners(object_names)
    if not corners:
        return False
    corners = [Vector(p) for p in expand_about_centre([tuple(c) for c in corners], margin_percent)]
    fit_camera(context, cam, corners, corners)
    return True


def frame_close_up(context, cam, points, width, object_names):
    """Fill the picture with `points` (the lines of a photo), but show at
    least `width` mm, so it stays clear which teeth they are on."""
    across = cam.matrix_world.to_3x3().normalized().col[0] * (width / 2)
    centre = (Vector([min(p[i] for p in points) for i in range(3)])
              + Vector([max(p[i] for p in points) for i in range(3)])) / 2
    wide = [Vector(p) for p in expand_about_centre([tuple(p) for p in points], 30.0)]
    wide += [centre - across, centre + across]
    fit_camera(context, cam, wide, wide + object_corners(object_names))


def fit_camera(context, cam, points, in_front_of):
    """Fit the camera to `points`. An orthographic camera also stays in
    front of every point of `in_front_of`, so it never cuts into a model."""
    render = context.scene.render
    if cam.data.type == 'ORTHO':
        # Own maths (core/render_views.ortho_fit): Blender's camera_fit_coords
        # gave a too-small ortho scale here (checked in bpy 5.0.1).
        rot = cam.matrix_world.to_3x3().normalized()
        right, up, back = rot.col[0], rot.col[1], rot.col[2]   # camera looks along -back
        cx, cy, scale = ortho_fit([(p.dot(right), p.dot(up)) for p in points],
                                  render.resolution_x * render.pixel_aspect_x,
                                  render.resolution_y * render.pixel_aspect_y,
                                  cam.data.sensor_fit)
        # keep the camera's distance, but stay at least 10 mm in front of everything
        depth = max(cam.matrix_world.translation.dot(back),
                    max(p.dot(back) for p in in_front_of) + cam.data.clip_start + 10.0)
        cam.data.ortho_scale = scale
        new_location = right * cx + up * cy + back * depth
    else:
        flat = [c for p in points for c in p]
        new_location, _ = cam.camera_fit_coords(context.evaluated_depsgraph_get(), flat)
    if cam.parent is None:
        cam.location = new_location
    else:
        cam.matrix_world.translation = new_location


# ----------------------------------------------------------------------------
# Standard cameras and lights. The values are in
# core/render_setup.py, copied from the reference scene.
# ----------------------------------------------------------------------------
def apply_camera_settings(obj, location, rotation):
    """Put a camera object back to the standard position and settings."""
    place_object(obj, location, rotation)
    for key, value in render_setup.CAMERA_SETTINGS.items():
        setattr(obj.data, key, value)


def apply_light_settings(obj, location, rotation, energy):
    """Put a light object back to the standard position and settings."""
    place_object(obj, location, rotation)
    for key, value in render_setup.LIGHT_SETTINGS.items():
        setattr(obj.data, key, value)
    obj.data.energy = energy


def place_object(obj, location, rotation):
    """Standard world position and rotation (rotation mode XYZ, scale 1).
    A parent, if the user added one, is kept: the world position is set."""
    obj.rotation_mode = 'XYZ'
    obj.scale = (1.0, 1.0, 1.0)
    obj.location = location
    obj.rotation_euler = rotation
    if obj.parent is not None:
        # location/rotation above are relative to the parent; set the world
        # transform instead so the object ends up where the table says.
        obj.matrix_world = Matrix.LocRotScale(Vector(location), Euler(rotation, 'XYZ'), None)


def new_standard_object(context, name, collection, kind):
    """A new camera or light called `name` in `collection` (made if missing)."""
    if kind == 'CAMERA':
        data = bpy.data.cameras.new(name)
    else:
        data = bpy.data.lights.new(name, render_setup.LIGHT_SETTINGS["type"])
    obj = bpy.data.objects.new(name, data)
    get_collection(context, collection, render_setup.PARENT_COLLECTION).objects.link(obj)
    return obj


def group_standard_collections(context):
    """Put the standard camera / light collections that exist ("Cameras",
    "Frontal light", ...) inside "Cameras and Lights".
    Only the collections move; their objects are not changed."""
    existing = [bpy.data.collections.get(n) for n in render_setup.standard_collections()]
    existing = [c for c in existing if c is not None]
    if not existing:
        return
    parent = get_collection(context, render_setup.PARENT_COLLECTION)
    for coll in existing:
        if coll.name in parent.children:
            continue
        # unlink from wherever it is now (scene top level or another collection)
        for owner in [context.scene.collection] + list(bpy.data.collections):
            if coll.name in owner.children:
                owner.children.unlink(coll)
        parent.children.link(coll)


def apply_render_settings(scene):
    """Render engine and resolution of the reference scene."""
    scene.render.engine = render_setup.RENDER_ENGINE
    scene.render.resolution_x, scene.render.resolution_y = render_setup.RESOLUTION
    scene.render.resolution_percentage = 100
    if scene.camera is None:
        scene.camera = bpy.data.objects.get(render_setup.DEFAULT_ACTIVE_CAMERA)


def setup_standard_objects(context, reset):
    """Make the missing standard cameras and lights; with reset=True also put
    the existing ones back to the standard values.
    Returns (made, reset_names, skipped): skipped = existing objects with a
    standard name that are not a camera / light (left alone)."""
    made, reset_names, skipped = [], [], []

    def get(name, collection, kind):
        """The object to set, or None to leave it alone."""
        obj = bpy.data.objects.get(name)
        if obj is None:
            made.append(name)
            return new_standard_object(context, name, collection, kind)
        if obj.type != kind:
            skipped.append(name)
            return None
        if reset:
            reset_names.append(name)
            return obj
        return None

    for name, location, rotation in render_setup.STANDARD_CAMERAS:
        obj = get(name, render_setup.CAMERA_COLLECTION, 'CAMERA')
        if obj is not None:
            apply_camera_settings(obj, location, rotation)
    for name, location, rotation, energy in render_setup.STANDARD_LIGHTS:
        obj = get(name, render_setup.light_collection(name), 'LIGHT')
        if obj is not None:
            apply_light_settings(obj, location, rotation, energy)

    group_standard_collections(context)
    if made or reset:
        apply_render_settings(context.scene)
    return made, reset_names, skipped


def report_setup(op, made, reset_names, skipped):
    if made:
        report(op, {'INFO'}, f"Added {len(made)}: " + ", ".join(made))
    if reset_names:
        report(op, {'INFO'}, f"Reset to standard {len(reset_names)}: " + ", ".join(reset_names))
    if skipped:
        report(op, {'WARNING'}, "Not a camera / light, left alone: " + ", ".join(skipped))
    if not (made or reset_names or skipped):
        report(op, {'INFO'}, "All standard cameras and lights are already there.")


class DENTAL_OT_AddStandardCamerasLights(bpy.types.Operator):
    bl_idname = "dental.add_cameras_lights"
    bl_label = "Add Missing"
    bl_description = ("Add the standard render cameras and lights that are missing "
                      "(existing ones are not changed). Also sets EEVEE and 1700 x 1500 "
                      "when something is added")
    bl_options = {'REGISTER', 'UNDO'}

    @logged
    def execute(self, context):
        made, reset_names, skipped = setup_standard_objects(context, reset=False)
        report_setup(self, made, reset_names, skipped)
        return {'FINISHED'}


class DENTAL_OT_ResetStandardCamerasLights(bpy.types.Operator):
    bl_idname = "dental.reset_cameras_lights"
    bl_label = "Reset to Standard"
    bl_description = ("Put every standard render camera and light back to the standard "
                      "position, rotation and settings (adds missing ones). "
                      "Also sets EEVEE and 1700 x 1500")
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    @logged
    def execute(self, context):
        made, reset_names, skipped = setup_standard_objects(context, reset=True)
        report_setup(self, made, reset_names, skipped)
        return {'FINISHED'}


# ----------------------------------------------------------------------------
# Rendering one picture. Also used for the pictures of a comparison
# (tools/comparison_views.py).
# ----------------------------------------------------------------------------
@contextlib.contextmanager
def rendering(context):
    """While pictures are made: the picture size of the panel, and afterwards
    everything put back that a picture changes."""
    scene, render = context.scene, context.scene.render
    original_states = {obj.name: obj.hide_render for obj in bpy.data.objects}
    original_camera = scene.camera
    original_filepath = render.filepath
    original_resolution = (render.resolution_x, render.resolution_y)
    original_stamp = render.use_stamp_filename
    original_cameras = {obj.name: (obj.matrix_world.copy(), obj.data.ortho_scale)
                        for obj in bpy.data.objects if obj.type == 'CAMERA'}
    render.resolution_x, render.resolution_y = resolution_for_aspect(
        render.resolution_x, render.resolution_y, scene.dental_aspect_ratio,
        (scene.dental_aspect_custom_width, scene.dental_aspect_custom_height))
    # Blender writes the full .blend path into every PNG it renders
    # (hidden text, "File"). Left out unless the Preferences allow it.
    if not record_full_path():
        render.use_stamp_filename = False
    try:
        yield
    finally:
        restore_object_visibility(original_states)
        scene.camera = original_camera
        render.filepath = original_filepath
        render.use_stamp_filename = original_stamp
        render.resolution_x, render.resolution_y = original_resolution
        for name, (matrix, ortho_scale) in original_cameras.items():
            cam = bpy.data.objects[name]
            cam.matrix_world = matrix
            cam.data.ortho_scale = ortho_scale


def aim_camera(context, config, close_up=0.0, points=()):
    """Make the view's camera the active one, show only the view's
    objects, and frame them (or a close-up of `points`). Returns the camera."""
    scene = context.scene
    cam = bpy.data.objects.get(config["camera"])
    isolate_objects(config["visible_objects"])
    scene.camera = cam
    context.view_layer.update()
    if close_up:
        frame_close_up(context, cam, points, close_up, config["visible_objects"])
    elif scene.dental_auto_frame:
        frame_camera(context, cam, config["visible_objects"], scene.dental_frame_margin)
    context.view_layer.update()
    return cam


def render_to(scene, path):
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


ASPECT_DESCRIPTIONS = {
    "SCENE": "Use the scene's own resolution (Output properties)",
    "CUSTOM": "Type the width : height below",
}


IN_CASE_FILE = "The pictures of a case file are made in the Stages tab"


class DENTAL_OT_RenderSelectedViews(bpy.types.Operator):
    bl_idname = "dental.render_selected_views"
    bl_label = "Render Selected Views"
    bl_description = ("Render the views you selected and, if ticked, the photos of the analyses "
                      "chosen in the Measurements panel")
    bl_options = {'REGISTER'}

    @logged
    def execute(self, context):
        scene = context.scene
        if stage_instances():
            report(self, {'ERROR'}, IN_CASE_FILE + " (Save Views in the Case panel).")
            return {'CANCELLED'}
        if unsaved_relative(render_output_dir(scene)):
            report(self, {'ERROR'}, SAVE_FIRST)
            return {'CANCELLED'}
        output_dir = bpy.path.abspath(render_output_dir(scene))   # fix 16

        selected_views = [filename for filename in CAMERAS
                          if getattr(scene, view_prop_name(filename), False)]
        photos = (analysis_photos.photos_for(chosen_analyses(scene))
                  if scene.dental_render_measurements else [])
        if not selected_views and not photos:
            report(self, {'ERROR'}, "No views selected.")
            return {'CANCELLED'}

        # Fix 12 (v0.5.0): check every camera before rendering anything.
        missing = sorted({CAMERAS[f]["camera"] for f in selected_views
                          if bpy.data.objects.get(CAMERAS[f]["camera"]) is None})
        if missing:
            report(self, {'ERROR'}, "Camera not found: " + ", ".join(missing)
                         + ". Nothing was rendered. Add Missing Cameras and Lights "
                         "(top of this panel) makes the standard ones.")
            return {'CANCELLED'}
        os.makedirs(output_dir, exist_ok=True)

        with rendering(context):
            for filename in selected_views:
                aim_camera(context, CAMERAS[filename])
                render_to(scene, os.path.join(output_dir, filename))
                report(self, {'INFO'}, f"Rendered: {filename}")
            saved, skipped = self.save_analysis_photos(context, photos, output_dir, selected_views)

        report(self, {'INFO'},
               analysis_photos.finished_text(len(selected_views), saved, skipped))
        return {'FINISHED'}

    def save_analysis_photos(self, context, photos, output_dir, rendered_views):
        """The photos of the analyses (core/analysis_photos.py), in the
        sub-folder "measurements". A picture is rendered once for all photos
        that show the same view; the lines are drawn on copies of it.
        A photo that can't be made does not stop the others.
        Returns (number saved, [(photo file name, reason), ...])."""
        scene = context.scene
        if not photos:
            return 0, []
        source = SceneSource()
        colors = photo_colors(scene)
        pictures = {view: os.path.join(output_dir, filename)
                    for view, filename in analysis_photos.MAIN_VIEW.items()
                    if filename in rendered_views}
        saved, skipped = 0, []
        with tempfile.TemporaryDirectory() as temporary:
            for photo in photos:
                config = analysis_photos.VIEWS[photo.view]
                if bpy.data.objects.get(config["camera"]) is None:
                    skipped.append((photo.filename, analysis_photos.NO_CAMERA))
                    continue
                try:
                    drawing = analysis_photos.drawing(source, photo)
                except (KeyError, ZeroDivisionError):
                    skipped.append((photo.filename, analysis_photos.NO_LANDMARKS))
                    continue
                cut = None
                try:
                    if photo.section:
                        cut, outline = cut_model(context, config["visible_objects"][0],
                                                 *analysis_photos.section_plane(source, photo))
                    if cut is not None:
                        config = dict(config, visible_objects=[cut.name] + config["visible_objects"][1:])
                        drawing.strokes.insert(0, ("section", outline))
                    points = [p for _, segments in drawing.strokes for s in segments for p in s]
                    cam = aim_camera(context, config, photo.close_up, points)
                    own_picture = photo.close_up or cut is not None     # no other photo shows it
                    picture = None if own_picture else pictures.get(photo.view)
                    if picture is None:
                        picture = os.path.join(temporary, photo.filename)
                        render_to(scene, picture)
                        if not own_picture:
                            pictures[photo.view] = picture
                    save_photo(scene, cam, picture,
                               os.path.join(output_dir, analysis_photos.FOLDER, photo.filename),
                               drawing, colors)
                except Exception as error:
                    log(logging.ERROR, f"render: photo {photo.filename} failed\n"
                        + traceback.format_exc())
                    report(self, {'WARNING'}, f"Photo {photo.filename} failed: {error}")
                    skipped.append((photo.filename, analysis_photos.FAILED))
                    continue
                finally:
                    remove_cut_model(cut)
                saved += 1
                report(self, {'INFO'}, f"Saved: {analysis_photos.FOLDER}/{photo.filename}")
        return saved, skipped


class DENTAL_OT_SelectAllViews(bpy.types.Operator):
    bl_idname = "dental.select_all_views"
    bl_label = "Select All Views"
    bl_description = "Check all render views"

    @logged
    def execute(self, context):
        scene = context.scene
        for filename in CAMERAS.keys():
            setattr(scene, view_prop_name(filename), True)
        return {'FINISHED'}


class DENTAL_OT_SelectNoViews(bpy.types.Operator):
    bl_idname = "dental.select_no_views"
    bl_label = "Select None"
    bl_description = "Uncheck all render views"

    @logged
    def execute(self, context):
        scene = context.scene
        for filename in CAMERAS.keys():
            setattr(scene, view_prop_name(filename), False)
        return {'FINISHED'}


class DENTAL_PT_RenderPanel(bpy.types.Panel):
    bl_label = "Render"
    bl_idname = "DENTAL_PT_render_views"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = TAB["render"]
    bl_order = ORDER["render"]

    def draw(self, context):
        layout = self.layout
        scene = context.scene

        # v0.12.1: standard cameras and lights (the reference scene)
        box = layout.box()
        box.label(text="Cameras and Lights", icon='OUTLINER_OB_CAMERA')
        row = box.row(align=True)
        row.operator("dental.add_cameras_lights", icon='ADD')
        row.operator("dental.reset_cameras_lights", icon='FILE_REFRESH')

        layout.prop(scene, "dental_output_dir")
        if not scene.dental_output_dir:
            draw_folder_used(layout, render_output_dir, scene)
        layout.prop(scene, "dental_aspect_ratio")
        if scene.dental_aspect_ratio == "CUSTOM":       # v0.12.1: typed by hand
            row = layout.row(align=True)
            row.prop(scene, "dental_aspect_custom_width", text="Width")
            row.label(text=":")
            row.prop(scene, "dental_aspect_custom_height", text="Height")
        row = layout.row()
        row.prop(scene, "dental_auto_frame")
        sub = row.row()
        sub.active = scene.dental_auto_frame
        sub.prop(scene, "dental_frame_margin")
        layout.separator()
        if stage_instances():            # a case file: only the size and the cameras above count
            layout.label(text=IN_CASE_FILE, icon='INFO')
            return

        layout.prop(scene, "dental_render_measurements")
        if scene.dental_render_measurements:
            count = len(analysis_photos.photos_for(chosen_analyses(scene)))
            layout.label(text=f"{count} photos, for the analyses chosen in Measurements", icon='INFO')
        layout.separator()

        row = layout.row(align=True)
        row.operator("dental.select_all_views", icon='CHECKBOX_HLT')
        row.operator("dental.select_no_views", icon='CHECKBOX_DEHLT')

        layout.separator()
        layout.label(text="Choose views to render:")

        for filename in CAMERAS.keys():
            layout.prop(scene, view_prop_name(filename), text=filename)

        layout.separator()
        layout.operator("dental.render_selected_views", icon='RENDER_STILL')


classes = (
    DENTAL_OT_AddStandardCamerasLights,
    DENTAL_OT_ResetStandardCamerasLights,
    DENTAL_OT_RenderSelectedViews,
    DENTAL_OT_SelectAllViews,
    DENTAL_OT_SelectNoViews,
    DENTAL_PT_RenderPanel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    # Fix 16 (v0.5.0): empty by default = use the folder from the Preferences
    # (whose default is the old hard-coded folder).
    bpy.types.Scene.dental_output_dir = bpy.props.StringProperty(
        name="Output Folder",
        default="",
        description="Folder where rendered images will be saved. "
                    "Empty = the folder set in the extension's Preferences",
        subtype='DIR_PATH',
    )

    # Fix 12 (v0.5.0). v0.12.1: called "Aspect Ratio" (was "Image Shape"),
    # plus "Custom" with the two fields below. Same property name and keys,
    # so .blend files keep their choice.
    bpy.types.Scene.dental_aspect_ratio = bpy.props.EnumProperty(
        name="Aspect Ratio",
        items=[(key, label, ASPECT_DESCRIPTIONS.get(key, f"Image width : height = {key}"))
               for key, (label, ratio) in ASPECT_RATIOS.items()],
        default=DEFAULT_ASPECT,
        description="Width : height of the rendered images (the width in pixels is kept)",
    )
    bpy.types.Scene.dental_aspect_custom_width = bpy.props.FloatProperty(
        name="Aspect Width",
        default=DEFAULT_CUSTOM_ASPECT[0], min=0.01, soft_max=100.0,
        description="Custom aspect ratio: the width part (e.g. 5 for 5:4)",
    )
    bpy.types.Scene.dental_aspect_custom_height = bpy.props.FloatProperty(
        name="Aspect Height",
        default=DEFAULT_CUSTOM_ASPECT[1], min=0.01, soft_max=100.0,
        description="Custom aspect ratio: the height part (e.g. 4 for 5:4)",
    )
    bpy.types.Scene.dental_auto_frame = bpy.props.BoolProperty(
        name="Fit Camera",
        default=True,
        description="Move each camera (keeping its direction) so the models "
                    "of that view are fully in the picture. Cameras are put back afterwards",
    )
    bpy.types.Scene.dental_frame_margin = bpy.props.FloatProperty(
        name="Margin %",
        default=DEFAULT_MARGIN_PERCENT, min=0.0, max=50.0,
        description="Empty border around the models, in % of their size",
    )

    bpy.types.Scene.dental_render_measurements = bpy.props.BoolProperty(
        name="Also Save Analysis Photos",
        default=True,
        description="Also save photos with the lines and values of each analysis chosen in the "
                    "Measurements panel, and two arch symmetry photos, in the sub-folder "
                    "'measurements'. An analysis whose points are not placed yet is skipped",
    )

    for filename in CAMERAS.keys():
        setattr(
            bpy.types.Scene,
            view_prop_name(filename),
            bpy.props.BoolProperty(
                name=filename,
                default=False,
            )
        )


def unregister():
    for filename in CAMERAS.keys():
        prop_name = view_prop_name(filename)
        if hasattr(bpy.types.Scene, prop_name):
            delattr(bpy.types.Scene, prop_name)

    del bpy.types.Scene.dental_output_dir
    del bpy.types.Scene.dental_aspect_ratio
    del bpy.types.Scene.dental_aspect_custom_width
    del bpy.types.Scene.dental_aspect_custom_height
    del bpy.types.Scene.dental_auto_frame
    del bpy.types.Scene.dental_frame_margin
    del bpy.types.Scene.dental_render_measurements

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
