# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""ABO base: the bmesh steps that build, engrave and repair the base mesh.

Moved unchanged from the old abo_base.py. The pure 2D outline/polygon
helpers are in core/abo_footprint.py.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree
from mathutils.geometry import delaunay_2d_cdt

from ...core.abo_footprint import (
    inset_polygon,
    inside_ring,
    make_ring,
    subdivide,
)
from ...core.abo_text import fit_back_text

OVERLAP = 0.5          # mm, clearance between the scan and the flat ledge (unused, also in the old plugin)


def world_points(obj):
    co = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", co)
    m = np.array(obj.matrix_world)
    return co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]


def new_object(name, bm, collection):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def prism(name, outline, z0, z1, collection):
    """Closed vertical prism between heights z0 and z1."""
    bm = bmesh.new()
    low, high = sorted((z0, z1))
    bottom = [bm.verts.new((x, y, low)) for x, y in outline]
    top = [bm.verts.new((x, y, high)) for x, y in outline]
    bm.faces.new(bottom[::-1])
    bm.faces.new(top)
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        bm.faces.new((bottom[i], bottom[j], top[j], top[i]))
    return new_object(name, bm, collection)


def boundary_loops(bm):
    """Group open edges into connected loops, longest first.

    Fix 14 (v0.5.0): `remaining` is a dict used as an ORDERED set, and each
    loop starts from its first edge in mesh order. Before, it was a Python
    set, whose order changes from run to run, so the same scan gave a
    slightly different base every time."""
    remaining = {e: None for e in bm.edges if e.is_boundary}
    loops = []
    while remaining:
        first = next(iter(remaining))
        del remaining[first]
        stack, loop = [first], []
        while stack:
            edge = stack.pop()
            loop.append(edge)
            for v in edge.verts:
                for other in v.link_edges:
                    if other in remaining:
                        del remaining[other]
                        stack.append(other)
        loops.append(loop)
    return sorted(loops, key=lambda es: sum(e.calc_length() for e in es), reverse=True)


def remove_object(obj):
    # NOTE (kept on purpose): unlike blender/scene.py remove_object_and_data,
    # this removes the mesh even if another object still uses it.
    mesh = obj.data
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(mesh)


def clean_scan(scan, outline):
    """World-space copy: debris removed, trimmed at posterior and heel walls."""
    bm = bmesh.new()
    bm.from_mesh(scan.data)
    bm.transform(scan.matrix_world)
    if scan.matrix_world.determinant() < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)

    # Only these walls can cross the scan: posterior, right heel, left heel.
    for i, j in ((0, 1), (1, 2), (-1, 0)):
        (ax, ay), (bx, by) = outline[i], outline[j]
        bmesh.ops.bisect_plane(
            bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
            plane_co=(ax, ay, 0), plane_no=Vector((by - ay, ax - bx, 0)).normalized(),
            clear_outer=True)

    # Remove "pinch" vertices, where the border touches itself.
    while True:
        pinched = [v for v in bm.verts if sum(e.is_boundary for e in v.link_edges) > 2]
        if not pinched:
            break
        bmesh.ops.delete(bm, geom=pinched, context='VERTS')

    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context='EDGES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context='VERTS')

    # Keep the largest connected piece.
    unseen, pieces = dict.fromkeys(bm.verts), []      # ordered set (fix 14)
    while unseen:
        first = next(iter(unseen))
        del unseen[first]
        stack = [first]
        piece = []
        while stack:
            v = stack.pop()
            piece.append(v)
            for e in v.link_edges:
                other = e.other_vert(v)
                if other in unseen:
                    del unseen[other]
                    stack.append(other)
        pieces.append(piece)
    pieces.sort(key=len, reverse=True)
    bmesh.ops.delete(bm, geom=[v for p in pieces[1:] for v in p], context='VERTS')
    return bm


def ordered_vertices(loop):
    """Vertices of a closed edge loop, in walking order, starting from the
    loop's first edge (fix 14: before, from a random edge of a set)."""
    edges = dict.fromkeys(loop)
    edge = loop[0]
    del edges[edge]
    start, v = edge.verts
    ordered = [start]
    while v != start:
        ordered.append(v)
        edge = next(e for e in v.link_edges if e in edges)
        del edges[edge]
        v = edge.other_vert(v)
    return ordered


