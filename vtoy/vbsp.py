"""Counter-Strike: Source / Half-Life 2 / Garry's Mod maps (.bsp "VBSP", versions 19 - 21) read into the same BspMap the
Half-Life (.bsp 30) maps give, so the same import makes a Torrente map of them; and Valve's .vpk archives (where the
game keeps its materials and models).

    parse(data) -> bsp.BspMap  (.faces, .entities, .models; .textures {material: (w, h)}; .source = "vbsp";
                                .pakfile = the map's own zip of materials (bytes); .static_props [(model, origin, angles)])
    ValvePak(path_dir_vpk).read(name) / .names()
    MaterialPool([folders], [vpk files], pakfile) .rgba(material) -> (h, w, 4) uint8 or None

What is drawn: the brush faces (no tool textures: nodraw, sky, clip, trigger...) and the displacements (the bumpy ground
of de_dust2 / cs_office ...), tessellated as Source does it.  Units stay Source's (1 = 1 inch, Z up), like a .bsp 30.
"""
from __future__ import annotations

import difflib
import io
import lzma
import os
import re
import struct
import zipfile
from typing import Dict, List, Optional

import numpy as np

from .bsp import BspFace, BspMap

# lump numbers
ENTITIES, PLANES, TEXDATA, VERTEXES, TEXINFO, FACES, EDGES, SURFEDGES, MODELS = 0, 1, 2, 3, 6, 7, 12, 13, 14
DISPINFO, DISPVERTS, GAME_LUMP, PAKFILE, TEXDATA_STRING_DATA, TEXDATA_STRING_TABLE = 26, 33, 35, 40, 43, 44
SURF_SKY2D, SURF_SKY, SURF_TRIGGER, SURF_NODRAW, SURF_HINT, SURF_SKIP = 0x2, 0x4, 0x40, 0x80, 0x100, 0x200
TOOL_PREFIXES = ("tools/", "tools\\")
CS_STARTS = {"info_player_counterterrorist": "info_player_start", "info_player_terrorist": "info_player_deathmatch"}


def _lzma(blob: bytes) -> bytes:
    """A lump packed the Valve way: 'LZMA' | u32 real size | u32 packed size | 5 bytes of properties | LZMA data."""
    if blob[:4] != b"LZMA":
        return blob
    size, _packed = struct.unpack_from("<II", blob, 4)
    props = blob[12:17]
    d = props[0]
    lc, lp, pb = d % 9, (d // 9) % 5, d // 45
    dict_size = struct.unpack_from("<I", props, 1)[0]
    dec = lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=[{"id": lzma.FILTER_LZMA1, "lc": lc, "lp": lp, "pb": pb,
                                                            "dict_size": dict_size}])
    return dec.decompress(blob[17:], max_length=size)


def is_vbsp(data: bytes) -> bool:
    return data[:4] == b"VBSP"


def _lumps(data: bytes):
    ver = struct.unpack_from("<i", data, 4)[0]
    if ver not in (17, 18, 19, 20, 21, 22, 23):
        raise ValueError(f"VBSP version {ver} is not one this reader knows (19 - 21: CS:Source, HL2, GMod)")
    out = []
    for i in range(64):
        a, b, c, d = struct.unpack_from("<iiii", data, 8 + 16 * i)
        off, ln = (b, a) if ver == 21 and a > b and b > 0 and a < 64 * 4 else (a, b)    # (L4D2 swapped the fields)
        out.append(_lzma(data[off:off + ln]) if ln > 0 else b"")
    return ver, out


def _disp_surface(corners: np.ndarray, start: np.ndarray, power: int, verts: np.ndarray):
    """The points (n*n, 3) of a displacement: the 4-sided face, turned so it begins at ``start``, cut in a
    (2^power + 1)^2 grid, each point moved by its vector * distance."""
    k = int(np.argmin(np.linalg.norm(corners - start, axis=1)))
    c = np.roll(corners, -k, axis=0)
    n = (1 << power) + 1
    t = np.linspace(0.0, 1.0, n)
    pts = np.empty((n, n, 3))
    for i in range(n):                               # rows go from edge c0-c1 ... to c3-c2 (Source's order)
        a = c[0] + (c[3] - c[0]) * t[i]
        b = c[1] + (c[2] - c[1]) * t[i]
        pts[i] = a[None, :] + (b - a)[None, :] * t[:, None]
    pts = pts.reshape(-1, 3)
    vec = verts[:, 0:3].astype(np.float64)
    dist = verts[:, 3:4].astype(np.float64)
    return pts + vec * dist, n


DISP_TOLERANCE = 6.0           # Source units (~15 cm): a displacement keeps only the points it needs to stay within this
DISP_EDGE_TOL = 0.25           # ... but its border points within this (no slit between it and its neighbours)
DISP_BLEND_TOL = 0.5           # ... and its blend between two textures (0..1) within this
BLEND_SUFFIX = {1: "|m", 2: "|2"}   # a ground triangle drawn half way (|m) or all (|2) with the material's $basetexture2


