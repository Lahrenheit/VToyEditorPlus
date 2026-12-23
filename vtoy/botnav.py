"""Where the bots of TOL Revival (BOTS.DLL) can walk on a map: the graph they read from data/dev/maps/<KEY>.txt.

The way of making it is the community's AutoNav (autonav.py of the TOL Revival project, free to use and change), written
again with numpy: the walkable floors of the height map on a grid of 50 units, closed where a wall or a collision box takes
the space of a body, a node each 100 units, joined to its neighbours when the way between them has no hole nor wall.  Then
the routes a player recorded (``gravar_proprio=1`` in data/dev/bots_servidor.ini) are joined to it - a big fall is a way of one
direction - and only what can be reached from the start points stays.

What the bots learn by themselves while they play (data/dev/maps/aprendizado, exploracao) is BOTS.DLL's: by coordinates, on
top of this graph.  It is never touched here.

Nothing here knows about the editor: positions are the engine's (x, y up, z)."""
from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

CELL, RADIUS, STEP, HEAD = 50.0, 38.0, 45.0, 150.0
NODE = 2                    # a node each 2 cells
ISLE = 25                   # bits with fewer nodes than this (roofs, tables) are not ways
SHUT_IN = 1500              # fewer nodes than this from the start points: a place one has to get out of
JUMP = 90.0                 # what a player jumps over (their recordings)
DROP = 600.0                # no fall higher than this one is found by itself (theirs have falls of 5 m in one go)
MOST = 60000                # nodes in a file: BOTS.DLL reads 65000 at most, the recorded ones it adds by itself among them
FALL = 150.0                # recorded: going down more than this is one way only
KINDS = ("spawn", "bandeira", "zona", "bomba", "botao")


# ------------------------------------------------------------------------------------------------------------ names
def key_of(scene: str) -> str:
    """MP_DMT_GARAJE -> DM_GARAJE: the name of the file.  Deathmatch, team deathmatch and Carrera Armada share one; the
    Congelados maps have their own (CONT_GARAJE)."""
    k = os.path.splitext(os.path.basename(str(scene)))[0].upper()
    k = k[3:] if k.startswith("MP_") else k
    for p in ("DMT_", "CA_"):
        if k.startswith(p):
            return "DM_" + k[len(p):]
    return k


def mode_of_key(key: str) -> str:
    """DM_GARAJE -> DM; CONT_GARAJE -> CONT."""
    return key.split("_", 1)[0]


# ------------------------------------------------------------------------------------------------------- the graph
@dataclass
class Graph:
    nodes: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    edges: List[Tuple[int, int, int]] = field(default_factory=list)        # (a, b, 1 = only from a to b)

    def segments(self) -> np.ndarray:
        e = np.asarray([x[:2] for x in self.edges], np.int64).reshape(-1, 2)
        return self.nodes[e] if len(e) else np.zeros((0, 2, 3))


def _triangles(hm) -> Tuple[np.ndarray, np.ndarray]:
    """(n, 3, 3) and the normals' y: the faces of the height map, each once (the sectors repeat them)."""
    seen, tris, up = set(), [], []
    for s in hm.root.walk():
        for f in s.faces:
            c0 = np.asarray(f.contours[0], np.float64).reshape(-1, 3)
            k = tuple(sorted(tuple(int(v) for v in np.rint(p)) for p in c0))
            if k in seen:
                continue
            seen.add(k)
            for c in f.contours:
                c = np.asarray(c, np.float64).reshape(-1, 3)
                for i in range(1, len(c) - 1):
                    tris.append((c[0], c[i], c[i + 1]))
                    up.append(float(f.normal[1]))
    return np.asarray(tris, np.float64).reshape(-1, 3, 3), np.asarray(up, np.float64)


