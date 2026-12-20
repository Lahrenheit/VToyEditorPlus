"""Fine collision: collision boxes that keep to the real volume of an object, never more.

How it works (all in the object's own frame, so a turned object gets turned boxes):
1. the triangles are sampled finely and every small cube ("voxel") they pass through is marked solid;
2. the cubes that cannot be reached from outside are solid too (the inside of a closed shape); with ``seal`` small
   openings of the model (a seam, a crack) are closed first so the inside counts as solid; with ``layers`` every
   horizontal slice whose outline is closed is filled (a car or a crate with no floor);
3. the solid cubes are joined into as few boxes as possible - exact: a box only holds solid cubes;
4. every box side that faces the open air is moved in to where the surface really is (better than one cube).
The grid's planes go through every flat side of the model (``exact``): a wall then closes the face between two cubes
instead of filling one, so the boxes of a rectangle, an L or a step end exactly on the walls, with no extra centimetres.

Gaps stay open: under a train car, between the legs of a table, the inside of an arch, behind a railing's bars when
the detail is finer than the gap.  A player (about 60 wide, 175 tall) or a bullet goes where the model is empty."""
from __future__ import annotations

import math
from typing import List, Optional, Tuple

import numpy as np

from . import ndi

Box = Tuple[np.ndarray, np.ndarray, np.ndarray]           # (centre engine, half extents, axes rows)


# ---------------------------------------------------------------------------------------------------------- frame
def yaw_frame(tris: np.ndarray) -> np.ndarray:
    """Axes (rows) turned about the vertical so the object's footprint fills its rectangle best (smallest area)."""
    p = tris.reshape(-1, 3)[:, [0, 2]]
    best, best_a = None, 0.0
    try:
        from .meshbox import _hull2
        h = _hull2(np.unique(np.round(p, 1), axis=0))
    except Exception:
        h = p
    angles = [0.0]
    if len(h) >= 3:
        e = np.roll(h, -1, axis=0) - h
        angles += list(np.arctan2(e[:, 1], e[:, 0]) % (math.pi / 2))
    for a in angles:
        c, s = math.cos(a), math.sin(a)
        u = h @ np.array([c, s])
        v = h @ np.array([-s, c])
        area = (u.max() - u.min()) * (v.max() - v.min())
        if best is None or area < best - 1e-6:
            best, best_a = area, a
    c, s = math.cos(best_a), math.sin(best_a)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def frame_of_matrix(M) -> Optional[np.ndarray]:
    """The turn of a 4x4 transform (rows = axes), without its scale; None when it is not a usable rotation."""
    R = np.asarray(M, np.float64)[:3, :3]
    n = np.linalg.norm(R, axis=1)
    if np.any(n < 1e-9):
        return None
    R = R / n[:, None]
    u, _s, vt = np.linalg.svd(R)                            # the nearest true rotation
    R = u @ vt
    if np.linalg.det(R) < 0:
        R[2] = -R[2]
    return R


