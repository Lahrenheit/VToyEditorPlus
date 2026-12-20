"""Fewer triangles for a map that has too many (big Counter-Strike maps: inferno, cobblestone...).

The game's own maps have up to about 40 000 triangles (mp_b_gotico, mp_do_plaza) in up to 840 meshes.  A .bsp cuts
every wall and floor into many pieces (the compiler splits faces along its tree), so a flat wall of one texture often
arrives as dozens of triangles.  Here the pieces of one flat surface with the same texture are joined again:

* triangles of one submesh (one material) on the same plane whose texture coordinates follow the same rule (the uv
  of a flat face is an affine function of the position: the texture keeps its place exactly) are grown into convex
  polygons, two neighbours at a time while the union stays convex;
* points in the middle of a straight edge are dropped only when no other triangle of the mesh uses them (no cracks);
* each polygon becomes a fan again: n - 2 triangles.

Nothing moves and no texture shifts.  Meshes with a second texture (light pages, glow) are left as they are: their
second coordinates belong to the old pieces.

    reduce_submesh(vertices, indices) -> (vertices, indices) or None (nothing to gain)
    reduce_opt(opt)                   -> {'before', 'after', 'meshes'}
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np

GAME_TRIANGLES = 45000        # a bit over the heaviest map of the game (40 135: mp_b_gotico / mp_do_plaza)
GAME_MESHES = 971             # the most meshes a map of the game has (see CHANGELOG)


def _plane_key(p: np.ndarray, n: np.ndarray) -> tuple:
    d = float(n @ p)
    return (round(float(n[0]), 3), round(float(n[1]), 3), round(float(n[2]), 3), round(d, 0))


def _uv_rule(P: np.ndarray, UV: np.ndarray):
    """The affine map position -> uv of a triangle (2 x 4), or None for a degenerate one."""
    a, b, c = P
    e1, e2 = b - a, c - a
    n = np.cross(e1, e2)
    if np.linalg.norm(n) < 1e-9:
        return None
    M = np.array([e1, e2, n])
    try:
        inv = np.linalg.inv(M)
    except np.linalg.LinAlgError:
        return None
    du = np.array([UV[1] - UV[0], UV[2] - UV[0], [0.0, 0.0]])     # uv change along e1, e2, n (none)
    G = inv @ du                                                  # 3 x 2: d(uv)/d(position)
    off = UV[0] - a @ G
    return np.concatenate([G.T, off[:, None]], axis=1)            # 2 x 4


def _convex(poly: List[int], P2: Dict[int, np.ndarray]) -> bool:
    n = len(poly)
    sign = 0
    for i in range(n):
        a, b, c = P2[poly[i]], P2[poly[(i + 1) % n]], P2[poly[(i + 2) % n]]
        z = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(z) < 1e-7:
            continue
        s = 1 if z > 0 else -1
        if sign == 0:
            sign = s
        elif s != sign:
            return False
    return True


def _join(p: List[int], q: List[int], a: int, b: int) -> Optional[List[int]]:
    """Union of polygons p (has edge a->b) and q (has edge b->a) along that edge."""
    i = p.index(a)
    if p[(i + 1) % len(p)] != b:
        return None
    j = q.index(b)
    if q[(j + 1) % len(q)] != a:
        return None
    pr = p[i + 1:] + p[:i + 1]          # starts at b, ends at a
    qr = q[j + 1:] + q[:j + 1]          # starts at a, ends at b
    out = pr[:-1] + qr[:-1]              # b .. (before a), a .. (before b)
    if len(set(out)) != len(out):
        return None
    return out


def reduce_submesh(V: np.ndarray, idx: np.ndarray, tol: float = 0.02):
    """(new vertices, new indices) with flat pieces joined, or None when nothing gets smaller."""
    if "uv2" in (V.dtype.names or ()):
        return None
    T = np.asarray(idx, np.int64).reshape(-1, 3)
    if len(T) < 4:
        return None
    pos = V["pos"].astype(np.float64)
    uv = V["uv"].astype(np.float64)
    # vertices at one place with one uv are one point (the .bsp import gives each face its own)
    key = np.round(np.concatenate([pos, uv * 4096.0], 1), 2)
    _u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    T2 = inv[T]
    usage = np.zeros(len(first), np.int64)
    np.add.at(usage, T2.reshape(-1), 1)
    groups: Dict[tuple, List[int]] = {}
    rules = {}
    for t, tri in enumerate(T2):
        P = pos[first[tri]]
        n = -np.cross(P[1] - P[0], P[2] - P[0])
        ln = np.linalg.norm(n)
        if ln < 1e-6:
            continue
        n /= ln
        R = _uv_rule(P, uv[first[tri]])
        if R is None:
            continue
        k = _plane_key(P[0], n) + tuple(np.round(R.reshape(-1), 4))
        groups.setdefault(k, []).append(t)
        rules[k] = n
    out_tris: List[Tuple[int, int, int]] = []
    done = np.zeros(len(T2), bool)
    for k, ts in groups.items():
        if len(ts) < 2:
            continue
        n = rules[k]
        u = np.cross(n, [0.0, 1.0, 0.0] if abs(n[1]) < 0.9 else [1.0, 0.0, 0.0])
        u /= np.linalg.norm(u)
        w = np.cross(n, u)
        polys = [list(T2[t]) for t in ts]
        P2 = {}
        for p in polys:
            for v in p:
                if v not in P2:
                    q = pos[first[v]]
                    P2[v] = np.array([q @ u, q @ w])
        alive = list(range(len(polys)))
        changed = True
        while changed:
            changed = False
            edge = {}
            for pi in alive:
                p = polys[pi]
                for i in range(len(p)):
                    edge[(p[i], p[(i + 1) % len(p)])] = pi
            for (a, b), pi in list(edge.items()):
                qi = edge.get((b, a))
                if qi is None or qi == pi or polys[pi] is None or polys[qi] is None:
                    continue
                if (a, b) not in edge or edge[(a, b)] != pi:
                    continue
                j = _join(polys[pi], polys[qi], a, b)
                if j is None or not _convex(j, P2):
                    continue
                polys[pi], polys[qi] = j, None
                alive.remove(qi)
                for i in range(len(j)):
                    edge[(j[i], j[(i + 1) % len(j)])] = pi
                changed = True
        for pi in alive:
            p = polys[pi]
            # drop points in the middle of a straight edge that nothing else uses (they only added triangles)
            q = list(p)
            i = 0
            while len(q) > 3 and i < len(q):
                a, b, c = P2[q[i - 1]], P2[q[i]], P2[q[(i + 1) % len(q)]]
                z = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
                inner = sum(1 for t in ts if q[i] in T2[t])
                if abs(z) < tol * max(1.0, np.hypot(c[0] - a[0], c[1] - a[1])) and usage[q[i]] == inner:
                    q.pop(i)
                    continue
                i += 1
            for i in range(1, len(q) - 1):
                out_tris.append((q[0], q[i], q[i + 1]))
        done[ts] = True
    for t in np.nonzero(~done)[0]:
        out_tris.append(tuple(T2[t]))
    if len(out_tris) >= len(T2):
        return None
    used = np.unique(np.array(out_tris).reshape(-1))
    remap = -np.ones(len(first), np.int64)
    remap[used] = np.arange(len(used))
    NV = V[first[used]].copy()
    NI = remap[np.array(out_tris)].reshape(-1)
    return NV, NI


def triangle_count(opt) -> int:
    n = 0
    for me in opt.meshes:
        for part in me.lods[0].parts:
            for sm in part.submeshes:
                if sm.vertices is not None:
                    n += len(sm.indices) // 3
    return n


def reduce_opt(opt, meshes=None) -> dict:
    """Join flat pieces in every submesh (of every level of detail) of the map's meshes (or of ``meshes``)."""
    before = triangle_count(opt)
    touched = 0
    for mi, me in enumerate(opt.meshes):
        if meshes is not None and mi not in meshes:
            continue
        hit = False
        for lod in me.lods:
            for part in lod.parts:
                for sm in part.submeshes:
                    if sm.vertices is None or len(sm.indices) < 12 or sm.remap is not None:
                        continue
                    r = reduce_submesh(sm.vertices, sm.indices)
                    if r is None:
                        continue
                    sm.vertices, sm.indices = r[0], r[1].astype(np.uint16)
                    hit = True
        if hit:
            touched += 1
    return {"before": before, "after": triangle_count(opt), "meshes": touched}
