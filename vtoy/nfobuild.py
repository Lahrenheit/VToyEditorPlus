"""Writing a NEW model file (.nfo, VTFF) from triangles: map meshes turned into models, GoldSrc .mdl models, the seasonal
objects (pumpkins, Christmas trees, presents ...).

The layout is the one of the game's own simple models (Bomba_lata.NFO, the museum glass panes):

    VTFF ─ INFO (u16 1, u16 1, u32 1)
         └ OBJ1 ─ INFO   u32 n_lods, n_boxes, 0, n_materials, n_nodes - n_meshes, n_meshes; 4x4 identity
                ├ MTR1 ─ CSTR(name) INFO(diffuse, ambient, specular rgba, 0, f32 power 100, u32 alpha, u32 1) CSTR(tex.bmp)
                ├ TRA1 ─ CSTR(node name) INFO(4x4 identity, i32 parent -1)          one node per mesh
                ├ LOD1 ─ INFO(f32 distance 1e7, u32 n_meshes)
                │      └ MSH1 ─ INFO  10 x i32 (1, node, -1, nv, nuv, nn, nt, n_polygons, 0, 0), positions, uvs, normals,
                │             │       per triangle material, position / uv / normal indices, bbox
                │             └ STP1 ─ INFO  one per triangle: material, 3, (pos, normal, uv) x 3
                └ BOX1        u32 0, u32 0, 8 corners (x-y-z+, x-y-z-, x-y+z-, x-y+z+, x+y-z+, x+y-z-, x+y+z-, x+y+z+)

Coordinates are the engine's (cm, y up) - the same space and triangle winding as the map's meshes (.opt), so a map mesh
is copied as it is.  The model's origin is where the module that shows it stands (RenderNFO, mp_cosa ...).
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

import numpy as np

from .nfo import Chunk, Nfo

LOD_FAR = 1.0e7


@dataclass
class ModelMaterial:
    name: str
    texture: str                     # texture name without folder: 'calabaza' -> texs/calabaza.tex (written 'calabaza.bmp')
    alpha: bool = False              # see-through parts (leaves, a fence)
    color: Tuple[int, int, int] = (127, 127, 127)


@dataclass
class ModelPart:
    """One mesh: triangles over its own vertices (pos / normal / uv per vertex), one material per triangle."""
    name: str
    pos: np.ndarray                  # (n, 3)
    nrm: np.ndarray                  # (n, 3)
    uv: np.ndarray                   # (n, 2)
    tris: np.ndarray                 # (m, 3) int
    mat: np.ndarray                  # (m,) int, index into the model's materials


@dataclass
class Model:
    materials: List[ModelMaterial] = field(default_factory=list)
    parts: List[ModelPart] = field(default_factory=list)
    boxes: List[Tuple[np.ndarray, np.ndarray]] = field(default_factory=list)     # (lo, hi): the model's own boxes

    def bounds(self):
        P = np.concatenate([p.pos for p in self.parts]) if self.parts else np.zeros((1, 3))
        return P.min(0), P.max(0)


def _cstr(tag: bytes, text: str) -> Chunk:
    return Chunk(tag, data=text.encode("latin-1", "replace") + b"\0")


def _bmp_name(tex: str) -> str:
    t = tex.replace("\\", "/").split("/")[-1]
    if t.lower().endswith((".tex", ".bmp", ".png", ".tga", ".dds")):
        t = t.rsplit(".", 1)[0]
    return t + ".bmp"


def _material(m: ModelMaterial) -> Chunk:
    r, g, b = (int(max(0, min(255, c))) for c in m.color)
    info = bytes([r, g, b, 255, 25, 25, 25, 255, 229, 229, 229, 255]) + b"\0" * 4 + struct.pack("<f", 100.0) \
        + struct.pack("<II", 1 if m.alpha else 0, 1)
    return Chunk(b"MTR1", children=[_cstr(b"CSTR", m.name), Chunk(b"INFO", data=info), _cstr(b"CSTR", _bmp_name(m.texture))])


def _node(name: str) -> Chunk:
    info = np.eye(4, dtype="<f4").tobytes() + struct.pack("<i", -1)
    return Chunk(b"TRA1", children=[_cstr(b"CSTR", name), Chunk(b"INFO", data=info)])


def _mesh(p: ModelPart, node: int) -> Chunk:
    pos = np.asarray(p.pos, "<f4").reshape(-1, 3)
    nrm = np.asarray(p.nrm, "<f4").reshape(-1, 3)
    uv = np.asarray(p.uv, "<f4").reshape(-1, 2)
    tri = np.asarray(p.tris, "<i4").reshape(-1, 3)
    mat = np.asarray(p.mat, "<i4").reshape(-1)
    nv, nt = len(pos), len(tri)
    head = struct.pack("<10i", 1, node, -1, nv, nv, nv, nt, nt, 0, 0)
    bbox = np.concatenate([pos.min(0), pos.max(0)]).astype("<f4") if nv else np.zeros(6, "<f4")
    info = head + pos.tobytes() + uv.tobytes() + nrm.tobytes() + mat.tobytes() + tri.tobytes() + tri.tobytes() \
        + tri.tobytes() + bbox.tobytes()
    kids = [Chunk(b"INFO", data=info)]
    for t, m in zip(tri, mat):                         # the polygon list: one triangle each (corner = pos, normal, uv)
        kids.append(Chunk(b"STP1", children=[Chunk(b"INFO", data=struct.pack(
            "<11i", int(m), 3, t[0], t[0], t[0], t[1], t[1], t[1], t[2], t[2], t[2]))]))
    return Chunk(b"MSH1", children=kids)


def _box(lo, hi) -> Chunk:
    lo = np.asarray(lo, np.float32); hi = np.asarray(hi, np.float32)
    x0, y0, z0 = lo; x1, y1, z1 = hi
    c = np.array([[x0, y0, z1], [x0, y0, z0], [x0, y1, z0], [x0, y1, z1],
                  [x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1]], "<f4")
    return Chunk(b"BOX1", data=struct.pack("<II", 0, 0) + c.tobytes())


MAX_VERTS = 65000


def _split(p: ModelPart) -> List[ModelPart]:
    """Parts the game can draw (16 bit indices): at most MAX_VERTS vertices each."""
    if len(p.pos) <= MAX_VERTS:
        return [p]
    out, cur = [], []
    used = {}
    for t in range(len(p.tris)):
        tri = p.tris[t]
        new = [v for v in tri if v not in used]
        if len(used) + len(new) > MAX_VERTS:
            out.append(cur); cur, used = [], {}
        for v in tri:
            used.setdefault(int(v), len(used))
        cur.append(t)
    out.append(cur)
    parts = []
    for k, ts in enumerate(out):
        T = p.tris[ts]
        u, inv = np.unique(T.ravel(), return_inverse=True)
        parts.append(ModelPart(f"{p.name}_{k}", p.pos[u], p.nrm[u], p.uv[u], inv.reshape(-1, 3), p.mat[ts]))
    return parts


def build(model: Model) -> bytes:
    """The .nfo file of ``model`` (bytes)."""
    if not model.parts or not model.materials:
        raise ValueError("a model needs at least one mesh and one material")
    parts = [q for p in model.parts if len(p.tris) for q in _split(p)]
    if not parts:
        raise ValueError("the model has no triangles")
    boxes = model.boxes or [model.bounds()]
    n_nodes = len(parts)
    head = struct.pack("<6I", 1, len(boxes), 0, len(model.materials), n_nodes - len(parts), len(parts))
    obj_info = head + np.eye(4, dtype="<f4").tobytes()
    kids = [Chunk(b"INFO", data=obj_info)]
    kids += [_material(m) for m in model.materials]
    kids += [_node(p.name[:60] or f"mesh{k}") for k, p in enumerate(parts)]
    lod = Chunk(b"LOD1", children=[Chunk(b"INFO", data=struct.pack("<fI", LOD_FAR, len(parts)))]
                + [_mesh(p, k) for k, p in enumerate(parts)])
    kids.append(lod)
    kids += [_box(lo, hi) for lo, hi in boxes]
    root = Chunk(b"VTFF", children=[Chunk(b"INFO", data=struct.pack("<HHI", 1, 1, 1)), Chunk(b"OBJ1", children=kids)])
    data = root.to_bytes()
    Nfo.parse(data)                                    # it reads back (the same parser the editor uses for the game's)
    return data


def save(model: Model, path: str) -> str:
    import os
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(build(model))
    return path


# ---------------------------------------------------------------------------------------------- from a map mesh
def from_static_mesh(me, origin=None, name: str = "mesh") -> Model:
    """A map mesh (opt StaticMesh) as a model: its first LOD, its materials; ``origin`` (engine point, default the middle
    of its bottom) becomes the model's 0, so the module that shows it stands there."""
    from .crop import mesh_bounds
    lo, hi = mesh_bounds(me)
    if origin is None:
        origin = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
    origin = np.asarray(origin, np.float64)
    mats, remap = [], {}
    parts = []
    for li, lod in enumerate(me.lods[:1]):
        for pi, part in enumerate(lod.parts):
            if not getattr(part, "active", True):
                continue
            for si, sm in enumerate(part.submeshes):
                if sm.vertices is None or sm.indices is None or not len(sm.indices):
                    continue
                mi = sm.material_index
                if mi not in remap:
                    mt = me.materials[mi] if 0 <= mi < len(me.materials) else None
                    tex = (mt.textures[0] if mt is not None and mt.textures else "white.tex")
                    remap[mi] = len(mats)
                    mats.append(ModelMaterial(f"mat{len(mats)}", tex))
                V = sm.vertices
                P = V["pos"].astype(np.float64) - origin
                parts.append(ModelPart(f"{name}_{pi}_{si}", P, V["nrm"].astype(np.float64), V["uv"].astype(np.float64),
                                       np.asarray(sm.indices, np.int64).reshape(-1, 3),
                                       np.full(len(sm.indices) // 3, remap[mi], np.int64)))
    return Model(mats, parts, [(lo - origin, hi - origin)])


# ---------------------------------------------------------------------------------------------- from a GoldSrc .mdl
def merge(models: Sequence[Model], name: str = "model", recenter: bool = True) -> Model:
    """Several models as one (their materials one after the other); ``recenter``: its 0 at the middle of its bottom."""
    mats, parts = [], []
    for m in models:
        off = len(mats)
        mats += list(m.materials)
        for p in m.parts:
            parts.append(ModelPart(p.name, p.pos.copy(), p.nrm, p.uv, p.tris, np.asarray(p.mat) + off))
    out = Model(mats, parts)
    if recenter:
        lo, hi = out.bounds()
        c = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
        for p in parts:
            p.pos -= c
    out.boxes = [out.bounds()]
    return out


def scaled(model: Model, factor: float) -> Model:
    """The model ``factor`` times as big (from its 0)."""
    parts = [ModelPart(p.name, p.pos * factor, p.nrm, p.uv, p.tris, p.mat) for p in model.parts]
    out = Model(list(model.materials), parts)
    out.boxes = [out.bounds()]
    return out


def bleed_alpha(rgba: np.ndarray, iters: int = 24) -> np.ndarray:
    """The colour of the see-through pixels (GoldSrc paints them blue) taken from the visible pixels next to them, so
    filtering and smaller mip levels do not show a blue / black fringe round leaves and fences."""
    a = np.array(rgba, np.uint8, copy=True)
    vis = a[..., 3] >= 128
    if vis.all() or not vis.any():
        return a
    col = a[..., :3].astype(np.float64) * vis[..., None]
    have = vis.copy()
    for _ in range(iters):
        acc = np.zeros_like(col)
        cnt = np.zeros(have.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            acc += np.roll(np.roll(col * have[..., None], dy, 0), dx, 1)
            cnt += np.roll(np.roll(have, dy, 0), dx, 1)
        fill = (~have) & (cnt > 0)
        if not fill.any():
            break
        col[fill] = acc[fill] / cnt[fill][:, None]
        have |= fill
    col[~have] = a[..., :3][vis].mean(0)
    out = a.copy()
    out[..., :3] = np.where(vis[..., None], a[..., :3], np.clip(col + 0.5, 0, 255).astype(np.uint8))
    return out


def rotated(model: Model, axis: str, degrees: float) -> Model:
    """The model turned round an axis ('x', 'y', 'z'; engine axes, y up), standing on its 0 again."""
    a = np.radians(degrees)
    c, s_ = np.cos(a), np.sin(a)
    R = {"x": [[1, 0, 0], [0, c, -s_], [0, s_, c]], "y": [[c, 0, s_], [0, 1, 0], [-s_, 0, c]],
         "z": [[c, -s_, 0], [s_, c, 0], [0, 0, 1]]}[axis]
    R = np.array(R, np.float64)
    parts = [ModelPart(p.name, p.pos @ R.T, p.nrm @ R.T, p.uv, p.tris, p.mat) for p in model.parts]
    return merge([Model(list(model.materials), parts)])


def orient(pos: np.ndarray, nrm: np.ndarray, tris: np.ndarray) -> np.ndarray:
    """Triangles turned the engine's way (visible side = -cross(b - a, c - a), as the map's meshes and the game's
    models), going by the vertex normals."""
    tris = np.asarray(tris, np.int64).copy()
    if not len(tris):
        return tris
    cr = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    n = nrm[tris].sum(1)
    flip = np.einsum("ij,ij->i", cr, n) > 0
    tris[flip] = tris[flip][:, [0, 2, 1]]
    return tris


def weld(part: ModelPart) -> ModelPart:
    """One vertex for corners with the same position, normal and uv (smaller files, fewer pieces)."""
    key = np.concatenate([np.round(part.pos, 3), np.round(part.nrm, 3), np.round(part.uv, 4)], 1)
    _u, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    return ModelPart(part.name, part.pos[first], part.nrm[first], part.uv[first], inv[part.tris], part.mat)


def smooth_normals(pos: np.ndarray, tris: np.ndarray, angle: float = 60.0) -> np.ndarray:
    """Per corner normals for triangles whose corners each have their own vertex (pos (3m, 3), tris (m, 3)): the
    faces meeting at a point within ``angle`` degrees of each other are shaded as one round surface."""
    pos = np.asarray(pos, np.float64)
    tris = np.asarray(tris, np.int64)
    fn = -np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])     # area weighted
    unit = fn / np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
    out = np.zeros_like(pos)
    corner_face = np.full(len(pos), -1, np.int64)
    corner_face[tris.ravel()] = np.repeat(np.arange(len(tris)), 3)
    key = np.round(pos * 20.0).astype(np.int64)
    _u, grp = np.unique(key, axis=0, return_inverse=True)
    grp = grp.ravel()
    order = np.argsort(grp, kind="stable")
    bounds = np.flatnonzero(np.diff(grp[order])) + 1
    cos = np.cos(np.radians(angle))
    for ids in np.split(order, bounds):
        ids = ids[corner_face[ids] >= 0]
        if not len(ids):
            continue
        f = corner_face[ids]
        U = unit[f]
        W = fn[f]
        ok = (U @ U.T) >= cos                                 # (k, k): which faces round off together
        out[ids] = ok.astype(np.float64) @ W
    ln = np.linalg.norm(out, axis=1)
    bad = ln < 1e-12
    out[~bad] /= ln[~bad][:, None]
    fallback = corner_face >= 0
    out[bad & fallback] = unit[corner_face[bad & fallback]]
    return out


def from_mdl(path: str, scale: float = 2.54, yaw: float = 0.0, body: int = 0, skin: int = 0) -> Tuple[Model, list]:
    """A Half-Life / CS 1.6 model (first frame of its first sequence) as a model: (Model, [(texture name, RGBA)]) - the
    pictures have to be written as .tex too.  GoldSrc units are inches: ``scale`` 2.54 makes them cm.  The same
    conversion as the CS map importer: (x, y, z) -> (x, z, y), a studio model's triangles turn clockwise."""
    import os
    from . import mdl as mdlmod, srcmdl
    if srcmdl.is_source_mdl(path):
        return from_source_mdl(path, scale, yaw, body, skin)
    sm = mdlmod.load(path)
    stem = os.path.splitext(os.path.basename(path))[0].lower().replace(" ", "_")
    tris = sm.triangles(body, skin)
    if not tris:
        raise ValueError("the model has no triangles")
    c, s_ = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    R = np.array([[c, 0.0, -s_], [0.0, 1.0, 0.0], [s_, 0.0, c]])
    mats, pics, tex_index = [], [], {}
    pos, nrm, uv, T, M = [], [], [], [], []
    for ti, pts, st in tris:
        if ti not in tex_index:
            tx = sm.textures[ti]
            tex_index[ti] = len(mats)
            tname = f"mdl_{stem}_{len(mats)}"
            masked = bool(tx.flags & mdlmod.STUDIO_NF_MASKED)
            mats.append(ModelMaterial(f"m{len(mats)}", tname, alpha=masked))
            pics.append((tname, bleed_alpha(tx.rgba()) if masked else tx.rgba()))
        q = np.asarray(pts, np.float64)
        nn = -np.cross(q[1] - q[0], q[2] - q[0])
        if np.linalg.norm(nn) < 1e-12:
            continue
        e = (q[:, [0, 2, 1]] * scale) @ R
        n = (nn / np.linalg.norm(nn))[[0, 2, 1]] @ R
        base = len(pos)
        pos += list(e); nrm += [n, n, n]; uv += [tuple(x) for x in np.asarray(st, np.float64)]
        T.append((base, base + 1, base + 2))
        M.append(tex_index[ti])
        if mats[tex_index[ti]].alpha:                      # see-through (leaves, wire, fences): seen from both sides
            base = len(pos)
            pos += list(e[[0, 2, 1]]); nrm += [-n, -n, -n]; uv += [tuple(x) for x in np.asarray(st, np.float64)[[0, 2, 1]]]
            T.append((base, base + 1, base + 2))
            M.append(tex_index[ti])
    if not T:
        raise ValueError("the model has no triangles")
    P = np.array(pos)
    lo, hi = P.min(0), P.max(0)
    P = P - np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])     # its 0: the middle of its bottom
    T = orient(P, np.array(nrm), np.array(T))
    N = smooth_normals(P, T)                                               # round things shaded round, not faceted
    part = weld(ModelPart(stem, P, N, np.array(uv), T, np.array(M)))
    model = Model(mats, [part])
    model.boxes = [model.bounds()]
    return model, pics