# ---------------------------------------------------------------------------------------------------------- voxels
def _samples(tris: np.ndarray, step: float) -> np.ndarray:
    """Points on the triangles no farther than ``step`` apart (their corners and edges included)."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    longest = np.max(np.stack([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1),
                               np.linalg.norm(a - c, axis=1)], 1), 1)
    k = np.maximum(1, np.ceil(longest / step)).astype(np.int64)
    out = [tris.reshape(-1, 3)]
    for kk in np.unique(k):
        sel = np.nonzero(k == kk)[0]
        i, j = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1), indexing="ij")
        ok = (i + j) <= kk
        u = (i[ok] / kk)[None, :, None]
        v = (j[ok] / kk)[None, :, None]
        A, B, C = a[sel][:, None], b[sel][:, None], c[sel][:, None]
        out.append((A + (B - A) * u + (C - A) * v).reshape(-1, 3))
    return np.concatenate(out)


def _decompose(G: np.ndarray) -> List[Tuple[int, int, int, int, int, int]]:
    """Exact cover of the solid cells of G (L, A, B) by boxes: runs along B, the same run on the next rows joined into
    rectangles, the same rectangle on the next layers joined into boxes.  -> [(l0, l1, a0, a1, b0, b1)] (ends excluded)."""
    L, A, B = G.shape
    out = []
    open3 = {}
    for l in range(L + 1):
        rects = []
        if l < L and G[l].any():
            row, s, e = ndi._runs(G[l])
            by_row = {}
            for r, b0, b1 in zip(row.tolist(), s.tolist(), e.tolist()):
                by_row.setdefault(r, []).append((b0, b1))
            open2 = {}
            prev = None
            for r in sorted(by_row) + [A + 1]:
                if prev is not None and r != prev + 1:          # an empty row after prev: close everything
                    for key, a0 in open2.items():
                        rects.append((a0, prev + 1) + key)
                    open2 = {}
                keys = set(by_row.get(r, ()))
                for key in [k for k in open2 if k not in keys]:
                    rects.append((open2.pop(key), r) + key)
                for key in keys:
                    open2.setdefault(key, r)
                prev = r
        cur = set(rects)
        for key in [k for k in open3 if k not in cur]:
            out.append((open3.pop(key), l) + key)
        for key in rects:
            if key not in open3:
                open3[key] = l
    return out


def _merge(boxes: list) -> list:
    """Join boxes that touch with a whole side (same size across) until nothing joins."""
    boxes = [list(b) for b in boxes]
    changed = True
    while changed:
        changed = False
        for ax in range(3):
            o = [d for d in range(3) if d != ax]
            ends = {}
            for i, b in enumerate(boxes):
                key = (b[2 * ax + 1], b[2 * o[0]], b[2 * o[0] + 1], b[2 * o[1]], b[2 * o[1] + 1])
                ends[key] = i
            gone = set()
            for i, b in enumerate(boxes):
                if i in gone:
                    continue
                key = (b[2 * ax], b[2 * o[0]], b[2 * o[0] + 1], b[2 * o[1]], b[2 * o[1] + 1])
                j = ends.get(key)
                if j is None or j == i or j in gone:
                    continue
                boxes[j][2 * ax + 1] = b[2 * ax + 1]        # j grows over i
                gone.add(i)
                ends.pop(key, None)
                ends[(b[2 * ax + 1], b[2 * o[0]], b[2 * o[0] + 1], b[2 * o[1]], b[2 * o[1] + 1])] = j
                changed = True
            boxes = [b for i, b in enumerate(boxes) if i not in gone]
    return [tuple(b) for b in boxes]


def _cover(solid: np.ndarray) -> list:
    """Fewest boxes over the three ways of stacking.  -> [(x0, x1, y0, y1, z0, z1)] in cells, ends excluded."""
    best = None
    for perm in ((0, 1, 2), (1, 0, 2), (2, 0, 1), (0, 2, 1), (1, 2, 0), (2, 1, 0)):
        G = np.transpose(solid, perm)
        got = []
        for l0, l1, a0, a1, b0, b1 in _decompose(np.ascontiguousarray(G)):
            r = [0] * 6
            for k, (lo, hi) in zip(perm, ((l0, l1), (a0, a1), (b0, b1))):
                r[2 * k], r[2 * k + 1] = lo, hi
            got.append(tuple(r))
        got = _merge(got)
        if best is None or len(got) < len(best):
            best = got
    return best or []


def solid_cells(local: np.ndarray, size: float, seal: float = 0.0, ignore_small: float = 0.0, layers: bool = False):
    """The solid cells of the triangles ``local`` (n, 3, 3) in a grid of cubes ``size`` wide.
    -> (solid bool grid, origin of cell 0, samples, sample cells)."""
    pts = _samples(local, size * 0.4)
    lo = pts.min(0)
    r = int(math.ceil(seal / 2 / size)) if seal > 0 else 0
    pad = 1 + r
    origin = lo - pad * size
    idx = np.floor((pts - origin) / size).astype(np.int64)
    dims = idx.max(0) + 1 + pad
    surf = np.zeros(tuple(int(d) for d in dims), bool)
    surf[idx[:, 0], idx[:, 1], idx[:, 2]] = True
    shell = surf
    if r:
        shell = ndi.binary_dilation(surf, iterations=r)
    lab, _n = ndi.label(~shell)
    outside_ids = np.unique(np.concatenate([lab[0].ravel(), lab[-1].ravel(), lab[:, 0].ravel(), lab[:, -1].ravel(),
                                            lab[:, :, 0].ravel(), lab[:, :, -1].ravel()]))
    outside = np.isin(lab, outside_ids[outside_ids > 0])
    solid = ~outside
    if r:                                                    # shrink back what the sealing added on the outside
        solid = ~ndi.binary_dilation(~solid, iterations=r) | surf
    if layers:                                               # each horizontal slice: what its outline closes is solid
        for j in range(solid.shape[1]):
            sl = solid[:, j, :]
            if not sl.any():
                continue
            lab, _n = ndi.label(~sl)
            edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
            solid[:, j, :] = ~np.isin(lab, edge[edge > 0])
    if ignore_small > 0:
        lab2, n2 = ndi.label(solid)
        for k, sl in enumerate(ndi.find_objects(lab2, n2), start=1):
            if sl is not None and max(s.stop - s.start for s in sl) * size < ignore_small:
                solid[sl][lab2[sl] == k] = False
    return solid, origin, pts, idx


def wall_planes(local: np.ndarray, size: float, pad: int = 1, min_area: float = 4.0):
    """Grid planes along each axis (frame of ``local``) that go through every flat side facing that axis (and the two
    ends), the space between two of them cut in cells no wider than ``size``: a box side then lies exactly on the wall.
    -> ([planes x, planes y, planes z], [wall coordinates x, y, z])"""
    t = local.reshape(-1, 3, 3)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    area = np.linalg.norm(n, axis=1) / 2
    nn = n / np.maximum(area[:, None] * 2, 1e-12)
    allv = local.reshape(-1, 3)
    merge = max(1.0, size / 4)
    planes, walls = [], []
    for d in range(3):
        on = (np.abs(nn[:, d]) > 0.9995) & (area > 0)
        c = t[on][:, :, d].mean(1)
        a = area[on]
        cand = {}
        for key, v, w in zip(np.round(c, 1).tolist(), c.tolist(), a.tolist()):
            sw, sv = cand.get(key, (0.0, 0.0))
            cand[key] = (sw + w, sv + v * w)
        lo, hi = float(allv[:, d].min()), float(allv[:, d].max())
        cs = sorted([lo, hi] + [sv / sw for sw, sv in cand.values() if sw >= min_area and lo + 0.05 < sv / sw < hi - 0.05])
        keep = []
        for v in cs:
            if keep and v - keep[-1] < merge:
                if v == hi:
                    keep[-1] = v
                continue
            keep.append(v)
        if len(keep) == 1:
            keep = [keep[0] - 0.5, keep[0] + 0.5]
        pl = [keep[0] - size * k for k in range(pad, 0, -1)]
        for a0, a1 in zip(keep[:-1], keep[1:]):
            m = max(1, int(math.ceil((a1 - a0) / size - 1e-6)))
            pl += list(np.linspace(a0, a1, m + 1)[:-1])
        pl += [keep[-1] + size * k for k in range(0, pad + 1)]
        planes.append(np.array(pl, np.float64))
        walls.append(np.array(keep, np.float64))
    return planes, walls


def solid_cells_exact(local: np.ndarray, size: float, seal: float = 0.0, ignore_small: float = 0.0,
                      layers: bool = False, max_elems: int = 40_000_000):
    """Like solid_cells but on a grid whose planes go through the flat sides of the model: a surface lying on a plane
    closes that face between two cells instead of making a cell solid (no cell sticks out of a wall).
    -> (solid, planes, samples, sample cells) or None when the grid would be too big."""
    r = int(math.ceil(seal / 2 / size)) if seal > 0 else 0
    pad = 1 + r
    planes, _walls = wall_planes(local, size, pad)
    dims = [len(p) - 1 for p in planes]
    if np.prod([2 * d + 1 for d in dims], dtype=np.float64) > max_elems:
        return None
    gaps = min(float(np.diff(p).min()) for p in planes)
    step = max(min(size * 0.4, gaps * 0.45), 0.25)
    pts = _samples(local, step)
    if len(pts) > 12_000_000:
        return None
    eps = 0.05
    D = np.zeros(tuple(2 * d + 1 for d in dims), bool)       # even index = a plane, odd = the cell between two
    didx = np.empty((len(pts), 3), np.int64)
    cidx = np.empty((len(pts), 3), np.int64)
    for d in range(3):
        p = planes[d]
        x = pts[:, d]
        k = np.clip(np.searchsorted(p, x), 0, len(p) - 1)
        near = np.where(np.abs(p[k] - x) <= eps, k, np.where(np.abs(p[np.maximum(k - 1, 0)] - x) <= eps, k - 1, -1))
        cell = np.clip(np.searchsorted(p, x, "right") - 1, 0, dims[d] - 1)
        didx[:, d] = np.where(near >= 0, 2 * near, 2 * cell + 1)
        cidx[:, d] = cell
    D[didx[:, 0], didx[:, 1], didx[:, 2]] = True
    ev = [np.arange(2 * d + 1) % 2 == 0 for d in dims]       # edges and corners of the cells: always closed, so the
    two = (ev[0][:, None, None].astype(np.int8) + ev[1][None, :, None] + ev[2][None, None, :]) >= 2   # way out is
    wall = D | two                                           # only through the faces between two cells
    if r:
        wall = ndi.binary_dilation(D, iterations=2 * r) | two
    lab, _n = ndi.label(~wall)
    outside_ids = np.unique(np.concatenate([lab[0].ravel(), lab[-1].ravel(), lab[:, 0].ravel(), lab[:, -1].ravel(),
                                            lab[:, :, 0].ravel(), lab[:, :, -1].ravel()]))
    outside = np.isin(lab, outside_ids[outside_ids > 0])
    solid = ~outside[1::2, 1::2, 1::2]
    surf = D[1::2, 1::2, 1::2]
    if r:
        solid = ~ndi.binary_dilation(~solid, iterations=r) | surf
    if layers:
        for j in range(solid.shape[1]):
            sl = solid[:, j, :]
            if not sl.any():
                continue
            lab2, _n = ndi.label(~sl)
            edge = np.unique(np.concatenate([lab2[0], lab2[-1], lab2[:, 0], lab2[:, -1]]))
            solid[:, j, :] = ~np.isin(lab2, edge[edge > 0])
    if ignore_small > 0:
        lab2, n2 = ndi.label(solid)
        for k, sl in enumerate(ndi.find_objects(lab2, n2), start=1):
            if sl is None:
                continue
            ext = max(planes[d][s.stop] - planes[d][s.start] for d, s in enumerate(sl))
            if ext < ignore_small:
                solid[sl][lab2[sl] == k] = False
    return solid, planes, pts, cidx


def fine_boxes(tris: np.ndarray, axes: Optional[np.ndarray] = None, detail: float = 8.0, max_boxes: int = 150,
               seal: float = 0.0, ignore_small: float = 0.0, min_half: float = 2.0, max_cells: int = 220,
               layers: bool = False, exact: bool = True) -> dict:
    """Boxes that keep to the volume of the triangles ``tris`` (engine).  ``axes``: the object's frame (rows; None or a
    tilted one = turned about the vertical to fit its footprint, as the game only turns boxes that way).  ``detail``: size of the cubes in cm (smaller = closer to the
    shape, more boxes); made coarser by itself when there would be more than ``max_boxes`` boxes.
    -> {'boxes': [(centre, half, axes)], 'detail': cube size used, 'fill': share of the box round it that is solid}"""
    tris = np.asarray(tris, np.float64).reshape(-1, 3, 3)
    if not len(tris):
        return {"boxes": [], "detail": detail, "fill": 0.0}
    R = None if axes is None else np.asarray(axes, np.float64)
    if R is None or abs(R[1, 1]) < 0.999:                  # the game only turns boxes about the vertical axis
        R = yaw_frame(tris)
    o = tris.reshape(-1, 3).mean(0)
    local = (tris - o) @ R.T
    ext = local.reshape(-1, 3).max(0) - local.reshape(-1, 3).min(0)
    size = max(float(detail), 0.5, float(ext.max()) / max_cells)
    planes = None
    for _try in range(12):
        ex = solid_cells_exact(local, size, seal, ignore_small, layers) if exact else None
        if ex is not None:
            solid, planes, pts, idx = ex
            origin = None
        else:
            planes = None
            solid, origin, pts, idx = solid_cells(local, size, seal, ignore_small, layers)
        cells = _cover(solid) if solid.any() else []
        if len(cells) <= max_boxes or _try == 11:
            break
        size *= 1.3
    walls = wall_planes(local, size)[1] if planes is not None else None
    # the exact extent of the surface inside each cell, to pull the outer sides of the boxes in to the surface
    shape = solid.shape
    flat = np.ravel_multi_index(idx.T, shape)
    vmin = [np.full(solid.size, np.inf) for _ in range(3)]
    vmax = [np.full(solid.size, -np.inf) for _ in range(3)]
    for d in range(3):
        np.minimum.at(vmin[d], flat, pts[:, d])
        np.maximum.at(vmax[d], flat, pts[:, d])
    vmin = [v.reshape(shape) for v in vmin]
    vmax = [v.reshape(shape) for v in vmax]
    out = []
    vol = 0.0
    for b in cells:
        sl = tuple(slice(b[2 * d], b[2 * d + 1]) for d in range(3))
        if planes is not None:
            lo = np.array([planes[d][b[2 * d]] for d in range(3)], np.float64)
            hi = np.array([planes[d][b[2 * d + 1]] for d in range(3)], np.float64)
        else:
            lo = origin + size * np.array([b[0], b[2], b[4]], np.float64)
            hi = origin + size * np.array([b[1], b[3], b[5]], np.float64)
        opened = np.zeros((3, 2), bool)
        for d in range(3):
            for side in (0, 1):
                cut = b[2 * d + 1] if side else b[2 * d] - 1
                if cut < 0 or cut >= shape[d]:
                    face_open = True
                else:
                    s2 = list(sl)
                    s2[d] = slice(cut, cut + 1)
                    face_open = not solid[tuple(s2)].any()
                if not face_open:
                    continue
                opened[d, side] = True
                if walls is not None and np.any(np.abs(walls[d] - (hi[d] if side else lo[d])) < 0.06):
                    continue                                # already exactly on a flat side of the model
                if side:
                    m = float(np.max(vmax[d][sl]))
                    if np.isfinite(m):
                        hi[d] = min(hi[d], m)
                else:
                    m = float(np.min(vmin[d][sl]))
                    if np.isfinite(m):
                        lo[d] = max(lo[d], m)
        skin = False
        for d in range(3):
            t = hi[d] - lo[d]
            if t >= 2 * min_half:
                continue
            if opened[d, 1] and not opened[d, 0]:           # thin, open above only: grow it inwards
                if t < 1.0:
                    skin = True                             # the surface lies on the box beside it: nothing to add
                lo[d] = hi[d] - 2 * min_half
            elif opened[d, 0] and not opened[d, 1]:
                if t < 1.0:
                    skin = True
                hi[d] = lo[d] + 2 * min_half
            else:
                m = (lo[d] + hi[d]) / 2
                lo[d], hi[d] = m - min_half, m + min_half
        if skin:
            continue
        half = (hi - lo) / 2
        c = (lo + hi) / 2
        vol += float(np.prod(half * 2))
        out.append((c @ R + o, half, R.copy()))
    lo_all, hi_all = local.reshape(-1, 3).min(0), local.reshape(-1, 3).max(0)
    whole = float(np.prod(np.maximum(hi_all - lo_all, 1.0)))
    return {"boxes": out, "detail": size, "fill": min(1.0, vol / whole), "axes": R, "origin": o, "lo": lo_all, "hi": hi_all}


def inside(box_raws, axes, origin, lo, hi, pad: float = 10.0) -> List[int]:
    """Indices of the collision boxes (raw 76 bytes) whose 8 corners all lie in the turned space lo..hi (+ ``pad``) of
    an object's frame (fine_boxes' 'axes', 'origin', 'lo', 'hi')."""
    s = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], np.float64)
    out = []
    for i, raw in enumerate(box_raws):
        a = np.frombuffer(raw, "<f4", 19).astype(np.float64)
        M = a[:16].reshape(4, 4)
        corners = (s * np.abs(a[16:19])) @ M[:3, :3] + M[3, :3]
        L = (corners - origin) @ np.asarray(axes).T
        if np.all(L >= np.asarray(lo) - pad) and np.all(L <= np.asarray(hi) + pad):
            out.append(i)
    return out


def wires(boxes) -> np.ndarray:
    """(n, 12, 2, 3) the edges of boxes [(centre, half, axes)] in engine space (to draw them)."""
    out = np.zeros((len(boxes), 12, 2, 3))
    s = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], np.float64)
    edges = [(a, b) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count("1") == 1]
    for i, (c, h, ax) in enumerate(boxes):
        corners = (s * np.asarray(h, np.float64)) @ np.asarray(ax, np.float64) + np.asarray(c, np.float64)
        for k, (a, b) in enumerate(edges):
            out[i, k, 0], out[i, k, 1] = corners[a], corners[b]
    return out


def pieces(tris: np.ndarray, gap: float = 12.0, max_pieces: int = 400) -> List[np.ndarray]:
    """Split triangles into separate objects: the parts joined by their corners, then the parts that touch (closer than
    ``gap``) together.  Each piece can then get boxes turned its own way (one mesh often holds the same side of many
    objects - every train car - standing at different angles).  -> [triangle indices]"""
    from .meshbox import _components
    tris = np.asarray(tris, np.float64).reshape(-1, 3, 3)
    comps = _components(tris, 0.5)
    if len(comps) <= 1 or len(comps) > 4000:
        return [np.arange(len(tris))]
    lo = np.array([tris[c].reshape(-1, 3).min(0) for c in comps]) - gap
    hi = np.array([tris[c].reshape(-1, 3).max(0) for c in comps]) + gap
    samp = [None] * len(comps)
    parent = list(range(len(comps)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def pts(k):
        if samp[k] is None:
            p = _samples(tris[comps[k]], gap * 0.8)
            samp[k] = p[:: max(1, len(p) // 3000)]
        return samp[k]

    for i in range(len(comps)):
        ov = np.nonzero(np.all(lo[i + 1:] <= hi[i], 1) & np.all(hi[i + 1:] >= lo[i], 1))[0] + i + 1
        for j in ov:
            if find(i) == find(int(j)):
                continue
            a, b = pts(i), pts(int(j))
            near = False
            for s in range(0, len(a), 512):
                d = ((a[s:s + 512, None, :] - b[None, :, :]) ** 2).sum(2)
                if d.min() <= gap * gap:
                    near = True
                    break
            if near:
                parent[find(int(j))] = find(i)
    groups = {}
    for k, c in enumerate(comps):
        groups.setdefault(find(k), []).append(c)
    out = [np.concatenate(g) for g in groups.values()]
    if len(out) > max_pieces:
        return [np.arange(len(tris))]
    return out