def blend_surface(bm, ring_edges, outline, dense, top, rim_z, roundness,
                  spacing=0.7, smoothing=4):
    """Curved surface from the scan border (ring) out to the top of the walls."""
    ring = list(dict.fromkeys(v for e in ring_edges for v in e.verts))   # fixed order (fix 14)
    index = {v: i for i, v in enumerate(ring)}
    xy = np.array([v.co.xy for v in ring])
    z = np.array([v.co.z for v in ring])
    ends = np.array([[index[v] for v in e.verts] for e in ring_edges])
    a, b = xy[ends[:, 0]], xy[ends[:, 1]]

    corners = np.array(outline)
    edge = np.roll(corners, -1, axis=0) - corners
    normals = np.c_[edge[:, 1], -edge[:, 0]] / np.linalg.norm(edge, axis=1)[:, None]

    def depth(p):                       # distance inside the (convex) outline
        return float((-((p - corners) * normals).sum(axis=1)).min())

    # Evenly spaced new vertices between ring and outline.
    new_xy, new_z = [], []
    low, high = corners.min(axis=0), corners.max(axis=0)
    for x in np.arange(low[0], high[0], spacing):
        for y in np.arange(low[1], high[1], spacing):
            p = np.array((x, y))
            d_out = depth(p)
            if d_out < spacing / 2 or inside_ring(p, a, b):
                continue
            d = np.linalg.norm(xy - p, axis=1)
            d_in = d.min()
            if d_in < spacing / 2:
                continue
            weight = (d_in / d) ** 4    # nearby border heights dominate
            z_in = (weight * z).sum() / weight.sum()
            t = d_in / (d_in + d_out)   # 0 at the scan border, 1 at the wall
            n = 1 + roundness           # 1 = straight, 2 = circular, 4 = very full
            f = (1 - (1 - t) ** n) ** (1 / n)
            new_xy.append(p)
            new_z.append(z_in + (rim_z(p[0], p[1]) - z_in) * f)

    # Constrained Delaunay in top view: ring, outline, then free points.
    n_ring, n_top = len(ring), len(dense)
    coords = [Vector(p) for p in xy] + dense + [Vector(p) for p in new_xy]
    edges = [tuple(int(i) for i in e) for e in ends]
    edges += [(n_ring + i, n_ring + (i + 1) % n_top) for i in range(n_top)]
    out_xy, _, faces, origin, _, _ = delaunay_2d_cdt(coords, edges, [], 0, 1e-5)

    free = [bm.verts.new((p[0], p[1], h)) for p, h in zip(new_xy, new_z)]
    existing = ring + top + free
    verts = [existing[o[0]] if o else bm.verts.new((p.x, p.y, rim_z(p.x, p.y)))
             for p, o in zip(out_xy, origin)]
    for face in faces:
        centre = sum((out_xy[i] for i in face), Vector((0, 0))) / 3
        corner_verts = [verts[i] for i in face]
        # depth ~ 0: a flat sliver lying along a straight wall, so skip it.
        if (depth(np.array(centre)) > 0.01
                and not inside_ring(centre, a, b) and len(set(corner_verts)) == 3
                and bm.faces.get(corner_verts) is None):
            bm.faces.new(corner_verts)

    # Smooth out ripples caused by the ragged border (heights only).
    for _ in range(smoothing):
        for v in free:
            if v.link_edges:
                v.co.z = sum(e.other_vert(v).co.z for e in v.link_edges) / len(v.link_edges)
    bmesh.ops.delete(bm, geom=[v for v in free if not v.link_faces], context='VERTS')


def zip_loops(bm, border, positions, ring):
    """Triangle strip between two closed loops: every loop edge is used once."""
    n, m = len(border), len(ring)
    i = k = 0
    while i < n or k < m:
        next_border = positions[i + 1] if i + 1 < n else 1.0
        if k >= m or (i < n and next_border <= (k + 1) / m):
            bm.faces.new((border[i], border[(i + 1) % n], ring[k % m]))
            i += 1
        else:
            bm.faces.new((border[i % n], ring[(k + 1) % m], ring[k]))
            k += 1


