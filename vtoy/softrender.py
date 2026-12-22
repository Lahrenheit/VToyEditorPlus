"""A picture of a whole map without the 3D view (no OpenGL): seen from high up at a corner, its textures and light pages,
for the map's preview (the picture of the game's map menu) when nobody took one in the editor.

Every triangle is covered by points (as many as the pixels it fills, a few more), each point coloured from its
texture and light page and kept where it is the nearest one - all in numpy, so a map of 200 000 triangles takes a
few seconds."""
from __future__ import annotations

from typing import Callable, Dict, Optional

import numpy as np

SKY_TOP, SKY_LOW = np.array([140, 178, 235]), np.array([200, 222, 245])


def camera(lo, hi, yaw: float = 45.0, pitch: float = 30.0, dist: float = 0.5, fov: float = 60.0):
    """eye, forward, right, up, tan(half fov) looking at the middle of ``lo``..``hi`` (engine)."""
    lo, hi = np.asarray(lo, np.float64), np.asarray(hi, np.float64)
    c = (lo + hi) / 2
    c[1] = lo[1] + (hi[1] - lo[1]) * 0.3
    size = float(np.linalg.norm((hi - lo)[[0, 2]]))
    y, p = np.radians(yaw), np.radians(pitch)
    fwd = np.array([np.cos(p) * np.cos(y), -np.sin(p), np.cos(p) * np.sin(y)])
    eye = c - fwd * size * dist
    right = np.cross([0.0, 1.0, 0.0], fwd)
    right /= np.linalg.norm(right)
    up = np.cross(fwd, right)
    return eye, fwd, right, up, float(np.tan(np.radians(fov / 2)))


def render(tris: np.ndarray, uv: np.ndarray, uv2: np.ndarray, tex_id: np.ndarray, lm_id: np.ndarray,
           textures: Dict[int, np.ndarray], size: int = 256, cam=None, density: float = 2.5, seed: int = 1) -> np.ndarray:
    """(size, size, 3) uint8. ``tris`` (n, 3, 3) engine, ``uv`` / ``uv2`` (n, 3, 2), ``tex_id`` / ``lm_id`` (n,) keys of
    ``textures`` ({id: (h, w, 4) uint8}; -1: none)."""
    W = H = int(size)
    yy = np.linspace(0.0, 1.0, H)[:, None, None]
    img = (SKY_TOP * (1 - yy) + SKY_LOW * yy).repeat(W, 1).reshape(H * W, 3)
    if not len(tris):
        return img.reshape(H, W, 3).astype(np.uint8)
    if cam is None:
        P = tris.reshape(-1, 3)
        P = P[P[:, 1] > np.percentile(P[:, 1], 1)]
        cam = camera(np.percentile(P, 2, 0), np.percentile(P, 98, 0))
    eye, fwd, right, up, tn = cam
    d = tris - eye
    zc = d @ fwd
    xc, yc = d @ right, d @ up
    ok = (zc > 10.0).all(1)
    tris, uv, uv2, tex_id, lm_id = tris[ok], uv[ok], uv2[ok], tex_id[ok], lm_id[ok]
    zc, xc, yc = zc[ok], xc[ok], yc[ok]
    sx = W * 0.5 + xc / zc / tn * W * 0.5
    sy = H * 0.5 - yc / zc / tn * W * 0.5
    inside = ~(((sx < 0).all(1)) | ((sx >= W).all(1)) | ((sy < 0).all(1)) | ((sy >= H).all(1)))
    sx, sy, zc, uv, uv2, tex_id, lm_id = sx[inside], sy[inside], zc[inside], uv[inside], uv2[inside], tex_id[inside], lm_id[inside]
    area = np.abs((sx[:, 1] - sx[:, 0]) * (sy[:, 2] - sy[:, 0]) - (sx[:, 2] - sx[:, 0]) * (sy[:, 1] - sy[:, 0])) / 2
    n = np.minimum(np.ceil(area * density).astype(np.int64) + 1, 20000)
    tri = np.repeat(np.arange(len(n)), n)
    rng = np.random.default_rng(seed)
    r1, r2 = rng.random(len(tri)), rng.random(len(tri))
    s1 = np.sqrt(r1)
    b0, b1 = 1 - s1, s1 * (1 - r2)
    b2 = 1 - b0 - b1
    B = np.stack([b0, b1, b2], 1)
    px = (B * sx[tri]).sum(1)
    py = (B * sy[tri]).sum(1)
    iz = 1.0 / zc[tri]
    wz = B * iz
    zz = 1.0 / wz.sum(1)
    u = (wz[:, :, None] * uv[tri]).sum(1) * zz[:, None]
    u2 = (wz[:, :, None] * uv2[tri]).sum(1) * zz[:, None]
    ix, iy = px.astype(np.int64), py.astype(np.int64)
    keep = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
    tri, u, u2, zz, ix, iy = tri[keep], u[keep], u2[keep], zz[keep], ix[keep], iy[keep]
    col = np.full((len(tri), 3), 150.0)
    alpha = np.ones(len(tri), bool)
    tid, lid = tex_id[tri], lm_id[tri]
    for k in np.unique(tid):
        t = textures.get(int(k))
        if t is None:
            continue
        m = tid == k
        h, w = t.shape[:2]
        uu = np.mod(u[m, 0], 1.0)
        vv = np.mod(u[m, 1], 1.0)
        px_ = t[(vv * h).astype(np.int64) % h, (uu * w).astype(np.int64) % w]
        col[m] = px_[:, :3]
        alpha[m] = px_[:, 3] >= 100
    for k in np.unique(lid):
        t = textures.get(int(k))
        if t is None or k < 0:
            continue
        m = lid == k
        h, w = t.shape[:2]
        uu = np.clip(u2[m, 0], 0, 0.9999)
        vv = np.clip(u2[m, 1], 0, 0.9999)
        px_ = t[(vv * h).astype(np.int64), (uu * w).astype(np.int64)][:, :3].astype(np.float64)
        col[m] *= np.minimum(2.0 * px_ / 255.0, 1.6)
    sel = alpha
    pix = (iy * W + ix)[sel]
    order = np.argsort(-zz[sel], kind="stable")                  # the far ones first: the nearest is written last
    img[pix[order]] = np.clip(col[sel][order], 0, 255)
    return img.reshape(H, W, 3).astype(np.uint8)


