"""Holes in the floor that the floor collision (.hm) still covers: a trench, an open manhole, a pothole - a player walks
over them on an invisible floor.  ``find`` looks for them from above: where what one sees is well under the floor the
player walks on.  ``open_hole`` takes the floor away there and puts, far under it, the floor nobody survives landing on
(the game only lets a player fall where some floor lies below: see bspimport.KILL_DROP).

Everything is in engine coordinates (y up).  Pure geometry, no editor state."""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np

DROP = 40.0            # what one sees is this much under the floor: a hole
ABOVE = 120.0          # something this near over the floor (a car, a plank, a lid) covers it: no hole
MIN_AREA = 0.25        # m2: smaller than this nobody falls in
MAX_AREA = 2500.0      # m2: bigger than this it is not a hole in a street (the edge of the map, a sea)
RING = 3               # cells round the hole that must be floor one sees (the hole is in a floor, not at its edge)
CELL_MIN = 8.0
LAYERS = 4             # floors over floors looked at (a storey, a roof over a street)
LAYER_GAP = 150.0      # the next layer down is at least this far under the one over it
MAX_CELLS = 6_000_000


# ------------------------------------------------------------------------------------------- what one sees
def map_triangles(opt) -> Tuple[np.ndarray, List[str]]:
    """Every triangle of the map one sees (static meshes, props in place) -> (tris (n, 3, 3), texture of each).
    The meshes the props are copies of are left out: they lie far away, in their own space."""
    from .facepaint import _tris
    out, tex = [], []
    used = {pr.mesh_index for pr in opt.props}

    def add(me, M):
        for lod in me.lods[:1]:
            for part in lod.parts:
                for sm in part.submeshes:
                    if sm.vertices is None or len(sm.indices) < 3:
                        continue
                    t = _tris(sm)
                    t = t[(t < len(sm.vertices)).all(1)]
                    if not len(t):
                        continue
                    v = sm.vertices["pos"].astype(np.float64)
                    if M is not None:
                        v = v @ M[:3, :3] + M[3, :3]
                    try:
                        name = str(me.materials[sm.material_index].diffuse)
                    except Exception:
                        name = ""
                    out.append(v[t])
                    tex.extend([name] * len(t))
    for i, me in enumerate(opt.meshes):
        if i not in used:
            add(me, None)
    for pr in opt.props:
        if 0 <= pr.mesh_index < len(opt.meshes):
            me = opt.meshes[pr.mesh_index]
            try:
                M = np.linalg.inv(me.world_transform.astype(np.float64)) @ pr.transform.astype(np.float64)
            except np.linalg.LinAlgError:
                continue
            add(me, M)
    if not out:
        return np.zeros((0, 3, 3)), []
    return np.concatenate(out), tex


class Grid:
    """Cell centres x0 + (i + 0.5) * d, z0 + (j + 0.5) * d."""

    def __init__(self, lo, hi, cell: float):
        self.d = float(cell)
        self.x0, self.z0 = float(lo[0]), float(lo[1])
        self.nx = max(1, int(np.ceil((hi[0] - lo[0]) / self.d)))
        self.nz = max(1, int(np.ceil((hi[1] - lo[1]) / self.d)))
        self.xs = self.x0 + (np.arange(self.nx) + 0.5) * self.d
        self.zs = self.z0 + (np.arange(self.nz) + 0.5) * self.d

    def xz(self, i, j) -> np.ndarray:
        return np.stack([self.x0 + (np.asarray(i) + 0.5) * self.d, self.z0 + (np.asarray(j) + 0.5) * self.d], -1)