def _disp_reduce(P: np.ndarray, n: int, tol: float = DISP_TOLERANCE, alpha: Optional[np.ndarray] = None) -> int:
    """The biggest grid step (1, 2, 4 ...) whose points, joined bilinearly, stay within ``tol`` of every point of the
    displacement: a flat or gently bent one needs a few triangles, not 128 or 512."""
    G = P.reshape(n, n, 3)
    best = 1
    step = 2
    while step <= n - 1:
        idx = np.arange(0, n, step)
        sub = G[np.ix_(idx, idx)]
        t = (np.arange(n) % step) / step
        i0 = np.minimum(np.arange(n) // step, len(idx) - 2)
        t = np.where(np.arange(n) // step > len(idx) - 2, 1.0, t)
        a = sub[i0][:, i0]; b = sub[i0][:, i0 + 1]; c = sub[i0 + 1][:, i0]; d = sub[i0 + 1][:, i0 + 1]
        u = t[None, :, None]; v = t[:, None, None]
        R = (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v
        if np.abs(R - G).max() > tol:
            break
        # the edges stay where they are (within DISP_EDGE_TOL): the next displacement, a wall or a curb meets them -
        # a straightened edge left wedge-shaped slits to the sky there, wide enough to fall through (de_cache)
        D = np.linalg.norm(R - G, axis=2)
        if max(D[0].max(), D[-1].max(), D[:, 0].max(), D[:, -1].max()) > DISP_EDGE_TOL:
            break
        if alpha is not None:                         # where the ground goes from one texture to the other: kept
            A = alpha.reshape(n, n)
            S = A[np.ix_(idx, idx)]
            RA = (S[i0][:, i0] * (1 - u[..., 0]) + S[i0][:, i0 + 1] * u[..., 0]) * (1 - v[..., 0]) + \
                 (S[i0 + 1][:, i0] * (1 - u[..., 0]) + S[i0 + 1][:, i0 + 1] * u[..., 0]) * v[..., 0]
            if np.abs(RA - A).max() > DISP_BLEND_TOL:
                break
        best = step
        step *= 2
    return best


def _sky_box(L, ver, planes, models, entities):
    """(lo, hi) (Source units) of the 3D skybox (the area of the leaf the sky_camera is in), or None."""
    cam = next((e for e in entities if e.get("classname", "").lower() == "sky_camera" and "origin" in e), None)
    if cam is None or not len(models):
        return None
    try:
        p = np.array([float(v) for v in cam["origin"].split()])
    except ValueError:
        return None
    nodes = np.frombuffer(L[5], np.dtype([("plane", "<i4"), ("ch", "<i4", 2), ("mins", "<i2", 3), ("maxs", "<i2", 3),
                                          ("ff", "<u2"), ("nf", "<u2"), ("area", "<i2"), ("pad", "<i2")]))
    lsz = _leaf_size(L, ver)
    leafs = np.frombuffer(L[10][:len(L[10]) // lsz * lsz], np.dtype([("contents", "<i4"), ("cluster", "<i2"),
                                                                     ("area", "<i2"), ("mins", "<i2", 3), ("maxs", "<i2", 3),
                                                                     ("rest", "V%d" % (lsz - 20))]))
    k = int(models[0]["head"])
    guard = 0
    while k >= 0 and guard < 10000:
        nd = nodes[k]
        pl = planes[nd["plane"]]
        k = int(nd["ch"][0] if float(pl["n"] @ p - pl["d"]) >= 0 else nd["ch"][1])
        guard += 1
    leaf = -1 - k
    if not (0 <= leaf < len(leafs)):
        return None
    area = int(leafs[leaf]["area"]) & 0x1FF
    if area <= 0:
        return None
    sel = (leafs["area"].astype(np.int32) & 0x1FF) == area
    if not sel.any():
        return None
    return leafs["mins"][sel].min(0).astype(np.float64) - 1, leafs["maxs"][sel].max(0).astype(np.float64) + 1


SOLID_MASK = 0x1 | 0x2 | 0x8 | 0x4000 | 0x10000          # solid, window, grate, moveable, player clip


def _leaf_size(L, ver) -> int:
    return 56 if ver <= 19 and len(L[10]) % 56 == 0 else 32


def _has_displacement(faces, bases) -> bool:
    """Does one of these brush faces carry a displacement (its plane and place are those of a displacement's base)?"""
    for f in faces:
        for c, n, d in bases:
            if float(f.normal @ n) > 0.999 and abs(f.d - d) < 0.5:
                lo, hi = f.points.min(0) - 1.0, f.points.max(0) + 1.0
                if np.all(c >= lo) and np.all(c <= hi):
                    return True
    return False


def _brush_solids(L, ver, planes, models, entities, sky, disp_tris, disp_bases=()):
    """{model: [(polygon, outward normal)]}: the outside of the solid brushes of each model (player clips included; no
    brush with a displacement - Source makes those not solid: the displacement itself is), plus the displacements'
    triangles - what a player collides with in CS: Source."""
    from .rmf import Face, Solid, visible_parts, _split
    brushes = np.frombuffer(L[18], np.dtype([("first", "<i4"), ("n", "<i4"), ("contents", "<i4")]))
    sides = np.frombuffer(L[19], np.dtype([("plane", "<u2"), ("ti", "<i2"), ("disp", "<i2"), ("bevel", "<i2")]))
    if not len(brushes):
        return {}
    nodes = np.frombuffer(L[5], np.dtype([("plane", "<i4"), ("ch", "<i4", 2), ("rest", "V20")]))
    lsz = _leaf_size(L, ver)
    leafs = np.frombuffer(L[10][:len(L[10]) // lsz * lsz], np.dtype([("c", "<i4"), ("cl", "<i2"), ("area", "<i2"),
                                                                     ("mm", "<i2", 6), ("ff", "<u2"), ("nf", "<u2"),
                                                                     ("fb", "<u2"), ("nb", "<u2"), ("rest", "V%d" % (lsz - 28))]))
    leafbrushes = np.frombuffer(L[17], "<u2")
    nonsolid_models = set()
    for e in entities:
        m = e.get("model", "")
        if m.startswith("*") and m[1:].isdigit():
            cls = e.get("classname", "").lower()
            if (cls == "func_brush" and e.get("Solidity", e.get("solidity", "0")) == "1") or cls.startswith("trigger") \
                    or cls in ("func_illusionary", "func_areaportal", "func_occluder", "func_dustmotes", "func_dustcloud",
                               "func_buyzone", "func_bomb_target", "func_hostage_rescue", "func_ladder", "func_precipitation",
                               "func_smokevolume", "func_areaportalwindow", "func_clip_vphysics"):
                nonsolid_models.add(int(m[1:]))
    owner = {}
    for mi, m in enumerate(models):
        stack = [int(m["head"])]
        seen = 0
        while stack and seen < 400000:
            k = stack.pop()
            seen += 1
            if k < 0:
                lf = leafs[-1 - k] if -1 - k < len(leafs) else None
                if lf is not None:
                    for bi in leafbrushes[lf["fb"]:lf["fb"] + lf["nb"]]:
                        owner.setdefault(int(bi), mi)
            elif k < len(nodes):
                stack += [int(nodes[k]["ch"][0]), int(nodes[k]["ch"][1])]
    BIG = 65536.0
    groups = {}
    for bi, br in enumerate(brushes):
        if not (int(br["contents"]) & SOLID_MASK):
            continue
        mi = owner.get(bi)
        if mi is None or mi in nonsolid_models:
            continue
        sd = sides[br["first"]:br["first"] + br["n"]]
        pls = [(planes[s_["plane"]]["n"].astype(np.float64), float(planes[s_["plane"]]["d"])) for s_ in sd]
        faces = []
        for k, s_ in enumerate(sd):
            if s_["bevel"] & 0xFF:
                continue
            n, d = pls[k]
            a = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
            u = np.cross(n, a); u /= np.linalg.norm(u)
            v = np.cross(n, u)
            c = n * d
            poly = np.array([c + (u + v) * BIG, c + (u - v) * BIG, c + (-u - v) * BIG, c + (-u + v) * BIG])
            for j, (n2, d2) in enumerate(pls):
                if j == k or poly is None:
                    continue
                _front, poly = _split(poly, n2, d2)
            if poly is None or len(poly) < 3:
                continue
            faces.append(Face("", poly, np.zeros(3), np.zeros(3), 0.0, 0.0, 1.0, 1.0, n, d))
        if len(faces) < 4:
            continue
        P = np.concatenate([f.points for f in faces])
        if sky is not None and np.all(P >= sky[0]) and np.all(P <= sky[1]):
            continue
        if disp_bases and _has_displacement(faces, disp_bases):
            continue                                  # (Source: the displacement collides, not its brush)
        if np.abs(P).max() > 40000:
            continue
        groups.setdefault(mi, []).append(Solid(faces))
    out = {}
    for mi, ss in groups.items():
        out[mi] = [(p, f.normal.copy()) for s_, f, p in visible_parts(ss, lambda s_, f: True, lambda s_: True)]
    for mi, tris in disp_tris.items():
        out.setdefault(mi, []).extend(tris)
    return out


def parse(data: bytes, collision: bool = True) -> BspMap:
    ver, L = _lumps(data)
    planes = np.frombuffer(L[PLANES], np.dtype([("n", "<f4", 3), ("d", "<f4"), ("t", "<i4")]))
    verts = np.frombuffer(L[VERTEXES], "<f4").reshape(-1, 3).astype(np.float64)
    edges = np.frombuffer(L[EDGES], "<u2").reshape(-1, 2)
    surfedges = np.frombuffer(L[SURFEDGES], "<i4")
    texinfo = np.frombuffer(L[TEXINFO], np.dtype([("s", "<f4", 4), ("t", "<f4", 4), ("ls", "<f4", 4), ("lt", "<f4", 4),
                                                  ("flags", "<i4"), ("texdata", "<i4")]))
    texdata = np.frombuffer(L[TEXDATA], np.dtype([("refl", "<f4", 3), ("name", "<i4"), ("w", "<i4"), ("h", "<i4"),
                                                  ("vw", "<i4"), ("vh", "<i4")]))
    sdata, stable = L[TEXDATA_STRING_DATA], np.frombuffer(L[TEXDATA_STRING_TABLE], "<i4")

    def tname(i: int) -> str:
        if not (0 <= i < len(stable)):
            return ""
        o = int(stable[i])
        e = sdata.find(b"\0", o)
        return sdata[o:e if e >= 0 else len(sdata)].decode("latin-1").replace("\\", "/")
    faces = np.frombuffer(L[FACES], np.dtype([("plane", "<u2"), ("side", "u1"), ("onnode", "u1"), ("first", "<i4"),
                                              ("n", "<i2"), ("ti", "<i2"), ("disp", "<i2"), ("fog", "<i2"),
                                              ("styles", "u1", 4), ("light", "<i4"), ("area", "<f4"),
                                              ("lmins", "<i4", 2), ("lsize", "<i4", 2), ("orig", "<i4"),
                                              ("nprims", "<u2"), ("firstprim", "<u2"), ("smooth", "<u4")]))
    models = np.frombuffer(L[MODELS], np.dtype([("mins", "<f4", 3), ("maxs", "<f4", 3), ("origin", "<f4", 3),
                                                ("head", "<i4"), ("first", "<i4"), ("n", "<i4")]))
    dinfo = L[DISPINFO]
    dverts = np.frombuffer(L[DISPVERTS], "<f4").reshape(-1, 5) if L[DISPVERTS] else np.zeros((0, 5), np.float32)
    owner = np.zeros(len(faces), np.int32)
    for mi, m in enumerate(models):
        owner[m["first"]:m["first"] + m["n"]] = mi
    text = L[ENTITIES].decode("latin-1", "replace")
    entities = []
    for block in re.findall(r"\{([^{}]*)\}", text):
        e = dict(re.findall(r'"([^"]*)"\s+"([^"]*)"', block))
        cls = e.get("classname", "").lower()
        if cls in CS_STARTS:                          # CS: Source names its starts by team; the 1.6 names are used
            e["source_classname"] = e["classname"]
            e["classname"] = CS_STARTS[cls]
        entities.append(e)
    sky = _sky_box(L, ver, planes, models, entities)
    disp_tris: Dict[int, list] = {}
    disp_bases: List[tuple] = []
    out = BspMap()
    out.sky_box = sky
    out.ladders = _ladders(L, planes)
    out.entities = entities
    out.raw = b""                                   # (the .bsp 30 lumps the CS-1.6 tools read: none here)
    out.source = "vbsp"
    out.version = ver
    out.pakfile = L[PAKFILE]
    out.models = [(m["mins"].astype(np.float64), m["maxs"].astype(np.float64)) for m in models]
    sizes: Dict[str, tuple] = {}
    for fi, f in enumerate(faces):
        ti = int(f["ti"])
        if not (0 <= ti < len(texinfo)) or f["n"] < 3:
            continue
        info = texinfo[ti]
        flags = int(info["flags"])
        td = texdata[info["texdata"]] if 0 <= info["texdata"] < len(texdata) else None
        name = tname(int(td["name"])) if td is not None else ""
        if not name or flags & (SURF_SKY2D | SURF_SKY | SURF_NODRAW | SURF_HINT | SURF_SKIP | SURF_TRIGGER) \
                or name.lower().startswith(TOOL_PREFIXES):
            continue
        w, h = (int(td["w"]), int(td["h"])) if td is not None else (64, 64)
        sizes.setdefault(name, (w, h))
        idx = []
        for k in range(int(f["n"])):
            se = int(surfedges[f["first"] + k])
            e = edges[abs(se)]
            idx.append(int(e[0]) if se >= 0 else int(e[1]))
        pts = verts[idx]
        if sky is not None and np.all(pts >= sky[0]) and np.all(pts <= sky[1]):
            continue                                  # the 3D skybox (a small model of the far view): not brought
        pl = planes[f["plane"]]
        nrm = pl["n"].astype(np.float64) * (-1.0 if f["side"] else 1.0)
        s, t = info["s"].astype(np.float64), info["t"].astype(np.float64)
        uvf = lambda p: np.stack([(p @ s[:3] + s[3]) / max(w, 1), (p @ t[:3] + t[3]) / max(h, 1)], 1)
        di = int(f["disp"])
        if di >= 0 and len(pts) == 4 and (di + 1) * 176 <= len(dinfo):
            start = np.array(struct.unpack_from("<3f", dinfo, di * 176), np.float64)
            vstart, _tstart, power = struct.unpack_from("<iii", dinfo, di * 176 + 12)
            n = (1 << power) + 1
            dv = dverts[vstart:vstart + n * n]
            if len(dv) == n * n:
                base = pts.copy()
                disp_bases.append((base.mean(0), nrm.copy(), float(nrm @ base[0])))
                P, n = _disp_surface(base, start, power, dv)
                # the flat face's texture coordinates, taken where each point was before being moved
                flat, _ = _disp_surface(base, start, power, np.zeros_like(dv))
                UV = uvf(flat)
                # Source blends two textures over the ground ($basetexture -> $basetexture2, "WorldVertexTransition")
                # by each point's alpha: grass into concrete, dirt into asphalt (de_cache: most of its floors)
                AL = np.clip(dv[:, 4].astype(np.float64) / 255.0, 0.0, 1.0) if dv.shape[1] > 4 else np.zeros(n * n)
                blend = bool(AL.max() > 0.05)
                st_ = _disp_reduce(P, n, alpha=AL if blend else None)
                if st_ > 1:                           # fewer points where the ground is flat enough
                    keep = np.arange(0, n, st_)
                    sel = (keep[:, None] * n + keep[None, :]).ravel()
                    P, UV, AL, n = P[sel], UV[sel], AL[sel], len(keep)
                for i in range(n - 1):
                    for j in range(n - 1):
                        a, b, c, d = i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j
                        for tri in ((a, b, c), (a, c, d)) if (i + j) % 2 == 0 else ((a, b, d), (b, c, d)):
                            q = P[list(tri)]
                            nn = np.cross(q[1] - q[0], q[2] - q[0])
                            ln = np.linalg.norm(nn)
                            if ln < 1e-6:
                                continue
                            nn /= ln
                            if nn @ nrm < 0:                  # same side as the face it replaces
                                q = q[::-1]; nn = -nn; tri = tri[::-1]
                            tri_name = name
                            if blend:
                                a = float(AL[list(tri)].mean())
                                tri_name = name + BLEND_SUFFIX[2] if a >= 0.7 else (name + BLEND_SUFFIX[1] if a >= 0.3 else name)
                            out.faces.append(BspFace(q, nn, tri_name, UV[list(tri)], int(owner[fi])))
                            disp_tris.setdefault(int(owner[fi]), []).append((q.copy(), nn.copy()))
                continue
        out.faces.append(BspFace(pts, nrm, name, uvf(pts), int(owner[fi])))
    out.textures = sizes
    props = static_props(L[GAME_LUMP], data)
    if sky is not None:
        props = [p for p in props if not (np.all(p[1] >= sky[0]) and np.all(p[1] <= sky[1]))]
    out.static_props = props
    if collision:
        out.solid_faces = _brush_solids(L, ver, planes, models, entities, sky, disp_tris, disp_bases)
    return out


def static_props(game_lump: bytes, whole: bytes) -> List[tuple]:
    """[(model path, origin (3,), angles (pitch, yaw, roll))] of the 'sprp' game lump (props_static)."""
    if len(game_lump) < 4:
        return []
    n = struct.unpack_from("<i", game_lump, 0)[0]
    for k in range(max(0, n)):
        gid, flags, ver, off, ln = struct.unpack_from("<iHHii", game_lump, 4 + 16 * k)
        if gid != 0x73707270 or ln <= 0:              # 'sprp'
            continue
        blob = whole[off:off + ln]
        if flags & 1:
            blob = _lzma(blob)
        try:
            p = 0
            nd = struct.unpack_from("<i", blob, p)[0]; p += 4
            names = [blob[p + 128 * i:p + 128 * (i + 1)].split(b"\0")[0].decode("latin-1").replace("\\", "/")
                     for i in range(nd)]
            p += 128 * nd
            nl = struct.unpack_from("<i", blob, p)[0]; p += 4 + 2 * nl
            np_ = struct.unpack_from("<i", blob, p)[0]; p += 4
            if np_ <= 0:
                return []
            size = (len(blob) - p) // np_
            out = []
            for i in range(np_):
                o = p + i * size
                org = np.array(struct.unpack_from("<3f", blob, o), np.float64)
                ang = np.array(struct.unpack_from("<3f", blob, o + 12), np.float64)
                ty = struct.unpack_from("<H", blob, o + 24)[0]
                if ty < len(names):
                    out.append((names[ty], org, ang))
            return out
        except struct.error:
            return []
    return []


# ---------------------------------------------------------------------------------------------- Valve's .vpk
class ValvePak:
    """A Valve .vpk (version 1 or 2): the _dir.vpk with its tree, the data in it (index 0x7fff) or in _000.vpk ..."""

    def __init__(self, path: str):
        self.path = path
        data = open(path, "rb").read()
        sig, ver, tree = struct.unpack_from("<III", data, 0)
        if sig != 0x55AA1234:
            raise ValueError(f"{os.path.basename(path)} is not a Valve .vpk")
        head = 12 if ver == 1 else 28
        self.data_start = head + tree
        self._dir = data
        self.entries: Dict[str, tuple] = {}
        p = head

        def cstr():
            nonlocal p
            e = data.index(b"\0", p)
            s = data[p:e].decode("latin-1")
            p = e + 1
            return s
        while True:
            ext = cstr()
            if not ext:
                break
            while True:
                d = cstr()
                if not d:
                    break
                while True:
                    fn = cstr()
                    if not fn:
                        break
                    _crc, pre, arc, off, ln, _term = struct.unpack_from("<IHHIIH", data, p)
                    p += 18
                    preload = data[p:p + pre]
                    p += pre
                    name = (fn + "." + ext) if d.strip() == "" else (d + "/" + fn + "." + ext)
                    self.entries[name.lower()] = (preload, arc, off, ln)

    def names(self):
        return list(self.entries)

    def read(self, name: str) -> Optional[bytes]:
        e = self.entries.get(name.replace("\\", "/").lower())
        if e is None:
            return None
        preload, arc, off, ln = e
        if ln == 0:
            return preload
        if arc == 0x7FFF:
            return preload + self._dir[self.data_start + off:self.data_start + off + ln]
        base = re.sub(r"_dir\.vpk$", "", self.path, flags=re.I)
        with open(f"{base}_{arc:03d}.vpk", "rb") as f:
            f.seek(off)
            return preload + f.read(ln)


class MaterialPool:
    """Where a map's materials are looked up, in order: the map's own zip (pakfile), loose folders (…/cstrike, with a
    materials folder, or the materials folder itself), Valve .vpk files (cstrike_pak_dir.vpk, …)."""

    def __init__(self, folders=(), vpks=(), pakfile: bytes = b""):
        self.zip = None
        if pakfile:
            try:
                self.zip = zipfile.ZipFile(io.BytesIO(pakfile))
                self._zipnames = {n.lower().replace("\\", "/"): n for n in self.zip.namelist()}
            except zipfile.BadZipFile:
                self.zip = None
        self.folders = []
        for f in folders or ():
            f = str(f).strip().strip('"')
            if f and os.path.isdir(f):
                self.folders.append(f[:-len("materials")].rstrip("/\\") if os.path.basename(f.rstrip("/\\")).lower()
                                    == "materials" else f)
        self.paks = []
        for v in vpks or ():
            v = str(v).strip().strip('"')
            if v and os.path.isfile(v):
                try:
                    self.paks.append(ValvePak(v))
                except (OSError, ValueError, struct.error):
                    pass

    def read(self, rel: str) -> Optional[bytes]:
        rel = rel.replace("\\", "/").lower()
        if self.zip is not None and rel in self._zipnames:
            return self.zip.read(self._zipnames[rel])
        for f in self.folders:
            p = _find_path_ci(f, rel)
            if p:
                return open(p, "rb").read()
        for v in self.paks:
            b = v.read(rel)
            if b is not None:
                return b
        return None

    def vmt(self, material: str) -> Dict[str, str]:
        """The fields of a material (.vmt), a 'patch' material's included one merged under its own."""
        from .vtf import vmt_text_fields
        seen = 0
        name = material
        fields: Dict[str, str] = {}
        while seen < 4:
            b = self.read("materials/" + name.lower().strip("/") + ".vmt")
            if b is None:
                break
            f = vmt_text_fields(b.decode("latin-1", "replace"))
            for k, v in f.items():
                fields.setdefault(k, v)
            inc = f.get("include", "")
            if not inc:
                break
            name = re.sub(r"^materials/", "", inc.replace("\\", "/").lower())
            name = re.sub(r"\.vmt$", "", name)
            seen += 1
        return fields

    @staticmethod
    def split_blend(material: str):
        """('name', level): level 0 the material, 1 half way to its $basetexture2, 2 its $basetexture2."""
        for lv, suf in BLEND_SUFFIX.items():
            if material.endswith(suf):
                return material[:-len(suf)], lv
        return material, 0

    def has_blend(self, material: str) -> bool:
        return bool(self.vmt(self.split_blend(material)[0]).get("$basetexture2"))

    def rgba(self, material: str):
        """The picture of a material: its $basetexture (else a .vtf of the same name), biggest mip; None if not found.
        ``name|2``: its $basetexture2; ``name|m``: the two mixed half and half (the ground between them)."""
        base, lv = self.split_blend(material)
        if lv:
            f = self.vmt(base)
            if not f.get("$basetexture2"):
                return self.rgba(base)
            two = self._rgba_of(base, [f["$basetexture2"]])
            if lv == 2 or two is None:
                return two if two is not None else self.rgba(base)
            one = self.rgba(base)
            if one is None:
                return two
            if two.shape != one.shape:
                from PIL import Image
                two = np.asarray(Image.fromarray(two).resize((one.shape[1], one.shape[0]), Image.BILINEAR))
            mix = ((one.astype(np.uint16) + two.astype(np.uint16)) // 2).astype(np.uint8)
            return mix
        f = self.vmt(material)
        cands = []
        for key in ("$basetexture", "$basetexture2"):
            if f.get(key):
                cands.append(f[key])
        cands.append(material)
        return self._rgba_of(material, cands)

    def _rgba_of(self, material: str, cands):
        from .vtf import load_rgba as parse_rgba
        f = self.vmt(material)
        for c in cands:
            c = re.sub(r"\.vtf$", "", c.replace("\\", "/").lower().strip("/"))
            b = self.read("materials/" + c + ".vtf")
            if b is not None:
                try:
                    img = parse_rgba(b)
                except Exception:
                    continue
                translucent = f.get("$translucent", "0") not in ("0", "") or f.get("$alphatest", "0") not in ("0", "")
                if not translucent:
                    img = img.copy()
                    img[..., 3] = 255
                tint = _vmt_colour(f.get("$color", "") or f.get("$color2", ""))
                if tint is not None:
                    img = img.copy()
                    img[..., :3] = np.clip(img[..., :3].astype(np.float32) * tint, 0, 255).astype(np.uint8)
                return img
        return None

    # ---- a look-alike from the same game when a material is not there (an hl2 one without hl2's .vpk files)
    _SKIP = ("_normal", "_bump", "_ssbump", "_height", "_mask", "_spec", "_exp", "_dudv", "_nrm", "_ref", "_phong",
             "_selfillum", "_illum", "_lightwarp", "_detail", "dt_", "ref", "_mip", "_alpha")
    _SKIP_DIRS = ("tools/", "skybox/", "debug/", "console/", "vgui/", "hud/", "effects/", "particle/", "sprites/",
                  "overlays/", "detail/", "lights/", "cubemap", "engine/", "editor/", "voice/", "vgui", "models/player",
                  "models/weapons", "models/hostages", "models/shadertest", "maps/")

    def _pictures(self):
        if getattr(self, "_pics", None) is None:
            names = set()
            if self.zip is not None:
                names.update(n for n in self._zipnames if n.startswith("materials/") and n.endswith(".vtf"))
            for v in self.paks:
                names.update(n for n in v.entries if n.startswith("materials/") and n.endswith(".vtf"))
            for root in self.folders:
                top = os.path.join(root, "materials")
                for d, _sub, files in os.walk(top):
                    for fn in files:
                        if fn.lower().endswith(".vtf"):
                            rel = os.path.relpath(os.path.join(d, fn), root).replace(os.sep, "/").lower()
                            names.add(rel)
            pics = []
            for n in sorted(names):
                rel = n[len("materials/"):-4]
                base = rel.rsplit("/", 1)[-1]
                if any(k in base for k in self._SKIP) or any(rel.startswith(d) or ("/" + d) in rel for d in self._SKIP_DIRS):
                    continue
                pics.append((rel, _name_words(rel)))
            self._pics = pics
        return self._pics

    def substitute(self, material: str) -> Optional[str]:
        """The picture (materials/<name>.vtf, without the extension) of the same game whose name looks most like
        ``material`` (or like the picture its .vmt asks for): same folder, same kind of word (brick, concrete, metal, door,
        window...). None when nothing is alike."""
        f = self.vmt(material)
        want = [w for w in (f.get("$basetexture", ""), f.get("include", ""), material) if w]
        best, score = None, 0.0
        for w in want:
            w = re.sub(r"^materials/", "", w.replace("\\", "/").lower().strip("/"))
            w = re.sub(r"\.(vtf|vmt)$", "", w)
            folder = w.rsplit("/", 1)[0] if "/" in w else ""
            words = _name_words(w)
            for rel, pw in self._pictures():
                sc = 3.0 * len(words["kind"] & pw["kind"]) + (2.0 if folder and rel.rsplit("/", 1)[0] == folder else 0.0)
                sc += 0.5 * len(words["folder"] & pw["folder"])
                if words["stem"] and words["stem"] == pw["stem"]:
                    sc += 4.0
                if sc + 1.5 < score:
                    continue
                if rel.startswith("models/") != w.startswith("models/"):
                    sc -= 1.0                                 # a map's wall from a wall, a model's skin from a model
                sc += 1.5 * difflib.SequenceMatcher(None, rel.rsplit("/", 1)[-1], w.rsplit("/", 1)[-1]).ratio()
                if sc > score:
                    best, score = rel, sc
        return best if score >= 3.0 else None

    def substitute_rgba(self, material: str):
        rel = self.substitute(material)
        if rel is None:
            return None
        from .vtf import load_rgba as parse_rgba
        b = self.read("materials/" + rel + ".vtf")
        try:
            img = parse_rgba(b).copy()
        except Exception:
            return None
        f = self.vmt(material)
        if not (f.get("$translucent", "0") not in ("0", "") or f.get("$alphatest", "0") not in ("0", "")):
            img[..., 3] = 255
        tint = _vmt_colour(f.get("$color", "") or f.get("$color2", ""))
        if tint is not None:
            img[..., :3] = np.clip(img[..., :3].astype(np.float32) * tint, 0, 255).astype(np.uint8)
        return img


CONTENTS_LADDER = 0x20000000


def _ladders(L, planes) -> List[tuple]:
    """(lo, hi) of every ladder brush (CONTENTS_LADDER), Source units: where CS climbs."""
    if len(L) < 20 or not L[18] or not L[19]:
        return []
    brushes = np.frombuffer(L[18], np.dtype([("first", "<i4"), ("n", "<i4"), ("contents", "<i4")]))
    sides = np.frombuffer(L[19], np.dtype([("plane", "<u2"), ("ti", "<i2"), ("disp", "<i2"), ("bevel", "<i2")]))
    out = []
    for br in brushes:
        if not (int(br["contents"]) & CONTENTS_LADDER):
            continue
        lo, hi = np.full(3, -1e9), np.full(3, 1e9)
        for sd in sides[br["first"]:br["first"] + br["n"]]:
            n, d = planes[int(sd["plane"])]["n"], float(planes[int(sd["plane"])]["d"])
            for k in range(3):
                if abs(n[k] - 1.0) < 1e-4:
                    hi[k] = min(hi[k], d)
                elif abs(n[k] + 1.0) < 1e-4:
                    lo[k] = max(lo[k], -d)
        if (hi > lo).all() and (hi - lo).max() < 1e5:
            out.append((lo, hi))
    return out


def plain_rgba(material: str, size: int = 64) -> np.ndarray:
    """A picture for a material nobody has and nothing looks like: Valve's grey "dev" squares (dev/reflectivity_50: 50 %
    grey with a darker line every 64 units), water a dark blue-green, anything else a mid grey with the same lines."""
    low = material.lower()
    m = re.search(r"reflectivity_(\d+)", low)
    if "water" in low or "liquid" in low or "slime" in low:
        base = np.array([40, 70, 75], np.float32)
    elif m:
        v = max(20, min(95, int(m.group(1)))) * 2.55
        base = np.array([v, v, v], np.float32)
    else:
        base = np.array([128, 128, 128], np.float32)
    img = np.empty((size, size, 4), np.uint8)
    img[..., :3] = base.astype(np.uint8)
    img[..., 3] = 255
    if not ("water" in low or "liquid" in low):
        line = (base * 0.75).astype(np.uint8)
        img[0, :, :3] = line
        img[:, 0, :3] = line
    return img


def material_stem(material: str, pool: "MaterialPool" = None) -> str:
    """The name a material's game texture gets: its last part; for the copies the compiler makes per cubemap
    (maps/<map>/metal/metalroof005a_-122_1933_-34, a 'patch' of metal/metalroof005a) the material they copy, so
    all of them share one texture.  A blend level (name|2, name|m) ends in _b2 / _bm."""
    base, lv = MaterialPool.split_blend(material)
    if lv:
        return material_stem(base, pool)[:22] + ("_b2" if lv == 2 else "_bm")
    n = material.replace("\\", "/")
    if n.lower().startswith("maps/"):
        inc = pool.vmt(material).get("include", "") if pool is not None else ""
        if inc:
            inc = re.sub(r"^materials/", "", inc.replace("\\", "/"), flags=re.I)
            return re.sub(r"\.vmt$", "", inc, flags=re.I).split("/")[-1]
        m = re.match(r"^(.*?)(_-?\d+){3}$", n.split("/")[-1])
        if m:
            return m.group(1)
    return n.split("/")[-1]


_KINDS = ("brick", "concrete", "cement", "metal", "steel", "rust", "door", "window", "glass", "wood", "plank", "plaster",
          "stone", "rock", "cliff", "sand", "dirt", "mud", "gravel", "grass", "tile", "floor", "wall", "roof", "ceiling",
          "trim", "fence", "pipe", "vent", "sign", "asphalt", "road", "stripe", "crate", "box", "barrel", "shelf",
          "truss", "template", "building", "corrugated", "grate", "stair", "step", "chain", "wire", "light", "lamp",
          "paper", "poster", "trash", "decal", "water", "pavement", "sidewalk", "curb", "column", "pillar", "beam",
          "girder", "tank", "container", "cargo", "train", "rail", "track", "blend", "leaf", "tree", "bark", "hedge")


def _name_words(rel: str) -> Dict[str, set]:
    rel = rel.lower()
    base = rel.rsplit("/", 1)[-1]
    folder = set(re.findall(r"[a-z]+", rel.rsplit("/", 1)[0])) if "/" in rel else set()
    kind = {k for k in _KINDS if k in rel}
    stem = re.sub(r"[\d_]+[a-z]?$", "", base)
    return {"kind": kind, "folder": folder, "stem": stem}


def _vmt_colour(v: str):
    """A material's $color ("{200 180 80}" in 0..255, "[0.8 0.7 0.3]" in 0..1) as RGB multipliers; None for white."""
    if not v:
        return None
    nums = re.findall(r"[-+]?\d*\.?\d+", v)
    if len(nums) < 3:
        return None
    c = np.array([float(x) for x in nums[:3]], np.float32)
    if "{" in v or c.max() > 1.0:
        c = c / 255.0
    if np.allclose(c, 1.0):
        return None
    return np.clip(c, 0.0, 2.0)


def _find_path_ci(root: str, rel: str) -> Optional[str]:
    p = os.path.join(root, *rel.split("/"))
    if os.path.isfile(p):
        return p
    cur = root
    for part in rel.split("/"):
        try:
            hit = next((n for n in os.listdir(cur) if n.lower() == part), None)
        except OSError:
            return None
        if hit is None:
            return None
        cur = os.path.join(cur, hit)
    return cur if os.path.isfile(cur) else None
