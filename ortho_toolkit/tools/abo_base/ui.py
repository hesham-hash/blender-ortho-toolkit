# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""ABO Study Model Base: settings, operators and panel.

Builds trimmed ABO-style printable bases (solid / hollow / open / honeycomb)
for occlusally aligned open-shell casts, engraves text on the back and
colours the base.

Class names, bl_idname and property names are the same as the old
abo_base.py, so existing .blend files keep their settings.
"""
import math

import bpy
import numpy as np

from ...core.abo_footprint import make_footprint
from ...blender.alignment import NOT_ALIGNED, UNKNOWN, alignment_status
from ...blender.scene import remove_object_and_data
from .build import build_base, edge_report, engrave_back, prism, remove_object, repair_mesh, world_points
from .base_color import color_base
from ...blender.ui import ORDER, TAB
from ...blender.log import logged, report


# ---------------------------------------------------------------- alignment check
def alignment_warning(scene):
    """In an aligned scene the occlusal frame equals the world axes.
    Raises ValueError if the scene is not aligned; returns a warning text
    if it can't be checked, "" if it is aligned.
    The test itself is shared with measurements (blender/alignment.py)."""
    if getattr(scene, "occlusal_align_settings", None) is None:
        return "Alignment not verified (align.py not enabled)."
    status = alignment_status(scene)
    if status == UNKNOWN:
        return "Alignment not verified (landmarks missing)."
    if status == NOT_ALIGNED:
        raise ValueError("Landmarks are not aligned. Run Align to Occlusal Plane first.")
    return ""


def replace_old_base(name):
    """Delete the base from an earlier run (and its ABO_ materials once
    nothing uses them), so re-running gives UpperBase again instead of
    UpperBase.001 and ABO_base.001. Fix 11 (v0.5.0)."""
    old = bpy.data.objects.get(name)
    if old is None or old.type != 'MESH':
        return
    materials = [m for m in old.data.materials if m is not None and m.name.startswith("ABO_")]
    remove_object_and_data(old)
    for mat in materials:
        if mat.users == 0:
            bpy.data.materials.remove(mat)


# v0.12.1: the bases are always called UpperBase / LowerBase (the
# names Render, Export and Case look for), whatever the scan is called,
# and go in their own collection. Before: <scan name>Base, in the active collection.
BASE_NAMES = {'MAX': "UpperBase", 'MAND': "LowerBase"}
BASES_COLLECTION = "Models with Bases"


def bases_collection(context):
    coll = bpy.data.collections.get(BASES_COLLECTION)
    if coll is None:
        coll = bpy.data.collections.new(BASES_COLLECTION)
        context.scene.collection.children.link(coll)
    return coll


# ---------------------------------------------------------------- Blender UI
def is_mesh(_self, obj):
    return obj.type == 'MESH'


def angle_prop(name, degrees, low, high):
    return bpy.props.FloatProperty(name=name, subtype='ANGLE', default=math.radians(degrees),
                                   min=math.radians(low), max=math.radians(high))


def mm_prop(name, default, low=0.0, high=1000.0):
    return bpy.props.FloatProperty(name=name + " (mm)", default=default, min=low, max=high)


class ABOSettings(bpy.types.PropertyGroup):
    jaw: bpy.props.EnumProperty(name="Model", items=[
        ('MAX', "Maxillary", ""), ('MAND', "Mandibular", "")])
    maxilla: bpy.props.PointerProperty(name="Maxilla", type=bpy.types.Object, poll=is_mesh)
    mandible: bpy.props.PointerProperty(name="Mandible", type=bpy.types.Object, poll=is_mesh)
    height: mm_prop("Base height", 35.0, 1.0)
    back_margin: mm_prop("Posterior margin", 5.0, -20.0)
    side_margin: mm_prop("Side margin", 2.0, -10.0)
    front_margin: mm_prop("Front margin", 2.0, -10.0)
    heel_length: mm_prop("Heel length", 13.0, 1.0)
    buccal_angle: angle_prop("Buccal angle", 65, 50, 85)
    front_angle: angle_prop("Front angle", 25, 5, 45)
    heel_angle: angle_prop("Heel angle", 130, 100, 160)
    roundness: bpy.props.FloatProperty(name="Roundness", default=1, min=0.0, max=4.0)
    seam_smooth: mm_prop("Seam smoothing", 1, high=5.0)
    back_text: bpy.props.StringProperty(name="Back text")
    text_size: mm_prop("Text size", 6.0, 1.0, 30.0)
    text_depth: mm_prop("Text depth", 0.8, 0.1, 3.0)
    color_mode: bpy.props.EnumProperty(name="Base color", items=[
        ('NONE', "None (gypsum)", "Do not add colors"),
        ('MATCH', "Match scan border", "Gradient from the scan's border colors"),
        ('CUSTOM', "Custom", "Pick a color")], default='MATCH')
    base_color: bpy.props.FloatVectorProperty(
        name="Color", subtype='COLOR', size=3, min=0, max=1,
        default=(0.80, 0.75, 0.65))      # ivory, linear RGB
    infill: bpy.props.EnumProperty(name="Inside", items=[
        ('SOLID', "Solid", ""),
        ('HOLLOW', "Hollow", "Closed cavity with two 3 mm drain holes"),
        ('OPEN', "Hollow, open bottom", "One large pocket open at the bottom, no base plate"),
        ('HONEYCOMB', "Honeycomb", "Hexagonal pockets open at the bottom")],
        default='OPEN')
    wall: mm_prop("Wall thickness", 2.0, 1.0, 5.0)
    hollow_shell: bpy.props.BoolProperty(
        name="Hollow scan shell too", default=True,
        description="Hollow the material under the scan, keeping the wall thickness")
    rim_rise: mm_prop("Rim rise", 3.0, 0.5)
    rim_follow: bpy.props.BoolProperty(
        name="Rim follows border", default=True,
        description="Wall tops follow the scan border height instead of a flat level above the whole scan")
    floor_slope: angle_prop("Floor slope", 8, 0, 25)
    cell: mm_prop("Cell size", 8.0, 4.0, 20.0)
    status: bpy.props.StringProperty()


class OBJECT_OT_abo_base(bpy.types.Operator):
    bl_idname = "object.abo_base"
    bl_label = "ABO Base"
    bl_options = {'REGISTER', 'UNDO'}
    apply: bpy.props.BoolProperty()

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    @logged
    def execute(self, context):
        p = context.scene.abo_settings
        mandible = p.jaw == 'MAND'
        sign = -1 if mandible else 1
        scan = p.mandible if mandible else p.maxilla
        try:
            if scan is None:
                raise ValueError("Pick the cast for the chosen model type.")
            warnings = [alignment_warning(context.scene)]
            points = world_points(scan)
            # One shared posterior wall: behind the most distal point of either cast.
            casts = [o for o in (p.maxilla, p.mandible) if o]
            y_back = min(world_points(o)[:, 1].min() for o in casts) - p.back_margin
            if len(casts) == 1:
                warnings.append("Only one cast set: the two bases may not match.")
            if points[:, 1].min() < y_back:
                warnings.append("Posterior wall cuts into the scan.")

            both = np.vstack([world_points(o)[:, :2] for o in casts])
            outline, heel_cut = make_footprint(points[:, :2], both, y_back, p, mandible)
            if heel_cut > 0:
                warnings.append(f"Heels trim up to {heel_cut:.1f} mm of scan.")

            if p.infill != 'SOLID' and p.back_text.strip() and p.text_depth > p.wall - 0.5:
                raise ValueError("Text depth must be 0.5 mm less than the wall thickness.")

            name = "ABO_preview_" + p.jaw
            if name in bpy.data.objects:
                remove_object(bpy.data.objects[name])

            if self.apply:
                base_name = BASE_NAMES[p.jaw]                    # v0.12.1
                if scan.name == base_name:
                    raise ValueError(f"The cast itself is called {base_name}: rename it "
                                     f"(e.g. to its file name) so the base can take that name.")
                collection = bases_collection(context)
                replace_old_base(base_name)
                result, holes, bad, back_top = build_base(
                    scan, outline, sign, p.height, p.rim_rise, p.rim_follow,
                    p.roundness, p.seam_smooth,
                    p.infill, p.wall, p.cell, p.floor_slope, p.hollow_shell,
                    collection, name=base_name)
                scan.hide_set(True)
                if holes:
                    warnings.append(f"Filled {holes} extra hole(s) in the copy.")
                if p.back_text.strip():
                    scale = engrave_back(result, p.back_text.strip(), p.text_size, p.text_depth,
                                         outline, back_top, sign, sign * p.height,
                                         collection)
                    if scale < 0.999:
                        warnings.append(f"Back text shrunk to {scale:.0%} to fit the back wall; "
                                        "raise Base height for larger text.")
                warnings.append(color_base(result, scan, p.color_mode, p.base_color))
                warnings.append(edge_report(result.data))
                message = f"Created {result.name}."
            else:
                preview = prism(name, outline, 0.0, sign * p.height, context.collection)
                preview.display_type = 'WIRE'
                preview.show_in_front = True
                preview.hide_render = True
                message = "Preview updated."
        except ValueError as error:
            p.status = str(error)
            report(self, {'ERROR'}, p.status)
            return {'CANCELLED'}
        except Exception as error:          # show the real cause, not a stale message
            import traceback
            traceback.print_exc()           # full details in the system console
            p.status = f"{type(error).__name__}: {error}"
            report(self, {'ERROR'}, p.status)
            return {'CANCELLED'}

        p.status = "\n".join([message] + [w for w in warnings if w])
        report(self, {'INFO'}, message)
        return {'FINISHED'}


class OBJECT_OT_abo_both(bpy.types.Operator):
    """Generate the maxillary and mandibular bases with the current settings"""
    bl_idname = "object.abo_base_both"
    bl_label = "Generate Both Bases"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    @logged
    def execute(self, context):
        p = context.scene.abo_settings

        # NOTE (kept on purpose): debug prints from the old plugin.
        print("\n========== ABO BOTH: BEFORE LOOP ==========")
        print("Scene:", context.scene.name)
        print("Scene pointer:", context.scene.as_pointer())
        print("Buccal:", math.degrees(p.buccal_angle))
        print("Front:", math.degrees(p.front_angle))
        print("Heel:", math.degrees(p.heel_angle))
        print("Floor:", math.degrees(p.floor_slope))

        if not (p.maxilla and p.mandible):
            p.status = "Set both Maxilla and Mandible."
            report(self, {'ERROR'}, p.status)
            return {'CANCELLED'}

        chosen, messages = p.jaw, []

        for jaw, label in (('MAX', "Maxilla"), ('MAND', "Mandible")):

            p.jaw = jaw

            print(f"\n========== BEFORE {label} GENERATION ==========")
            print("Scene:", context.scene.name)
            print("Scene pointer:", context.scene.as_pointer())
            print("Buccal:", math.degrees(p.buccal_angle))
            print("Front:", math.degrees(p.front_angle))
            print("Heel:", math.degrees(p.heel_angle))
            print("Floor:", math.degrees(p.floor_slope))

            p.status = ""

            try:
                bpy.ops.object.abo_base(apply=True)
            except RuntimeError:
                report(self, {'ERROR'}, f"{label}: {p.status}")

            messages.append(f"{label}: {p.status}")

        p.jaw = chosen
        p.status = "\n".join(messages)

        return {'FINISHED'}


class OBJECT_OT_abo_repair(bpy.types.Operator):
    """Repair non-manifold geometry of the selected meshes (run after generating)"""
    bl_idname = "object.abo_base_repair"
    bl_label = "Repair Selected"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and any(o.type == 'MESH' for o in context.selected_objects)

    @logged
    def execute(self, context):
        lines = []
        for obj in context.selected_objects:
            if obj.type != 'MESH':
                continue
            before = edge_report(obj.data)
            repair_mesh(obj.data)
            after = edge_report(obj.data)
            lines.append(f"{obj.name}: {after or 'clean'}" + (f" (was: {before})" if before else ""))
        context.scene.abo_settings.status = "\n".join(lines)
        return {'FINISHED'}


class VIEW3D_PT_abo_base(bpy.types.Panel):
    """v0.11.0: the models and the buttons on top; the settings in the
    collapsed sub-panels below (Shape, Back Text, Infill, Color)."""
    bl_label = "Base (ABO)"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = TAB["abo_base"]
    bl_order = ORDER["abo_base"]

    def draw(self, context):
        layout = self.layout
        p = context.scene.abo_settings

        layout.prop(p, "jaw", expand=True)
        layout.prop(p, "maxilla")
        layout.prop(p, "mandible")
        row = layout.row()
        row.operator("object.abo_base", text="Preview").apply = False
        row.operator("object.abo_base", text="Generate").apply = True
        layout.operator("object.abo_base_both", text="Generate Both")
        layout.operator("object.abo_base_repair")
        for line in p.status.splitlines():
            layout.label(text=line)


class _ABOSubPanel:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_parent_id = "VIEW3D_PT_abo_base"
    bl_options = {'DEFAULT_CLOSED'}


class VIEW3D_PT_abo_base_shape(_ABOSubPanel, bpy.types.Panel):
    bl_label = "Shape"

    def draw(self, context):
        p = context.scene.abo_settings
        for name in ("height", "back_margin", "side_margin", "front_margin", "heel_length",
                     "buccal_angle", "front_angle", "heel_angle", "roundness", "rim_rise",
                     "rim_follow", "seam_smooth"):
            self.layout.prop(p, name)


class VIEW3D_PT_abo_base_text(_ABOSubPanel, bpy.types.Panel):
    bl_label = "Back Text"

    def draw(self, context):
        p = context.scene.abo_settings
        for name in ("back_text", "text_size", "text_depth"):
            self.layout.prop(p, name)


class VIEW3D_PT_abo_base_infill(_ABOSubPanel, bpy.types.Panel):
    bl_label = "Infill"

    def draw(self, context):
        layout = self.layout
        p = context.scene.abo_settings
        layout.prop(p, "infill")
        if p.infill != 'SOLID':
            layout.prop(p, "wall")
        if p.infill != 'SOLID':
            layout.prop(p, "hollow_shell")
        if p.infill == 'HOLLOW':
            layout.prop(p, "floor_slope")
        if p.infill == 'HONEYCOMB':
            layout.prop(p, "cell")


class VIEW3D_PT_abo_base_color(_ABOSubPanel, bpy.types.Panel):
    bl_label = "Color"

    def draw(self, context):
        layout = self.layout
        p = context.scene.abo_settings
        layout.prop(p, "color_mode")
        if p.color_mode == 'CUSTOM':
            layout.prop(p, "base_color")


classes = (ABOSettings, OBJECT_OT_abo_base, OBJECT_OT_abo_both,
           OBJECT_OT_abo_repair, VIEW3D_PT_abo_base,
           VIEW3D_PT_abo_base_shape, VIEW3D_PT_abo_base_text,
           VIEW3D_PT_abo_base_infill, VIEW3D_PT_abo_base_color)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.abo_settings = bpy.props.PointerProperty(type=ABOSettings)



def unregister():
    del bpy.types.Scene.abo_settings
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)