def map_picture(opt, texture: Callable[[str], Optional[np.ndarray]], size: int = 256, yaw: float = 45.0,
                pitch: float = 30.0, dist: float = 0.5, tex_size: int = 64) -> np.ndarray:
    """The whole map (meshes and props) seen from a corner: (size, size, 3) uint8. ``texture(name)``: its RGBA."""
    ids: Dict[str, int] = {}
    textures: Dict[int, np.ndarray] = {}

    def tid(name: str) -> int:
        k = str(name or "").lower()
        if not k:
            return -1
        if k not in ids:
            ids[k] = len(ids)
            try:
                rgba = texture(name)
            except Exception:
                rgba = None
            if rgba is not None:
                rgba = np.asarray(rgba)
                step = max(1, max(rgba.shape[:2]) // tex_size)
                textures[ids[k]] = np.ascontiguousarray(rgba[::step, ::step, :4])
        return ids[k]
    T, U, U2, A, L = [], [], [], [], []
    count: Dict[int, list] = {}
    for p in opt.props:                                       # a prop: its mesh moved by inverse(world) @ its transform
        if 0 <= p.mesh_index < len(opt.meshes):
            wt = np.asarray(opt.meshes[p.mesh_index].world_transform, np.float64)
            count.setdefault(p.mesh_index, []).append(np.linalg.inv(wt) @ np.asarray(p.transform, np.float64))
    for i, me in enumerate(opt.meshes):
        places = count.get(i)
        for sm in me.render_submeshes():
            if sm.vertices is None or sm.indices is None or not len(sm.indices):
                continue
            mat = me.materials[sm.material_index] if sm.material_index < len(me.materials) else None
            if mat is None or not mat.textures:
                continue
            names = sm.vertices.dtype.names
            I = sm.indices.reshape(-1, 3).astype(np.int64)
            pos = sm.vertices["pos"].astype(np.float64)
            a = tid(mat.textures[0])
            b = tid(mat.textures[1]) if len(mat.textures) > 1 and "uv2" in names else -1
            uv = sm.vertices["uv"].astype(np.float64)[I]
            uv2 = sm.vertices["uv2"].astype(np.float64)[I] if "uv2" in names else np.zeros_like(uv)
            for M in (places or [None]):
                q = pos if M is None else pos @ M[:3, :3] + M[3, :3]
                T.append(q[I]); U.append(uv); U2.append(uv2)
                A.append(np.full(len(I), a)); L.append(np.full(len(I), b))
    if not T:
        return render(np.zeros((0, 3, 3)), np.zeros((0, 3, 2)), np.zeros((0, 3, 2)), np.zeros(0, int), np.zeros(0, int),
                      {}, size)
    tris = np.concatenate(T)
    P = tris.reshape(-1, 3)
    low = np.percentile(P[:, 1], 1)
    P = P[P[:, 1] > low]
    cam = camera(np.percentile(P, 2, 0), np.percentile(P, 98, 0), yaw, pitch, dist)
    return render(tris, np.concatenate(U), np.concatenate(U2), np.concatenate(A), np.concatenate(L), textures, size, cam)
