"""Ready-made shapes to build with (box, cylinder, cone, ramp, stairs, pyramid, tube, pipe, half pipe, quarter pipe,
arch, doorway, room, dome, sphere, spiral stairs, ring, star, stepped pyramid, arched bridge, roof, prism from points ...),
as faces - and, for the hollow ones, the collision boxes that leave their hollow open (``boxes``).

Every shape is made in its own frame (x = width, y = up, z = depth; origin = bottom centre), then turned ``yaw`` degrees
about the vertical axis and put at ``at`` (engine).  Faces are (points (n, 3), outward normal); concave outlines are cut
in triangles here, so every face can be drawn as a fan.

    faces(kind, size, at, yaw, sides, steps)   the shape
    from_points(kind, points, height, ...)     a shape drawn by points (like in a drawing program):
        'polygon'  the outline A, B, C ... raised ``height`` (a prism; concave outlines are fine)
        'rect'     A and B are two opposite corners of the base (turned like A -> B's first side when ``aligned``)
        'circle'   A is the centre, B a point of the edge
"""
from __future__ import annotations

import math
from typing import List, Sequence, Tuple

import numpy as np

KINDS = ("box", "cylinder", "cone", "ramp", "stairs", "pyramid", "wall", "disc",
         "tube", "pipe", "half_pipe", "quarter_pipe", "arch", "doorway", "room", "dome", "sphere", "spiral", "ring", "star",
         "podium", "bridge", "roof", "terrain")
POINT_KINDS = ("polygon", "rect", "circle")
DEFAULT_SIZE = {"box": (200.0, 200.0, 200.0), "cylinder": (150.0, 300.0, 150.0), "cone": (200.0, 300.0, 200.0),
                "ramp": (200.0, 150.0, 400.0), "stairs": (200.0, 200.0, 400.0), "pyramid": (300.0, 250.0, 300.0),
                "wall": (600.0, 300.0, 20.0), "disc": (300.0, 12.0, 300.0),
                "tube": (200.0, 300.0, 200.0),          # standing: a chimney, a silo, a well
                "pipe": (300.0, 300.0, 800.0),          # lying along its depth: a tunnel you walk through
                "half_pipe": (600.0, 250.0, 1000.0),    # a U channel along its depth
                "quarter_pipe": (400.0, 250.0, 300.0),  # a curved ramp: flat at the front, upright at the back
                "arch": (400.0, 400.0, 60.0), "doorway": (400.0, 300.0, 20.0), "room": (500.0, 300.0, 500.0),
                "dome": (400.0, 200.0, 400.0), "sphere": (200.0, 200.0, 200.0), "spiral": (400.0, 400.0, 400.0),
                "ring": (400.0, 80.0, 400.0), "star": (300.0, 100.0, 300.0), "podium": (600.0, 160.0, 600.0),
                "bridge": (200.0, 150.0, 800.0), "roof": (400.0, 200.0, 600.0),
                "terrain": (3000.0, 400.0, 3000.0)}      # ground with hills: height = its highest hill
DEFAULT_SIDES = {"star": 5, "terrain": 32}
DEFAULT_STEPS = {"spiral": 20, "podium": 4}
DEFAULT_THICK = {"tube": 20.0, "pipe": 20.0, "half_pipe": 20.0, "arch": 60.0, "room": 20.0, "spiral": 25.0, "bridge": 20.0}
THICK_KINDS = tuple(DEFAULT_THICK)
SIDES_KINDS = ("cylinder", "cone", "disc", "tube", "pipe", "half_pipe", "quarter_pipe", "arch", "dome", "sphere", "ring",
               "star", "bridge", "terrain")
STEPS_KINDS = ("stairs", "spiral", "podium")
# climbed on / walked through: only floor and wall faces of the height map, no collision box (a box would be a wall or
# would fill their hollow)
CLIMB = ("ramp", "stairs", "cone", "pyramid", "pipe", "half_pipe", "quarter_pipe", "dome", "spiral", "ring", "podium",
         "bridge", "roof", "terrain")
DOOR_W, DOOR_H = 120.0, 220.0

Face = Tuple[np.ndarray, np.ndarray]


def _rot_y(deg: float) -> np.ndarray:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0.0, -s], [0.0, 1.0, 0.0], [s, 0.0, c]])


def _quad(*p) -> np.ndarray:
    return np.array(p, np.float64)


def _normal(pts: np.ndarray) -> np.ndarray:
    n = np.zeros(3)
    for i in range(len(pts)):
        n += np.cross(pts[i], pts[(i + 1) % len(pts)])
    ln = np.linalg.norm(n)
    return n / ln if ln > 1e-12 else np.array([0.0, 1.0, 0.0])