def raster_max(T: np.ndarray, g: Grid, cap: Optional[np.ndarray] = None, floor: Optional[np.ndarray] = None) -> np.ndarray:
    """Per cell the highest y of the triangles over the cell's centre (below ``cap`` there, and above ``floor``), -inf
    where none.  Small triangles go in batches, big ones one by one."""
    H = np.full((g.nx, g.nz), -np.inf)
    if not len(T):
        return H
    a2 = T[:, :, [0, 2]]
    lo = np.floor((a2.min(1) - [g.x0, g.z0]) / g.d - 0.5).astype(np.int64) + 1     # first cell centre >= min
    hi = np.floor((a2.max(1) - [g.x0, g.z0]) / g.d - 0.5).astype(np.int64)         # last cell centre <= max
    lo = np.maximum(lo, 0)
    hi = np.minimum(hi, [g.nx - 1, g.nz - 1])
    ok = (hi >= lo).all(1)
    a, b, c = a2[:, 0], a2[:, 1], a2[:, 2]
    v0, v1 = b - a, c - a
    den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
    ok &= np.abs(den) > 1e-9
    span = (hi - lo + 1).max(1)
    K = 6

    def put(ii, jj, y, m):
        ii, jj, y = ii[m], jj[m], y[m]
        if cap is not None:
            keep = y < cap[ii, jj]
            ii, jj, y = ii[keep], jj[keep], y[keep]
        if floor is not None:
            keep = y > floor[ii, jj]
            ii, jj, y = ii[keep], jj[keep], y[keep]
        np.maximum.at(H, (ii, jj), y)

    def bary(sel, px, pz):
        wx = px - a[sel, 0][:, None]
        wz = pz - a[sel, 1][:, None]
        dd = den[sel][:, None]
        u = (wx * v1[sel, 1][:, None] - v1[sel, 0][:, None] * wz) / dd
        v = (v0[sel, 0][:, None] * wz - wx * v0[sel, 1][:, None]) / dd
        inside = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        y = (T[sel, 0, 1][:, None] + u * (T[sel, 1, 1] - T[sel, 0, 1])[:, None]
             + v * (T[sel, 2, 1] - T[sel, 0, 1])[:, None])
        return inside, y

    small = np.nonzero(ok & (span <= K))[0]
    off = np.stack(np.meshgrid(np.arange(K), np.arange(K), indexing="ij"), -1).reshape(-1, 2)
    for s in range(0, len(small), 20000):
        sel = small[s:s + 20000]
        ii = lo[sel, 0][:, None] + off[None, :, 0]
        jj = lo[sel, 1][:, None] + off[None, :, 1]
        valid = (ii <= hi[sel, 0][:, None]) & (jj <= hi[sel, 1][:, None])
        inside, y = bary(sel, g.x0 + (ii + 0.5) * g.d, g.z0 + (jj + 0.5) * g.d)
        put(ii.ravel(), jj.ravel(), y.ravel(), (inside & valid).ravel())
    for t in np.nonzero(ok & (span > K))[0]:
        ii, jj = np.meshgrid(np.arange(lo[t, 0], hi[t, 0] + 1), np.arange(lo[t, 1], hi[t, 1] + 1), indexing="ij")
        ii, jj = ii.ravel(), jj.ravel()
        for s in range(0, len(ii), 2_000_000):
            i2, j2 = ii[s:s + 2_000_000], jj[s:s + 2_000_000]
            inside, y = bary(np.array([t]), (g.x0 + (i2 + 0.5) * g.d)[None], (g.z0 + (j2 + 0.5) * g.d)[None])
            put(i2, j2, y[0], inside[0])
    return H


def face_triangles(faces, min_up: float = 0.7) -> np.ndarray:
    """The up-facing faces of the height map as triangles (n, 3, 3) on their planes."""
    from .holecut import _pieces_of
    out = []
    for f in faces:
        nx, ny, nz = (float(v) for v in f.normal)
        if ny < min_up:
            continue
        for c in f.contours:
            c = np.asarray(c, np.float64)
            if len(c) < 3:
                continue
            for piece in _pieces_of(c[:, [0, 2]]):
                for k in range(1, len(piece) - 1):
                    q = np.array([piece[0], piece[k], piece[k + 1]])
                    y = -(float(f.distance) + nx * q[:, 0] + nz * q[:, 1]) / ny
                    out.append(np.stack([q[:, 0], y, q[:, 1]], 1))
    return np.array(out) if out else np.zeros((0, 3, 3))


def seen_faces(faces, tris: np.ndarray, reach: float = 1500.0) -> list:
    """The faces with something one sees on them or a little over them: not the deadly floors laid under the holes
    already opened (nothing one sees there)."""
    if not len(tris):
        return []
    cen = tris.mean(1)
    out = []
    for f in faces:
        if not f.contours:
            continue
        p = np.concatenate([np.asarray(c, np.float64) for c in f.contours])
        lo, hi = p.min(0), p.max(0)
        near = ((cen[:, 0] >= lo[0] - 1) & (cen[:, 0] <= hi[0] + 1) & (cen[:, 2] >= lo[2] - 1) & (cen[:, 2] <= hi[2] + 1)
                & (cen[:, 1] >= lo[1] - 100.0) & (cen[:, 1] <= hi[1] + reach))
        if near.any():
            out.append(f)
    return out