def smooth_seam(bm, seam, radius, fixed, iterations=30):
    """Round the crease: relax all vertices within `radius` mm of the seam."""
    radius = min(radius, 5.0)       # never smooth far into the anatomy
    if radius <= 0:
        return
    tree = KDTree(len(seam))
    for i, co in enumerate(seam):
        tree.insert(co, i)
    tree.balance()
    region = [v for v in bm.verts if v not in fixed and tree.find(v.co)[2] <= radius]
    for _ in range(iterations):
        bmesh.ops.smooth_vert(bm, verts=region, factor=0.5,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # Extra relaxing of the new blend only (the scan is not touched here).
    layer = bm.faces.layers.int["abo_scan"]
    blend = [v for v in bm.verts if v not in fixed and tree.find(v.co)[2] <= 3 * radius
             and not any(f[layer] for f in v.link_faces)]
    for _ in range(4 * iterations):
        bmesh.ops.smooth_vert(bm, verts=blend, factor=0.5,
                              use_axis_x=True, use_axis_y=True, use_axis_z=True)


def quad(bm, a, b, c, d):
    """A quad as two triangles (the mesh is kept all-triangles)."""
    return [bm.faces.new((a, b, c)), bm.faces.new((a, c, d))]


def wall_grid(bm, upper, lower, spacing=1.2):
    """Vertical wall between two rings, as a grid of small triangles."""
    steps = max(1, math.ceil(max(abs(u.co.z - l.co.z) for u, l in zip(upper, lower)) / spacing))
    rows = [upper]
    for k in range(1, steps):
        rows.append([bm.verts.new(u.co.lerp(l.co, k / steps)) for u, l in zip(upper, lower)])
    rows.append(lower)
    faces = []
    for top_row, bottom_row in zip(rows, rows[1:]):
        for i in range(len(upper)):
            j = (i + 1) % len(upper)
            faces += quad(bm, top_row[i], top_row[j], bottom_row[j], bottom_row[i])
    return faces


def fill_flat(bm, edges, axes, spacing=1.5):
    """Fill a flat region (outline edges + hole edges) with an even triangle grid.

    `axes` are the two coordinates spanning the plane: (0, 1) = XY, (0, 2) = XZ.
    """
    a_i, b_i = axes
    c_i = 3 - a_i - b_i
    verts = list(dict.fromkeys(v for e in edges for v in e.verts))     # fixed order (fix 14)
    index = {v: i for i, v in enumerate(verts)}
    uv = np.array([(v.co[a_i], v.co[b_i]) for v in verts])
    const = verts[0].co[c_i]
    ends = np.array([[index[v] for v in e.verts] for e in edges])
    p0, p1 = uv[ends[:, 0]], uv[ends[:, 1]]
    seg = p1 - p0
    seg_len2 = (seg * seg).sum(axis=1) + 1e-12

    free = []
    low, high = uv.min(axis=0), uv.max(axis=0)
    for u in np.arange(low[0] + spacing / 2, high[0], spacing):
        for v in np.arange(low[1] + spacing / 2, high[1], spacing):
            p = np.array((u, v))
            if not inside_ring(p, p0, p1):
                continue
            t = np.clip(((p - p0) * seg).sum(axis=1) / seg_len2, 0, 1)
            if np.linalg.norm(p0 + t[:, None] * seg - p, axis=1).min() < spacing / 2:
                continue                      # keep clear of the boundary
            co = [0.0, 0.0, 0.0]
            co[a_i], co[b_i], co[c_i] = u, v, const
            free.append(bm.verts.new(co))

    existing = verts + free
    coords = [Vector(p) for p in uv] + [Vector((v.co[a_i], v.co[b_i])) for v in free]
    constraint = [tuple(int(i) for i in e) for e in ends]
    out_xy, _, faces, origin, _, _ = delaunay_2d_cdt(coords, constraint, [], 0, 1e-5)
    made = [existing[o[0]] if o else None for o in origin]
    for tri in faces:
        pts = [out_xy[i] for i in tri]
        area = abs((pts[1] - pts[0]).cross(pts[2] - pts[0])) / 2
        centre = (pts[0] + pts[1] + pts[2]) / 3
        corner = [made[i] for i in tri]
        # Tiny area: a sliver along a straight edge, not a real triangle.
        if (area > 1e-3 and None not in corner and inside_ring(centre, p0, p1)
                and len(set(corner)) == 3 and bm.faces.get(corner) is None):
            bm.faces.new(corner)
    return free


def ring_prism(bm, lower, z_top):
    """Walls from a ring of vertices up to z_top; returns the upper ring."""
    upper = [bm.verts.new((v.co.x, v.co.y, z_top(v.co.x, v.co.y) if callable(z_top) else z_top))
             for v in lower]            # z_top may be a function of (x, y)
    wall_grid(bm, upper, lower)
    return upper


def ring_edges_of(bm, verts):
    return [bm.edges.get((verts[i], verts[(i + 1) % len(verts)])) for i in range(len(verts))]


def make_roof(bm, wall_faces, sign, wall, cell=1.0):
    """Roof of the cavity: the scan + blend surface as seen from the base, pushed
    towards the base by `wall` (a spherical offset of a height map), so the shell
    over the scan has a thickness of at least `wall`. Returns a function (x, y) -> z."""
    used = {v for f in bm.faces if f not in wall_faces for v in f.verts}
    pts = np.array([v.co for v in used])
    # s = height measured towards the base
    pad = math.ceil(wall / cell) + 2
    low = pts[:, :2].min(axis=0) - pad * cell
    nx, ny = np.ceil((pts[:, :2].max(axis=0) - low) / cell).astype(int) + pad + 1
    grid = np.full((nx, ny), -np.inf)
    index = ((pts[:, :2] - low) / cell).astype(int)
    np.maximum.at(grid, (index[:, 0], index[:, 1]), sign * pts[:, 2])
    s_top = grid[np.isfinite(grid)].max()
    grid[np.isinf(grid)] = s_top               # no surface here: stay at the flat roof

    reach = math.ceil(wall / cell)
    roof = np.full_like(grid, -np.inf)
    for dx in range(-reach, reach + 1):
        for dy in range(-reach, reach + 1):
            d2 = (dx * cell) ** 2 + (dy * cell) ** 2
            if d2 <= wall ** 2:
                shifted = np.roll(np.roll(grid, dx, axis=0), dy, axis=1)
                roof = np.maximum(roof, shifted + math.sqrt(wall ** 2 - d2))
    roof = np.minimum(roof + cell / 2, s_top + wall)   # margin; never above the flat roof

    def roof_z(x, y):
        u, v = (x - low[0]) / cell - 0.5, (y - low[1]) / cell - 0.5
        i = min(max(int(math.floor(u)), 0), nx - 2)
        j = min(max(int(math.floor(v)), 0), ny - 2)
        fu, fv = min(max(u - i, 0), 1), min(max(v - j, 0), 1)
        s = ((1 - fu) * (1 - fv) * roof[i, j] + fu * (1 - fv) * roof[i + 1, j]
             + (1 - fu) * fv * roof[i, j + 1] + fu * fv * roof[i + 1, j + 1])
        return sign * float(s)

    return roof_z


def close_roof(bm, upper_ring, roof):
    """Fill the top of the cavity; with a roof function, shape it like the scan."""
    free = fill_flat(bm, ring_edges_of(bm, upper_ring), (0, 1))
    if roof:
        for v in free:
            v.co.z = roof(v.co.x, v.co.y)


def add_underside(bm, base, dense, sign, height, z_top, mode, wall, cell, slope, roof=None):
    """Bottom face: solid, hollow (closed cavity + 2 drain holes) or honeycomb
    (hexagonal pockets open at the bottom, so resin drains by itself)."""
    z_base = sign * height
    if mode == 'SOLID':
        fill_flat(bm, ring_edges_of(bm, base), (0, 1))
        return
    corners = np.array(dense)
    edge = np.roll(corners, -1, axis=0) - corners
    normals = np.c_[edge[:, 1], -edge[:, 0]] / np.linalg.norm(edge, axis=1)[:, None]

    def depth(p):                                  # distance inside the outline
        return float((-((np.array(p) - corners) * normals).sum(axis=1)).min())

    base_holes = []
    if mode == 'HONEYCOMB':
        r = (cell - wall) / math.sqrt(3)           # pocket corner radius
        low, high = corners.min(axis=0), corners.max(axis=0)
        for row, y in enumerate(np.arange(low[1], high[1], cell * math.sqrt(3) / 2)):
            for x in np.arange(low[0] + (cell / 2 if row % 2 else 0), high[0], cell):
                pts = [Vector((x + r * math.cos(math.radians(30 + 60 * k)),
                               y + r * math.sin(math.radians(30 + 60 * k)))) for k in range(6)]
                if min(depth(p) for p in pts) < wall:
                    continue                       # keep a solid outer skin
                lower = [bm.verts.new((p.x, p.y, z_base)) for p in pts]
                z_pocket = z_top if roof is None else sign * max(sign * roof(p.x, p.y) for p in pts)
                fill_flat(bm, ring_edges_of(bm, ring_prism(bm, lower, z_pocket)), (0, 1))
                base_holes += ring_edges_of(bm, lower)
        if not base_holes:
            raise ValueError("Cell size is too large for this base.")
    elif mode == 'OPEN':
        # One large pocket open at the bottom: a hollow shell without a base plate.
        lower = [bm.verts.new((p.x, p.y, z_base)) for p in inset_polygon(dense, wall)]
        close_roof(bm, ring_prism(bm, lower, roof or z_top), roof)
        base_holes += ring_edges_of(bm, lower)
    else:
        z_floor = sign * (height - wall)
        cavity = inset_polygon(dense, wall)
        y_drain = min(p.y for p in dense) + wall + 8
        centres = [Vector((-10.0, y_drain)), Vector((10.0, y_drain))]

        # The cavity floor slopes towards the drain holes (like a funnel), so resin
        # runs out by gravity when the base faces down. The slope is limited so the
        # floor never rises more than half of the cavity height.
        reach = max(min((p - c).length for c in centres) for p in cavity)
        cap = 0.5 * abs(z_top - z_floor)
        tilt = min(math.tan(slope), cap / reach)

        def floor_z(p):                 # the floor rises into the cavity (-sign)
            return z_floor - sign * tilt * min((p - c).length for c in centres)

        floor_ring = [bm.verts.new((p.x, p.y, floor_z(p))) for p in cavity]
        close_roof(bm, ring_prism(bm, floor_ring, roof or z_top), roof)
        floor_holes = []
        for centre in centres:                      # two 3 mm drain holes at the back
            pts = [Vector((centre.x + 1.5 * math.cos(k * math.pi / 6),
                           centre.y + 1.5 * math.sin(k * math.pi / 6))) for k in range(12)]
            if min(depth(p) for p in pts) < wall + 1:
                raise ValueError("No room for the drain holes.")
            at_base = [bm.verts.new((p.x, p.y, z_base)) for p in pts]
            at_floor = [bm.verts.new((p.x, p.y, floor_z(p))) for p in pts]
            for i in range(12):
                j = (i + 1) % 12
                quad(bm, at_base[i], at_base[j], at_floor[j], at_floor[i])
            base_holes += ring_edges_of(bm, at_base)
            floor_holes += ring_edges_of(bm, at_floor)
        for v in fill_flat(bm, ring_edges_of(bm, floor_ring) + floor_holes, (0, 1)):
            v.co.z = floor_z(v.co.xy)               # lift the new floor points onto the funnel
    fill_flat(bm, ring_edges_of(bm, base) + base_holes, (0, 1))


def close_hole(bm, loop):
    """Fill one hole of the scan; tries three methods, never raises."""
    def still_open():
        return [e for e in loop if e.is_valid and e.is_boundary]
    attempts = (
        lambda: bmesh.ops.holes_fill(bm, edges=still_open(), sides=len(loop) + 1),
        lambda: bmesh.ops.triangle_fill(bm, edges=still_open(), use_beauty=True),
        lambda: bm.faces.new(ordered_vertices(still_open())),
    )
    for attempt in attempts:
        if not still_open():
            return
        try:
            attempt()
        except Exception:
            pass


def build_base(scan, outline, sign, height, rise, follow, roundness, seam_radius,
               infill, wall, cell, slope, shell, collection, name=None):
    """Stitch scan border -> rounded blend -> walls -> base.
    name: the new object's name (v0.12.1: UpperBase / LowerBase);
    None = the scan's name + "Base" (as before)."""
    bm = clean_scan(scan, outline)
    layer = bm.faces.layers.int.new("abo_scan")
    for face in bm.faces:
        face[layer] = 1
    loops = boundary_loops(bm)
    if not loops:
        bm.free()
        raise ValueError("Mesh is already closed; an open shell is expected.")
    holes = loops[1:]
    for hole in holes:
        close_hole(bm, hole)

    # Ring: clean copy of the border, 0.3 mm towards the base, zipped to it.
    border = ordered_vertices(loops[0])
    seam = [v.co.copy() for v in border]
    points, positions = make_ring([v.co for v in border], outline)
    ring = [bm.verts.new((p[0], p[1], p[2] + sign * 0.3)) for p in points]
    zip_loops(bm, border, positions, ring)
    ring_edges = [bm.edges.get((ring[k - 1], ring[k])) for k in range(len(ring))]

    # Rim: top edge of the side walls, `rise` mm above the scan border. With
    # `follow` it follows the border height (so a deep palatal vault does not push
    # the whole rim up); otherwise it is flat, above the highest border point.
    ring_xy = points[:, :2]
    ring_s = sign * points[:, 2] + 0.3          # border height towards the base

    def rim_z(x, y):
        if not follow:
            return sign * (ring_s.max() + rise)
        d = np.linalg.norm(ring_xy - (x, y), axis=1) + 1e-6
        weight = (d.min() / d) ** 4              # nearest border points dominate
        return sign * (float((weight * ring_s).sum() / weight.sum()) + rise)

    dense = subdivide(outline, 1.2)
    s_top = max(max(sign * v.co.z for v in bm.verts),
                max(sign * rim_z(p.x, p.y) for p in dense)) + 0.2
    skins = {'SOLID': 0, 'HOLLOW': 2}.get(infill, 1)
    needed = s_top + skins * wall + {'SOLID': 1.5, 'HOLLOW': 6}.get(infill, 3)
    if height < needed:
        bm.free()
        raise ValueError(f"Base height must be at least {needed:.1f} mm for these settings.")

    # Walls and flat base.
    top = [bm.verts.new((p.x, p.y, rim_z(p.x, p.y))) for p in dense]
    base = [bm.verts.new((p.x, p.y, sign * height)) for p in dense]
    flat_faces = []                         # walls and bottom stay crisp
    flat_faces += wall_grid(bm, top, base)

    blend_surface(bm, ring_edges, outline, dense, top, rim_z, roundness)
    smooth_seam(bm, seam, seam_radius, set(top) | set(base))
    roof = make_roof(bm, set(flat_faces), sign, wall) if shell and infill != 'SOLID' else None
    before = set(bm.faces)
    add_underside(bm, base, dense, sign, height, sign * (s_top + wall), infill, wall, cell, slope, roof)
    flat_faces += [f for f in bm.faces if f not in before]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for face in bm.faces:
        face.smooth = True
    for face in flat_faces:
        face.smooth = False
    bad_edges = sum(not e.is_manifold for e in bm.edges)
    back = [v for v in top if abs(v.co.y - outline[0][1]) < 1e-3]     # posterior wall
    back_top = sorted((v.co.x, v.co.z) for v in back)                 # its top edge, seen from behind
    return (new_object(name or scan.name + "Base", bm, collection), len(holes), bad_edges,
            back_top)


def flat_text(text, size, collection):
    """Flat, welded triangle mesh of `text`, centred on the origin (XY plane)."""
    curve = bpy.data.curves.new("abo_text", 'FONT')
    curve.body, curve.size = text, size
    curve.align_x, curve.align_y = 'CENTER', 'CENTER'
    curve.resolution_u = 24                 # smoother letter outlines
    obj = bpy.data.objects.new("abo_text", curve)
    collection.objects.link(obj)
    mesh = bpy.data.meshes.new_from_object(
        obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(obj)
    bpy.data.curves.remove(curve)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bpy.data.meshes.remove(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    for _ in range(8):                      # outline edges no longer than ~0.35 mm
        long_edges = [e for e in bm.edges if e.is_boundary and e.calc_length() > 0.35]
        if not long_edges:
            break
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    return bm


def engrave_back(obj, text, size, depth, outline, back_top, sign, z_b, collection):
    """Cut `text` into the posterior wall (no boolean): rebuild the wall around it.

    `back_top` is the wall's top edge as (x, z) points; the text is kept
    below it over the width it covers (core/abo_text.py). Returns the scale
    used (1.0 = the size asked for)."""
    y_back = outline[0][1]
    letters = flat_text(text, size, collection)
    if not letters.faces:
        letters.free()
        raise ValueError("The text has no printable characters.")
    xs = [v.co.x for v in letters.verts]
    ys = [v.co.y for v in letters.verts]
    # Shrink if needed to fit the wall, below its top edge under the text.
    scale, z_mid = fit_back_text(back_top, sign, z_b, outline[1][0] - outline[0][0],
                                 max(xs) - min(xs), max(ys) - min(ys))
    x_mid, y_mid = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2

    def place(co, y):       # readable from behind: text x -> +X, text y -> +Z
        return ((co.x - x_mid) * scale, y, z_mid + (co.y - y_mid) * scale)

    bm = bmesh.new()
    bm.from_mesh(obj.data)

    def on_back(verts):
        return all(abs(v.co.y - y_back) < 1e-3 for v in verts)

    bmesh.ops.delete(bm, geom=[f for f in bm.faces if on_back(f.verts)], context='FACES_ONLY')
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context='EDGES')
    wall_edges = [e for e in bm.edges if e.is_boundary and on_back(e.verts)]

    # Letter outlines: one ring on the wall surface, one on the engraved floor.
    surface, floor, letter_edges, floor_edges = {}, {}, [], []
    for e in letters.edges:
        if not e.is_boundary:
            continue
        for v in e.verts:
            if v not in surface:
                surface[v] = bm.verts.new(place(v.co, y_back))
                floor[v] = bm.verts.new(place(v.co, y_back + depth))
        a, b = e.verts
        quad(bm, surface[a], surface[b], floor[b], floor[a])
        letter_edges.append(bm.edges.get((surface[a], surface[b])))
        floor_edges.append(bm.edges.get((floor[a], floor[b])))
    letters.free()

    fill_flat(bm, floor_edges, (0, 2), spacing=0.7)             # letter floors
    fill_flat(bm, wall_edges + letter_edges, (0, 2), spacing=1.0)  # wall around them
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(obj.data)
    bm.free()
    return scale


def repair_mesh(mesh):
    """Close small holes, merge doubles, drop duplicate or sliver faces."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges[:])

    bm.verts.index_update()
    seen, duplicates = set(), []
    for face in bm.faces:
        key = tuple(sorted(v.index for v in face.verts))
        if key in seen:
            duplicates.append(face)
        else:
            seen.add(key)
    bmesh.ops.delete(bm, geom=duplicates, context='FACES_ONLY')
    for _ in range(5):                       # edges shared by 3+ faces: drop the smallest face
        crowded = [e for e in bm.edges if len(e.link_faces) > 2]
        if not crowded:
            break
        doomed = {min(e.link_faces, key=lambda f: f.calc_area()) for e in crowded}
        bmesh.ops.delete(bm, geom=list(doomed), context='FACES_ONLY')

    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context='EDGES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_edges], context='VERTS')
    open_edges = [e for e in bm.edges if e.is_boundary]
    if open_edges:
        bmesh.ops.holes_fill(bm, edges=open_edges, sides=200)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def edge_report(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    open_edges = sum(len(e.link_faces) < 2 for e in bm.edges)
    crowded = sum(len(e.link_faces) > 2 for e in bm.edges)
    bm.free()
    if open_edges or crowded:
        return f"Non-manifold: {open_edges} open, {crowded} with 3+ faces."
    return ""

