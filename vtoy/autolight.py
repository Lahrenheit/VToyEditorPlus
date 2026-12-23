"""Automatic lightmaps for a map: the light of its own lamps (the .opt's point / spot lights), a sun with shadows and an
ambient light, baked into light pages the way the light of a CS map goes in (see ``lightmap``): every mesh gets a
second texture (an atlas page, 128 = as bright as without it, the game draws  texture x page x 2) and second texture
coordinates.

    bake(opt, settings, progress)      -> Bake   (only computes: the map is not touched; can run in a thread)
    apply_bake(opt, bake, write, name) -> counts (gives the meshes their page; write(name, rgb) -> texture file name)
    lightmap.strip(opt) takes it off again (the pages are named <map>_lmN.tex, like the CS light's).

Everything in numpy (the editor runs on the user's PC without a compiler): flat light per chart of coplanar
triangles, shadows of the lamps by ray tests against the map's triangles near each ray, the sun's by a shadow map.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

from . import lightmap as LM

PAGE = 512


@dataclass
class LightSettings:
    """The game already lights its maps (the .opt's directional lights, per vertex); a light page multiplies that
    (128 = unchanged).  So the page holds what the game does not do: the shadows of the sun, the light pools of the
    lamps (with their shadows) and an overall brightness."""
    texel: float = 48.0                    # map units (cm) per light texel
    brightness: float = 1.0                # the whole map (1 = as the game lights it)
    shadows: bool = True
    shadow_strength: float = 0.45          # how much darker the sun's shadows are (0 = none, 1 = black)
    sun: bool = True
    sun_from_map: bool = True              # the direction of the map's strongest directional light
    sun_elevation: float = 50.0            # (when not from the map) degrees above the horizon
    sun_azimuth: float = 35.0              # degrees, 0 = towards +Z, 90 = towards +X
    map_lights: bool = True                # the .opt's point / spot lights (lamps)
    lamp_strength: float = 0.8
    max_pages: int = 8
    page: int = PAGE
    meshes: Optional[List[int]] = None     # only these mesh numbers (None: every mesh that can be lit)
    models: bool = True                    # the scene's .nfo objects (trees, snowmen, cars...) cast shadows too


class _Sky:
    """Skyline packer of one light page (fills the gaps a shelf packer leaves)."""

    def __init__(self, size: int):
        self.size = size
        self.img = np.zeros((size, size, 3), np.float64)
        self.sky = [(0, 0, size)]                          # (x, y, width): the top of what is placed

    def _find(self, sky, w, h):
        best = None
        for i in range(len(sky)):
            x = sky[i][0]
            if x + w > self.size:
                break
            y, need, j = 0, w, i
            while need > 0:
                y = max(y, sky[j][1])
                need -= sky[j][2]
                j += 1
            if y + h <= self.size and (best is None or (y + h, x) < (best[1] + h, best[0])):
                best = (x, y, i)
        return best

    @staticmethod
    def _place(sky, x, y, w, h, i):
        new = (x, y + h, w)
        out = sky[:i]
        end = x + w
        rest = []
        for sx, sy, sw in sky[i:]:
            if sx + sw <= end:
                continue
            if sx < end:
                rest.append((end, sy, sx + sw - end))
            else:
                rest.append((sx, sy, sw))
        merged = []
        for seg in out + [new] + rest:
            if merged and merged[-1][1] == seg[1]:
                merged[-1] = (merged[-1][0], seg[1], merged[-1][2] + seg[2])
            else:
                merged.append(seg)
        return merged

    def put(self, w, h):
        f = self._find(self.sky, w, h)
        if f is None:
            return None
        x, y, i = f
        self.sky = self._place(self.sky, x, y, w, h, i)
        return x, y

    def fits(self, sizes) -> bool:
        sky = list(self.sky)
        for w, h in sizes:
            f = self._find(sky, w, h)
            if f is None:
                return False
            sky = self._place(sky, f[0], f[1], w, h, f[2])
        return True


@dataclass
class _Chart:
    mesh: int
    tris: np.ndarray                       # indices into the mesh's triangle list
    u: np.ndarray                          # plane basis
    v: np.ndarray
    n: np.ndarray                          # the lit side
    d: float
    umin: float
    vmin: float
    ts: float                              # texel size of this chart
    w: int
    h: int
    light: Optional[np.ndarray] = None     # (h, w, 3) 0..2
    cell: Tuple[int, int, int] = (0, 0, 0)  # page, x, y


@dataclass
class Bake:
    jobs: list                             # [(mesh index, [(submesh, triangles, vertex records)])]
    charts: List[_Chart]
    tri_chart: Dict[int, np.ndarray]       # mesh index -> chart of each of its triangles
    pages: List[np.ndarray] = field(default_factory=list)
    texel: float = 48.0
    info: dict = field(default_factory=dict)


# --------------------------------------------------------------------------------------------------- geometry
def _jobs(opt, only=None):
    """Meshes that can take a light page: drawn where they are (not a prop's model), no second texture of their own
    (a glow / gradient of the game's maps) unless it is a light page already."""
    import re
    used = {p.mesh_index for p in opt.props}
    jobs = []
    for mi, m in enumerate(opt.meshes):
        if only is not None and mi not in only:
            continue
        if mi in used or not m.lods:
            continue
        if any(len(mat.textures) > 1 and not re.search(r"_lm\d+(_\d+)?\.tex$", str(mat.textures[1]), re.I)
               for mat in m.materials):
            continue
        subs = []
        for part in m.lods[0].parts:
            for sm in part.submeshes:
                if sm.vertices is None or len(sm.indices) < 3 or sm.remap is not None:
                    continue
                idx = np.asarray(sm.indices, np.int64)[: len(sm.indices) // 3 * 3].reshape(-1, 3)
                idx = idx[(idx < len(sm.vertices)).all(1)]
                if not len(idx):
                    continue
                world = np.asarray(sm.vertices["pos"], np.float64)
                subs.append((sm, world[idx], sm.vertices[idx]))
        if subs:
            jobs.append((mi, subs))
    return jobs


def occluders(opt) -> np.ndarray:
    """Every triangle that casts a shadow (meshes where they are and props), (n, 3, 3)."""
    from . import autohm
    used = {p.mesh_index for p in opt.props}
    out = []
    for kind, n in (("mesh", len(opt.meshes)), ("prop", len(opt.props))):
        for i in range(n):
            if kind == "mesh" and i in used:
                continue
            try:
                t, _f = autohm.triangles_of(opt, kind, i)
            except Exception:
                continue
            if len(t):
                out.append(np.asarray(t, np.float64))
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def _groups(tri: np.ndarray, nrm: np.ndarray) -> np.ndarray:
    """Group id of each triangle: triangles sharing an edge on the same plane (and lit side) go together."""
    n = len(tri)
    parent = np.arange(n)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    if n == 0:
        return parent
    keys = np.round(tri.reshape(-1, 3) * 2.0).astype(np.int64)
    _u, vid = np.unique(keys, axis=0, return_inverse=True)
    vid = vid.reshape(-1, 3)
    e = np.concatenate([np.sort(vid[:, [0, 1]], 1), np.sort(vid[:, [1, 2]], 1), np.sort(vid[:, [2, 0]], 1)])
    owner = np.tile(np.arange(n), 3)
    code = e[:, 0] * (int(vid.max()) + 1) + e[:, 1]
    order = np.argsort(code, kind="stable")
    code, owner = code[order], owner[order]
    same = np.nonzero(code[1:] == code[:-1])[0]
    a, b = owner[same], owner[same + 1]
    d = np.einsum("ij,ij->i", nrm, tri[:, 0])
    ok = (np.einsum("ij,ij->i", nrm[a], nrm[b]) > 0.996) & (np.abs(d[a] - d[b]) < 1.0)
    for x, y in zip(a[ok], b[ok]):
        rx, ry = find(int(x)), find(int(y))
        if rx != ry:
            parent[ry] = rx
    return np.array([find(i) for i in range(n)])


def _basis(n: np.ndarray):
    ref = np.array([0.0, 1.0, 0.0]) if abs(n[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = np.cross(ref, n)
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    return u, v


def _mesh_charts(mi, subs, texel: float, maxsize: int, base: int):
    tri = np.concatenate([t for _sm, t, _r in subs])
    rec = np.concatenate([r for _sm, _t, r in subs])
    geo = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(geo, axis=1)
    geo = geo / np.maximum(ln, 1e-9)[:, None]
    facing = rec["nrm"].astype(np.float64).mean(1)
    flip = np.einsum("ij,ij->i", geo, facing) < 0
    geo[flip] *= -1.0
    degenerate = ln < 1e-6
    geo[degenerate] = np.where(np.linalg.norm(facing[degenerate], axis=1, keepdims=True) > 1e-6,
                               facing[degenerate], [0.0, 1.0, 0.0])
    geo /= np.maximum(np.linalg.norm(geo, axis=1), 1e-9)[:, None]
    gid = _groups(tri, geo)
    tc = np.full(len(tri), -1, np.int64)
    out = []
    for g in np.unique(gid):
        ids = np.nonzero(gid == g)[0]
        nn = geo[ids[np.argmax(ln[ids])]]
        u, v = _basis(nn)
        pts = tri[ids].reshape(-1, 3)
        U, V = pts @ u, pts @ v
        umin, umax, vmin, vmax = U.min(), U.max(), V.min(), V.max()
        ts = texel
        w = int(math.ceil((umax - umin) / ts)) + 1
        h = int(math.ceil((vmax - vmin) / ts)) + 1
        if max(w, h) > maxsize:                            # a very big wall: coarser texels
            ts = max(umax - umin, vmax - vmin) / (maxsize - 1)
            w = int(math.ceil((umax - umin) / ts)) + 1
            h = int(math.ceil((vmax - vmin) / ts)) + 1
        tc[ids] = base + len(out)
        out.append(_Chart(mi, ids, u, v, nn, float(nn @ pts[0]), float(umin), float(vmin), float(ts), max(1, w), max(1, h)))
    return out, tc


def _area(charts) -> int:
    return sum(LM._cell(c.w, c.h)[0] * LM._cell(c.w, c.h)[1] for c in charts)


def _charts(jobs, texel: float, maxsize: int, page: int):
    """Charts of every mesh; a mesh whose charts would not fit one page (one light page per mesh) gets coarser texels."""
    charts: List[_Chart] = []
    tri_chart = {}
    for mi, subs in jobs:
        ts = texel
        for _k in range(12):
            cs, tc = _mesh_charts(mi, subs, ts, maxsize, len(charts))
            if _area(cs) <= 0.6 * page * page and _Sky(page).fits([LM._cell(c.w, c.h) for c in cs]):
                break
            ts *= 1.4
        charts += cs
        tri_chart[mi] = tc
    return charts, tri_chart


def _texels(c: _Chart):
    """World points (h, w, 3) of a chart's texel centres, a hair off the surface."""
    i = np.arange(c.w) * c.ts + c.umin
    j = np.arange(c.h) * c.ts + c.vmin
    I, J = np.meshgrid(i, j)
    return I[..., None] * c.u + J[..., None] * c.v + (c.d + 1.5) * c.n


def _coverage(c: _Chart, tri: np.ndarray) -> np.ndarray:
    """Texels whose centre (or a point a third of a texel away) lies on one of the chart's triangles."""
    t = tri[c.tris]
    U = (t @ c.u - c.umin) / c.ts
    V = (t @ c.v - c.vmin) / c.ts
    cov = np.zeros((c.h, c.w), bool)
    jj, ii = np.mgrid[0:c.h, 0:c.w]
    for du, dv in ((0, 0), (0.33, 0), (-0.33, 0), (0, 0.33), (0, -0.33)):
        px, py = ii.ravel() + du, jj.ravel() + dv
        for k in range(0, len(t), 256):
            a = np.stack([U[k:k + 256], V[k:k + 256]], -1)           # (m, 3, 2)
            x0, y0 = a[:, 0, 0][:, None], a[:, 0, 1][:, None]
            x1, y1 = a[:, 1, 0][:, None], a[:, 1, 1][:, None]
            x2, y2 = a[:, 2, 0][:, None], a[:, 2, 1][:, None]
            d1 = (px - x1) * (y0 - y1) - (x0 - x1) * (py - y1)
            d2 = (px - x2) * (y1 - y2) - (x1 - x2) * (py - y2)
            d3 = (px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)
            neg = (d1 < -1e-9) | (d2 < -1e-9) | (d3 < -1e-9)
            pos = (d1 > 1e-9) | (d2 > 1e-9) | (d3 > 1e-9)
            cov.ravel()[:] |= (~(neg & pos)).any(0)
    return cov


# ------------------------------------------------------------------------------------------------------ shadows
def _occluded(O: np.ndarray, D: np.ndarray, T: np.ndarray, lo: np.ndarray, hi: np.ndarray, chunk: int = 128) -> np.ndarray:
    """For rays O + t D, t in (0, 1): does any triangle of T (with its boxes lo / hi) cut them?"""
    out = np.zeros(len(O), bool)
    if not len(T) or not len(O):
        return out
    key = np.floor(O / 512.0).astype(np.int64)
    order = np.lexsort((key[:, 2], key[:, 1], key[:, 0]))
    e1 = T[:, 1] - T[:, 0]
    e2 = T[:, 2] - T[:, 0]
    for s in range(0, len(O), chunk):
        ids = order[s:s + chunk]
        o, d = O[ids], D[ids]
        end = o + d
        blo = np.minimum(o.min(0), end.min(0)) - 1.0
        bhi = np.maximum(o.max(0), end.max(0)) + 1.0
        cand = np.nonzero(((lo <= bhi) & (hi >= blo)).all(1))[0]
        if not len(cand):
            continue
        hit = np.zeros(len(ids), bool)
        for c0 in range(0, len(cand), max(1, 400000 // len(ids))):
            cc = cand[c0:c0 + max(1, 400000 // len(ids))]
            a, b1, b2 = T[cc, 0], e1[cc], e2[cc]
            p = np.cross(d[:, None, :], b2[None])                        # (r, t, 3)
            det = np.einsum("rtk,tk->rt", p, b1)
            ok = np.abs(det) > 1e-9
            inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
            tv = o[:, None, :] - a[None]
            uu = np.einsum("rtk,rtk->rt", tv, p) * inv
            q = np.cross(tv, b1[None])
            vv = np.einsum("rk,rtk->rt", d, q) * inv
            tt = np.einsum("tk,rtk->rt", b2, q) * inv
            hit |= (ok & (uu >= 0) & (vv >= 0) & (uu + vv <= 1) & (tt > 1e-3) & (tt < 0.999)).any(1)
            if hit.all():
                break
        out[ids] = hit
    return out


class _SunMap:
    """Software shadow map of the sun: the depth (along the sun) of the nearest triangle over each cell."""

    def __init__(self, T: np.ndarray, to_sun: np.ndarray, cell: float, maxres: int = 3072):
        self.dir = to_sun / np.linalg.norm(to_sun)
        self.u, self.v = _basis(self.dir)
        P = T.reshape(-1, 3)
        U, V, W = P @ self.u, P @ self.v, P @ self.dir
        self.u0, self.v0 = U.min() - cell, V.min() - cell
        span = max(U.max() - self.u0, V.max() - self.v0) + cell
        self.cell = max(cell, span / maxres)
        self.res = int(math.ceil(span / self.cell)) + 1
        self.depth = np.full((self.res, self.res), -np.inf)      # the highest (nearest the sun) point over each cell
        X = ((U - self.u0) / self.cell).reshape(-1, 3)
        Y = ((V - self.v0) / self.cell).reshape(-1, 3)
        Z = W.reshape(-1, 3)
        for x, y, z in zip(X, Y, Z):
            x0, x1 = int(math.floor(x.min())), int(math.ceil(x.max()))
            y0, y1 = int(math.floor(y.min())), int(math.ceil(y.max()))
            if x1 < 0 or y1 < 0 or x0 >= self.res or y0 >= self.res:
                continue
            x0, y0 = max(x0, 0), max(y0, 0)
            x1, y1 = min(x1, self.res - 1), min(y1, self.res - 1)
            gy, gx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
            gx = gx + 0.5
            gy = gy + 0.5
            den = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
            if abs(den) < 1e-12:
                continue
            l0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / den
            l1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / den
            l2 = 1.0 - l0 - l1
            e = 0.02
            inside = (l0 >= -e) & (l1 >= -e) & (l2 >= -e)
            if not inside.any():
                cx, cy = int(np.clip(x.mean(), 0, self.res - 1)), int(np.clip(y.mean(), 0, self.res - 1))
                self.depth[cy, cx] = max(self.depth[cy, cx], z.max())
                continue
            zz = l0 * z[0] + l1 * z[1] + l2 * z[2]
            sub = self.depth[y0:y1 + 1, x0:x1 + 1]
            np.maximum(sub, np.where(inside, zz, -np.inf), out=sub)

    def lit(self, P: np.ndarray, bias) -> np.ndarray:
        """0..1: how much of the sun reaches each point (3x3 cells: soft edges)."""
        x = (P @ self.u - self.u0) / self.cell
        y = (P @ self.v - self.v0) / self.cell
        z = P @ self.dir
        acc = np.zeros(len(P))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                xi = np.clip(np.floor(x).astype(np.int64) + dx, 0, self.res - 1)
                yi = np.clip(np.floor(y).astype(np.int64) + dy, 0, self.res - 1)
                acc += (self.depth[yi, xi] <= z + bias)
        return acc / 9.0


# --------------------------------------------------------------------------------------------------------- bake
def sun_vector(elevation: float, azimuth: float) -> np.ndarray:
    """Towards the sun (engine axes, Y up)."""
    e, a = math.radians(elevation), math.radians(azimuth)
    return np.array([math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a)])


def _lamps(opt, s: LightSettings):
    """[(position, colour, range, spot direction or None, cos of the cone or -1)] of the map's lamps."""
    out = []
    if not s.map_lights:
        return out
    for l in opt.lights:
        t = int(l.type)
        if t not in (0, 1):
            continue
        rng = float(l.end or l.radius or 0.0)
        if rng <= 1.0:
            continue
        col = np.clip(np.asarray(l.diffuse[:3], np.float64), 0, 4) * s.lamp_strength
        if col.max() <= 0:
            continue
        if t == 1:
            d = np.asarray(l.direction, np.float64)
            d = d / max(np.linalg.norm(d), 1e-9)
            cone = float(l.cone or 0.0)
            cc = math.cos(min(math.radians(cone) if cone > 3.2 else cone, math.pi)) if cone else -1.0
            out.append((np.asarray(l.position, np.float64), col, rng, d, cc))
        else:
            out.append((np.asarray(l.position, np.float64), col, rng, None, -1.0))
    return out


def map_sun(opt) -> Optional[np.ndarray]:
    """Towards the sun of the map: against the direction of its strongest directional light that shines down."""
    best = None
    for l in opt.lights:
        if int(l.type) != 2:
            continue
        d = np.asarray(l.direction, np.float64)
        if np.linalg.norm(d) < 1e-6 or d[1] > -0.1:          # light from below / sideways: a fill light, not the sun
            continue
        k = float(np.sum(l.diffuse[:3]))
        if best is None or k > best[0]:
            best = (k, -d / np.linalg.norm(d))
    return None if best is None else best[1]


def shadow_for_map(opt) -> tuple:
    """The players' shadow for a map (an OptMap or the path of its .opt): the way its sun shines (its strongest
    directional light shining down), else nearly straight down - never 'off' nor from the side (no shadow on the floor)."""
    try:
        if isinstance(opt, str):
            from .opt import OptMap
            opt = OptMap.load(opt)
        t = map_sun(opt)
    except Exception:
        t = None
    v = -np.asarray(t, np.float64) if t is not None else np.array([-0.12, -0.99, -0.11])
    if v[1] / (np.linalg.norm(v) + 1e-9) > -0.35:            # a low sun: shadows too long / none on the floor
        v = np.array([v[0] * 0.5, -1.0, v[2] * 0.5])
    return tuple(float(x) for x in np.round(v / np.linalg.norm(v), 4))


def map_ambient(opt) -> Optional[Tuple[float, float, float]]:
    """The ambient light the map itself names (an AMBIENT light), if any."""
    for l in opt.lights:
        if int(l.type) == 3:
            return tuple(float(c) for c in l.diffuse[:3])
    return None


def bake(opt, s: Optional[LightSettings] = None, progress: Optional[Callable[[float, str], None]] = None,
         occ: Optional[np.ndarray] = None) -> Bake:
    s = s or LightSettings()

    def tell(f, what):
        if progress is not None:
            progress(float(f), what)
    tell(0.0, "charts")
    jobs = _jobs(opt, None if s.meshes is None else set(int(i) for i in s.meshes))
    if not jobs:
        return Bake([], [], {}, texel=s.texel, info={"meshes": 0})
    texel = float(s.texel)
    maxsize = s.page // 2 - 2
    for _try in range(6):                                  # coarser texels until the map fits its pages
        charts, tri_chart = _charts(jobs, texel, maxsize, s.page)
        cells = _area(charts)
        if cells <= 0.8 * s.max_pages * s.page * s.page:
            break
        texel *= math.sqrt(cells / (0.7 * s.max_pages * s.page * s.page))
    T = occ if occ is not None else (occluders(opt) if s.shadows else np.zeros((0, 3, 3)))
    lo, hi = (T.min(1), T.max(1)) if len(T) else (np.zeros((0, 3)), np.zeros((0, 3)))
    tri_all = {mi: np.concatenate([t for _sm, t, _r in subs]) for mi, subs in jobs}
    # every texel: where it is, its normal, which chart
    P, N, owner, covs = [], [], [], []
    for k, c in enumerate(charts):
        p = _texels(c).reshape(-1, 3)
        P.append(p)
        N.append(np.broadcast_to(c.n, p.shape))
        owner.append(np.full(len(p), k))
        covs.append(_coverage(c, tri_all[c.mesh]))
        if k % 200 == 0:
            tell(0.05 + 0.1 * k / len(charts), "charts")
    P = np.concatenate(P)
    N = np.concatenate(N)
    owner = np.concatenate(owner)
    light = np.full((len(P), 3), float(s.brightness))
    sun_used = None
    if s.sun and s.shadows and s.shadow_strength > 0:
        tell(0.15, "sun")
        L = map_sun(opt) if s.sun_from_map else None
        L = L if L is not None else sun_vector(s.sun_elevation, s.sun_azimuth)
        sun_used = L
        ndl = N @ L
        if len(T):
            sm = _SunMap(T, L, max(texel / 2.0, 8.0))
            tell(0.35, "sun")
            c = np.clip(ndl, 0.05, 1.0)                       # slope-scaled bias and a step off the surface: no acne
            tan = np.sqrt(1.0 - c * c) / c
            vis = sm.lit(P + N * (sm.cell * 1.5), bias=sm.cell * (1.5 + np.minimum(tan, 6.0)))
            # facing the sun: its shadow where something stands in the way; facing away the game already darkens it
            face = np.clip(ndl * 4.0, 0.0, 1.0)
            light *= (1.0 - s.shadow_strength * (1.0 - vis) * face)[:, None]
    lamps = _lamps(opt, s)
    for li, (pos, col, rng, sdir, cc) in enumerate(lamps):
        tell(0.4 + 0.55 * li / max(1, len(lamps)), f"lamp {li + 1}/{len(lamps)}")
        D = pos - P
        dist = np.linalg.norm(D, axis=1)
        near = np.nonzero((dist < rng) & (np.einsum("ij,ij->i", N, D) > 0))[0]
        if not len(near):
            continue
        d = dist[near]
        L = D[near] / np.maximum(d, 1e-6)[:, None]
        f = np.clip(np.einsum("ij,ij->i", N[near], L), 0, 1) * (1.0 - d / rng) ** 2
        if sdir is not None and cc > -1.0:
            f *= np.clip((np.einsum("ij,j->i", -L, sdir) - cc) / max(1e-3, 1.0 - cc) * 4.0, 0, 1)
        keep = f > 0.01
        near, f = near[keep], f[keep]
        if s.shadows and len(T) and len(near):
            blo, bhi = pos - rng, pos + rng
            ti = np.nonzero(((lo <= bhi) & (hi >= blo)).all(1))[0]
            if len(ti):
                f = f * ~_occluded(P[near], D[near], T[ti], lo[ti], hi[ti])
        light[near] += f[:, None] * col * s.brightness
    tell(0.95, "pages")
    # back into the charts, texels off the surface take their neighbours' light
    k = 0
    for c, cov in zip(charts, covs):
        n = c.w * c.h
        img = light[k:k + n].reshape(c.h, c.w, 3).copy()
        k += n
        if cov.any() and not cov.all():
            have = cov.copy()
            for _ in range(3):
                acc = np.zeros_like(img)
                cnt = np.zeros(have.shape)
                for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                    sh = np.roll(np.roll(have, dy, 0), dx, 1)
                    si = np.roll(np.roll(img, dy, 0), dx, 1)
                    if dy == 1: sh[0] = False
                    if dy == -1: sh[-1] = False
                    if dx == 1: sh[:, 0] = False
                    if dx == -1: sh[:, -1] = False
                    acc += si * sh[..., None]
                    cnt += sh
                fill = (~have) & (cnt > 0)
                img[fill] = acc[fill] / cnt[fill][:, None]
                have |= fill
                if have.all():
                    break
        if np.ptp(img.reshape(-1, 3), 0).max() * 128.0 < 3.0 and (c.w > 1 or c.h > 1):
            img = img.reshape(-1, 3).mean(0).reshape(1, 1, 3)     # one light all over: one texel
            c.w = c.h = 1
        c.light = img
    # pages: all the charts of a mesh on one page (its materials get that page as second texture)
    pages: List[_Sky] = []
    by_mesh: Dict[int, List[int]] = {}
    for k, c in enumerate(charts):
        by_mesh.setdefault(c.mesh, []).append(k)
    for mi in sorted(by_mesh, key=lambda m: -_area([charts[k] for k in by_mesh[m]])):
        ks = sorted(by_mesh[mi], key=lambda i: -charts[i].h)
        sizes = [LM._cell(charts[k].w, charts[k].h) for k in ks]
        pi = next((i for i, pg in enumerate(pages) if pg.fits(sizes)), None)
        if pi is None:
            pages.append(_Sky(s.page))
            pi = len(pages) - 1
        pg = pages[pi]
        for k, (cw, ch) in zip(ks, sizes):
            c = charts[k]
            x, y = pg.put(cw, ch)
            val = c.light * 128.0
            big = np.pad(val, ((1, ch - c.h - 1), (1, cw - c.w - 1), (0, 0)), mode="edge")
            pg.img[y:y + ch, x:x + cw] = big
            c.cell = (pi, x + 1, y + 1)
    imgs = [np.clip(p.img + 0.5, 0, 255).astype(np.uint8) for p in pages]
    tell(1.0, "")
    lit = light.mean(1)
    return Bake(jobs, charts, tri_chart, imgs, texel,
                {"meshes": len(jobs), "charts": len(charts), "texels": int(len(P)), "pages": len(imgs),
                 "lamps": len(lamps), "texel": round(texel, 1), "occluders": int(len(T)),
                 "shadowed": float((lit < 0.97 * s.brightness).mean()), "sun": None if sun_used is None else
                 [round(float(x), 3) for x in sun_used]})


def apply_bake(opt, b: Bake, write_texture: Callable[[str, np.ndarray], str], name: str) -> dict:
    """Give the meshes of a bake their light page (second texture) and second texture coordinates."""
    from .opt import VERTEX2_DTYPE
    if not b.pages:
        return {"meshes": 0, "pages": 0}
    names = [write_texture(f"{name}_lm{i}", img) for i, img in enumerate(b.pages)]
    page = b.pages[0].shape[0]
    n_lit = 0
    for mi, subs in b.jobs:
        m = opt.meshes[mi]
        tc = b.tri_chart[mi]
        k = 0
        page_of_mesh = None
        for sm, tri, rec in subs:
            cnt = len(tri)
            uv2 = np.empty((cnt, 3, 2), np.float64)
            for t in range(cnt):
                c = b.charts[int(tc[k + t])]
                pi, x0, y0 = c.cell
                page_of_mesh = pi if page_of_mesh is None else page_of_mesh
                s_ = (tri[t] @ c.u - c.umin) / c.ts
                t_ = (tri[t] @ c.v - c.vmin) / c.ts
                s_ = np.clip(s_, 0.0, c.w - 1.0)
                t_ = np.clip(t_, 0.0, c.h - 1.0)
                uv2[t, :, 0] = (x0 + s_ + 0.5) / page
                uv2[t, :, 1] = (y0 + t_ + 0.5) / page
            k += cnt
            flat = rec.reshape(-1)
            nv = np.zeros(len(flat), VERTEX2_DTYPE)
            for fld in ("pos", "nrm", "uv"):
                nv[fld] = flat[fld]
            nv["uv2"] = uv2.reshape(-1, 2)
            keys = np.ascontiguousarray(nv).view(np.dtype((np.void, nv.dtype.itemsize)))
            _u, first, inv = np.unique(keys, return_index=True, return_inverse=True)
            order = np.argsort(first)
            remap = np.empty_like(order)
            remap[order] = np.arange(len(order))
            if len(order) > 65535:
                raise ValueError(f"mesh {mi} got too many vertices for its light")
            sm.vertices = nv[first[order]]
            sm.indices = remap[inv.reshape(-1)].astype(np.uint16)
            sm.stride_type = 1
        for mat in m.materials:
            mat.textures = [mat.textures[0] if mat.textures else "", names[page_of_mesh or 0]]
        n_lit += 1
    return {"meshes": n_lit, "pages": len(names), "textures": names}


# ------------------------------------------------------------------------------- automatic artificial light (lights)
# The game lights a map with the lights of its .opt (per vertex): DIRECTIONAL ones (the sun and its fill lights), one
# AMBIENT and POINT lights (lamps: full strength up to 'start', none past 'end').  The shipped maps use 2-3 directional
# lights, 0-1 ambient and up to ~100 point lights; no shipped map uses SPOT lights.
# The players' shadow (scene: shadow_light_direction) is the direction the main directional light travels: several
# shipped scenes carry exactly their map's key light (mp_dm_loveboat, marb, ruinas, gimnasio).
LAMP_WORDS = ("lamp", "lampara", "lámpara", "farol", "farola", "luz", "luces", "light", "neon", "bombilla", "foco",
              "fluor", "halogen", "glow", "brillo", "flare", "vela", "candle", "xmas_light", "guirnalda")


def sky_analysis(rgba: np.ndarray) -> dict:
    """What a sky picture of the game (u all round, v 0 up .. 0.5 horizon) says: day or night, where its brightest
    spot (sun / moon) is (engine direction towards it), the sun's colour, the sky's average colour."""
    a = np.asarray(rgba, np.float64)[..., :3]
    h, w = a.shape[:2]
    top = a[: max(1, h // 2)]
    lum = top @ [0.299, 0.587, 0.114]
    mean = float(lum.mean())
    # a coarse grid (sun discs are a few pixels; a blur keeps a single bright pixel from winning)
    gh, gw = max(1, top.shape[0] // 8), max(1, w // 8)
    g = lum[: gh * 8, : gw * 8].reshape(gh, 8, gw, 8).mean((1, 3))
    gy, gx = np.unravel_index(int(np.argmax(g)), g.shape)
    peak = float(g[gy, gx])
    v = (gy + 0.5) / gh * 0.5                              # 0 up .. 0.5 horizon
    u = (gx + 0.5) / gw
    el = np.pi / 2 - np.pi * v
    if peak < mean + 25:                                   # overcast: no clear spot - a high sun on the bright side
        el = np.radians(55.0)
    el = max(el, np.radians(20.0))
    az = 2 * np.pi * u
    gl_p = np.array([np.cos(el) * np.cos(az), np.sin(el), np.cos(el) * np.sin(az)])     # the editor's sky sphere
    toward = np.array([gl_p[0], gl_p[1], -gl_p[2]])                                    # GL -> engine (z flipped)
    y0, x0 = int(gy * 8), int(gx * 8)
    spot = top[max(0, y0 - 8): y0 + 16, max(0, x0 - 8): x0 + 16].reshape(-1, 3)
    sun_col = np.clip(spot.mean(0) / max(spot.mean(0).max(), 1.0), 0.3, 1.0)
    sky_col = np.clip(top.reshape(-1, 3).mean(0) / 255.0, 0.0, 1.0)
    return {"day": mean > 70.0, "brightness": mean, "toward_sun": toward / np.linalg.norm(toward),
            "sun_color": sun_col, "sky_color": sky_col, "clear_spot": peak >= mean + 25}


def lamp_candidates(opt, tex_color: Optional[Callable[[str], np.ndarray]] = None, max_size: float = 400.0) -> list:
    """[(position, colour, why)] where the map has something that gives light: glow decals and small meshes / props
    whose texture names say lamp, light, neon, glow..."""
    from . import autohm
    out = []
    words = LAMP_WORDS

    def col_of(name):
        if tex_color is None:
            return np.array([1.0, 0.92, 0.75])
        try:
            c = np.asarray(tex_color(name), np.float64)[:3] / 255.0
            m = c.max()
            return np.clip(c / m, 0.25, 1.0) if m > 0.05 else np.array([1.0, 0.92, 0.75])
        except Exception:
            return np.array([1.0, 0.92, 0.75])
    for d in opt.decals:
        name = str(getattr(d, "name", "")).lower()
        if any(w in name for w in words):
            out.append((np.asarray(d.position, np.float64), col_of(name), f"decal {name}"))
    used = {p.mesh_index for p in opt.props}
    for kind, n in (("mesh", len(opt.meshes)), ("prop", len(opt.props))):
        for i in range(n):
            if kind == "mesh" and i in used:
                continue
            me = opt.meshes[i] if kind == "mesh" else opt.meshes[opt.props[i].mesh_index]
            texs = [str(m.textures[0]).lower() for m in me.materials if m.textures]
            hit = next((t for t in texs if any(w in t for w in words)), None)
            if hit is None:
                continue
            try:
                tris, _f = autohm.triangles_of(opt, kind, i)
            except Exception:
                continue
            if not len(tris):
                continue
            P = tris.reshape(-1, 3)
            lo, hi = P.min(0), P.max(0)
            if (hi - lo).max() > max_size:
                continue
            out.append(((lo + hi) / 2, col_of(hit), f"{kind} {i} ({hit})"))
    return out


def suggest_lights(opt, sky_rgba=None, tex_color=None, spots: bool = False, max_lamps: int = 64,
                   keep_lamps: bool = True) -> dict:
    """Lights for a map 'the way the game's maps are lit': a key directional light from the sky's sun (moon at night),
    a fill light from the other side, a soft light from above, an ambient light of the sky's colour, and a point light
    (or a spot light pointing down, ``spots``) at every lamp the map has.  -> {"lights": [Light], "shadow": vector,
    "report": text, "day": bool}."""
    from .opt import Light, LightType
    info = sky_analysis(sky_rgba) if sky_rgba is not None else {
        "day": True, "brightness": 120.0, "toward_sun": sun_vector(55.0, 35.0), "sun_color": np.array([1.0, 0.95, 0.85]),
        "sky_color": np.array([0.55, 0.6, 0.7]), "clear_spot": False}
    day = info["day"]
    if info.get("clear_spot") is False and sky_rgba is not None:
        ms = map_sun(opt)
        if ms is not None:
            info["toward_sun"] = ms                         # no sun in the picture: where the map's light comes from
    t = np.asarray(info["toward_sun"], np.float64)
    key_dir = -t
    sun = np.asarray(info["sun_color"], np.float64)
    sky = np.asarray(info["sky_color"], np.float64)
    k = 0.85 if day else 0.35
    lights = []

    def L(kind, direction=(0, -1, 0), diffuse=(1, 1, 1), pos=(0, 0, 0), start=0.0, end=0.0, cone=0.0):
        return Light(type=kind, position=np.asarray(pos, np.float32), direction=np.asarray(direction, np.float32),
                     radius=end, start=start, end=end, cone=cone,
                     diffuse=tuple(float(min(max(c, 0.0), 1.0)) for c in diffuse) + (0.0,),
                     ambient=(0.0, 0.0, 0.0, 0.0), specular=(0.0, 0.0, 0.0, 0.0))
    lights.append(L(LightType.DIRECTIONAL, key_dir, sun * k))
    fill = np.array([t[0], -0.3, t[2]])
    if np.linalg.norm(fill[[0, 2]]) < 1e-3:
        fill = np.array([0.7, -0.3, 0.7])
    fill /= np.linalg.norm(fill)
    lights.append(L(LightType.DIRECTIONAL, fill, sky * (0.45 if day else 0.25)))
    lights.append(L(LightType.DIRECTIONAL, (0.0, -1.0, 0.0), (sky * 0.5 + 0.1) * (0.6 if day else 0.35)))
    amb = (sky * 0.4 + 0.25) if day else (sky * 0.3 + 0.12)
    lights.append(L(LightType.AMBIENT, (0.0, -1.0, 0.0), amb))
    # lamps
    cands = lamp_candidates(opt, tex_color)
    have = [np.asarray(l.position, np.float64) for l in opt.lights if int(l.type) in (0, 1)] if keep_lamps else []
    placed = []
    for pos, col, why in cands:
        if any(np.linalg.norm(pos - q) < 300.0 for q in have + placed):
            continue
        placed.append(pos)
        if len(placed) > max_lamps:
            break
        strength = 1.0 if not day else 0.7
        end = 1200.0 if not day else 800.0
        if spots:
            lights.append(L(LightType.SPOT, (0.0, -1.0, 0.0), col * strength, pos - [0, 10, 0], end * 0.4, end, 1.0))
        else:
            lights.append(L(LightType.POINT, (0.0, -1.0, 0.0), col * strength, pos, end * 0.5, end))
    shadow = key_dir / np.linalg.norm(key_dir)
    rep = (f"{'day' if day else 'night'} sky (brightness {info['brightness']:.0f}); sun towards "
           f"{np.round(t, 2).tolist()}; 3 directional + 1 ambient; {len(placed)} lamps "
           f"({'spot' if spots else 'point'} lights) from {len(cands)} lamp-like decals / meshes")
    return {"lights": lights, "shadow": shadow, "report": rep, "day": day, "lamps": len(placed)}