def deadly_faces(faces, tris: np.ndarray, least: float = 900.0, most: float = 6300.0,
                 strict: bool = True) -> List[Tuple[int, float]]:
    """The deadly floors of the height map (laid under holes and pools one falls into): flat, nothing one sees on them,
    no floor over their middle (the hole) and round their edges (1 m out) a floor one walks on ``least`` to ``most`` cm
    over them (where a player falls from: the lowest such floor at each point round it, their middle value).
    ``strict`` (to move them): also a rectangle at least 1 m wide, that far under that floor as this editor lays
    them (bspimport.KILL_DROP, or OLD_KILL_DROPS), nothing in between over its middle.
    -> [(index in faces, y of that floor)]."""
    from .crop import points_in_polygon
    ups = []
    for f in faces:
        if f.contours and f.normal[1] > 0.7:
            p = np.concatenate([np.asarray(c, np.float64) for c in f.contours])
            ups.append((p.min(0), p.max(0), f))

    def heights(probes, lo, hi, y0, y1):
        """Per probe the floors between y0 and y1 (a list each)."""
        got = [[] for _ in range(len(probes))]
        for a, b, g in ups:
            if b[0] < lo[0] - 101 or a[0] > hi[0] + 101 or b[2] < lo[2] - 101 or a[2] > hi[2] + 101:
                continue
            nx, ny, nz = (float(v) for v in g.normal)
            for c in g.contours:
                c = np.asarray(c, np.float64)
                inside = points_in_polygon(probes, c[:, [0, 2]])
                if not inside.any():
                    continue
                gy = -(float(g.distance) + nx * probes[:, 0] + nz * probes[:, 1]) / ny
                for k in np.nonzero(inside & (gy >= y0) & (gy <= y1))[0]:
                    got[k].append(float(gy[k]))
        return got

    from .bspimport import KILL_DROP, OLD_KILL_DROPS
    out = []
    for i, f in enumerate(faces):
        if not f.contours or f.normal[1] < 0.999:
            continue
        p = np.concatenate([np.asarray(c, np.float64) for c in f.contours])
        lo, hi = p.min(0), p.max(0)
        y = float(p[:, 1].mean())
        if strict and (len(f.contours) != 1 or len(p) != 4 or min(hi[0] - lo[0], hi[2] - lo[2]) < 100.0):
            continue                                     # not a floor this editor laid under a hole
        if len(tris):                                    # something one sees lies on it (looked at from above): a floor
            near = tris[(tris[:, :, 0].max(1) >= lo[0]) & (tris[:, :, 0].min(1) <= hi[0])
                        & (tris[:, :, 2].max(1) >= lo[2]) & (tris[:, :, 2].min(1) <= hi[2])
                        & (tris[:, :, 1].max(1) >= y - 100.0) & (tris[:, :, 1].min(1) <= y + 300.0)]
            if len(near):
                g = Grid(lo[[0, 2]], hi[[0, 2]], max((hi[0] - lo[0]) / 6.0, (hi[2] - lo[2]) / 6.0, 1.0))
                top = raster_max(near, g, cap=np.full((g.nx, g.nz), y + 300.0), floor=np.full((g.nx, g.nz), y - 100.0))
                if np.isfinite(top).any():
                    continue
        mx, mz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
        probes = np.array([(x, z) for x in (lo[0] - 100, mx, hi[0] + 100) for z in (lo[2] - 100, mz, hi[2] + 100)
                           if not (x == mx and z == mz)])
        cands = heights(probes, lo, hi, y + least, y + most)
        flat = [c for cs in cands for c in cs]
        if not flat:
            continue
        ref = None
        for d in tuple(OLD_KILL_DROPS) + (KILL_DROP,):   # laid by this editor: that far under the floor
            close = [c for c in flat if abs(c - (y + d)) <= 150.0]
            if close:
                ref = float(np.median(close))
                break
        if ref is None:
            if strict:
                continue
            ref = float(np.median([min(cs) for cs in cands if cs]))
        if not strict:
            out.append((i, ref))
            continue
        wx, wz = (hi[0] - lo[0]) / 4, (hi[2] - lo[2]) / 4
        mid = np.array([(mx, mz), (mx - wx, mz), (mx + wx, mz), (mx, mz - wz), (mx, mz + wz)])
        if any(heights(mid, lo, hi, y + 50.0, ref - 50.0)):
            continue                                     # a floor over its middle: not under a hole
        out.append((i, ref))
    return out


