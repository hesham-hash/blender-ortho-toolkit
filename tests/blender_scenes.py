# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic test scenes (landmarks, casts, cameras, lights) shared by the
Blender tests. Everything is built from
fixed numbers or a fixed random seed, so every run builds the same scene.
"""
import math
import random

import bpy

# Landmarks that already sit in the aligned frame (occlusal plane = XY,
# +Y anterior, +Z superior). Used by the ABO base alignment check.
ALIGNED_OCCLUSAL_LANDMARKS = {
    "occlusalplane.anterior": (0.0, 30.0, 0.0),
    "occlusalplane.right.posterior": (20.0, 0.0, 0.0),
    "occlusalplane.left.posterior": (-20.0, 0.0, 0.0),
    "occlusalplane.superior": (0.0, 10.0, 10.0),
}


def add_empty(name, location, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    if parent is not None:
        obj.parent = parent
    return obj


def add_landmarks(coords, parent=None):
    return {name: add_empty(name, co, parent) for name, co in coords.items()}


def random_point(rng, spread=30.0):
    return tuple(rng.uniform(-spread, spread) for _ in range(3))


def add_mesh(name, verts, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def add_cube(name, size=10.0, location=(0, 0, 0)):
    h = size / 2
    verts = [(x, y, z) for x in (-h, h) for y in (-h, h) for z in (-h, h)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    obj = add_mesh(name, verts, faces)
    obj.location = location
    return obj


def make_arch_cast(name, upper=True, n_along=48, n_across=11, color_domain=None, seed=0):
    """An open-shell, horseshoe-shaped 'scan' around the arch, in the aligned
    frame: crest near z = 0, borders 9 mm towards the base (+Z for the upper
    cast, -Z for the lower). One boundary loop, like a real trimmed scan.

    color_domain: None, 'POINT' or 'CORNER' -> adds a 'Col' colour attribute."""
    sign = 1 if upper else -1
    rng = random.Random(seed)
    verts = []
    for i in range(n_along):
        theta = -0.1 * math.pi + 1.2 * math.pi * i / (n_along - 1)
        cx, cy = 22 * math.cos(theta), -10 + 32 * math.sin(theta)
        nx, ny = 32 * math.cos(theta), 22 * math.sin(theta)
        length = math.hypot(nx, ny)
        nx, ny = nx / length, ny / length
        bump = max(0.0, math.sin(theta * 14)) ** 2
        for k in range(n_across):
            q = 1 - 2 * k / (n_across - 1)          # +1 buccal border, -1 lingual border
            w = 5 * q
            h = 9 * q * q + 0.8 * (1 - q * q) * (1 - bump) + rng.uniform(0, 0.05)
            verts.append((cx + nx * w, cy + ny * w, sign * h))
    faces = []
    for i in range(n_along - 1):
        for k in range(n_across - 1):
            a = i * n_across + k
            faces.append((a, a + 1, a + n_across + 1, a + n_across))
    obj = add_mesh(name, verts, faces)

    if color_domain is not None:
        mesh = obj.data
        attr = mesh.color_attributes.new("Col", 'FLOAT_COLOR', color_domain)
        for i, item in enumerate(attr.data):
            item.color = (0.5 + 0.4 * math.sin(i * 0.37), 0.4 + 0.3 * math.cos(i * 0.11),
                          0.3 + 0.2 * math.sin(i * 0.05), 1.0)
        mesh.color_attributes.active_color = attr
    return obj


def make_vault_cast(name, depth):
    """An open-shell upper 'scan' with a palatal vault `depth` mm deep, in the
    aligned frame. Its back border crosses the palate, so with "Rim follows
    border" the back wall's top edge rises under the palate (the case where
    the back text used to float, v0.10.1)."""
    nx, ny = 45, 33
    verts = []
    for j in range(ny):
        y = -12 + 40 * j / (ny - 1)
        for i in range(nx):
            x = -27 + 54 * i / (nx - 1)
            vault = max(0.0, 1 - (x / 20) ** 2) * min(1.0, max(0.0, (26 - y) / 16))
            verts.append((x, y, 1.0 + depth * vault))
    faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i)
             for j in range(ny - 1) for i in range(nx - 1)]
    return add_mesh(name, verts, faces)


def add_camera(name, location, rotation=(0, 0, 0)):
    cam_data = bpy.data.cameras.new(name)
    obj = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation
    return obj


def add_light(name, energy=100.0, light_type='POINT', data=None, location=(0, 0, 30)):
    if data is None:
        data = bpy.data.lights.new(name, light_type)
        data.energy = energy
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    return obj


# ---------------------------------------------------------------- stage files
def palate_z(x, y):
    """Synthetic palate: a vault about 12 mm deep with rugae-like ridges.
    (v0.10.2: deeper and with sharper ridges than before; on the old, almost
    flat one a 5 mm deep area A was too weak a shape to pin down a rotation,
    which a real palate is not.)"""
    return (14 - 0.06 * x * x - 0.01 * (y - 10) ** 2
            + 0.8 * math.sin(1.5 * y + 0.5 * abs(x)) * math.exp(-((x / 10) ** 2)))


STAGE_UR6 = {"mesial": (22, 5, 0), "distal": (22, -5, 0), "facial": (26, 0, 4),
             "mesiobuccal_cusp": (25, 3, -1)}


STAGE_RUGAE_POINTS = {
    "rugae.third.right.medial": (2, 18), "rugae.third.right.lateral": (12, 15),
    "rugae.third.left.medial": (-2, 18), "rugae.third.left.lateral": (-12, 15),
    "UR6_lingual_groove": (13, 0), "UL6_lingual_groove": (-13, 0),
}


def save_rugae_areas(base):
    """Save areas A and B as vertex groups on the upper model, from its rugae
    points: what a stage file of an older version of the toolkit holds."""
    from ortho_study_model.blender.case_stages import AREA_GROUPS, area_vertices
    points = {o.name: o.matrix_world.translation.copy() for o in base.children}
    for area in ("A", "B"):
        group = base.vertex_groups.new(name=AREA_GROUPS[area])
        group.add(area_vertices(base, points, area), 1.0, 'REPLACE')


def make_stage_file(path, stage_move, tooth_shift=(0, 0, 0), grid_offset=0.0, n=60,
                    extras=False, saved_areas=True):
    """Save a stage .blend: upper cast = palate grid with a 'rugae' vertex
    group (front part), plus UR6 landmarks parented to it.
    stage_move  = where the scanner put this stage (4x4 matrix)
    tooth_shift = real UR6 movement relative to the palate (mm)
    grid_offset = shifts the sampling, so two stages are different scans.
    extras      = also add what real stage files carry: a grid curve, the
                  occlusal plane disc, a camera.
    saved_areas = with the vertex groups of an older version."""
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    verts, faces = [], []
    for i in range(n):
        for j in range(n):
            x = -14 + 28 * (i + grid_offset) / n
            y = -5 + 32 * (j + grid_offset) / n
            verts.append((x, y, palate_z(x, y)))
    for i in range(n - 1):
        for j in range(n - 1):
            a = i * n + j
            faces.append((a, a + 1, a + n + 1, a + n))   # palate faces down, as on a cast
    base = add_mesh("UpperBase", verts, faces)
    group = base.vertex_groups.new(name="rugae")
    group.add([k for k, v in enumerate(verts) if v[1] > 5 and abs(v[0]) < 12], 1.0, 'REPLACE')
    for lm, co in STAGE_UR6.items():
        add_empty(f"UR6_{lm}", Vector(co) + Vector(tooth_shift), parent=base)
    # Standard rugae area landmarks (v0.10.2), on the palate surface.
    for name, (x, y) in STAGE_RUGAE_POINTS.items():
        shift = Vector(tooth_shift) if name.startswith("UR6_") else Vector()
        add_empty(name, Vector((x, y, palate_z(x, y))) + shift, parent=base)
    base.matrix_world = stage_move
    bpy.context.view_layer.update()
    if saved_areas:
        save_rugae_areas(base)
    if extras:
        curve = bpy.data.curves.new("Grid_Upper", "CURVE")
        curve.splines.new("POLY")
        grid = bpy.data.objects.new("Grid_Upper", curve)
        bpy.context.scene.collection.objects.link(grid)
        add_cube("Occlusal_Plane", 5.0)
        add_camera("Camera_Front", (0, 100, 0))
    bpy.ops.wm.save_as_mainfile(filepath=path)
