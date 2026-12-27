# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""Trim Models core (core/trim.py): known inputs and outputs."""
import math

import numpy as np
import pytest

from core.trim import connected_pieces, largest_piece_mask


def test_pieces_two_triangles_and_a_lone_vertex():
    # vertices 0-2 a triangle, 3-5 a triangle, 6 alone
    edges = [(0, 1), (1, 2), (2, 0), (5, 4), (4, 3)]
    assert connected_pieces(7, edges).tolist() == [0, 0, 0, 3, 3, 3, 6]


def test_pieces_long_chain_given_backwards():
    n = 1000
    edges = [(i + 1, i) for i in reversed(range(n - 1))]
    assert set(connected_pieces(n, edges).tolist()) == {0}


def test_pieces_no_edges():
    assert connected_pieces(3, []).tolist() == [0, 1, 2]


def test_largest_piece():
    edges = [(0, 1), (2, 3), (3, 4), (4, 5)]
    assert largest_piece_mask(7, edges).tolist() == [False, False, True, True, True, True, False]


def test_largest_piece_tie_keeps_lowest_index():
    assert largest_piece_mask(4, [(2, 3), (0, 1)]).tolist() == [True, True, False, False]


def test_largest_piece_empty_mesh():
    assert largest_piece_mask(0, []).tolist() == []


# ---------------------------------------------------------------- outline helpers
from core.trim import flatten, inside_outline, inside_polygon, plane_axes  # noqa: E402

SQUARE = [(0, 0), (10, 0), (10, 10), (0, 10)]


def test_inside_polygon_square_and_concave():
    pts = [(5, 5), (11, 5), (-1, 5), (5, 11)]
    assert inside_polygon(pts, SQUARE).tolist() == [True, False, False, False]
    u_shape = [(0, 0), (10, 0), (10, 10), (7, 10), (7, 3), (3, 3), (3, 10), (0, 10)]
    assert inside_polygon([(5, 8), (5, 1), (1, 8), (8.5, 8)], u_shape).tolist() == [False, True, True, True]
    # clockwise gives the same answer
    assert inside_polygon([(5, 5)], SQUARE[::-1]).tolist() == [True]


def test_inside_polygon_too_few_points():
    assert inside_polygon([(0, 0)], [(0, 0), (1, 1)]).tolist() == [False]


def test_plane_axes_are_perpendicular():
    for n in ((0, 0, 1), (1, 0, 0), (0.3, -0.4, 0.8)):
        u, v = plane_axes(n)
        n = np.array(n) / np.linalg.norm(n)
        assert abs(u @ n) < 1e-12 and abs(v @ n) < 1e-12 and abs(u @ v) < 1e-12
        assert abs(np.linalg.norm(u) - 1) < 1e-12 and abs(np.linalg.norm(v) - 1) < 1e-12


def test_inside_outline_cuts_through_the_whole_depth():
    outline = [(0, 0, 3), (10, 0, 3), (10, 10, 3), (0, 10, 3)]
    pts = [(5, 5, -20), (5, 5, 40), (15, 5, 0)]
    assert inside_outline(pts, outline, (0, 0, -1)).tolist() == [True, True, False]
    # seen from the side (along y), the same square outline is a flat line: nothing inside
    assert not inside_outline(pts, outline, (0, 1, 0)).any()


def test_flatten_keeps_distances_across_the_direction():
    p = flatten([(0, 0, 0), (3, 4, 99)], (0, 0, 1))
    assert np.linalg.norm(p[1] - p[0]) == pytest.approx(5)


from core.trim import outline_normal  # noqa: E402


def test_outline_normal_of_a_level_outline_ignores_the_view():
    # an outline around an arch, clicked on a bumpy surface (z 0..2), in a tilted view
    t = np.linspace(0, np.pi, 12)
    pts = np.column_stack((25 * np.cos(t), 30 * np.sin(t), np.where(np.arange(12) % 2, 2.0, 0.0)))
    tilted_view = (0, 0.7, -0.7)
    n = outline_normal(pts, tilted_view)
    assert abs(abs(n[2]) - 1) < 0.01
    assert n[2] < 0                                     # same side as the view


def test_outline_normal_falls_back_to_the_view():
    view = (0, 0, -2)
    assert outline_normal([(0, 0, 0), (1, 0, 0)], view).tolist() == [0, 0, -1]
    assert outline_normal([(0, 0, 0), (1, 0, 0), (2, 0, 0)], view).tolist() == [0, 0, -1]


# ---------------------------------------------------------------- cut along the surface
from core.trim import (  # noqa: E402
    OutlineError, edge_graph, face_pieces, outer_border_edges, outline_faces_to_delete, outline_seam, shortest_path,
)


def grid_mesh(n=21, fold=None):
    """A flat n x n grid of quads, 1 mm apart, centred on 0. With fold=r the
    part farther than r from the centre (square distance) is folded under:
    pulled in to 40 % and dropped, so seen from above it lies INSIDE the
    middle, like a lingual wall under the teeth."""
    h = (n - 1) / 2
    coords = []
    for j in range(n):
        for i in range(n):
            x, y = i - h, j - h
            r = max(abs(x), abs(y))
            if fold is not None and r > fold:
                coords.append((0.4 * x, 0.4 * y, -5 - (r - fold)))
            else:
                coords.append((x, y, 0.0))
    coords = np.array(coords)
    faces = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i)
             for j in range(n - 1) for i in range(n - 1)]
    edge_ids, edges, loop_vertex, loop_face, loop_edge = {}, [], [], [], []
    for f, face in enumerate(faces):
        for k, v in enumerate(face):
            w = face[(k + 1) % 4]
            key = (min(v, w), max(v, w))
            if key not in edge_ids:
                edge_ids[key] = len(edges)
                edges.append(key)
            loop_vertex.append(v)
            loop_face.append(f)
            loop_edge.append(edge_ids[key])
    return coords, np.array(edges), np.array(loop_vertex), np.array(loop_face), np.array(loop_edge), len(faces)