# ------------------------------------------------------------------------------------------- outlines
def _hull(p: np.ndarray) -> np.ndarray:
    p = np.unique(np.asarray(p, np.float64), axis=0)
    if len(p) < 3:
        return p
    p = p[np.lexsort((p[:, 1], p[:, 0]))]

    def half(pts):
        h = []
        for q in pts:
            while len(h) >= 2 and ((h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0])) <= 0:
                h.pop()
            h.append(q)
        return h
    lower, upper = half(p), half(p[::-1])
    return np.array(lower[:-1] + upper[:-1])


def _area(p) -> float:
    p = np.asarray(p, np.float64)
    return 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))


def mask_outline(m: np.ndarray, g: Grid, i0: int = 0, j0: int = 0) -> List[np.ndarray]:
    """Convex pieces (x, z) covering the cells of ``m`` (a block of the grid starting at cell i0, j0): its hull when the
    cells fill it, else rectangles (runs of cells along z merged with the same runs of the next columns).  The pieces
    run along the cell centres plus a quarter cell: a little inside the hole's real edge."""
    ii, jj = np.nonzero(m)
    if not len(ii):
        return []
    q = g.d * 0.25
    corners = []
    for di in (-q, q):
        for dj in (-q, q):
            corners.append(g.xz(ii + i0, jj + j0) + [di, dj])
    hull = _hull(np.concatenate(corners))
    if len(hull) >= 3 and abs(_area(hull)) > 0 and m.sum() * g.d * g.d >= 0.8 * abs(_area(hull)):
        return [hull]
    rects, open_ = [], {}
    for i in range(m.shape[0] + 1):
        runs = set()
        if i < m.shape[0]:
            col = np.concatenate([[0], m[i].astype(np.int8), [0]])
            d = np.diff(col)
            runs = set(zip(np.nonzero(d == 1)[0].tolist(), np.nonzero(d == -1)[0].tolist()))
        for r in list(open_):
            if r not in runs:
                rects.append((open_.pop(r), i, r[0], r[1]))
        for r in runs:
            open_.setdefault(r, i)
    out = []
    for a0, a1, b0, b1 in rects:                      # cells a0..a1-1 along x, b0..b1-1 along z
        x0, z0 = g.xz(a0 + i0, b0 + j0) - q
        x1, z1 = g.xz(a1 - 1 + i0, b1 - 1 + j0) + q
        out.append(np.array([[x0, z0], [x1, z0], [x1, z1], [x0, z1]]))
    return out


