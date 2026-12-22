"""Fewer, bigger pieces for a map made of many small ones (an imported CS map: one mesh per texture and per square of
30 m, most of them a few triangles): the meshes with the same textures that lie near each other are joined into one,
up to the size of the game's own meshes. The game draws a mesh at a time, so fewer meshes is less work for it.

Only plain meshes are joined: one level of detail, one part, one submesh, not used by props (an instance moves with
its prop), the same material (textures, two-sided) and the same kind of vertices."""
from __future__ import annotations

import copy
from typing import Dict, List, Tuple

import numpy as np

from . import crop as cropmod
from .opt import Lod, MeshPart, OptMap, StaticMesh, SubMesh

MAX_CORNERS = 1400          # the game's own meshes have at most 1427 corners
MERGE_AREA = 6000.0         # joined pieces stay inside squares of this side (engine units): drawn only where they are


def _key(me: StaticMesh):
    if len(me.lods) != 1 or len(me.lods[0].parts) != 1 or len(me.lods[0].parts[0].submeshes) != 1:
        return None
    sm = me.lods[0].parts[0].submeshes[0]
    if sm.vertices is None or sm.indices is None or sm.remap is not None or sm.material_index >= len(me.materials):
        return None
    mats = tuple((tuple(str(t).lower() for t in m.textures), bool(m.two_sided), m.uv_map, float(m.unk_float))
                 for m in me.materials)
    return mats, sm.material_index, sm.stride_type, sm.vertices.dtype.descr.__repr__(), me.lods[0].unk


def _join(group: List[StaticMesh]) -> StaticMesh:
    first = group[0]
    V, I, off = [], [], 0
    for me in group:
        sm = me.lods[0].parts[0].submeshes[0]
        V.append(sm.vertices)
        I.append(sm.indices.astype(np.int64) + off)
        off += len(sm.vertices)
    v = np.concatenate(V)
    idx = np.concatenate(I).astype(np.uint16)
    sm0 = first.lods[0].parts[0].submeshes[0]
    sub = SubMesh(stride_type=sm0.stride_type, material_id=sm0.material_id, material_index=sm0.material_index, unk=0,
                  vertices=v, indices=idx)
    lo, hi = v["pos"].min(0), v["pos"].max(0)
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], np.float32)
    part = MeshPart(active=True, corners=corners.astype("<f4").tobytes(), submeshes=[sub])
    me = StaticMesh(materials=copy.deepcopy(first.materials), lods=[Lod(unk=first.lods[0].unk, parts=[part])],
                    corners=corners)
    me.world_transform = np.eye(4, dtype=np.float32)
    me.world_transform[3, :3] = (lo + hi) / 2
    return me


def plan(opt: OptMap, max_corners: int = MAX_CORNERS, area: float = MERGE_AREA, skip=()) -> List[List[int]]:
    """Groups (mesh indices, 2 or more each) to join."""
    used = {p.mesh_index for p in opt.props}
    skip = set(skip) | used
    rain = cropmod.rain_mesh_index(opt)
    if rain is not None and rain >= 0:
        skip.add(rain)
    buckets: Dict[tuple, List[Tuple[float, float, int, int]]] = {}
    for i, me in enumerate(opt.meshes):
        if i in skip:
            continue
        k = _key(me)
        if k is None:
            continue
        sm = me.lods[0].parts[0].submeshes[0]
        n = len(sm.vertices)
        if n >= max_corners:
            continue
        c = sm.vertices["pos"].mean(0)
        cell = (int(np.floor(c[0] / area)), int(np.floor(c[2] / area)))
        buckets.setdefault((k, cell), []).append((float(c[0]), float(c[2]), i, n))
    out = []
    for _key_, items in buckets.items():
        if len(items) < 2:
            continue
        items.sort()
        cur, size = [], 0
        for _x, _z, i, n in items:
            if cur and size + n > max_corners:
                if len(cur) > 1:
                    out.append(cur)
                cur, size = [], 0
            cur.append(i)
            size += n
        if len(cur) > 1:
            out.append(cur)
    return out


def merge_pieces(opt: OptMap, max_corners: int = MAX_CORNERS, area: float = MERGE_AREA, skip=()) -> Tuple[int, int]:
    """Join the small meshes of the same material near each other. Returns (meshes before, after)."""
    before = len(opt.meshes)
    groups = plan(opt, max_corners, area, skip)
    if not groups:
        return before, before
    joined = [_join([opt.meshes[i] for i in g]) for g in groups]
    cropmod.add_meshes(opt, joined)
    cropmod.remove_meshes(opt, {i for g in groups for i in g}, collision=False)
    return before, len(opt.meshes)


def texture_areas(opt: OptMap) -> Dict[str, float]:
    """{texture (lower case): square metres it covers} over the meshes and props of the map."""
    count = {}
    for p in opt.props:
        count[p.mesh_index] = count.get(p.mesh_index, 0) + 1
    out: Dict[str, float] = {}
    for i, me in enumerate(opt.meshes):
        times = count.get(i, 1)                       # a prop's mesh is drawn where its props are, only there
        for sm in me.render_submeshes():
            if sm.vertices is None or sm.indices is None or not len(sm.indices):
                continue
            P = sm.vertices["pos"].astype(np.float64)[sm.indices.reshape(-1, 3).astype(np.int64)]
            a = float(np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1).sum() / 2 / 10000.0)
            mat = me.materials[sm.material_index] if sm.material_index < len(me.materials) else None
            if mat is not None and mat.textures:
                t = str(mat.textures[0]).lower()
                out[t] = out.get(t, 0.0) + a * times
    return out
