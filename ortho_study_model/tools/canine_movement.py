# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Canine movement: the box in the Case (Stages) panel where the user chooses
the methods, and the buttons that add their points in a stage file.

The methods and what they mean are in core/model/canine_movement.py. The
results are written by Export Tooth Movement (tools/case.py). See docs/case.md.
"""
import bpy

from ..blender import case_stages
from ..blender.alignment import ALIGNED, alignment_status
from ..blender.log import logged, report
from ..blender.preferences import file_settings
from ..blender.snapping import snap_to_face_once
from ..core.canine_points import COLLECTION, PALATAL_POINTS, starting_places
from ..core.model.canine_movement import METHODS, OPTIONS, Choice, points_needed
from ..core.settings import SettingsError
from .landmark_setup import ALIGN_NAMES, Snapper, add_empty, cast_for, get_collection, world

OPTION_NAMES = {"canine_point": "Canine Point", "rugae_line": "Rugae Line",
                "rotation_points": "Rotation Points"}

# One tick per method (none ticked at first) and one list per option.
CanineMovementSettings = type("CanineMovementSettings", (bpy.types.PropertyGroup,), {
    "__annotations__": {
        **{name: bpy.props.BoolProperty(
            name=method.label, default=False,
            description=f"{method.definition} [{method.source}]")
           for name, method in METHODS.items()},
        **{f"option_{option}": bpy.props.EnumProperty(
            name=OPTION_NAMES[option],
            items=[(value, words, "") for value, words in values.items()])
           for option, values in OPTIONS.items()},
    },
})


def chosen(scene):
    """(Choice, True when it comes from the settings file). The settings file
    is used while nothing is ticked in this .blend file. Raises SettingsError."""
    s = scene.ortho_canine_movement
    ticked = tuple(name for name in METHODS if getattr(s, name))
    from_file = file_settings().get("canine_movement")
    if not ticked and from_file is not None:
        return from_file, True
    return Choice(ticked, **{option: getattr(s, f"option_{option}") for option in OPTIONS}), False


class ORTHO_OT_AddCaninePoints(bpy.types.Operator):
    """In a stage file: add the missing points of the ticked methods and superimposition points, \
ready to be moved. Existing points are never moved"""
    bl_idname = "ortho.add_canine_points"
    bl_label = "Add Canine Points"
    bl_options = {'REGISTER', 'UNDO'}

    first_model: bpy.props.BoolProperty(
        name="First Model", default=True,
        description="The first stage (e.g. T0). The other stages need fewer points: with a "
                    "superimposition, the raphe is only placed on the first model")

    @logged
    def execute(self, context):
        choice, _ = chosen(context.scene)
        names = points_needed(choice, self.first_model)
        names += [name for name in ticked_palatal_points(context.scene) if name not in names]
        if not names:
            report(self, {'WARNING'}, "No method is ticked: tick the canine movement methods "
                                      "you want first.")
            return {'CANCELLED'}
        if alignment_status(context.scene) != ALIGNED:
            report(self, {'WARNING'}, "Scene is not aligned: points were placed as if it "
                                      "were. Run Align first for better starting places.")
        snap_to_face_once(context.scene)
        context.view_layer.update()
        places = starting_places(*(world(name) for name in ALIGN_NAMES[:3]))
        snapper = Snapper(context, cast_for(context.scene.ortho_landmark_setup, "upper"))
        missing = [name for name in names if bpy.data.objects.get(name) is None]
        for name in missing:
            add_empty(get_collection(context, COLLECTION), name, snapper.snap(places[name]))
        message = (f"Added {len(missing)} point(s): {', '.join(missing)}. Move each one to its place."
                   if missing else "Nothing to add.")
        if len(missing) < len(names):
            message += f" {len(names) - len(missing)} were already there and were not moved."
        if missing and snapper.tree is None:
            message += " Not snapped to the upper cast (choose it in Measurements > Points)."
        report(self, {'INFO'}, message)
        return {'FINISHED'}


def ticked_palatal_points(scene):
    """Names of the points ticked for the superimposition, in a fixed order."""
    ticked = scene.ortho_case.palatal_points
    return [name for name in PALATAL_POINTS if name in ticked]


class VIEW3D_PT_OrthoCanineMovement(bpy.types.Panel):
    bl_label = "Canine Movement"
    bl_idname = "VIEW3D_PT_ortho_canine_movement"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_parent_id = "VIEW3D_PT_ortho_case"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        s = context.scene.ortho_canine_movement
        try:
            choice, from_file = chosen(context.scene)
        except SettingsError as e:
            layout.label(text=str(e), icon='ERROR')
            return
        box = layout.box()
        box.label(text="Methods (they give different numbers):")
        for name, method in METHODS.items():
            box.prop(s, name)
        if from_file:
            box.label(text="Nothing ticked. From the settings file:", icon='PREFERENCES')
            for name in choice.methods:
                box.label(text=METHODS[name].label)
        else:
            used = {option for name in choice.methods for option in METHODS[name].options}
            for option in OPTIONS:
                if option in used:
                    layout.prop(s, f"option_{option}")
        if case_stages.stage_instances():      # a case file: its points are in the stage files
            if not choice.methods:
                layout.label(text="Tick here too, not only in the stage files", icon='INFO')
            layout.label(text="Points are added in the stage files")
            layout.label(text="Results: Export Tooth Movement, above")
            return
        box = layout.box()
        box.label(text="In each stage file, add the points:")
        row = box.row(align=True)
        row.operator("ortho.add_canine_points", text="First Model").first_model = True
        row.operator("ortho.add_canine_points", text="Later Model").first_model = False
        layout.label(text="Results: Export Tooth Movement, in the case file")


classes = (
    CanineMovementSettings,
    ORTHO_OT_AddCaninePoints,
    VIEW3D_PT_OrthoCanineMovement,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ortho_canine_movement = bpy.props.PointerProperty(type=CanineMovementSettings)


def unregister():
    del bpy.types.Scene.ortho_canine_movement
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