def from_source_mdl(path: str, scale: float = 2.54, yaw: float = 0.0, body: int = 0, skin: int = 0,
                    stem: Optional[str] = None, recenter: bool = True) -> Tuple[Model, list]:
    """A Source engine model (.mdl v44-49 + .vvd + .vtx; CS: Source, Garry's Mod) as a model, its textures read from
    the .vtf of each material (the 'materials' folder of the game folder the model is in).  Materials drawn from both
    sides in Source ($nocull: leaves, paper) get their back faces too.  (Model, [(texture name, RGBA)])."""
    import os
    from . import srcmdl, vtf as vtfmod
    sm = srcmdl.load(path)
    stem = stem or os.path.splitext(os.path.basename(path))[0].lower().replace(" ", "_")
    tris = sm.triangles(body, skin)
    if not tris:
        raise ValueError("the model has no triangles")
    c, s_ = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    R = np.array([[c, 0.0, -s_], [0.0, 1.0, 0.0], [s_, 0.0, c]])
    mats, pics, index, twosided = [], [], {}, set()
    missing = []
    for name, _p, _n, _uv in tris:
        if name in index:
            continue
        vmt, vtf_path = sm.material_files(name)
        f = vtfmod.vmt_fields(vmt) if vmt else {}
        rgba = None
        if vtf_path:
            try:
                rgba = vtfmod.load_rgba(vtf_path)
            except Exception:
                rgba = None
        if rgba is None:
            missing.append(name)
            rgba = np.full((8, 8, 4), (200, 200, 200, 255), np.uint8)
        alpha = f.get("$alphatest") == "1" or f.get("$translucent") == "1"
        if not alpha:
            rgba = rgba.copy(); rgba[..., 3] = 255            # the alpha of an opaque Source texture is a gloss mask
        else:
            rgba = bleed_alpha(rgba)
        base = os.path.basename(name.replace("\\", "/")).lower()
        tname = f"src_{stem}_{base}"[:40]
        index[name] = len(mats)
        if f.get("$nocull") == "1":
            twosided.add(len(mats))
        mats.append(ModelMaterial(f"m{len(mats)}", tname, alpha=bool(alpha)))
        pics.append((tname, rgba))
    pos, nrm, uv, M = [], [], [], []
    for name, p, n, st in tris:
        k = index[name]
        e = (np.asarray(p)[:, [0, 2, 1]] * scale) @ R
        nn = np.asarray(n)[:, [0, 2, 1]] @ R
        for side in ((0, 1, 2), (0, 2, 1)) if k in twosided else ((0, 1, 2),):
            sgn = 1.0 if side == (0, 1, 2) else -1.0
            pos += list(e[list(side)]); nrm += list(nn[list(side)] * sgn); uv += [tuple(x) for x in np.asarray(st)[list(side)]]
            M.append(k)
    P = np.array(pos, np.float64)
    N = np.array(nrm, np.float64)
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
    T = np.arange(len(P)).reshape(-1, 3)
    keep = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) > 1e-9
    T, M = T[keep], np.array(M)[keep]
    lo, hi = P.min(0), P.max(0)
    if recenter:
        P = P - np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])     # its 0: the middle of its bottom
    S = N[T].sum(1)
    G = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    cosang = np.einsum("ij,ij->i", S, G) / np.maximum(np.linalg.norm(S, axis=1) * np.linalg.norm(G, axis=1), 1e-12)
    flat = (np.linalg.norm(S, axis=1) < 1e-3) | (np.abs(cosang) < 0.05)    # normals cancel / along the face: flat
    if flat.any():
        g = -np.cross(P[T[flat, 1]] - P[T[flat, 0]], P[T[flat, 2]] - P[T[flat, 0]])
        g /= np.maximum(np.linalg.norm(g, axis=1), 1e-12)[:, None]
        N[T[flat]] = g[:, None, :]
    T = orient(P, N, T)
    part = weld(ModelPart(stem, P, N, np.array(uv, np.float64), T, M))
    model = Model(mats, [part])
    model.boxes = [model.bounds()]
    model.missing_textures = missing
    return model, pics