def _hull(pts) -> np.ndarray:
    pts = sorted({(round(float(x), 1), round(float(z), 1)) for x, z in pts})
    if len(pts) < 3:
        return np.asarray(pts, np.float64).reshape(-1, 2)

    def half(seq):
        out = []
        for q in seq:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (q[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (q[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(q)
        return out[:-1]
    return np.asarray(half(pts) + half(pts[::-1]), np.float64)


class Ground:
    """The floors of a map on the grid, and what of them is closed."""

    def __init__(self, hm):
        tris, up = _triangles(hm)
        if not len(tris):
            raise ValueError("this map has no floor collision (.hm): nothing to walk on")
        walk = up > 0.6
        self.x0, self.z0 = float(tris[:, :, 0].min()) - 200.0, float(tris[:, :, 2].min()) - 200.0
        self.w = int((float(tris[:, :, 0].max()) + 200.0 - self.x0) / CELL) + 2
        self.h = int((float(tris[:, :, 2].max()) + 200.0 - self.z0) / CELL) + 2
        levels: Dict[Tuple[int, int], List[float]] = {}
        for t in tris[walk]:
            a, b, c = t
            i0, i1, j0, j1 = self._window(t[:, 0].min(), t[:, 0].max(), t[:, 2].min(), t[:, 2].max(), 1.0)
            if i1 <= i0 or j1 <= j0:
                continue
            d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
            if abs(d) < 1e-6:
                continue
            cx = (self.x0 + np.arange(i0, i1) * CELL)[:, None] - c[0]
            cz = (self.z0 + np.arange(j0, j1) * CELL)[None, :] - c[2]
            l1 = ((b[2] - c[2]) * cx + (c[0] - b[0]) * cz) / d
            l2 = ((c[2] - a[2]) * cx + (a[0] - c[0]) * cz) / d
            l3 = 1.0 - l1 - l2
            y = l1 * a[1] + l2 * b[1] + l3 * c[1]
            for i, j in np.argwhere((l1 >= -1e-4) & (l2 >= -1e-4) & (l3 >= -1e-4)):
                got = levels.setdefault((i0 + int(i), j0 + int(j)), [])
                v = float(y[i, j])
                if all(abs(v - g) > 20.0 for g in got):
                    got.append(v)
        deep = max((len(v) for v in levels.values()), default=1)
        self.y = np.full((self.w, self.h, deep), np.nan)
        for (i, j), v in levels.items():
            self.y[i, j, :len(v)] = v
        self.shut = np.zeros(self.y.shape, bool)
        self.things: List[Tuple[np.ndarray, float, float, bool]] = []          # what closes: (outline, bottom, top, solid)
        for t in tris[~walk]:                                  # walls, steep slopes, ceilings
            self._close(t[:, [0, 2]], float(t[:, 1].min()), float(t[:, 1].max()), False)

    def _window(self, x0, x1, z0, z1, pad):
        """The cells whose middle is in that box, ``pad`` around."""
        i0 = max(0, int(math.ceil((x0 - pad - self.x0) / CELL - 1e-9)))
        i1 = min(self.w, int(math.floor((x1 + pad - self.x0) / CELL + 1e-9)) + 1)
        j0 = max(0, int(math.ceil((z0 - pad - self.z0) / CELL - 1e-9)))
        j1 = min(self.h, int(math.floor((z1 + pad - self.z0) / CELL + 1e-9)) + 1)
        return i0, i1, j0, j1

    def _close(self, ring: np.ndarray, y0: float, y1: float, solid: bool) -> None:
        """No body fits nearer than its radius to that outline (``solid``: nor inside), between those heights."""
        self.things.append((ring, y0, y1, solid))
        i0, i1, j0, j1 = self._window(ring[:, 0].min(), ring[:, 0].max(), ring[:, 1].min(), ring[:, 1].max(), RADIUS)
        if i1 <= i0 or j1 <= j0:
            return
        lv = self.y[i0:i1, j0:j1]
        with np.errstate(invalid="ignore"):
            tall = (y1 > lv + STEP) & (y0 < lv + HEAD)
        if not tall.any():
            return
        px = (self.x0 + np.arange(i0, i1) * CELL)[:, None]
        pz = (self.z0 + np.arange(j0, j1) * CELL)[None, :]
        near = np.full((i1 - i0, j1 - j0), np.inf)
        inside = np.full(near.shape, solid and len(ring) >= 3)
        for (ax, az), (bx, bz) in zip(ring, np.roll(ring, -1, 0)):
            vx, vz = bx - ax, bz - az
            ll = vx * vx + vz * vz
            u = np.zeros(near.shape) if ll < 1e-9 else np.clip(((px - ax) * vx + (pz - az) * vz) / ll, 0.0, 1.0)
            near = np.minimum(near, np.hypot(ax + u * vx - px, az + u * vz - pz))
            if solid:
                inside &= (vx * (pz - az) - vz * (px - ax)) >= 0
        self.shut[i0:i1, j0:j1] |= tall & ((near <= RADIUS) | inside)[:, :, None]

    def free_line(self, a, b) -> bool:
        """Whether a body goes from ``a`` straight over to ``b`` at the height of the higher one: over what is lower than a jump
        (JUMP), with no wall, railing nor ceiling in the way."""
        y = max(a[1], b[1])
        t = np.linspace(0.0, 1.0, 2 + int(math.hypot(b[0] - a[0], b[2] - a[2]) // 15))
        x, z = a[0] + (b[0] - a[0]) * t, a[2] + (b[2] - a[2]) * t
        for ring, y0, y1, solid in self.things:
            if y1 <= y + JUMP or y0 >= y + HEAD or ring[:, 0].min() > x.max() + 25 or ring[:, 0].max() < x.min() - 25 \
                    or ring[:, 1].min() > z.max() + 25 or ring[:, 1].max() < z.min() - 25:
                continue
            inside = np.full(len(t), solid and len(ring) >= 3)
            for (ax, az), (bx, bz) in zip(ring, np.roll(ring, -1, 0)):
                vx, vz = bx - ax, bz - az
                ll = vx * vx + vz * vz
                u = np.zeros(len(t)) if ll < 1e-9 else np.clip(((x - ax) * vx + (z - az) * vz) / ll, 0.0, 1.0)
                if (np.hypot(ax + u * vx - x, az + u * vz - z) <= 25.0).any():
                    return False
                inside &= (vx * (z - az) - vz * (x - ax)) >= 0
            if inside.any():
                return False
        return True

    def close_boxes(self, boxes) -> None:
        """``boxes``: collision boxes, each (4x4 matrix, half sizes)."""
        signs = np.array([(a, b, c) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)], np.float64)
        for m, h in boxes:
            m = np.asarray(m, np.float64).reshape(4, 4)
            c = (signs * np.asarray(h, np.float64)) @ m[:3, :3] + m[3, :3]
            y0, y1 = float(c[:, 1].min()), float(c[:, 1].max())
            ring = _hull(c[:, [0, 2]])
            if y1 - y0 >= 1.0 and len(ring) >= 2:
                self._close(ring, y0, y1, True)

    def _at(self, i, j, h):
        """(the floor nearest in height to ``h`` on each cell, its number, whether one can step there)."""
        ok = (i >= 0) & (j >= 0) & (i < self.w) & (j < self.h)
        ii, jj = np.where(ok, i, 0), np.where(ok, j, 0)
        lv = self.y[ii, jj]
        d = np.where(np.isnan(lv), np.inf, np.abs(lv - h[:, None]))
        k = d.argmin(1)
        r = np.arange(len(k))
        return lv[r, k], k, ok & (d[r, k] <= STEP) & ~self.shut[ii, jj, k]

    def graph(self) -> Graph:
        I, J, K = np.nonzero(~np.isnan(self.y) & ~self.shut)
        m = (I % NODE == 0) & (J % NODE == 0)
        I, J, K = I[m], J[m], K[m]
        if not len(I):
            return Graph()
        num = np.full(self.y.shape, -1, np.int64)
        num[I, J, K] = np.arange(len(I))
        H = self.y[I, J, K]
        pairs = []
        for di, dj in ((NODE, 0), (0, NODE), (NODE, NODE), (NODE, -NODE)):
            hi, hj = di // 2, dj // 2
            h1, _k, good = self._at(I + hi, J + hj, H)
            if di and dj:                                      # across a corner: both cells beside it too
                good &= self._at(I + hi, J, H)[2] & self._at(I, J + hj, H)[2]
            _h2, k2, ok2 = self._at(I + di, J + dj, np.where(np.isnan(h1), 0.0, h1))
            good &= ok2
            a = np.nonzero(good)[0]
            pairs.append(np.stack([a, num[I[a] + di, J[a] + dj, k2[a]]], 1))
        e = np.concatenate(pairs)
        e = e[e[:, 1] >= 0]
        nodes = np.stack([self.x0 + I * CELL, H, self.z0 + J * CELL], 1)
        part = _parts(len(nodes), e)
        keep = np.bincount(part)[part] >= ISLE
        new = np.cumsum(keep) - 1
        e = e[keep[e[:, 0]] & keep[e[:, 1]]]
        return Graph(nodes[keep], [(int(new[a]), int(new[b]), 0) for a, b in e])


def _parts(n: int, e: np.ndarray) -> np.ndarray:
    """The number of the bit each node is in (nodes joined by edges)."""
    adj: List[List[int]] = [[] for _ in range(n)]
    for a, b in e.tolist():
        adj[a].append(b)
        adj[b].append(a)
    part, k = np.full(n, -1, np.int64), 0
    for s in range(n):
        if part[s] >= 0:
            continue
        part[s], todo = k, [s]
        while todo:
            for v in adj[todo.pop()]:
                if part[v] < 0:
                    part[v] = k
                    todo.append(v)
        k += 1
    return part


class _Near:
    """The first ``n`` nodes on a coarse grid, to find the nearest to a point."""

    def __init__(self, nodes):
        self.p: List[Tuple[float, float, float]] = []
        self.g: Dict[Tuple[int, int], List[int]] = {}
        for q in nodes:
            self.add(q)

    def add(self, q) -> int:
        q = (float(q[0]), float(q[1]), float(q[2]))
        self.p.append(q)
        self.g.setdefault((int(q[0] // 100), int(q[2] // 100)), []).append(len(self.p) - 1)
        return len(self.p) - 1

    def find(self, p, wide: float, tall: float) -> int:
        best, bd, r = -1, wide, int(math.ceil(wide / 100.0))
        gx, gz = int(p[0] // 100), int(p[2] // 100)
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                for i in self.g.get((gx + dx, gz + dz), ()):
                    q = self.p[i]
                    if abs(q[1] - p[1]) <= tall:
                        d = math.hypot(q[0] - p[0], q[2] - p[2])
                        if d < bd:
                            best, bd = i, d
        return best


def add_routes(g: Graph, routes) -> Tuple[Graph, int]:
    """The ways a player recorded, joined to the graph.  -> it, and how many of their points were on this map."""
    near = _Near(g.nodes)
    edges = {(min(a, b), max(a, b)) if not o else (a, b): o for a, b, o in g.edges}
    used = 0
    for r in routes:
        prev = None
        for p in r:
            a = near.find(p, 130.0, 80.0)
            if a < 0 and near.find(p, 400.0, 150.0) < 0:       # off this map (another mode's layout)
                prev = None
                continue
            if a < 0 or math.hypot(near.p[a][0] - p[0], near.p[a][2] - p[2]) > 45.0:
                c = near.add(p)
                if a >= 0:
                    edges[(a, c)] = 0
                a = c
            if prev is not None and prev != a:
                drop = near.p[prev][1] - near.p[a][1]
                if abs(drop) < FALL:
                    edges.setdefault((min(prev, a), max(prev, a)), 0)
                elif drop >= FALL:
                    edges[(prev, a)] = 1
            prev = a
            used += 1
    return Graph(np.asarray(near.p, np.float64).reshape(-1, 3), [(a, b, o) for (a, b), o in edges.items()]), used


def join_starts(ground: Ground, g: Graph, starts, each: int = 6) -> Tuple[Graph, int]:
    """Where a player is born and cannot walk out - a platform, a ledge, a room behind a low wall - he jumps or drops out: the
    ways from there to the biggest place with start points, next to it and with nothing in between.  A drop is of one direction.
    -> it, and how many."""
    n = 0
    if not len(g.nodes):
        return g, n
    near = _Near(g.nodes)
    at = [i for i in (near.find(p, 250.0, 200.0) for p in starts) if i >= 0]
    for _ in range(20):
        part = _parts(len(g.nodes), np.asarray([e[:2] for e in g.edges], np.int64).reshape(-1, 2))
        size = np.bincount(part)
        zones = sorted({int(part[i]) for i in at}, key=lambda z: size[z])
        new = []
        for z in zones[:-1]:
            Q = np.nonzero(part == z)[0]
            others = np.nonzero(np.isin(part, [o for o in zones if size[o] > size[z] or (size[o] == size[z] and o > z)]))[0]
            q, m = g.nodes[Q], g.nodes[others]
            box = ((m[:, 0] > q[:, 0].min() - 210) & (m[:, 0] < q[:, 0].max() + 210) & (m[:, 2] > q[:, 2].min() - 210) & (m[:, 2] < q[:, 2].max() + 210))
            others, m = others[box], m[box]
            pairs = []
            for i in range(0, len(q) if len(m) else 0, 300):
                d = np.hypot(q[i:i + 300, None, 0] - m[None, :, 0], q[i:i + 300, None, 2] - m[None, :, 2])
                dy = m[None, :, 1] - q[i:i + 300, None, 1]
                a, b = np.nonzero((d <= 205.0) & (d >= 40.0) & (dy <= JUMP) & (dy >= -DROP))
                pairs += [(d[k, j] + abs(dy[k, j]), int(Q[i + k]), int(others[j])) for k, j in zip(a, b)]
            got = []
            for tries, (_w, a, b) in enumerate(sorted(pairs)):
                if len(got) >= each or tries > 4000:
                    break
                if all(math.hypot(*(g.nodes[a] - g.nodes[c])[[0, 2]]) > 250.0 for c, _d in got) and ground.free_line(g.nodes[a], g.nodes[b]):
                    got.append((a, b))
            if got:
                new = [(a, b, 1) if g.nodes[a][1] - g.nodes[b][1] > JUMP else (min(a, b), max(a, b), 0) for a, b in got]
                break
        if not new:
            break
        n += len(new)
        g = Graph(g.nodes, g.edges + new)
    return g, n


def shut_in(g: Graph, starts) -> int:
    """How many of ``starts`` are not joined to the place where most of them are."""
    near = _Near(g.nodes)
    part = _parts(len(g.nodes), np.asarray([e[:2] for e in g.edges], np.int64).reshape(-1, 2))
    z = [int(part[i]) for i in (near.find(p, 250.0, 200.0) for p in starts) if i >= 0]
    return len(z) - max((z.count(q) for q in set(z)), default=0)


def _on_grid(g: Graph) -> np.ndarray:
    """Which of the nodes are of the grid (the others were recorded): the place in their 100 units that most have."""
    q = np.rint(g.nodes[:, [0, 2]]).astype(np.int64) % 100
    if not len(q):
        return np.zeros(0, bool)
    k = q[:, 0] * 100 + q[:, 1]
    top = np.bincount(k).argmax()
    d = np.abs(q - [top // 100, top % 100])
    return (np.minimum(d, 100 - d) <= 1).all(1)


def recorded_in(g: Graph) -> List[List[Tuple[float, float, float]]]:
    """The ways a player recorded that are in a graph made before (their recording may not be there any more), as routes."""
    on = _on_grid(g)
    p = [tuple(float(v) for v in q) for q in g.nodes]
    return [[p[a], p[b]] for a, b, o in g.edges
            if o or not (on[a] and on[b]) or math.hypot(p[a][0] - p[b][0], p[a][2] - p[b][2]) > 145.0 or abs(p[a][1] - p[b][1]) > 2 * STEP]


def reached(g: Graph, starts) -> Tuple[Graph, List[int]]:
    """What can be walked to from ``starts``.  -> it, and which of them are not next to any way (their numbers)."""
    near = _Near(g.nodes)
    adj: List[List[int]] = [[] for _ in near.p]
    for a, b, o in g.edges:
        adj[a].append(b)
        if not o:
            adj[b].append(a)
    first, off = set(), []
    for n, p in enumerate(starts):
        i = near.find(p, 250.0, 200.0)
        first.add(i) if i >= 0 else off.append(n)
    seen, todo = set(first), list(first)
    while todo:
        for v in adj[todo.pop()]:
            if v not in seen:
                seen.add(v)
                todo.append(v)
    keep = sorted(seen)
    new = {o: i for i, o in enumerate(keep)}
    return Graph(g.nodes[keep] if keep else np.zeros((0, 3)), [(new[a], new[b], o) for a, b, o in g.edges if a in new and b in new]), off


def trimmed(g: Graph, points, most: int = MOST) -> Graph:
    """A graph with more than ``most`` nodes (the ground for kilometres round the map) cut to the ones nearest, walking, to
    ``points``; the ways between them stay."""
    if len(g.nodes) <= most:
        return g
    near = _Near(g.nodes)
    adj: List[List[int]] = [[] for _ in near.p]
    for a, b, _o in g.edges:
        adj[a].append(b)
        adj[b].append(a)
    goals = {i for i in (near.find(p, 250.0, 200.0) for p in points) if i >= 0}
    keep: Dict[int, None] = {}
    left = set(goals)
    while left:                                                # each bit of the map: from one of its points to the others in it
        first = min(left)
        back, todo = {first: -1}, [first]
        for i in todo:
            for v in adj[i]:
                if v not in back:
                    back[v] = i
                    todo.append(v)
        for i in left & back.keys():
            while i >= 0 and i not in keep:
                keep[i] = None
                i = back[i]
        left -= back.keys()
    todo = list(keep)
    for i in todo:
        if len(todo) >= most:
            break
        for v in adj[i]:
            if v not in keep:
                keep[v] = None
                todo.append(v)
    seen = np.zeros(len(near.p), bool)
    seen[list(keep)] = True
    new = np.cumsum(seen) - 1
    return Graph(g.nodes[seen], [(int(new[a]), int(new[b]), o) for a, b, o in g.edges if seen[a] and seen[b]])


def is_near(g: Graph, items) -> List[bool]:
    """Whether a way passes next to each of ``items`` (of an Aims): 2.5 m; a flag can be high up on its pole, and
    a bomb zone is the middle of what has to be blown up, that can be big: 5 m."""
    out = []
    for kind, _t, p in items:
        d = np.hypot(g.nodes[:, 0] - p[0], g.nodes[:, 2] - p[2]) <= (500.0 if kind == "zona" else 250.0)
        dy = g.nodes[:, 1] - p[1]
        out.append(bool((d & (dy <= 200.0) & (dy >= (-900.0 if kind == "bandeira" else -300.0))).any()))
    return out


def read_routes(path: str) -> List[List[Tuple[float, float, float]]]:
    """A recording: a line ``x y z`` a point, ``-`` between stretches."""
    out: List[list] = [[]]
    with open(path, encoding="latin-1") as f:
        for line in f:
            w = line.split()
            if w == ["-"]:
                out.append([])
                continue
            try:
                p = tuple(float(v) for v in w[:3])
            except ValueError:
                continue
            if len(p) != 3 or not all(math.isfinite(v) for v in p):
                continue
            if p == (0.0, 0.0, 0.0):
                out.append([])
            else:
                out[-1].append(p)
    return [r for r in out if r]


# --------------------------------------------------------------------------------------------------------- the file
@dataclass
class Aims:
    """What there is to do on one scene: [(kind of KINDS, team or None, (x, y, z))]."""
    scene: str
    items: List[Tuple[str, Optional[int], Tuple[float, float, float]]] = field(default_factory=list)

    def of(self, *kinds) -> list:
        return [p for k, _t, p in self.items if k in kinds]


def aims_of(name: str, scene) -> Aims:
    """The start points, flags, bomb zones, bombs and buttons of a parsed scene."""
    out = Aims(os.path.splitext(os.path.basename(name))[0].upper())
    kinds = {"mp_bombzone": "zona", "mp_bomba": "bomba", "mp_boton": "botao"}
    for r in scene.modules:
        k, p = r.clean_name.lower(), r.parsed
        if p is None:
            continue
        if k == "mp_cstartpoint":
            out.items.append(("spawn", int(p.team), tuple(float(v) for v in p.position)))
        elif k == "mp_flag" or k in kinds:
            at = tuple(float(v) for v in np.asarray(p.transform)[3, :3])
            if k == "mp_flag":                                 # (as AutoNav tells them: 0 the red one, 1 the yellow one)
                out.items.append(("bandeira", int("amarill" in (str(r.object_name) + str(p.model_name)).lower()), at))
            else:
                out.items.append((kinds[k], None, at))
    return out


def text_of(key: str, aims: Sequence[Aims], g: Graph) -> str:
    L = [f"# Torrente Online - mapa {key} (VToyEditor Plus+, metodo AutoNav de TOL Revival)",
         "# cena <nome> / spawn <time> x y z / bandeira <time 0=roja 1=amarilla> x y z / zona x y z / bomba x y z / botao x y z"]
    for a in aims:
        L.append(f"cena {a.scene}")
        L += [" ".join([k] + ([str(t)] if t is not None else []) + ["%.0f" % v for v in p]) for k, t, p in a.items]
    L.append(f"nos {len(g.nodes)}")
    L += ["%.0f %.0f %.0f" % tuple(p) for p in g.nodes]
    L.append(f"arestas {len(g.edges)}")
    L += [f"{a} {b}" + (" 1" if o else "") for a, b, o in g.edges]
    return "\r\n".join(L) + "\r\n"


def parse(text: str) -> Tuple[List[Aims], Graph]:
    """A <KEY>.txt back.  ValueError when it is not one."""
    aims: List[Aims] = []
    lines = [x for x in (y.strip() for y in text.splitlines()) if x and not x.startswith("#")]
    i, nodes, edges = 0, [], []
    try:
        while i < len(lines):
            w = lines[i].split()
            i += 1
            if w[0] == "cena":
                aims.append(Aims(w[1].upper()))
            elif w[0] in KINDS and aims:
                team = int(w[1]) if w[0] in ("spawn", "bandeira") else None
                p = tuple(float(v) for v in w[-3:])
                aims[-1].items.append((w[0], team, p))
            elif w[0] == "nos":
                n = int(w[1])
                nodes = [tuple(float(v) for v in x.split()[:3]) for x in lines[i:i + n]]
                i += n
            elif w[0] == "arestas":
                n = int(w[1])
                edges = [(int(e[0]), int(e[1]), int(len(e) > 2 and e[2] == "1")) for e in (x.split() for x in lines[i:i + n])]
                i += n
    except (ValueError, IndexError) as e:
        raise ValueError(f"not a map of ways for the bots: {e}")
    if not nodes or any(not (0 <= a < len(nodes) and 0 <= b < len(nodes)) for a, b, _o in edges):
        raise ValueError("not a map of ways for the bots")
    return aims, Graph(np.asarray(nodes, np.float64), edges)


def picture(g: Graph, routes, aims: Sequence[Aims], size: int = 1000):
    """From above (a PIL image): the ways coloured by height, recordings yellow, start points green, flags, zones."""
    from PIL import Image, ImageDraw
    pts = np.concatenate([g.nodes] + [np.asarray(r, np.float64) for r in routes] or [np.zeros((1, 3))])
    x0, x1, z0, z1 = pts[:, 0].min(), pts[:, 0].max(), pts[:, 2].min(), pts[:, 2].max()
    s = size / max(x1 - x0, z1 - z0, 1.0)
    y0, y1 = float(g.nodes[:, 1].min()), float(g.nodes[:, 1].max()) + 1.0
    im = Image.new("RGB", (int((x1 - x0) * s) + 20, int((z1 - z0) * s) + 20), (15, 15, 20))
    dr = ImageDraw.Draw(im)

    def at(p):
        return 10 + (p[0] - x0) * s, 10 + (z1 - p[2]) * s
    for a, b, o in g.edges:
        t = (g.nodes[a][1] - y0) / (y1 - y0)
        dr.line([at(g.nodes[a]), at(g.nodes[b])], fill=(255, 90, 90) if o else (int(60 + 150 * t), int(90 + 80 * (1 - t)), int(200 * (1 - t) + 40)))
    for r in routes:
        if len(r) > 1:
            dr.line([at(p) for p in r], fill=(255, 255, 0), width=2)
    for a in aims:
        for k, t, p in a.items:
            col = {"spawn": (0, 255, 0), "bandeira": (255, 220, 0) if t else (255, 0, 0), "zona": (255, 0, 255), "bomba": (255, 128, 0),
                   "botao": (0, 255, 255)}[k]
            (x, y), rr = at(p), 4 if k == "spawn" else 9
            dr.ellipse([x - rr, y - rr, x + rr, y + rr], outline=col, width=3)
    return im


# maps whose modes are the same place (AutoNav's list): what is recorded in one mode is good for the others
SAME_PLACE = ("INDUSTRIAL", "MARB", "LOVEBOAT", "MOONLIGHT", "VERTIGO")


def recording_for(file_name: str, key: str, also: Sequence[str] = ()) -> bool:
    """Whether a recording (<KEY>.txt or <SCENE>.txt) is of that map: the same key; a Congelados one, those of its deathmatch
    map, and the other way round (FT_ is what they were called); or one of the names in ``also``."""
    n = os.path.splitext(os.path.basename(file_name))[0].upper()
    if n.endswith("_BOTS") or not re.fullmatch(r"[\w\-]+", n):
        return False
    n = key_of(n)
    (m1, _, b1), (m2, _, b2) = n.partition("_"), key.upper().partition("_")
    team = ("DM", "CONT", "FT")
    return n == key.upper() or (b1 == b2 and (b1 in SAME_PLACE or (m1 in team and m2 in team))) or n in {key_of(a.strip()) for a in also}
