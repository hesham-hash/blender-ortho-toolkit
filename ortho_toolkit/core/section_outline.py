# SPDX-FileCopyrightText: 2026 Hesham Nabil Al-Qamhawy
# SPDX-License-Identifier: GPL-3.0-or-later
"""The outline of a cut model, drawn as if its base were solid. No bpy.

A base can be solid, hollow or honeycomb inside. For the palatal height
photo only the outside matters, so every base must look the same: the empty
space inside is left out of the outline.

A point is (x, z): left-right and height on the cut. The base is flat, at the
greatest height of an upper model.
"""
BASE_TOLERANCE = 0.01       # mm: points this close to the greatest height are on the flat base


def closed_loops(pairs):
    """Join the edges of the cut into closed loops. pairs = [(a, b), ...],
    a and b = numbers of the points. Returns [[point, point, ...], ...];
    pieces that do not close (a scan without a base) are left out."""
    neighbours = {}
    for a, b in pairs:
        neighbours.setdefault(a, set()).add(b)
        neighbours.setdefault(b, set()).add(a)
    loops = []
    for start in neighbours:
        path, place = [start], {start: 0}       # place = where a point is in the path
        while path:
            current = path[-1]
            if not neighbours[current]:         # an open end: step back
                del place[path.pop()]
                continue
            onward = neighbours[current].pop()
            neighbours[onward].discard(current)
            if onward in place:                 # back at a point of the path: a closed loop
                loop = path[place[onward]:]
                loops.append(loop)
                for point in loop[1:]:
                    del place[point]
                del path[place[onward] + 1:]
            else:
                place[onward] = len(path)
                path.append(onward)
    return loops


def inside(point, polygon):
    """True if the point is inside the polygon ([(x, z), ...])."""
    x, z = point
    result = False
    for (x1, z1), (x2, z2) in zip(polygon, polygon[1:] + polygon[:1]):
        if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1:
            result = not result
    return result


def without_cavity(loop, points):
    """The loop without the empty space that is open at the flat base.

    The part of the loop between the left and the right corner of the base is
    either the outside of the model or the way along the base, in and out of
    the empty space. Only the outside is kept; its ends are joined by a
    straight line, the base."""
    top = max(points[i][1] for i in loop)
    on_base = [k for k, i in enumerate(loop) if points[i][1] > top - BASE_TOLERANCE]
    left = min(on_base, key=lambda k: points[loop[k]][0])
    right = max(on_base, key=lambda k: points[loop[k]][0])
    if left == right:
        return loop                         # no flat base
    turned = loop[left:] + loop[:left]      # starts at the left corner
    end = (right - left) % len(loop)
    ways = turned[:end + 1], turned[end:] + turned[:1]
    # The teeth are on the outside, so that way goes furthest from the base.
    return min(ways, key=lambda way: min(points[i][1] for i in way))


def solid_loops(loops, points):
    """The outside of a cut model: loops inside another loop (closed empty
    spaces) are left out, and so is an empty space open at the base."""
    loops = [without_cavity(loop, points) for loop in loops]
    polygons = [[points[i] for i in loop] for loop in loops]

    def within(k, j):
        """Loop k is inside loop j. A quarter of its points is enough: up to
        half of them can be on the edge of j (the flat base)."""
        return sum(inside(p, polygons[j]) for p in polygons[k]) > len(polygons[k]) / 4

    return [loop for k, loop in enumerate(loops)
            if not any(within(k, j) for j in range(len(loops)) if j != k)]