SQUARE_5 = [(-5, -5, 0), (5, -5, 0), (5, 5, 0), (-5, 5, 0)]


def test_shortest_path_along_a_grid_row():
    coords, edges, *_ = grid_mesh(5)
    path = shortest_path(edge_graph(coords, edges), coords, 0, 4)
    assert len(path) == 4
    assert shortest_path(edge_graph(coords, edges), coords, 3, 3) == []


def test_seam_closed_on_the_surface():
    coords, edges, *_ = grid_mesh()
    seam = outline_seam(coords, edges, SQUARE_5)
    assert seam.sum() == 40                       # 4 sides x 10 edges


def test_seam_not_closed_when_a_point_is_beside_the_scan():
    coords, edges, *_ = grid_mesh()
    assert outline_seam(coords, edges, SQUARE_5[:3] + [(-5, 5, 9)]) is None


def test_face_pieces_split_by_the_seam():
    coords, edges, lv, lf, le, nf = grid_mesh()
    labels = face_pieces(nf, lf, le, outline_seam(coords, edges, SQUARE_5))
    assert sorted(np.bincount(labels)[np.bincount(labels) > 0].tolist()) == [100, 300]


def test_outer_border():
    coords, edges, lv, lf, le, nf = grid_mesh()
    assert outer_border_edges(coords, edges, le).sum() == 80


def test_keep_inside_drops_a_wall_folded_under_the_middle():
    # a user's screenshot: a wall that seen from above lies inside the outline
    coords, edges, lv, lf, le, nf = grid_mesh(fold=5)
    delete = outline_faces_to_delete(coords, edges, lv, lf, le, nf, SQUARE_5, (0, 0, -1))
    kept = np.unique(lv[~delete[lf]])
    assert (~delete).sum() == 100
    assert (coords[kept][:, 2] == 0).all()        # only the flat middle stays
    # Delete Inside: the middle goes, the folded wall stays
    delete = outline_faces_to_delete(coords, edges, lv, lf, le, nf, SQUARE_5, (0, 0, -1), keep_inside=False)
    assert delete.sum() == 100


def test_outline_beside_the_scan_is_an_error():
    coords, edges, lv, lf, le, nf = grid_mesh()
    above = [(-5, -5, 3), (5, -5, 3), (5, 5, 3), (-5, 5, 3)]        # above the scan: not on it
    with pytest.raises(OutlineError):
        outline_faces_to_delete(coords, edges, lv, lf, le, nf, above, (0, 0, -1))


def test_outline_all_along_the_border_keeps_everything():
    coords, edges, lv, lf, le, nf = grid_mesh()
    edge = [(-10, -10, 0), (10, -10, 0), (10, 10, 0), (-10, 10, 0)]  # along the scan's own border
    assert not outline_faces_to_delete(coords, edges, lv, lf, le, nf, edge, (0, 0, -1)).any()


def test_outline_crossing_a_strip_encloses_nothing():
    # a "loop" that cuts the scan from border to border and back on the same line encloses nothing
    coords, edges, lv, lf, le, nf = grid_mesh()
    line = [(-10, 0, 0), (0, 0, 0), (10, 0, 0)]
    with pytest.raises(OutlineError):
        outline_faces_to_delete(coords, edges, lv, lf, le, nf, line, (0, 0, -1))


def test_small_outline_in_the_middle():
    coords, edges, lv, lf, le, nf = grid_mesh(5)
    delete = outline_faces_to_delete(coords, edges, lv, lf, le, nf,
                                     [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], (0, 0, -1))
    assert (~delete).sum() == 4


def test_outline_running_along_the_end_of_the_scan():
    # the closing line runs along the scan's own border (behind the last molar)
    coords, edges, lv, lf, le, nf = grid_mesh()
    along_end = [(-5, -10, 0), (5, -10, 0), (5, 0, 0), (-5, 0, 0)]
    delete = outline_faces_to_delete(coords, edges, lv, lf, le, nf, along_end, (0, 0, -1))
    assert (~delete).sum() == 100


# ---------------------------------------------------------------- Brush Trim
from core.trim import brush_mask, project_to_region, stroke_centers  # noqa: E402


def test_project_to_region_orthographic_top_view():
    # 100 mm wide view of 200 x 100 px, looking down at the origin
    m = np.diag([2 / 100, 2 / 50, -0.01, 1.0])
    screen, front = project_to_region([(0, 0, 5), (50, 25, 0), (-25, 0, -3)], m, 200, 100)
    assert screen.ravel().tolist() == pytest.approx([100, 50, 200, 100, 50, 50])
    assert front.all()


def test_project_to_region_perspective_behind_the_view():
    m = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, -1, 0]], dtype=float)
    screen, front = project_to_region([(1, 0, -2), (1, 0, 2)], m, 100, 100)
    assert front.tolist() == [True, False]
    assert screen[0].tolist() == pytest.approx([75, 50])       # x / depth = 0.5


def test_brush_mask_circle():
    screen = [(0, 0), (3, 4), (6, 0), (1, 1)]
    mask = brush_mask(screen, [True, True, True, False], (0, 0), 5)
    assert mask.tolist() == [True, True, False, False]


def test_stroke_centers_fill_gaps():
    c = stroke_centers((0, 0), (10, 0), 4)
    assert len(c) == 5 and c[-1] == (10, 0)
    assert stroke_centers((0, 0), (0, 0), 4) == [(0, 0)]