def _box(x0, x1, y0, y1, z0, z1) -> List[Face]:
    out = []
    for pts, n in (((x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)), (0, 1, 0)), \
                  (((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)), (0, -1, 0)), \
                  (((x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)), (0, 0, -1)), \
                  (((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), (0, 0, 1)), \
                  (((x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)), (-1, 0, 0)), \
                  (((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)), (1, 0, 0)):
        out.append((_quad(*pts), np.array(n, np.float64)))
    return out


def _ring(rx: float, rz: float, sides: int, y: float) -> np.ndarray:
    a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    return np.stack([rx * np.cos(a), np.full(sides, y), rz * np.sin(a)], 1)


def triangulate(outline: np.ndarray) -> List[Tuple[int, int, int]]:
    """Ear clipping of a simple polygon given as (n, 2) points (either winding).  Returns index triples."""
    p = np.asarray(outline, np.float64)
    n = len(p)
    if n < 3:
        return []
    area = 0.5 * sum(p[i, 0] * p[(i + 1) % n, 1] - p[(i + 1) % n, 0] * p[i, 1] for i in range(n))
    idx = list(range(n)) if area > 0 else list(range(n))[::-1]

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def inside(pt, a, b, c):
        return cross(a, b, pt) >= 0 and cross(b, c, pt) >= 0 and cross(c, a, pt) >= 0
    out = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        m = len(idx)
        for k in range(m):
            i0, i1, i2 = idx[(k - 1) % m], idx[k], idx[(k + 1) % m]
            a, b, c = p[i0], p[i1], p[i2]
            if cross(a, b, c) <= 1e-9:
                continue
            if any(inside(p[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            out.append((i0, i1, i2))
            idx.pop(k)
            break
        else:                                           # nothing clean left (a self-crossing outline): fan the rest
            break
    for k in range(1, len(idx) - 1):
        out.append((idx[0], idx[k], idx[k + 1]))
    return out


def prism(outline_xz: np.ndarray, y0: float, y1: float) -> List[Face]:
    """A solid with the outline (n, 2) (x, z) as base, from height y0 to y1."""
    o = np.asarray(outline_xz, np.float64)
    tris = triangulate(o)
    out = []
    for a, b, c in tris:
        top = np.array([[o[i, 0], y1, o[i, 1]] for i in (a, b, c)])
        n = _normal(top)
        if n[1] < 0:
            top = top[::-1]
        out.append((top, np.array([0.0, 1.0, 0.0])))
        bot = top.copy()
        bot[:, 1] = y0
        out.append((bot[::-1], np.array([0.0, -1.0, 0.0])))
    cen = o.mean(0)
    for i in range(len(o)):
        a, b = o[i], o[(i + 1) % len(o)]
        q = _quad((a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1]))
        e = b - a
        n = np.array([e[1], 0.0, -e[0]])
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            continue
        n /= ln
        # outward: away from the inside (test a point just next to the edge middle)
        mid = (a + b) / 2 + n[[0, 2]] * 0.5
        if _point_in(mid, o):
            n = -n
        out.append((q, n))
    return out


def _point_in(pt, poly) -> bool:
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-300) + x1:
            inside = not inside
    return inside


def _orient(pts: np.ndarray, want) -> Face:
    """A face with its normal turned towards ``want`` (the points reversed when needed)."""
    n = _normal(pts)
    if n @ np.asarray(want, np.float64) < 0:
        return pts[::-1].copy(), -n
    return pts, n


def _ellipse(rx: float, ry: float, a0: float, a1: float, n: int) -> np.ndarray:
    a = np.linspace(a0, a1, n)
    return np.stack([rx * np.cos(a), ry * np.sin(a)], 1)


def _hollow(outer: np.ndarray, inner: np.ndarray, s0: float, s1: float, to3, closed: bool = True) -> List[Face]:
    """A wall of thickness between the cross-section curves ``outer`` and ``inner`` ((n, 2), round the origin of the
    section) pulled from s0 to s1; ``to3(u, v, s)`` puts a section point in the shape's frame.  Open curves (a U) also get
    the two lips."""
    P = lambda q, s_: np.asarray(to3(q[0], q[1], s_), np.float64)
    axis = lambda s_: P((0.0, 0.0), s_)
    n = len(outer)
    out = []
    sm = (s0 + s1) / 2
    along = axis(s1) - axis(s0)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        for ring, sign in ((outer, 1.0), (inner, -1.0)):
            q = np.array([P(ring[i], s0), P(ring[j], s0), P(ring[j], s1), P(ring[i], s1)])
            out.append(_orient(q, sign * (q.mean(0) - axis(sm))))
        for s_, sign in ((s0, -1.0), (s1, 1.0)):
            q = np.array([P(outer[i], s_), P(outer[j], s_), P(inner[j], s_), P(inner[i], s_)])
            out.append(_orient(q, sign * along))
    if not closed:
        for k, kn in ((0, 1), (n - 1, n - 2)):
            q = np.array([P(outer[k], s0), P(inner[k], s0), P(inner[k], s1), P(outer[k], s1)])
            mid, nxt = (outer[k] + inner[k]) / 2, (outer[kn] + inner[kn]) / 2
            out.append(_orient(q, P(mid, sm) - P(nxt, sm)))
    return out


def _swap(faces_: List[Face], order) -> List[Face]:
    """Faces with their coordinates re-ordered (a prism made along y turned to lie along x or z)."""
    o = list(order)
    return [(p[:, o].copy(), n[o].copy()) for p, n in faces_]


def _extrude_x(profile_zy: np.ndarray, x0: float, x1: float) -> List[Face]:
    """The (z, y) profile pulled along x from x0 to x1."""
    return _swap(prism(np.asarray(profile_zy, np.float64), x0, x1), (1, 2, 0))


def _extrude_z(profile_xy: np.ndarray, z0: float, z1: float) -> List[Face]:
    """The (x, y) profile pulled along z from z0 to z1."""
    return _swap(prism(np.asarray(profile_xy, np.float64), z0, z1), (0, 2, 1))


def _surface(grid: np.ndarray, centre_of) -> List[Face]:
    """Quads of a (rows, cols, 3) grid of points closed round its columns, each turned away from ``centre_of(face)``;
    the quads with a corner twice (the poles) are triangles."""
    out = []
    r, c = grid.shape[:2]
    for i in range(r - 1):
        for j in range(c):
            jj = (j + 1) % c
            q = [grid[i, j], grid[i, jj], grid[i + 1, jj], grid[i + 1, j]]
            u = []
            for p_ in q:
                if not any(np.allclose(p_, v, atol=1e-6) for v in u):
                    u.append(p_)
            if len(u) < 3:
                continue
            f = np.array(u)
            out.append(_orient(f, f.mean(0) - centre_of(f)))
    return out


def _arch_dims(w, h, t):
    ow = max(10.0, w - 2 * t)
    top = max(10.0, min(t, h / 4))
    ry = max(5.0, min(ow / 2, h - top - 5.0))
    ys = max(0.0, h - top - ry)
    return ow, ow / 2, ry, ys


def local_faces(kind: str, size, sides: int = 16, steps: int = 8, thick: float = 20.0, terrain=None) -> List[Face]:
    if kind == "terrain":                               # terrain = {'seed', 'hills', 'bumps'}
        tp = terrain or {}
        return terrain_faces(size, sides, tp.get("seed", 1), tp.get("hills", 6), tp.get("bumps", ()))
    w, h, d = (max(float(v), 0.5) for v in size)
    t = max(1.0, float(thick))
    n = max(3, int(sides))
    if kind == "tube":                                  # standing, open at both ends
        t = min(t, w / 2 - 1.0, d / 2 - 1.0)
        a0, a1 = 0.0, 2 * math.pi * (1 - 1 / n)
        return _hollow(_ellipse(w / 2, d / 2, a0, a1, n), _ellipse(w / 2 - t, d / 2 - t, a0, a1, n), 0.0, h,
                       lambda u, v, s_: (u, s_, v))
    if kind == "pipe":                                  # lying along z, its bottom on the floor
        t = min(t, w / 2 - 1.0, h / 2 - 1.0)
        a0, a1 = 0.0, 2 * math.pi * (1 - 1 / n)
        return _hollow(_ellipse(w / 2, h / 2, a0, a1, n), _ellipse(w / 2 - t, h / 2 - t, a0, a1, n), -d / 2, d / 2,
                       lambda u, v, s_: (u, v + h / 2, s_))
    if kind == "half_pipe":                             # the lower half of a pipe along z: a U channel
        t = min(t, w / 2 - 1.0, h - 1.0)
        m = max(3, n // 2 + 1)
        return _hollow(_ellipse(w / 2, h, math.pi, 2 * math.pi, m), _ellipse(w / 2 - t, h - t, math.pi, 2 * math.pi, m),
                       -d / 2, d / 2, lambda u, v, s_: (u, v + h, s_), closed=False)
    if kind == "quarter_pipe":                          # rises along +z: flat at -d/2, upright at +d/2
        a = np.linspace(0.0, math.pi / 2, max(3, n // 2 + 1))
        prof = [(-d / 2 + d * math.sin(x), h * (1 - math.cos(x))) for x in a] + [(d / 2, 0.0)]
        return _extrude_x(np.array(prof), -w / 2, w / 2)
    if kind == "bridge":                                # an arched walkway along z, its ends on the floor
        zz = np.linspace(-d / 2, d / 2, max(5, n // 2 + 1))
        hb = max(1.0, h - t)
        top = [(z, t + hb * (1 - (2 * z / d) ** 2)) for z in zz]
        bot = [(z, hb * (1 - (2 * z / d) ** 2)) for z in zz[::-1]]
        return _extrude_x(np.array(top + bot), -w / 2, w / 2)
    if kind == "roof":                                  # a gable: a triangle along z
        return _extrude_z(np.array([(-w / 2, 0.0), (w / 2, 0.0), (0.0, h)]), -d / 2, d / 2)
    if kind == "arch":                                  # a wall (d thick) with a round-topped gate; pillars ``thick`` wide
        ow, rx, ry, ys = _arch_dims(w, h, t)
        arc = _ellipse(rx, ry, math.pi, 0.0, max(3, n // 2 + 1))
        prof = [(-w / 2, 0.0), (-ow / 2, 0.0)] + [(x, ys + y) for x, y in arc] + [(ow / 2, 0.0), (w / 2, 0.0), (w / 2, h),
                                                                                  (-w / 2, h)]
        return _extrude_z(np.array(prof), -d / 2, d / 2)
    if kind == "doorway":                               # a wall with a door (DOOR_W x DOOR_H, smaller in a small wall)
        dw, dh = min(DOOR_W, w - 20.0), min(DOOR_H, h - 10.0)
        prof = [(-w / 2, 0.0), (-dw / 2, 0.0), (-dw / 2, dh), (dw / 2, dh), (dw / 2, 0.0), (w / 2, 0.0), (w / 2, h), (-w / 2, h)]
        return _extrude_z(np.array(prof), -d / 2, d / 2)
    if kind == "room":                                  # four walls ``thick`` thick, a roof, a door at the front (-z)
        out = []
        for b in _room_parts(w, h, d, t):
            out += _box(*b)
        return out
    if kind in ("sphere", "dome"):
        cy = h / 2 if kind == "sphere" else 0.0
        ry = h / 2 if kind == "sphere" else h
        m = max(2, n // 2 if kind == "sphere" else n // 4)
        lat = np.linspace(-math.pi / 2 if kind == "sphere" else 0.0, math.pi / 2, m + 1)
        lon = np.linspace(0, 2 * math.pi, n, endpoint=False)
        g = np.array([[[w / 2 * math.cos(b) * math.cos(a), cy + ry * math.sin(b), d / 2 * math.cos(b) * math.sin(a)]
                       for a in lon] for b in lat])
        out = _surface(g, lambda f: np.array([0.0, cy, 0.0]))
        if kind == "dome":
            out.append((g[0][::-1].copy(), np.array([0.0, -1.0, 0.0])))
            if _normal(out[-1][0])[1] > 0:
                out[-1] = (g[0].copy(), np.array([0.0, -1.0, 0.0]))
        return out
    if kind == "ring":                                  # a ring lying on the floor (a tyre, a fountain's rim): h = its thickness
        r = min(h / 2, w / 4, d / 4)
        m = max(6, n // 2)
        lon = np.linspace(0, 2 * math.pi, n, endpoint=False)
        g = np.array([[[(w / 2 - r + r * math.cos(b)) * math.cos(a), r + r * math.sin(b), (d / 2 - r + r * math.cos(b)) * math.sin(a)]
                       for b in np.linspace(0, 2 * math.pi, m, endpoint=False)] for a in lon])
        g = np.concatenate([g, g[:1]], 0)               # rows round the ring (closed), columns round the tube

        def tube_centre(f):
            c = f.mean(0)
            a = math.atan2(c[2] / (d / 2 - r), c[0] / (w / 2 - r))
            return np.array([(w / 2 - r) * math.cos(a), r, (d / 2 - r) * math.sin(a)])
        return _surface(g, tube_centre)
    if kind == "star":                                  # ``sides`` points, raised h
        k = max(3, int(sides))
        a = np.linspace(0, 2 * math.pi, 2 * k, endpoint=False) + math.pi / 2
        rr = np.where(np.arange(2 * k) % 2 == 0, 1.0, 0.45)
        return prism(np.stack([w / 2 * rr * np.cos(a), d / 2 * rr * np.sin(a)], 1), 0.0, h)
    if kind == "podium":                                # ``steps`` blocks, each smaller than the one under it
        k = max(1, int(steps))
        out = []
        for i in range(k):
            f = 1.0 - 0.75 * i / k
            out += _box(-w / 2 * f, w / 2 * f, h * i / k, h * (i + 1) / k, -d / 2 * f, d / 2 * f)
        return out
    if kind == "spiral":                                # ``steps`` steps round a column ``thick`` in radius, one full turn
        k = max(3, int(steps))
        rc = min(max(5.0, t), min(w, d) / 2 - 20.0)
        out = prism(_ring(rc, rc, max(8, n // 2), 0.0)[:, [0, 2]], 0.0, h)
        for i in range(k):
            a0, a1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
            arc = np.linspace(a0, a1, 4)
            outline = [(rc * 0.9 * math.cos(a0), rc * 0.9 * math.sin(a0))]
            outline += [(w / 2 * math.cos(x), d / 2 * math.sin(x)) for x in arc]
            outline += [(rc * 0.9 * math.cos(a1), rc * 0.9 * math.sin(a1))]
            out += prism(np.array(outline), h * i / k, h * (i + 1) / k)
        return out
    if kind in ("box", "wall"):
        return _box(-w / 2, w / 2, 0.0, h, -d / 2, d / 2)
    if kind in ("cylinder", "disc"):
        n = max(3, int(sides))
        return prism(_ring(w / 2, d / 2, n, 0.0)[:, [0, 2]], 0.0, h)
    if kind == "cone":
        n = max(3, int(sides))
        base = _ring(w / 2, d / 2, n, 0.0)
        apex = np.array([0.0, h, 0.0])
        out = [(base[::-1].copy(), np.array([0.0, -1.0, 0.0]))]
        for i in range(n):
            tri = np.array([base[i], apex, base[(i + 1) % n]])
            nn = _normal(tri)
            if nn @ ((base[i] + base[(i + 1) % n]) / 2 - [0, 0, 0]) < 0:
                tri = tri[::-1]
                nn = -nn
            out.append((tri, nn))
        return out
    if kind == "pyramid":
        b = np.array([[-w / 2, 0, -d / 2], [w / 2, 0, -d / 2], [w / 2, 0, d / 2], [-w / 2, 0, d / 2]], np.float64)
        apex = np.array([0.0, h, 0.0])
        out = [(b.copy(), np.array([0.0, -1.0, 0.0]))]
        for i in range(4):
            tri = np.array([b[i], apex, b[(i + 1) % 4]])
            nn = _normal(tri)
            mid = (b[i] + b[(i + 1) % 4]) / 2
            if nn @ mid < 0:
                tri, nn = tri[::-1], -nn
            out.append((tri, nn))
        return out
    if kind == "ramp":                                  # rises along +z: from the floor at -d/2 to h at +d/2
        z0, z1, x0, x1 = -d / 2, d / 2, -w / 2, w / 2
        slope = _quad((x0, 0, z0), (x0, h, z1), (x1, h, z1), (x1, 0, z0))
        out = [(slope, _normal(slope) if _normal(slope)[1] > 0 else -_normal(slope)),
               (_quad((x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)), np.array([0.0, -1.0, 0.0])),
               (_quad((x0, 0, z1), (x1, 0, z1), (x1, h, z1), (x0, h, z1)), np.array([0.0, 0.0, 1.0])),
               (np.array([[x0, 0, z0], [x0, 0, z1], [x0, h, z1]], np.float64), np.array([-1.0, 0.0, 0.0])),
               (np.array([[x1, 0, z0], [x1, h, z1], [x1, 0, z1]], np.float64), np.array([1.0, 0.0, 0.0]))]
        return out
    if kind == "stairs":                                # ``steps`` boxes rising along +z
        n = max(1, int(steps))
        out = []
        for k in range(n):
            za = -d / 2 + d * k / n
            out += _box(-w / 2, w / 2, 0.0, h * (k + 1) / n, za, d / 2 if k == n - 1 else -d / 2 + d * (k + 1) / n)
        return out
    raise ValueError(f"unknown shape {kind}")


# ------------------------------------------------------------------------------------------------ terrain
TERRAIN_BORDER = 0.12      # this part of each side stays flat at height 0 (it meets the floor around it)


def terrain_heights(size, res: int = 32, seed: int = 1, hills: int = 6, bumps=()) -> tuple:
    """(xs, zs, Y) of a ground with hills: a (res+1) x (res+1) grid over the shape (x across, z along), its height Y:
    ``hills`` round hills placed by ``seed`` (the highest one ``size[1]`` high, 0 = flat), plus ``bumps`` =
    [(x, z, height, radius)] in the shape's own frame (height < 0: a hollow).  The border stays at 0."""
    w, h, d = (max(float(v), 1.0) for v in size)
    n = max(2, min(int(res), 160))
    xs = np.linspace(-w / 2, w / 2, n + 1)
    zs = np.linspace(-d / 2, d / 2, n + 1)
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    Y = np.zeros_like(X)
    rng = np.random.default_rng(int(seed))
    for _ in range(max(0, int(hills))):
        cx, cz = rng.uniform(-0.35, 0.35) * w, rng.uniform(-0.35, 0.35) * d
        r = rng.uniform(0.12, 0.3) * min(w, d)
        Y += rng.uniform(0.35, 1.0) * np.exp(-((X - cx) ** 2 + (Z - cz) ** 2) / (r * r))
    if hills and Y.max() > 1e-9:
        Y *= h / Y.max()
    for b in bumps or ():
        bx, bz, bh, br = (float(v) for v in b)
        Y += bh * np.exp(-((X - bx) ** 2 + (Z - bz) ** 2) / max(br * br, 1.0))
    fx = np.clip((w / 2 - np.abs(X)) / (TERRAIN_BORDER * w), 0.0, 1.0)
    fz = np.clip((d / 2 - np.abs(Z)) / (TERRAIN_BORDER * d), 0.0, 1.0)
    f = fx * fz
    Y *= f * f * (3 - 2 * f)                              # smooth to 0 at the border
    return xs, zs, Y


def terrain_faces(size, res: int = 32, seed: int = 1, hills: int = 6, bumps=()) -> List[Face]:
    """The ground: two triangles per grid cell (normals up), its four sides down to the bottom and the bottom."""
    xs, zs, Y = terrain_heights(size, res, seed, hills, bumps)
    n = len(xs) - 1
    bottom = min(0.0, float(Y.min())) - 20.0
    P = lambda i, j: np.array([xs[i], Y[i, j], zs[j]])
    out = []
    for i in range(n):
        for j in range(n):
            a, b, c, e = P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)
            for tri in ((a, b, c), (a, c, e)):
                f = np.array(tri)
                out.append(_orient(f, (0.0, 1.0, 0.0)))
    for edge in ([(i, 0) for i in range(n + 1)], [(n, j) for j in range(n + 1)],
                 [(i, n) for i in range(n, -1, -1)], [(0, j) for j in range(n, -1, -1)]):
        for (i0, j0), (i1, j1) in zip(edge[:-1], edge[1:]):
            p0, p1 = P(i0, j0), P(i1, j1)
            q = np.array([p0, p1, [p1[0], bottom, p1[2]], [p0[0], bottom, p0[2]]])
            mid = q.mean(0)
            out.append(_orient(q, (mid[0], 0.0, mid[2])))
    w, d = xs[-1] - xs[0], zs[-1] - zs[0]
    out += [(np.array([[-w / 2, bottom, -d / 2], [w / 2, bottom, -d / 2], [w / 2, bottom, d / 2], [-w / 2, bottom, d / 2]]),
             np.array([0.0, -1.0, 0.0]))]
    return out


def terrain_height_at(size, x: float, z: float, res: int = 32, seed: int = 1, hills: int = 6, bumps=()) -> float:
    """The ground's height at (x, z) of its own frame (bilinear in the grid)."""
    xs, zs, Y = terrain_heights(size, res, seed, hills, bumps)
    fi = np.interp(x, xs, np.arange(len(xs)))
    fj = np.interp(z, zs, np.arange(len(zs)))
    i0, j0 = min(int(fi), len(xs) - 2), min(int(fj), len(zs) - 2)
    u, v = fi - i0, fj - j0
    return float(Y[i0, j0] * (1 - u) * (1 - v) + Y[i0 + 1, j0] * u * (1 - v) + Y[i0, j0 + 1] * (1 - u) * v
                 + Y[i0 + 1, j0 + 1] * u * v)


def _room_parts(w, h, d, t):
    """The boxes (x0, x1, y0, y1, z0, z1) a room is made of: walls, the front one split round the door, the roof."""
    t = min(t, w / 4, d / 4, h / 4)
    dw, dh = min(DOOR_W, w - 2 * t - 20.0), min(DOOR_H, h - t - 10.0)
    yw = h - t
    return [(-w / 2, -w / 2 + t, 0.0, yw, -d / 2, d / 2), (w / 2 - t, w / 2, 0.0, yw, -d / 2, d / 2),
            (-w / 2 + t, w / 2 - t, 0.0, yw, d / 2 - t, d / 2),
            (-w / 2 + t, -dw / 2, 0.0, yw, -d / 2, -d / 2 + t), (dw / 2, w / 2 - t, 0.0, yw, -d / 2, -d / 2 + t),
            (-dw / 2, dw / 2, dh, yw, -d / 2, -d / 2 + t),
            (-w / 2, w / 2, yw, h, -d / 2, d / 2)]


def local_boxes(kind: str, size, sides: int = 16, steps: int = 8, thick: float = 20.0):
    """Collision boxes [(centre, half, axes)] of a hollow shape in its own frame, leaving the hollow free (the gate of an
    arch, the door of a room, the inside of a tube); None for the shapes whose boxes are fitted to the mesh."""
    w, h, d = (max(float(v), 0.5) for v in size)
    t = max(1.0, float(thick))
    I = np.eye(3)
    box = lambda x0, x1, y0, y1, z0, z1: (np.array([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]),
                                          np.array([(x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2]), I)
    if kind == "room":
        return [box(*b) for b in _room_parts(w, h, d, t)]
    if kind == "doorway":
        dw, dh = min(DOOR_W, w - 20.0), min(DOOR_H, h - 10.0)
        return [box(-w / 2, -dw / 2, 0, h, -d / 2, d / 2), box(dw / 2, w / 2, 0, h, -d / 2, d / 2),
                box(-dw / 2, dw / 2, dh, h, -d / 2, d / 2)]
    if kind == "arch":
        ow, rx, ry, ys = _arch_dims(w, h, t)
        out = [box(-w / 2, -ow / 2, 0, h, -d / 2, d / 2), box(ow / 2, w / 2, 0, h, -d / 2, d / 2)]
        k = max(4, int(sides) // 2)
        for i in range(k):                              # over the gate: slices down to the arc at their outer edge
            xa, xb = -rx + 2 * rx * i / k, -rx + 2 * rx * (i + 1) / k
            e = min(1.0, max(abs(xa), abs(xb)) / rx)
            y = ys + ry * math.sqrt(max(0.0, 1 - e * e))
            if y < h - 1.0:
                out.append(box(xa, xb, y, h, -d / 2, d / 2))
        return out
    if kind == "tube":                                  # one thin upright box per side of the ring
        t = min(t, w / 2 - 1.0, d / 2 - 1.0)
        n = max(3, int(sides))
        mid = _ellipse(w / 2 - t / 2, d / 2 - t / 2, 0.0, 2 * math.pi * (1 - 1 / n), n)
        out = []
        for i in range(n):
            a, b = mid[i], mid[(i + 1) % n]
            e = b - a
            L = float(np.hypot(*e))
            x = np.array([e[0] / L, 0.0, e[1] / L])
            ax = np.array([x, [0.0, 1.0, 0.0], [-x[2], 0.0, x[0]]])
            out.append((np.array([(a[0] + b[0]) / 2, h / 2, (a[1] + b[1]) / 2]), np.array([L / 2 + 1.0, h / 2, t / 2]), ax))
        return out
    return None


# ------------------------------------------------------------------------------------------------ handrails
RAIL_KINDS = ("stairs", "ramp", "bridge", "spiral")
RAIL_TOP = 90.0            # the handrail's top over the steps / the walkway
RAIL_POST = 150.0          # at most this far between two posts
RAIL_W = 6.0               # the handrail and the posts: 6 cm thick
RAIL_BOX_STEP = 15.0       # collision: a box every 15 cm along a slope (the game's boxes only turn about the vertical)


def _hexa(c: np.ndarray) -> List[Face]:
    """The 6 faces of a hexahedron from its 8 corners (0-3 one end, 4-7 the other, in the same order), turned out."""
    mid = c.mean(0)
    quads = ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
    return [_orient(c[list(q)].copy(), c[list(q)].mean(0) - mid) for q in quads]


def _bar(a, b, w: float, hgt: float) -> List[Face]:
    """A bar from a to b (its top edge's middle line), ``w`` wide across, ``hgt`` high, its sides upright."""
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    e = b - a
    side = np.array([-e[2], 0.0, e[0]])
    side = side / max(np.linalg.norm(side), 1e-9) * (w / 2)
    dn = np.array([0.0, hgt, 0.0])
    c = np.array([a - side, a + side, a + side - dn, a - side - dn, b - side, b + side, b + side - dn, b - side - dn])
    return _hexa(c)


def _rail_paths(kind: str, size, steps: int, thick: float = 20.0):
    """The handrails' paths: lists of (point on the walking surface under the rail) per side, along the shape."""
    w, h, d = (max(float(v), 0.5) for v in size)
    n = max(1, int(steps))
    inset = RAIL_W / 2 + 1.0
    if kind in ("stairs", "ramp", "bridge"):
        if kind == "bridge":
            zz = np.linspace(-d / 2, d / 2, 17)
            t = max(1.0, float(thick))
            surf = lambda z: t + max(1.0, h - t) * (1 - (2 * z / d) ** 2)
        elif kind == "ramp":
            zz = np.linspace(-d / 2, d / 2, 2)
            surf = lambda z: h * (z + d / 2) / d
        else:                                             # through the front edges of the steps
            zz = np.linspace(-d / 2, d / 2 - d / n, 2) if n > 1 else np.array([-d / 2, d / 2])
            surf = lambda z: min(h, h * (z + d / 2) / d + h / n)
        return [[np.array([x, surf(z), z]) for z in zz] for x in (-w / 2 + inset, w / 2 - inset)]
    if kind == "spiral":                                  # round the outside of the steps, one full turn
        k = max(3, n)
        a = np.linspace(0.0, 2 * math.pi, 4 * k + 1)
        rx, rz = w / 2 - inset, d / 2 - inset
        return [[np.array([rx * math.cos(x), min(h, h * x / (2 * math.pi) + h / k), rz * math.sin(x)]) for x in a]]
    return []


def rail_faces(kind: str, size, steps: int = 8, thick: float = 20.0) -> List[Face]:
    """Handrails of a stair, ramp, arched bridge or spiral staircase: a rail RAIL_TOP over the walking surface on
    posts at most RAIL_POST apart (both sides; the spiral: its outside)."""
    out = []
    for path in _rail_paths(kind, size, steps, thick):
        top = [p + [0.0, RAIL_TOP, 0.0] for p in path]
        for a, b in zip(top[:-1], top[1:]):
            out += _bar(a, b, RAIL_W, RAIL_W)
        L = np.cumsum([0.0] + [float(np.linalg.norm((b - a)[[0, 2]])) for a, b in zip(path[:-1], path[1:])])
        k = max(1, int(math.ceil(L[-1] / RAIL_POST)))
        for s_ in np.linspace(0.0, L[-1], k + 1):
            i = min(int(np.searchsorted(L, s_, side="right")) - 1, len(path) - 2)
            f = 0.0 if L[i + 1] <= L[i] else (s_ - L[i]) / (L[i + 1] - L[i])
            p = path[i] + (path[i + 1] - path[i]) * f
            x0, z0 = p[0] - RAIL_W / 2, p[2] - RAIL_W / 2
            out += _box(x0, x0 + RAIL_W, p[1] - 1.0, p[1] + RAIL_TOP - RAIL_W / 2, z0, z0 + RAIL_W)
    return out


def rail_boxes(kind: str, size, steps: int = 8, thick: float = 20.0):
    """Collision of the handrails: short boxes along each rail (every RAIL_BOX_STEP on a slope), each from the walking
    surface to the rail's top, turned along the rail - only as high as the rail one sees."""
    out = []
    for path in _rail_paths(kind, size, steps, thick):
        for a, b in zip(path[:-1], path[1:]):
            e = b - a
            L = float(np.hypot(e[0], e[2]))
            if L < 1e-6:
                continue
            m = 1 if abs(e[1]) < 1.0 else max(1, int(math.ceil(L / RAIL_BOX_STEP)))
            x = np.array([e[0] / L, 0.0, e[2] / L])
            ax = np.array([x, [0.0, 1.0, 0.0], [-x[2], 0.0, x[0]]])
            for j in range(m):
                pa, pb = a + e * j / m, a + e * (j + 1) / m
                lo = min(pa[1], pb[1]) - 5.0
                hi = (pa[1] + pb[1]) / 2 + RAIL_TOP
                c = (pa + pb) / 2
                out.append((np.array([c[0], (lo + hi) / 2, c[2]]), np.array([L / m / 2 + 0.5, (hi - lo) / 2, RAIL_W / 2 + 2.0]),
                            ax))
    return out


def place_boxes(bx, at, yaw: float = 0.0):
    """Boxes of a shape's own frame put at ``at`` and turned ``yaw`` like its faces."""
    R = _rot_y(yaw)
    t = np.asarray(at, np.float64)
    return [(np.asarray(c) @ R + t, np.asarray(hf), np.asarray(ax) @ R) for c, hf, ax in bx]


def boxes(kind: str, size, at, yaw: float = 0.0, sides: int = 16, steps: int = 8, thick: float = 20.0):
    """local_boxes put at ``at`` and turned ``yaw`` like the faces; None when the boxes are to be fitted to the mesh."""
    bx = local_boxes(kind, size, sides, steps, thick)
    if bx is None:
        return None
    R = _rot_y(yaw)
    t = np.asarray(at, np.float64)
    return [(c @ R + t, hf, ax @ R) for c, hf, ax in bx]


def place(faces: List[Face], at, yaw: float = 0.0) -> List[Face]:
    R = _rot_y(yaw)
    t = np.asarray(at, np.float64)
    return [(p @ R + t, n @ R) for p, n in faces]


def faces(kind: str, size, at, yaw: float = 0.0, sides: int = 16, steps: int = 8, thick: float = 20.0,
          terrain=None) -> List[Face]:
    return place(local_faces(kind, size, sides, steps, thick, terrain), at, yaw)


def from_points(kind: str, points: Sequence, height: float, sides: int = 24) -> List[Face]:
    """A shape drawn by points (engine): see the module text.  The base stands on the lowest point."""
    pts = [np.asarray(p, np.float64) for p in points]
    if kind == "polygon":
        if len(pts) < 3:
            raise ValueError("mark at least three points for the outline")
        y0 = min(p[1] for p in pts)
        o = np.array([[p[0], p[2]] for p in pts])
        return prism(o, y0, y0 + float(height))
    if len(pts) < 2:
        raise ValueError("mark two points")
    a, b = pts[0], pts[1]
    y0 = min(a[1], b[1])
    if kind == "rect":
        x0, x1 = sorted((a[0], b[0]))
        z0, z1 = sorted((a[2], b[2]))
        if x1 - x0 < 1 or z1 - z0 < 1:
            raise ValueError("the two corners must not be in a line")
        return _box(x0, x1, y0, y0 + float(height), z0, z1)
    if kind == "circle":
        r = float(np.hypot(*(b - a)[[0, 2]]))
        if r < 1:
            raise ValueError("the edge point is on the centre")
        ring = _ring(r, r, max(3, int(sides)), 0.0)[:, [0, 2]] + a[[0, 2]]
        return prism(ring, a[1] if True else y0, a[1] + float(height))
    raise ValueError(f"unknown shape {kind}")


def triangles(faces_: List[Face]) -> np.ndarray:
    """(n, 3, 3) triangles of the faces (fans)."""
    out = []
    for p, _n in faces_:
        for k in range(1, len(p) - 1):
            out.append([p[0], p[k], p[k + 1]])
    return np.asarray(out, np.float64).reshape(-1, 3, 3)


def edges(faces_: List[Face]) -> np.ndarray:
    """(n, 2, 3) outline segments of the faces (for a wire preview)."""
    out = []
    for p, _n in faces_:
        for k in range(len(p)):
            out.append([p[k], p[(k + 1) % len(p)]])
    return np.asarray(out, np.float64).reshape(-1, 2, 3)
