# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Save Views in the Case panel: the pictures of what is compared.

Each timepoint has its own colour. Which pictures there are and what is drawn on
them is in core/comparison_photos.py; the cameras, lights and picture size are
those of the Render panel.

The stages are linked, so their materials can't be changed here, and must not be.
The pictures are made of stand-ins: objects of this file that share the mesh of
the linked models and have a colour of their own. One material that shows the
colour of its object is used for everything while rendering. All of it is removed
afterwards.
"""
import contextlib
import logging
import os
import tempfile
import traceback

import bpy
from mathutils import Matrix

from ..blender import case_comparisons, case_stages
from ..blender.log import log, logged, report
from ..blender.preferences import SAVE_FIRST, unsaved_relative
from ..blender.section import cut_model, remove_cut_model
from ..core import analysis_photos, comparison_photos
from ..core.analysis_points import MODULES
from ..core.compare import EVERY_TOOTH
from .case import comparison_path, reasons_not_to_measure
from .photos import photo_colors, save_photo
from .render import aim_camera, render_to, rendering, report_setup, setup_standard_objects

FOLDER_ENDING = "_views"
LIGHTS = 0.7            # the standard lights are bright: without this a dark colour comes out pale


def views_folder(scene):
    """"case_comparison_views", next to the report."""
    return os.path.splitext(comparison_path(scene))[0] + FOLDER_ENDING


def color_material():
    """Plaster in the colour of the object it is on."""
    material = bpy.data.materials.new("ortho_timepoint")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    shader = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs["Roughness"].default_value = 0.8
    info = nodes.new("ShaderNodeObjectInfo")
    material.node_tree.links.new(info.outputs["Color"], shader.inputs["Base Color"])
    return material


@contextlib.contextmanager
def stand_ins(context, labels):
    """{(stage, "UpperBase" or "LowerBase"): stand-in}, while pictures are made."""
    colors = comparison_photos.timepoint_colors(labels)
    made, material = {}, color_material()
    layer, before = context.view_layer, context.view_layer.material_override
    try:
        for label in labels:
            models = {obj.name: obj for obj in case_stages.stage_objects(label)
                      if case_stages.object_group(obj) == "models" and not obj.is_missing}
            models = {"UpperBase": case_stages.upper_model(label), "LowerBase": models.get("LowerBase")}
            for name, model in models.items():
                if model is not None:
                    copy = bpy.data.objects.new(f"{label} {name} picture", model.data)
                    copy.color = (*(c * LIGHTS for c in comparison_photos.scene_color(colors[label])[:3]), 1.0)
                    context.scene.collection.objects.link(copy)
                    made[label, name] = (copy, model)
        layer.material_override = material
        yield {key: copy for key, (copy, _) in made.items()}, made
    finally:
        layer.material_override = before
        for copy, _ in made.values():
            bpy.data.objects.remove(copy)
        bpy.data.materials.remove(material)


def put(made, in_case_file, turn):
    """Put the stand-ins where the stages are in this file, or where the models are
    in their own files, and turn them for the view."""
    instances = case_stages.stage_instances()
    for (label, _), (copy, model) in made.items():
        copy.matrix_world = turn @ (case_stages.stage_matrix(instances[label]) @ model.matrix_world
                                    if in_case_file else model.matrix_world)


def config_for(picture, copies):
    """The view with the stand-ins in place of the models it names."""
    config = comparison_photos.view_config(picture.view)
    shown = [copies[label, name].name for name in config["visible_objects"]
             for label in picture.labels if (label, name) in copies]
    lights = [name for name in config["visible_objects"] if name not in ("UpperBase", "LowerBase")]
    return dict(config, visible_objects=shown + lights), bool(shown)


def drawing_of(picture, stages, sources):
    """What is drawn on a picture, or None for the plain models. Raises LookupError
    for a point that is missing."""
    if picture.photo is not None:
        return analysis_photos.drawing(sources[picture.labels[0]], picture.photo)
    if picture.own is not None:
        return picture.own.draw({stage.label: stage for stage in stages})
    if not picture.name:
        return None
    if picture.name == EVERY_TOOTH:
        return comparison_photos.position_drawing(
            stages, comparison_photos.every_tooth_points(stages), (), picture.view)
    module, (choices, _, _) = MODULES[picture.name], case_comparisons.choices_of(picture.name)
    asked = module.case_points(choices, True)
    reference = [line for line in module.COMPARE.reference if set(line) <= set(asked)]
    return comparison_photos.position_drawing(stages, module.needed(choices), reference, picture.view)


def turn_of(picture, stages):
    """How the models are turned for a picture."""
    if picture.own is None or picture.own.turn is None:
        return Matrix.Identity(4)
    return comparison_photos.turned(*picture.own.turn({stage.label: stage for stage in stages}))


@contextlib.contextmanager
def true_colors(scene):
    """Colours as they are chosen: the usual view of Blender (AgX) makes them pale."""
    view = scene.view_settings
    before = view.view_transform, view.look, view.exposure, view.gamma
    view.view_transform, view.look, view.exposure, view.gamma = 'Standard', 'None', 0.0, 1.0
    try:
        yield
    finally:
        view.view_transform, view.look, view.exposure, view.gamma = before


class ORTHO_OT_SaveComparisonViews(bpy.types.Operator):
    """Render pictures of what is ticked above, each timepoint in its own colour. Points: the \