# ------------------------------------------------------------------------------------------- finding them
def find(tris: np.ndarray, textures: List[str], faces, cell: float = 10.0, drop: float = DROP,
         min_area: float = MIN_AREA, max_area: float = MAX_AREA) -> List[dict]:
    """The holes: [{'pieces' [(k, 2) x, z], 'area' m2, 'floor' y of the floor over it, 'bottom' y one sees down there
    (None: nothing, the void), 'centre' (x, y, z), 'lo' / 'hi' (x, z), 'textures' [(name, m2)] of its sides and bottom}]
    biggest first.  ``faces``: the height map's faces."""
    if not len(tris):
        return []
    deadly = {i for i, _r in deadly_faces(faces, tris, strict=False)}
    FT = face_triangles([f for f in seen_faces(faces, tris) if not any(f is faces[i] for i in deadly)])
    if not len(FT):
        return []
    lo = FT[:, :, [0, 2]].reshape(-1, 2).min(0)
    hi = FT[:, :, [0, 2]].reshape(-1, 2).max(0)
    vis = tris[:, :, [0, 2]].reshape(-1, 2)
    lo = np.maximum(lo, vis.min(0))
    hi = np.minimum(hi, vis.max(0))
    if (hi <= lo).any():
        return []
    cell = max(float(cell), CELL_MIN, float(np.sqrt((hi - lo).prod() / MAX_CELLS)))
    g = Grid(lo - cell * (RING + 1), hi + cell * (RING + 1), cell)
    # the triangles that are not walls (seen from above)
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    ln = np.linalg.norm(n, axis=1)
    flat_t = tris[np.abs(n[:, 1]) > 0.2 * np.maximum(ln, 1e-12)]
    from .ndi import binary_dilation, find_objects, label
    out = []
    cent = tris.mean(1)
    cap_f = None
    for _layer in range(LAYERS):                     # a floor over a floor (storeys, a roof): one layer at a time
        floor = raster_max(FT, g, cap=cap_f)
        has = np.isfinite(floor)
        if not has.any():
            break
        cap_f = np.where(has, floor - LAYER_GAP, -np.inf)
        ymin, ymax = float(floor[has].min()), float(floor[has].max())
        keep = (flat_t[:, :, 1].max(1) > ymin - 3000.0) & (flat_t[:, :, 1].min(1) < ymax + ABOVE)
        seen = raster_max(flat_t[keep], g, cap=np.where(has, floor + ABOVE, -np.inf))
        with np.errstate(invalid="ignore"):
            hole = has & (seen < floor - drop)
            floor_seen = has & (np.abs(seen - floor) <= drop)
        lab, k = label(hole)
        if not k:
            continue
        for idx, sl in enumerate(find_objects(lab, k), start=1):
            if sl is None:
                continue
            si, sj = sl
            if si.start <= 0 or sj.start <= 0 or si.stop >= g.nx or sj.stop >= g.nz:
                continue                                # at the edge of the floor: not a hole in it
            a = float(((lab[sl] == idx).sum()) * cell * cell / 10000.0)
            if a < min_area or a > max_area:
                continue
            i0, i1 = max(si.start - RING, 0), min(si.stop + RING, g.nx)
            j0, j1 = max(sj.start - RING, 0), min(sj.stop + RING, g.nz)
            m = lab[i0:i1, j0:j1] == idx
            ring = binary_dilation(m, full=True, iterations=RING) & ~m
            if ring.sum() == 0 or floor_seen[i0:i1, j0:j1][ring].mean() < 0.6:
                continue                                # not in a floor one sees round it
            pieces = mask_outline(m, g, i0, j0)
            if not pieces:
                continue
            fy = float(np.median(floor[i0:i1, j0:j1][m]))
            sb = seen[i0:i1, j0:j1][m]
            fin = sb[np.isfinite(sb)]
            bottom = float(np.median(fin)) if len(fin) > 0.5 * len(sb) else None
            allp = np.concatenate(pieces)
            plo, phi = allp.min(0), allp.max(0)
            # what lines it: triangles inside its outline (a little wider), under the floor
            near = ((cent[:, 0] > plo[0] - 20) & (cent[:, 0] < phi[0] + 20) & (cent[:, 2] > plo[1] - 20)
                    & (cent[:, 2] < phi[1] + 20) & (cent[:, 1] < fy - 5.0) & (cent[:, 1] > fy - 3000.0))
            deep = float(tris[near][:, :, 1].min()) if near.any() else None
            texs: Dict[str, float] = {}
            for t in np.nonzero(near)[0]:
                name = textures[t] if t < len(textures) else ""
                if not name:
                    continue
                ar = 0.5 * float(np.linalg.norm(np.cross(tris[t, 1] - tris[t, 0], tris[t, 2] - tris[t, 0]))) / 10000.0
                key = name.replace("\\", "/").split("/")[-1]
                texs[key] = texs.get(key, 0.0) + ar
            c2 = (plo + phi) / 2
            out.append({"pieces": pieces, "area": a, "floor": fy, "bottom": bottom, "deep": deep,
                        "centre": np.array([c2[0], fy, c2[1]]), "lo": plo, "hi": phi,
                        "textures": sorted(texs.items(), key=lambda kv: -kv[1])})
    out.sort(key=lambda h: -h["area"])
    return out


# ------------------------------------------------------------------------------------------- opening them
def hole_of(h: dict):
    """The holecut.Hole for a found hole: lying on its floor, facing up, its pieces as the cutters."""
    from .holecut import Hole, _area as harea
    c = np.asarray(h["centre"], np.float64)

    def to2(p):                                        # holecut.frame on a floor: u = +x, v = -z
        p = np.asarray(p, np.float64)
        return np.stack([p[:, 0] - c[0], -(p[:, 1] - c[2])], 1)
    pieces = []
    for p in h["pieces"]:
        q = to2(p)
        if harea(q) < 0:
            q = q[::-1].copy()
        pieces.append(q)
    allp = np.concatenate(pieces)
    hole = Hole(c, np.array([0.0, 1.0, 0.0]), pieces[0], 0.0)
    hole.pieces = pieces
    hole.lo, hole.hi = allp.min(0) - 1.0, allp.max(0) + 1.0
    return hole


