"""Holes in the map: a door or a window through a wall, a pothole / pit or a hatch in a floor.

The hole is an outline (rectangle, ellipse, or either with a ragged edge) laid on the surface one looks at (its point
``o`` and normal ``n``).  What lies on that surface - and, for a hole that goes through, on the back of the wall or
under the floor slab - is cut away: the triangles of the static meshes (all their levels of detail), the faces of the
height map (.hm) and the collision boxes.  Then the hole gets its own sides: the jambs of a door through the wall, or
the walls and the bottom of a pit, as a new mesh with its floor / wall faces.

Everything is in engine coordinates (static meshes are stored in world space).  Pure geometry, no editor state."""
from __future__ import annotations

import math
from typing import List, Optional, Tuple

import numpy as np

EPS = 1e-7
THROUGH_SEARCH = 120.0     # a hole through: the back of the wall / the underside of the slab is looked for this deep
SLAB_TOL = 3.0             # what is this near the surface's plane (in front of it) counts as the surface
PARALLEL = 0.7             # |cos| between a triangle's normal and the surface's: the triangle lies on the surface


# ------------------------------------------------------------------------------------------- the outline
def frame(n) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(u, v, n) of the surface: on a floor u = x and v = z; on a wall u is level and v goes up."""
    n = np.asarray(n, np.float64)
    n = n / max(np.linalg.norm(n), 1e-12)
    if abs(n[1]) > 0.7:
        u = np.array([1.0, 0.0, 0.0]) - n * n[0]
    else:
        u = np.cross(np.array([0.0, 1.0, 0.0]), n)
    u /= max(np.linalg.norm(u), 1e-12)
    v = np.cross(n, u)
    v /= max(np.linalg.norm(v), 1e-12)
    return u, v, n


SHAPES = ("rect", "round", "arch", "semicircle", "octagon", "hexagon", "triangle", "diamond")


def _regular(k: int, w: float, h: float, turn: float) -> np.ndarray:
    a = turn + np.arange(k) * 2 * math.pi / k
    p = np.stack([np.cos(a), np.sin(a)], 1)
    p = p / np.abs(p).max(0)                          # stretched to fill w x h
    return p * [w / 2, h / 2]


def move_on_surface(p, n, ox: float, oz: float, snap: float = 0.0) -> np.ndarray:
    """The point ``p`` of a surface (normal ``n``) moved: on a floor / a ceiling by ``ox`` along the map's X and ``oz``
    along its Z; on a wall ``ox`` sideways along it and ``oz`` up.  ``snap`` (cm, 0 = off): its centre then goes to
    the nearest point of a grid that size (holes in a row line up)."""
    p = np.asarray(p, np.float64).copy()
    n = np.asarray(n, np.float64)
    if abs(n[1]) >= 0.7:
        p[0] += ox
        p[2] += oz
        if snap > 0.5:
            p[0] = round(p[0] / snap) * snap
            p[2] = round(p[2] / snap) * snap
    else:
        u, v, _n = frame(n)
        p += ox * u + oz * v
        if snap > 0.5:
            s = float(p @ u)
            p += (round(s / snap) * snap - s) * u
            p[1] = round(p[1] / snap) * snap
    return p


def outline(shape: str, w: float, h: float, sides: int = 24, ragged: float = 0.0, seed: int = 1) -> np.ndarray:
    """The hole's outline (k, 2) round (0, 0), counter-clockwise, ``w`` wide and ``h`` high: 'rect', 'round' (an
    ellipse), 'arch' (straight sides, a round top: an arched door or window), 'semicircle' (a flat bottom, a round top),
    'octagon', 'hexagon', 'triangle' (its point up), 'diamond'.  ``ragged`` (0 .. 0.35): the edge goes in and out by up
    to that part of the size, like broken asphalt."""
    w, h = max(float(w), 2.0), max(float(h), 2.0)
    k = max(6, int(sides))
    poly = None
    if shape == "round":
        a = np.linspace(0, 2 * math.pi, k, endpoint=False)
        pts = np.stack([w / 2 * np.cos(a), h / 2 * np.sin(a)], 1)
    elif shape == "arch":
        r = min(w / 2, h)
        straight = h - r
        a = np.linspace(0, math.pi, max(4, k // 2) + 1)
        top = np.stack([w / 2 * np.cos(a), -h / 2 + straight + r * np.sin(a)], 1)
        pts = np.concatenate([[(-w / 2, -h / 2), (w / 2, -h / 2)], top if straight > 1e-6 else top[1:-1]])
    elif shape == "semicircle":
        a = np.linspace(0, math.pi, max(4, k // 2) + 1)
        pts = np.stack([w / 2 * np.cos(a), -h / 2 + h * np.sin(a)], 1)
    elif shape == "octagon":
        poly = _regular(8, w, h, math.pi / 8)
    elif shape == "hexagon":
        poly = _regular(6, w, h, 0.0)
    elif shape == "triangle":
        poly = np.array([(-w / 2, -h / 2), (w / 2, -h / 2), (0.0, h / 2)])
    elif shape == "diamond":
        poly = np.array([(0.0, -h / 2), (w / 2, 0.0), (0.0, h / 2), (-w / 2, 0.0)])
    else:
        poly = np.array([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], np.float64)
    if poly is not None:
        pts = poly
        if ragged > 0:                                    # more points along the sides, to move them
            m = max(2, k // len(poly))
            pts = np.concatenate([poly[i] + (poly[(i + 1) % len(poly)] - poly[i]) * np.linspace(0, 1, m, endpoint=False)[:, None]
                                  for i in range(len(poly))])
    pts = np.asarray(pts, np.float64)
    rg = min(max(float(ragged), 0.0), 0.35)
    if rg > 0:
        rng = np.random.default_rng(int(seed))
        f = 1.0 + rg * rng.uniform(-1.0, 1.0, len(pts))
        f = (f + np.roll(f, 1) + np.roll(f, -1)) / 3.0     # a little smoother: chips, not spikes
        pts = pts * f[:, None]
    if _area(pts) < 0:
        pts = pts[::-1].copy()
    return pts


def _area(p) -> float:
    p = np.asarray(p, np.float64)
    return 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))


def _convex(p) -> bool:
    n = len(p)
    for i in range(n):
        a, b, c = p[i], p[(i + 1) % n], p[(i + 2) % n]
        if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) < -1e-9:
            return False
    return True


def convex_pieces(p) -> List[np.ndarray]:
    """The outline as convex pieces (itself if convex; else a fan of triangles from its middle: it is star-shaped)."""
    p = np.asarray(p, np.float64)
    if _convex(p):
        return [p]
    c = np.zeros(2)
    return [np.array([c, p[i], p[(i + 1) % len(p)]]) for i in range(len(p))]


def _clip(poly: np.ndarray, a, b, left: bool) -> np.ndarray:
    """The part of ``poly`` on the left (or right) of the line a -> b (Sutherland-Hodgman)."""
    if len(poly) == 0:
        return poly
    ex, ey = b[0] - a[0], b[1] - a[1]
    s = ex * (poly[:, 1] - a[1]) - ey * (poly[:, 0] - a[0])
    if not left:
        s = -s
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        sp, sq = s[i], s[(i + 1) % n]
        if sp >= 0:
            out.append(p)
        if (sp >= 0) != (sq >= 0):
            t = sp / (sp - sq)
            out.append(p + (q - p) * t)
    return np.array(out) if len(out) >= 3 else np.zeros((0, 2))


def subtract_convex(poly: np.ndarray, cutter: np.ndarray) -> List[np.ndarray]:
    """``poly`` (convex) minus ``cutter`` (convex, counter-clockwise) as convex pieces."""
    pieces, rest = [], np.asarray(poly, np.float64)
    for i in range(len(cutter)):
        a, b = cutter[i], cutter[(i + 1) % len(cutter)]
        out = _clip(rest, a, b, False)
        if len(out) and abs(_area(out)) > 1e-3:
            pieces.append(out)
        rest = _clip(rest, a, b, True)
        if not len(rest) or abs(_area(rest)) < 1e-6:
            return pieces
    return pieces                                         # what is left of ``rest`` is inside: the hole


def subtract(poly, cutters) -> List[np.ndarray]:
    pieces = [np.asarray(poly, np.float64)]
    for c in cutters:
        nxt = []
        for p in pieces:
            nxt += subtract_convex(p, c)
        pieces = nxt
        if not pieces:
            break
    return pieces


def _overlaps(poly2, lo, hi) -> bool:
    return not (poly2[:, 0].max() < lo[0] or poly2[:, 0].min() > hi[0] or poly2[:, 1].max() < lo[1]
                or poly2[:, 1].min() > hi[1])


class Hole:
    """The hole: outline ``pts`` (k, 2) on the plane through ``o`` with normal ``n``; ``back``: how deep behind the
    surface it cuts (the wall's thickness for a hole through; ~0 for a pit, whose own walls go ``depth`` down)."""

    def __init__(self, o, n, pts, back: float):
        self.o = np.asarray(o, np.float64)
        self.u, self.v, self.n = frame(n)
        self.pts = np.asarray(pts, np.float64)
        self.pieces = convex_pieces(self.pts)
        self.back = float(back)
        self.lo, self.hi = self.pts.min(0) - 1.0, self.pts.max(0) + 1.0

    def to2(self, p) -> np.ndarray:
        q = np.asarray(p, np.float64) - self.o
        return np.stack([q @ self.u, q @ self.v], -1)

    def depth_of(self, p) -> np.ndarray:
        return (np.asarray(p, np.float64) - self.o) @ self.n

    def to3(self, q, s: float = 0.0) -> np.ndarray:
        q = np.asarray(q, np.float64)
        return self.o + q[..., :1] * self.u + q[..., 1:2] * self.v + s * self.n

    def in_slab(self, d) -> np.ndarray:
        return (d <= SLAB_TOL) & (d >= -self.back - SLAB_TOL)

    def inside(self, q) -> bool:
        """Is the 2D point inside the outline?"""
        from .crop import points_in_polygon
        return bool(points_in_polygon(np.asarray(q, np.float64).reshape(1, 2), self.pts)[0])


# ------------------------------------------------------------------------------------------- meshes
def _bary(p2, tri2):
    a, b, c = tri2
    v0, v1, v2 = b - a, c - a, p2 - a
    d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
    d20, d21 = v2 @ v0, v2 @ v1
    den = d00 * d11 - d01 * d01
    if abs(den) < 1e-12:
        return None
    vv = (d11 * d20 - d01 * d21) / den
    ww = (d00 * d21 - d01 * d20) / den
    return np.array([1 - vv - ww, vv, ww])


def cut_submesh(sm, hole: Hole) -> Tuple[int, int, List[float]]:
    """Cut the hole out of one submesh.  Returns (triangles touched, triangles after, depths of the triangles facing
    away from the surface that the hole crosses = the back of the wall / the underside of the slab)."""
    if sm.vertices is None or len(sm.vertices) == 0 or len(sm.indices) < 3:
        return 0, 0, []
    idx = np.asarray(sm.indices, np.int64).reshape(-1, 3)
    idx = idx[(idx < len(sm.vertices)).all(1)]
    pos = sm.vertices["pos"].astype(np.float64)
    P = pos[idx]                                          # (t, 3, 3)
    e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    nt = np.cross(e1, e2)
    ln = np.linalg.norm(nt, axis=1)
    ok = ln > 1e-9
    nt[ok] /= ln[ok, None]
    cosn = nt @ hole.n
    d = hole.depth_of(P.reshape(-1, 3)).reshape(-1, 3)
    q = hole.to2(P.reshape(-1, 3)).reshape(-1, 3, 2)
    cand = ok & (np.abs(cosn) > PARALLEL) & hole.in_slab(d).all(1)
    cand &= ~((q[:, :, 0].max(1) < hole.lo[0]) | (q[:, :, 0].min(1) > hole.hi[0])
              | (q[:, :, 1].max(1) < hole.lo[1]) | (q[:, :, 1].min(1) > hole.hi[1]))
    if not cand.any():
        return 0, len(idx), []
    backs = []
    new_v, new_t = [], []
    nv0 = len(sm.vertices)
    keep = np.ones(len(idx), bool)
    touched = 0
    for k in np.where(cand)[0]:
        tri2 = q[k]
        pieces = subtract(tri2, hole.pieces)
        whole = len(pieces) == 1 and abs(abs(_area(pieces[0])) - abs(_area(tri2))) < 1e-3
        if whole:
            continue
        touched += 1
        keep[k] = False
        if cosn[k] < 0:
            backs.append(float(d[k].mean()))
        src = sm.vertices[idx[k]]
        sgn = np.sign(_area(tri2)) or 1.0
        for pc in pieces:
            if np.sign(_area(pc)) != sgn:
                pc = pc[::-1]
            base = nv0 + len(new_v)
            for p2 in pc:
                bc = _bary(p2, tri2)
                if bc is None:
                    bc = np.array([1.0, 0.0, 0.0])
                rec = src[0].copy()
                for name in src.dtype.names:
                    val = (bc[:, None] * src[name].astype(np.float64)).sum(0) if src[name].ndim > 1 else (bc * src[name]).sum()
                    rec[name] = val
                new_v.append(rec)
            for i in range(1, len(pc) - 1):
                a_, b_, c_ = pc[0], pc[i], pc[i + 1]
                if abs((b_[0] - a_[0]) * (c_[1] - a_[1]) - (b_[1] - a_[1]) * (c_[0] - a_[0])) < 1e-4:
                    continue                              # (corners in a row: no triangle)
                new_t.append((base, base + i, base + i + 1))
    if touched == 0:
        return 0, len(idx), []
    verts = np.concatenate([sm.vertices, np.array(new_v, dtype=sm.vertices.dtype)]) if new_v else sm.vertices
    tris = np.concatenate([idx[keep], np.array(new_t, np.int64).reshape(-1, 3)])
    used, inv = np.unique(tris, return_inverse=True)
    if len(used) > 65535:
        raise ValueError("the cut needs more corners than a piece of mesh can hold (65535): make the hole smaller")
    sm.vertices = verts[used]
    sm.indices = inv.reshape(-1).astype(sm.indices.dtype if hasattr(sm.indices, "dtype") else np.uint16)
    return touched, len(tris), backs


def cut_meshes(opt, hole: Hole, meshes=None) -> dict:
    """Cut every static mesh (or those of ``meshes``: indices) in all its levels of detail.
    {'meshes': [indices cut], 'triangles': touched, 'backs': depths found}."""
    from . import crop
    from .facepaint import _renumber, _was_cumulative
    out = {"meshes": [], "triangles": 0, "backs": []}
    rng = range(len(opt.meshes)) if meshes is None else meshes
    big = float(np.abs(hole.pts).max()) + 50.0
    for mi in rng:
        me = opt.meshes[mi]
        if not me.lods:
            continue
        lo, hi = crop.mesh_bounds(me)
        c = np.clip(hole.o, lo, hi)                       # quick reject: the mesh is far from the hole
        if np.linalg.norm(c - hole.o) > big + hole.back + 10.0:
            continue
        n = 0
        for li, lod in enumerate(me.lods):
            for part in lod.parts:
                cum = _was_cumulative(part)
                for sm in part.submeshes:
                    t, _after, backs = cut_submesh(sm, hole)
                    n += t
                    if li == 0:
                        out["backs"] += backs
                if cum:
                    _renumber(part)
        if n:
            out["meshes"].append(mi)
            out["triangles"] += n
    return out


# ------------------------------------------------------------------------------------------- the hole's own sides
def side_faces(hole: Hole, s0: float, s1: float, bottom: bool) -> List[tuple]:
    """Faces [(points, normal)] lining the hole from depth s0 to s1 behind the surface (s1 > s0 >= 0): one quad per edge
    of the outline facing into the hole, and (``bottom``) the bottom at s1 facing out of it."""
    pts = hole.pts
    out = []
    k = len(pts)
    for i in range(k):
        a, b = pts[i], pts[(i + 1) % k]
        e = b - a
        if np.hypot(*e) < 1e-6:
            continue
        inward2 = np.array([-e[1], e[0]]) / np.hypot(*e)     # counter-clockwise outline: the left side is inside
        nn = inward2[0] * hole.u + inward2[1] * hole.v
        quad = np.array([hole.to3(a, -s0), hole.to3(b, -s0), hole.to3(b, -s1), hole.to3(a, -s1)])
        out.append((quad, nn))
    if bottom:
        c = hole.to3(np.zeros(2), -s1)
        for i in range(k):
            tri = np.array([c, hole.to3(pts[i], -s1), hole.to3(pts[(i + 1) % k], -s1)])
            out.append((tri, hole.n.copy()))
    return out


# ------------------------------------------------------------------------------------------- the height map
def _pieces_of(q) -> List[np.ndarray]:
    """A polygon (k, 2) as convex pieces: itself if convex, else triangles (ear clipping)."""
    q = np.asarray(q, np.float64)
    if _area(q) < 0:
        q = q[::-1]
    if _convex(q):
        return [q]
    idx = list(range(len(q)))
    tris = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            a, b, c = q[idx[k - 1]], q[idx[k]], q[idx[(k + 1) % len(idx)]]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 1e-12:
                continue
            tri = np.array([a, b, c])
            if any(_inside_tri(q[m], tri) for m in idx if m not in (idx[k - 1], idx[k], idx[(k + 1) % len(idx)])):
                continue
            tris.append(tri)
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        tris.append(q[idx])
    return tris


def _inside_tri(p, t) -> bool:
    def s(a, b):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    return s(t[0], t[1]) >= 0 and s(t[1], t[2]) >= 0 and s(t[2], t[0]) >= 0


def cut_hm_faces(faces, hole: Hole, make_face, select=None) -> Tuple[list, int]:
    """The height map's faces with the hole cut out of those on the surface (and its back).  ``make_face(points,
    toward)`` builds a face; ``select(face)`` (optional) says which faces to cut instead of 'on the surface or its
    back'.  Returns (faces, how many were cut)."""
    out, cut = [], 0
    for f in faces:
        nf = np.asarray(f.normal, np.float64)
        den = float(nf @ hole.n)
        if abs(den) <= PARALLEL or not f.contours:
            out.append(f)
            continue
        pts = np.concatenate([np.asarray(c, np.float64) for c in f.contours])
        if select is not None:
            if not select(f) or not _overlaps(hole.to2(pts), hole.lo, hole.hi):
                out.append(f)
                continue
        elif not hole.in_slab(hole.depth_of(pts)).all() or not _overlaps(hole.to2(pts), hole.lo, hole.hi):
            out.append(f)
            continue
        pieces, changed = [], False
        for c in f.contours:
            for piece in _pieces_of(hole.to2(np.asarray(c, np.float64))):
                rest = subtract(piece, hole.pieces)
                if not (len(rest) == 1 and abs(sum(abs(_area(r)) for r in rest) - abs(_area(piece))) < 1e-3):
                    changed = True
                pieces += rest
        if not changed:
            out.append(f)
            continue
        cut += 1
        dist = float(f.distance)
        for r in pieces:
            if abs(_area(r)) < 1.0:
                continue
            p3 = hole.to3(r)                              # back onto the face's own plane (along the hole's normal)
            s = -(p3 @ nf + dist) / den
            p3 = p3 + s[:, None] * hole.n
            try:
                out.append(make_face(p3, nf))
            except ValueError:
                pass
    return out, cut


# ------------------------------------------------------------------------------------------- collision boxes
def split_boxes(boxes, hole: Hole, s_back: float) -> Tuple[list, List[int]]:
    """Boxes [(centre, half, axes rows)] that the hole crosses, split round it (only those with an axis along the
    surface's normal: their other two axes lie on the surface).  Returns (new boxes, indices to drop)."""
    new, drop = [], []
    corners2 = np.array([[hole.lo[0], hole.lo[1]], [hole.hi[0], hole.lo[1]], [hole.hi[0], hole.hi[1]],
                         [hole.lo[0], hole.hi[1]]])
    for i, (c, h, ax) in enumerate(boxes):
        c, h, ax = (np.asarray(x, np.float64) for x in (c, h, ax))
        al = np.abs(ax @ hole.n)
        k = int(np.argmax(al))
        if al[k] < 0.95:
            continue
        # the hole's prism in the box's own frame
        pr = np.concatenate([hole.to3(corners2, 0.0 + SLAB_TOL), hole.to3(corners2, -s_back - SLAB_TOL)])
        loc = (pr - c) @ ax.T
        plo, phi = loc.min(0), loc.max(0)
        if np.any(phi < -h) or np.any(plo > h):
            continue                                       # the hole misses this box
        others = [j for j in range(3) if j != k]
        a_, b_ = others
        # what the hole's own outline covers of the box (seen along the normal): the box may be turned against it
        rect = np.array([[-h[a_], -h[b_]], [h[a_], -h[b_]], [h[a_], h[b_]], [-h[a_], h[b_]]])
        cover = []
        for pc in hole.pieces:
            q = ((hole.to3(pc, 0.0) - c) @ ax.T)[:, [a_, b_]]
            for i_ in range(4):
                q = _clip(q, rect[i_], rect[(i_ + 1) % 4], True)
                if not len(q):
                    break
            if len(q) and abs(_area(q)) > 1.0:
                cover.append(q)
        if not cover:
            continue                                       # only the hole's bounding box touched it
        cv = np.concatenate(cover)
        a0, a1 = max(cv[:, 0].min(), -h[a_]), min(cv[:, 0].max(), h[a_])
        b0, b1 = max(cv[:, 1].min(), -h[b_]), min(cv[:, 1].max(), h[b_])
        if a1 - a0 < 1.0 or b1 - b0 < 1.0:
            continue
        drop.append(i)

        def piece(ra, rb):
            lo_, hi_ = -h.copy(), h.copy()
            lo_[a_], hi_[a_] = ra
            lo_[b_], hi_[b_] = rb
            if np.any(hi_ - lo_ < 1.0):
                return
            mid = (lo_ + hi_) / 2
            new.append((c + mid @ ax, (hi_ - lo_) / 2, ax))
        piece((-h[a_], a0), (-h[b_], h[b_]))
        piece((a1, h[a_]), (-h[b_], h[b_]))
        piece((a0, a1), (-h[b_], b0))
        piece((a0, a1), (b1, h[b_]))
        for rk in ((max(phi[k], -h[k]), h[k]), (-h[k], min(plo[k], h[k]))):   # over and under the hole's prism
            lo_, hi_ = -h.copy(), h.copy()
            lo_[a_], hi_[a_] = a0, a1
            lo_[b_], hi_[b_] = b0, b1
            lo_[k], hi_[k] = rk
            if np.all(hi_ - lo_ >= 1.0):
                new.append((c + ((lo_ + hi_) / 2) @ ax, (hi_ - lo_) / 2, ax))
    return new, drop