models with the points and their numbers, each alone and superimposed. Values: each model with its \
measured lines"""
    bl_idname = "ortho.save_comparison_views"
    bl_label = "Save Views"
    bl_options = {'REGISTER'}

    @logged
    def execute(self, context):
        scene = context.scene
        labels, names = list(case_stages.stage_instances()), case_comparisons.ticked(scene)
        plain = scene.ortho_case.plain_views
        if unsaved_relative(comparison_path(scene)):
            report(self, {'ERROR'}, SAVE_FIRST)
            return {'CANCELLED'}
        if len(labels) < 2 or not (names or plain):
            report(self, {'ERROR'}, "Link two timepoints or more, and tick what to compare first.")
            return {'CANCELLED'}
        refused = reasons_not_to_measure(names + ([EVERY_TOOTH] if plain else []))
        if refused:
            report(self, {'ERROR'}, "No pictures made. " + " ".join(refused))
            return {'CANCELLED'}
        made, reset, skipped = setup_standard_objects(context, reset=False)
        if made or skipped:
            report_setup(self, made, reset, skipped)
        folder = bpy.path.abspath(views_folder(scene))
        os.makedirs(folder, exist_ok=True)
        choices = {name: case_comparisons.choices_of(name)[0] for name in names if name in MODULES}
        pictures = comparison_photos.pictures_for(names, labels, plain, choices)
        saved, not_made = self.save(context, pictures, labels, names, folder)
        for filename, reason in not_made:
            report(self, {'WARNING'}, f"Not made: {filename} ({reason})")
        report(self, {'INFO'}, f"{saved} picture(s) saved in {folder}")
        return {'FINISHED'}

    def save(self, context, pictures, labels, names, folder):
        """Returns (number saved, [(file name, why it was not made)])."""
        scene, looks = context.scene, comparison_photos.looks(labels)
        colors = {**photo_colors(scene), **{kind: look[1] for kind, look in looks.items()
                                            if kind not in analysis_photos.KINDS}}
        case_stages.refresh_stages()
        sources = {label: case_stages.StageSource(label) for label in labels}
        points = [p.name for name in names if name in MODULES
                  for p in (*MODULES[name].POINTS, *MODULES[name].CASE_POINTS)]
        stages = case_stages.read_compared_stages(points)[0]
        off = case_comparisons.not_superimposed()
        saved, not_made = 0, []
        with rendering(context), true_colors(scene), stand_ins(context, labels) as (copies, made), \
                tempfile.TemporaryDirectory() as temporary:
            for picture in pictures:
                loose = [label for label in picture.labels if label in off] if picture.superimposed else []
                if loose:
                    not_made.append((picture.filename, f"not superimposed on {labels[0]}: {', '.join(loose)}"))
                    continue
                cut = None
                try:
                    drawing, turn = drawing_of(picture, stages, sources), turn_of(picture, stages)
                    if drawing is not None:
                        drawing = drawing.moved(turn)
                        drawing.strokes += [(label, []) for label in picture.labels]    # in the colour key
                    put(made, picture.in_case_file, turn)
                    context.view_layer.update()
                    config, there = config_for(picture, copies)
                    if not there:
                        not_made.append((picture.filename, "there is no model for this view"))
                        continue
                    photo = picture.photo
                    if photo is not None and photo.section:
                        name = config["visible_objects"][0]
                        cut, outline = cut_model(context, name, *analysis_photos.section_plane(
                            sources[picture.labels[0]], photo))
                        if cut is not None:
                            cut.color = bpy.data.objects[name].color
                            config["visible_objects"][0] = cut.name
                            drawing.strokes.insert(0, ("section", outline))
                    drawn = [p for _, segments in drawing.strokes for s in segments for p in s] if drawing else []
                    camera = aim_camera(context, config, picture.close_up, drawn)
                    path = os.path.join(folder, picture.filename)
                    if drawing is None:
                        render_to(scene, path)
                    else:
                        plain = os.path.join(temporary, picture.filename)
                        render_to(scene, plain)
                        save_photo(scene, camera, plain, path, drawing, colors, looks)
                except comparison_photos.NoPoints:
                    continue
                except (LookupError, ZeroDivisionError) as error:
                    not_made.append((picture.filename, f"not placed: {str(error).strip(chr(39))}"))
                    continue
                except ValueError as error:             # e.g. two points in the same place
                    not_made.append((picture.filename, str(error)))
                    continue
                except Exception as error:
                    log(logging.ERROR, f"picture {picture.filename} failed\n" + traceback.format_exc())
                    not_made.append((picture.filename, f"failed, see the log file: {error}"))
                    continue
                finally:
                    remove_cut_model(cut)
                saved += 1
        return saved, not_made


def register():
    bpy.utils.register_class(ORTHO_OT_SaveComparisonViews)


def unregister():
    bpy.utils.unregister_class(ORTHO_OT_SaveComparisonViews)