def bottom_level(h: dict) -> float:
    """Where a dark floor hides what is under the hole (the sky): just over the bottom one sees, else just under the
    lowest of its sides, else 3 m down."""
    if h.get("bottom") is not None:
        return float(h["bottom"]) + 2.0
    if h.get("deep") is not None and h["deep"] < h["floor"] - 20.0:
        return float(h["deep"]) - 3.0
    return float(h["floor"]) - 300.0


def bottom_faces(h: dict, margin: float = 30.0, y: Optional[float] = None) -> list:
    """Faces [(points, normal up)] of a floor covering the hole (``margin`` wider: its outline runs a little inside the
    hole's real edge) at ``y`` (default bottom_level)."""
    y = bottom_level(h) if y is None else float(y)
    out = []
    for p in h["pieces"]:
        p = np.asarray(p, np.float64)
        c = p.mean(0)
        d = np.linalg.norm(p - c, axis=1)
        q = c + (p - c) * ((d + margin) / np.maximum(d, 1e-6))[:, None]
        if _area(q) < 0:
            q = q[::-1]
        out.append((np.c_[q[:, 0], np.full(len(q), y), q[:, 1]], np.array([0.0, 1.0, 0.0])))
    return out


def _keep_side(q: np.ndarray, a: float, b: float, c: float) -> np.ndarray:
    """The part of the polygon ``q`` (x, z) where a x + b z >= c."""
    if not len(q):
        return q
    out = []
    v = q[:, 0] * a + q[:, 1] * b - c
    for i in range(len(q)):
        j = (i + 1) % len(q)
        if v[i] >= 0:
            out.append(q[i])
        if (v[i] >= 0) != (v[j] >= 0):
            t = v[i] / (v[i] - v[j])
            out.append(q[i] + (q[j] - q[i]) * t)
    return np.array(out) if out else np.zeros((0, 2))


def open_faces(faces, h: dict, kill_y: float, make_face, above: float = 30.0) -> Tuple[list, int]:
    """The height map's faces with the hole ``h`` taken out of every floor from just over its floor down to
    ``kill_y`` - of a sloping floor only the part that low (a hillside going up out of a pit keeps its upper part);
    then the floor nobody survives at ``kill_y`` under it.  -> (faces, how many were cut)."""
    from .holecut import cut_hm_faces
    from .hmcopy import floor_quad
    top = float(h["floor"]) + above
    lo_y = float(kill_y) + 50.0
    hlo, hhi = np.asarray(h["lo"], np.float64), np.asarray(h["hi"], np.float64)
    out, n = [], 0
    for f in faces:
        nx, ny, nz = (float(v) for v in f.normal)
        if ny < 0.5 or not f.contours:
            out.append(f)
            continue
        pts = np.concatenate([np.asarray(c, np.float64) for c in f.contours])
        if (pts[:, 1].max() < lo_y or pts[:, 1].min() > top or pts[:, 0].max() < hlo[0] or pts[:, 0].min() > hhi[0]
                or pts[:, 2].max() < hlo[1] or pts[:, 2].min() > hhi[1]):
            out.append(f)
            continue
        d = float(f.distance)
        pieces = []
        for pc in h["pieces"]:                          # y <= top and y >= lo_y on this face's plane
            q = _keep_side(np.asarray(pc, np.float64), nx, nz, -d - top * ny)
            q = _keep_side(q, -nx, -nz, d + lo_y * ny)
            if len(q) >= 3 and abs(_area(q)) > 1.0:
                pieces.append(q)
        if not pieces:
            out.append(f)
            continue
        res, k = cut_hm_faces([f], hole_of(dict(h, pieces=pieces)), make_face, select=lambda _f: True)
        out.extend(res)
        n += k
    m = 60.0
    out.append(floor_quad(hlo[0] - m, hhi[0] + m, hlo[1] - m, hhi[1] + m, float(kill_y)))
    return out, n
