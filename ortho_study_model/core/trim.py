# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Trim Models: the parts of trimming that need no Blender, so they can be tested with pytest.

- connected_pieces / largest_piece_mask: which vertices belong to the
  largest connected part of a scan (Remove Loose Pieces).
- outline_*: the outline clicked on the model, cut along its surface
  (Keep Inside / Delete Inside).
- project_to_region, brush_mask, stroke_centers: Brush Trim.

Nothing here changes a measurement: trimming only removes scan surface.
"""
import numpy as np


def connected_pieces(vertex_count, edges):
    """Label of the connected piece of each vertex (array of length
    vertex_count). Vertices joined by edges share a label; a vertex with no
    edge is a piece of its own. `edges` is an (N, 2) array of vertex indices.

    Labels are the smallest vertex index in the piece, so the result does
    not depend on the order of the edges."""
    labels = np.arange(vertex_count)
    edges = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    if len(edges) == 0:
        return labels
    a, b = edges[:, 0], edges[:, 1]
    # Union by hooking roots, then full path compression (labels[v] <= v
    # always; a root points to itself). Few rounds even for long, thin pieces.
    while True:
        ra, rb = labels[a], labels[b]
        differ = ra != rb
        if not differ.any():
            return labels
        np.minimum.at(labels, np.maximum(ra[differ], rb[differ]), np.minimum(ra[differ], rb[differ]))
        while True:
            jumped = labels[labels]
            if np.array_equal(jumped, labels):
                break
            labels = jumped


def largest_piece_mask(vertex_count, edges):
    """True for the vertices of the largest connected piece (most vertices).
    If two pieces are the same size, the one with the lowest vertex index
    is kept."""
    labels = connected_pieces(vertex_count, edges)
    if vertex_count == 0:
        return np.zeros(0, dtype=bool)
    counts = np.bincount(labels, minlength=vertex_count)
    return labels == int(np.argmax(counts))


# ------------------------------------------------------------------ outline helpers
def plane_axes(normal):
    """Two unit vectors (u, v) at right angles to `normal` and to each
    other: the 2D axes used to look at the scan along `normal`."""
    n = np.asarray(normal, dtype=float)
    n = n / np.linalg.norm(n)
    helper = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(n, helper)
    u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def flatten(points, normal):
    """The points (N x 3) seen along `normal`: N x 2 coordinates on plane_axes."""
    u, v = plane_axes(normal)
    points = np.asarray(points, dtype=float).reshape(-1, 3)
    return np.column_stack((points @ u, points @ v))


def inside_polygon(points, polygon):
    """True for each 2D point (N x 2) inside the closed polygon (M x 2,
    any winding, last point joined to the first). Even-odd rule, so a
    point exactly on an edge may fall either way."""
    points = np.asarray(points, dtype=float).reshape(-1, 2)
    polygon = np.asarray(polygon, dtype=float).reshape(-1, 2)
    x, y = points[:, 0], points[:, 1]
    inside = np.zeros(len(points), dtype=bool)
    if len(polygon) < 3:
        return inside
    for (x1, y1), (x2, y2) in zip(polygon, np.roll(polygon, -1, axis=0)):
        if y1 == y2:
            continue
        crosses = (y1 > y) != (y2 > y)
        x_cross = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
        inside ^= crosses & (x < x_cross)
    return inside


def outline_normal(outline, fallback):
    """The direction the outline cuts along: the normal of the plane that
    best fits its points (least squares), so an outline clicked on the
    model's surface around the arch cuts at right angles to the occlusal
    level, whatever view the points were clicked in. Pointing the same way
    as `fallback`; `fallback` itself (normalised) for fewer than 3 points or
    points (nearly) on one line."""
    fallback = np.asarray(fallback, dtype=float)
    fallback = fallback / np.linalg.norm(fallback)
    points = np.asarray(outline, dtype=float).reshape(-1, 3)
    if len(points) < 3:
        return fallback
    _, spread, axes = np.linalg.svd(points - points.mean(axis=0))
    if spread[1] < 1e-6 * max(spread[0], 1e-12):
        return fallback
    normal = axes[2]
    return -normal if normal @ fallback < 0 else normal


def inside_outline(points, outline, direction):
    """True for each 3D point (N x 3) whose projection along `direction`
    falls inside the outline (M x 3 points, in clicking order): a cookie
    cutter through the whole depth of the scan."""
    return inside_polygon(flatten(points, direction), flatten(outline, direction))


# ------------------------------------------------------------------ outline cut along the surface
# Keep Inside / Delete Inside (v0.12.1): seen
# from above, a steep wall under the teeth (the lingual flange) lies inside
# the outline, so a straight-down cut keeps it. Instead the scan is cut
# ALONG ITS SURFACE, on the shortest path between the outline's points, and
# whole pieces are kept or deleted.

# A piece counts as enclosed by the outline when at least this share of its
# faces lies inside the outline seen from above.
ENCLOSED_SHARE = 0.75


def edge_graph(coords, edges):
    """Neighbours of each vertex for shortest paths: (start, neighbour,
    edge id, length) arrays in CSR form: the neighbours of vertex v are
    neighbour[start[v]:start[v + 1]]."""
    coords = np.asarray(coords, dtype=float)
    edges = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    ids = np.arange(len(edges))
    a = np.concatenate((edges[:, 0], edges[:, 1]))
    b = np.concatenate((edges[:, 1], edges[:, 0]))
    e = np.concatenate((ids, ids))
    order = np.argsort(a, kind="stable")
    a, b, e = a[order], b[order], e[order]
    start = np.searchsorted(a, np.arange(len(coords) + 1))
    length = np.linalg.norm(coords[b] - coords[a], axis=1)
    return start, b, e, length


def shortest_path(graph, coords, source, target):
    """Edge ids of the shortest path along mesh edges from vertex `source`
    to vertex `target` (A* search), [] if they are the same vertex, None if
    they are not connected."""
    import heapq
    if source == target:
        return []
    start, neighbour, edge_id, length = graph
    coords = np.asarray(coords, dtype=float)
    goal = coords[target]
    best = {source: 0.0}
    came = {}
    heap = [(float(np.linalg.norm(coords[source] - goal)), 0.0, source)]
    while heap:
        _, dist, v = heapq.heappop(heap)
        if v == target:
            path = []
            while v != source:
                v, e = came[v]
                path.append(e)
            return path[::-1]
        if dist > best.get(v, np.inf):
            continue
        lo, hi = start[v], start[v + 1]
        for w, e, l in zip(neighbour[lo:hi].tolist(), edge_id[lo:hi].tolist(), length[lo:hi].tolist()):
            d = dist + l
            if d < best.get(w, np.inf):
                best[w] = d
                came[w] = (v, e)
                heapq.heappush(heap, (d + float(np.linalg.norm(coords[w] - goal)), d, w))
    return None


def path_vertices(edges, source, edge_ids):
    """The vertices along a path given as edge ids, starting at `source`."""
    edges = np.asarray(edges).reshape(-1, 2)
    vertices = [source]
    for e in edge_ids:
        a, b = edges[e]
        vertices.append(int(b) if a == vertices[-1] else int(a))
    return vertices


def nearest_vertices(coords, points):
    """Index of the scan vertex nearest to each point, and its distance."""
    coords = np.asarray(coords, dtype=float)
    found, dist = [], []
    for p in np.asarray(points, dtype=float).reshape(-1, 3):
        d2 = ((coords - p) ** 2).sum(axis=1)
        i = int(np.argmin(d2))
        found.append(i)
        dist.append(float(np.sqrt(d2[i])))
    return found, dist


def outline_paths(coords, edges, outline, graph=None, closed=True):
    """The outline on the scan's surface: for each pair of consecutive
    outline points (and last back to first if `closed`), the shortest path
    along mesh edges between the vertices nearest to them, as a list of
    (vertex ids, edge ids). None when the outline is not on the scan: a
    point has no vertex within ON_SURFACE typical edge lengths, or two
    points are on separate pieces."""
    coords = np.asarray(coords, dtype=float)
    edges = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    outline = np.asarray(outline, dtype=float).reshape(-1, 3)
    if len(outline) < 2 or len(edges) == 0:
        return None
    graph = graph if graph is not None else edge_graph(coords, edges)
    tolerance = ON_SURFACE * float(np.median(graph[3]))
    nearest, dist = nearest_vertices(coords, outline)
    if max(dist) > tolerance:
        return None
    pairs = list(zip(nearest, nearest[1:] + (nearest[:1] if closed else [])))
    paths = []
    for a, b in pairs:
        edge_ids = shortest_path(graph, coords, a, b)
        if edge_ids is None:
            return None
        paths.append((path_vertices(edges, a, edge_ids), edge_ids))
    return paths


def outline_seam(coords, edges, outline):
    """Bool mask of the mesh edges along the closed outline on the surface
    (outline_paths), or None when the outline is not on the scan."""
    paths = outline_paths(coords, edges, outline)
    if paths is None or len(np.asarray(outline).reshape(-1, 3)) < 3:
        return None
    seam = np.zeros(len(np.asarray(edges).reshape(-1, 2)), dtype=bool)
    for _, edge_ids in paths:
        seam[edge_ids] = True
    return seam


ON_SURFACE = 2.0     # outline points within 2 typical edge lengths of a vertex are on the scan


def face_pieces(face_count, loop_face, loop_edge, cut_edges):
    """Label of the connected piece of each face, where faces connect
    through shared edges that are not cut (cut_edges: bool mask over edges)."""
    loop_face = np.asarray(loop_face, dtype=np.int64)
    loop_edge = np.asarray(loop_edge, dtype=np.int64)
    order = np.argsort(loop_edge, kind="stable")
    e, f = loop_edge[order], loop_face[order]
    same = e[1:] == e[:-1]
    pairs = np.column_stack((f[:-1][same], f[1:][same]))
    pairs = pairs[~np.asarray(cut_edges)[e[1:][same]]]
    return connected_pieces(face_count, pairs)


def outer_border_edges(coords, edges, loop_edge):
    """Bool mask of the edges on the scan's outer border: the open border
    (edges with one face) whose connected loop is the longest. Small holes
    in the scan are other, shorter loops."""
    coords = np.asarray(coords, dtype=float)
    edges = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    border = np.bincount(np.asarray(loop_edge, dtype=np.int64), minlength=len(edges)) == 1
    outer = np.zeros(len(edges), dtype=bool)
    if not border.any():
        return outer
    ids = np.flatnonzero(border)
    labels = connected_pieces(len(coords), edges[ids])[edges[ids, 0]]
    lengths = np.linalg.norm(coords[edges[ids, 0]] - coords[edges[ids, 1]], axis=1)
    per_loop = np.bincount(labels, weights=lengths)
    outer[ids[labels == int(np.argmax(per_loop))]] = True
    return outer


class OutlineError(ValueError):
    """The outline cannot cut the scan (shown to the user)."""


def outline_faces_to_delete(coords, edges, loop_vertex, loop_face, loop_edge, face_count,
                            outline, normal, keep_inside=True):
    """Keep Inside (keep_inside=True) / Delete Inside: bool mask of the faces
    to delete. coords are the scan's world vertices; loop_* are the mesh's
    face corners (vertex, face and edge of each).

    Definition: the lines between the points run over
    the model's surface; everything beyond that outline is cut, everything
    inside it is kept. So the scan is cut along the outline on its surface
    (outline_seam), and the pieces enclosed by it are those that do not
    reach the scan's outer border (outer_border_edges); walls and flaps
    beyond the outline reach it, even where they hang under the teeth. A
    sanity check: an enclosed piece also lies at least half inside the
    outline seen along `normal`. Border edges that the outline itself runs
    along do not count. For a scan with no open border (a closed
    solid) the piece with the most faces inside the outline seen along
    `normal` (at least ENCLOSED_SHARE of it) is the enclosed one.
    Keep Inside deletes every piece that is not enclosed; Delete Inside
    deletes the enclosed pieces.
    Raises OutlineError when the outline is not on the scan or encloses no
    piece of it."""
    coords = np.asarray(coords, dtype=float)
    edges = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    loop_vertex = np.asarray(loop_vertex, dtype=np.int64)
    loop_face = np.asarray(loop_face, dtype=np.int64)
    loop_edge = np.asarray(loop_edge, dtype=np.int64)
    seam = outline_seam(coords, edges, outline)
    if seam is None:
        raise OutlineError("The outline is not on the model. Clear it and draw it again on the model.")

    corners = np.bincount(loop_face, minlength=face_count)
    centres = np.column_stack([np.bincount(loop_face, weights=coords[loop_vertex, i], minlength=face_count)
                               for i in range(3)]) / np.maximum(corners, 1)[:, None]
    inside = inside_outline(centres, outline, normal)
    labels = face_pieces(face_count, loop_face, loop_edge, seam)
    total = np.bincount(labels, minlength=face_count)
    inside_count = np.bincount(labels, weights=inside, minlength=face_count)
    share = inside_count / np.maximum(total, 1)

    outer = outer_border_edges(coords, edges, loop_edge)
    if outer.any():
        reaches_border = np.zeros(face_count, dtype=bool)
        # border edges that ARE the outline (e.g. a closing line along the end
        # of the scan, behind the last molar) do not count
        reaches_border[labels[loop_face[(outer & ~seam)[loop_edge]]]] = True
        enclosed = (total > 0) & ~reaches_border & (share >= 0.5)
    else:
        candidates = (total > 0) & (share >= ENCLOSED_SHARE)
        enclosed = np.zeros(face_count, dtype=bool)
        if candidates.any():
            enclosed[int(np.argmax(np.where(candidates, inside_count, -1)))] = True
    if not enclosed.any():
        raise OutlineError("The outline does not enclose a part of the model: "
                           "close it around the part to keep, on the model.")
    return ~enclosed[labels] if keep_inside else enclosed[labels]


# ------------------------------------------------------------------ Brush Trim
# A circle brush painted on the screen marks what to cut, through the whole
# depth of the scan (like X-ray): every vertex that falls inside the circle,
# seen from the view, is painted.

def project_to_region(points, perspective_matrix, width, height):
    """Screen positions (N x 2, pixels from the view's bottom-left corner)
    of world points (N x 3), with the view's perspective_matrix (4 x 4,
    as Blender's RegionView3D gives it). Also returns a bool mask of the
    points in front of the view (behind it they have no screen position)."""
    points = np.asarray(points, dtype=float).reshape(-1, 3)
    m = np.asarray(perspective_matrix, dtype=float).reshape(4, 4)
    clip = points @ m[:3, :3].T + m[:3, 3]
    w = points @ m[3, :3] + m[3, 3]
    in_front = w > 1e-9
    safe = np.where(in_front, w, 1.0)
    x = (clip[:, 0] / safe + 1.0) * (width / 2.0)
    y = (clip[:, 1] / safe + 1.0) * (height / 2.0)
    return np.column_stack((x, y)), in_front


def brush_mask(screen, in_front, center, radius):
    """True for the points whose screen position is within `radius` pixels
    of `center` (and in front of the view)."""
    screen = np.asarray(screen, dtype=float).reshape(-1, 2)
    d2 = ((screen - np.asarray(center, dtype=float)) ** 2).sum(axis=1)
    return np.asarray(in_front, dtype=bool) & (d2 <= radius * radius)


def stroke_centers(start, end, radius):
    """Brush positions from `start` to `end` (pixels), close enough
    (half a radius apart) that a fast stroke leaves no gaps. Includes `end`,
    not `start` (painted by the previous step)."""
    start, end = np.asarray(start, dtype=float), np.asarray(end, dtype=float)
    steps = max(1, int(np.ceil(np.linalg.norm(end - start) / max(radius / 2.0, 1e-9))))
    return [tuple(start + (end - start) * k / steps) for k in range(1, steps + 1)]
