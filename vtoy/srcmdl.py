"""Source engine models (.mdl version 44 - 49 + .vvd + .vtx: Counter-Strike: Source, Garry's Mod, HL2 props).

    m = load("models/props/xmastree.mdl")            the .vvd / .vtx next to it are read too
    m.triangles(body=0, skin=0)  -> [(material name, positions (3, 3), normals (3, 3), uvs (3, 2))]   in Source units
    m.material_files(name)       -> (.vmt path or None, .vtf path or None)  (looked up in the materials folder of the
                                    game folder the model is in: .../cstrike/models/x.mdl -> .../cstrike/materials/)

Only the bind pose (what a prop looks like standing still): no animation.  File names are matched without caring for
upper / lower case (Source packs mix them: giftbox_mini_ribbon_specialA.dx90.vtx next to giftbox_mini_ribbon_speciala.mdl).
"""
from __future__ import annotations

import os
import struct
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

VTX_ORDER = (".dx90.vtx", ".dx80.vtx", ".sw.vtx", ".vtx", ".xbox.vtx")


def _cstr(data: bytes, at: int) -> str:
    if at <= 0 or at >= len(data):
        return ""
    end = data.find(b"\0", at)
    return data[at:end if end >= 0 else len(data)].decode("latin-1", "replace")


def _find_ci(folder: str, name: str) -> Optional[str]:
    """A file in ``folder`` named ``name`` whatever its case."""
    p = os.path.join(folder, name)
    if os.path.isfile(p):
        return p
    try:
        low = name.lower()
        for f in os.listdir(folder):
            if f.lower() == low:
                return os.path.join(folder, f)
    except OSError:
        pass
    return None


def _walk_ci(root: str, parts: List[str]) -> Optional[str]:
    cur = root
    for i, part in enumerate(parts):
        if not part:
            continue
        nxt = _find_ci(cur, part)
        if nxt is None:
            return None
        cur = nxt
    return cur


@dataclass
class SourceModel:
    path: str
    version: int
    name: str
    textures: List[str]
    cd_paths: List[str]
    skins: List[List[int]]
    # bodypart -> models -> meshes: (material index, vertex start, vertex count, [triangles as global vertex ids])
    bodyparts: List[List[List[Tuple[int, np.ndarray]]]] = field(default_factory=list)
    pos: np.ndarray = None
    nrm: np.ndarray = None
    uv: np.ndarray = None
    flags: int = 0

    # ------------------------------------------------------------------------------------------------ geometry
    def triangles(self, body: int = 0, skin: int = 0):
        """Every triangle of the chosen body (each body part's model number ``body`` % its models) and skin."""
        fam = self.skins[min(skin, len(self.skins) - 1)] if self.skins else []
        out = []
        for models in self.bodyparts:
            if not models:
                continue
            meshes = models[min(body, len(models) - 1)] if len(models) > 1 else models[0]
            for mat, tris in meshes:
                ti = fam[mat] if mat < len(fam) else mat
                name = self.textures[ti] if 0 <= ti < len(self.textures) else f"material{mat}"
                for a, b, c in tris:
                    ids = [a, b, c]
                    out.append((name, self.pos[ids], self.nrm[ids], self.uv[ids]))
        return out

    def body_count(self) -> int:
        return max((len(m) for m in self.bodyparts), default=1)

    # ---------------------------------------------------------------------------------------------- materials
    def game_root(self) -> Optional[str]:
        """The folder that holds this model's 'models' folder (cstrike/, garrysmod/ ...)."""
        d = os.path.dirname(os.path.abspath(self.path))
        while True:
            if os.path.basename(d).lower() == "models":
                return os.path.dirname(d)
            up = os.path.dirname(d)
            if up == d:
                return None
            d = up

    def material_files(self, name: str) -> Tuple[Optional[str], Optional[str]]:
        """(.vmt, .vtf of its $basetexture) of a material, looked up in the model's material folders; also a .vtf
        lying next to the model or in a 'materials' folder anywhere above it."""
        from . import vtf as vtfmod
        roots = []
        r = self.game_root()
        if r:
            roots.append(_find_ci(r, "materials") or os.path.join(r, "materials"))
        d = os.path.dirname(os.path.abspath(self.path))
        for _ in range(6):
            m = _find_ci(d, "materials")
            if m and m not in roots:
                roots.append(m)
            d = os.path.dirname(d)
        rel_names = [name] if ("/" in name or "\\" in name) else []
        rel_names += [os.path.join(cd, name) for cd in self.cd_paths] + [name]
        vmt = None
        for root in roots:
            for rel in rel_names:
                parts = rel.replace("\\", "/").strip("/").split("/")
                parts[-1] += ".vmt"
                vmt = _walk_ci(root, parts)
                if vmt:
                    break
            if vmt:
                break
        tex_rel = None
        if vmt:
            f = vmtmod_fields(vmt)
            tex_rel = f.get("$basetexture")
            if not tex_rel and f.get("include"):
                inc = _walk_ci(os.path.dirname(roots[0]) if roots else "", f["include"].replace("\\", "/").split("/"))
                if inc:
                    tex_rel = vmtmod_fields(inc).get("$basetexture")
        cands = []
        if tex_rel:
            cands.append(tex_rel)
        cands += rel_names
        for root in roots + [os.path.dirname(os.path.abspath(self.path))]:
            for rel in cands:
                parts = rel.replace("\\", "/").strip("/").split("/")
                parts[-1] += ".vtf"
                p = _walk_ci(root, parts)
                if p:
                    return vmt, p
                p = _find_ci(root, os.path.basename(rel) + ".vtf")
                if p:
                    return vmt, p
        return vmt, None


def vmtmod_fields(path: str) -> Dict[str, str]:
    from . import vtf as vtfmod
    try:
        return vtfmod.vmt_fields(path)
    except OSError:
        return {}


# ---------------------------------------------------------------------------------------------------- readers
def _vvd(data: bytes):
    if data[:4] != b"IDSV":
        raise ValueError("not a .vvd file")
    ver, chk, nlods = struct.unpack_from("<iii", data, 4)
    lod_verts = struct.unpack_from("<8i", data, 16)
    nfix, fix_at, vert_at, tan_at = struct.unpack_from("<4i", data, 48)
    n = lod_verts[0]
    end = tan_at if tan_at > vert_at else len(data)
    total = (end - vert_at) // 48
    rec = np.frombuffer(data, np.dtype([("w", "<f4", 3), ("b", "u1", 3), ("nb", "u1"), ("pos", "<f4", 3),
                                        ("nrm", "<f4", 3), ("uv", "<f4", 2)]), count=total, offset=vert_at)
    if nfix:                                              # LOD 0 vertices from the fixup table
        idx = []
        for i in range(nfix):
            lod, src, cnt = struct.unpack_from("<3i", data, fix_at + 12 * i)
            if lod >= 0:
                idx.extend(range(src, src + cnt))
        rec = rec[np.asarray(idx, np.int64)]
    else:
        rec = rec[:n]
    return rec["pos"].astype(np.float64), rec["nrm"].astype(np.float64), rec["uv"].astype(np.float64)


def _vtx(data: bytes, mdl_version: int, lod_wanted: int = 0):
    """bodyparts -> models -> meshes -> triangles of mesh-local vertex numbers (LOD ``lod_wanted``, or the model's last
    one). The vertices are LOD 0's for every LOD (the .vvd built for root LOD 0 holds them all)."""
    ver, cache, mbs, mbt, mbv, chk, nlods, mrl, nbp, bp_at = struct.unpack_from("<iiHHiiiiii", data, 0)
    if ver != 7:
        raise ValueError(f".vtx version {ver} is not supported")
    sg_size = 25 if mdl_version < 49 else 33
    out = []
    for b in range(nbp):
        bp = bp_at + 8 * b
        nm, m_at = struct.unpack_from("<ii", data, bp)
        models = []
        for m in range(nm):
            mo = bp + m_at + 8 * m
            nl, l_at = struct.unpack_from("<ii", data, mo)
            lod = mo + l_at + 12 * max(0, min(int(lod_wanted), nl - 1))
            nmesh, mesh_at, _sw = struct.unpack_from("<iif", data, lod)
            meshes = []
            for k in range(nmesh):
                me = lod + mesh_at + 9 * k
                nsg, sg_at = struct.unpack_from("<ii", data, me)
                tris = []
                for g in range(nsg):
                    sg = me + sg_at + sg_size * g
                    nv, v_at, ni, i_at, ns, s_at = struct.unpack_from("<6i", data, sg)
                    verts = np.frombuffer(data, np.dtype([("bw", "u1", 3), ("nb", "u1"), ("orig", "<u2"),
                                                          ("bid", "i1", 3)]), count=nv, offset=sg + v_at)["orig"]
                    idx = np.frombuffer(data, "<u2", count=ni, offset=sg + i_at).astype(np.int64)
                    local = []
                    for s in range(ns):
                        st = sg + s_at + 27 * s
                        sni, si_at, snv, sv_at = struct.unpack_from("<4i", data, st)
                        sflags = data[st + 18]
                        ii = idx[si_at:si_at + sni]
                        if sflags & 2:                   # triangle strip
                            for j in range(len(ii) - 2):
                                t = (ii[j], ii[j + 1], ii[j + 2]) if j % 2 == 0 else (ii[j + 1], ii[j], ii[j + 2])
                                if len(set(t)) == 3:
                                    local.append(t)
                        else:
                            local.extend(ii[: len(ii) // 3 * 3].reshape(-1, 3).tolist())
                    if ns == 0 and ni:
                        local.extend(idx[: ni // 3 * 3].reshape(-1, 3).tolist())
                    if local:
                        L = np.asarray(local, np.int64)
                        L = L[(L < len(verts)).all(1)]
                        tris.extend(verts[L].astype(np.int64).tolist())
                meshes.append(tris)
            models.append(meshes)
        out.append(models)
    return out


def lod_count(path: str) -> int:
    """How many levels of detail the model's .vtx has (1 when it cannot tell)."""
    folder, base = os.path.split(os.path.abspath(path))
    stem = os.path.splitext(base)[0]
    vtx = next((p for p in (_find_ci(folder, stem + e) for e in VTX_ORDER) if p), None)
    if vtx is None:
        return 1
    data = open(vtx, "rb").read()
    try:
        return max(1, struct.unpack_from("<i", data, 20)[0]) if struct.unpack_from("<i", data, 0)[0] == 7 else 1
    except struct.error:
        return 1


def load(path: str, lod: int = 0) -> SourceModel:
    data = open(path, "rb").read()
    if data[:4] != b"IDST":
        raise ValueError("not a model (.mdl)")
    version = struct.unpack_from("<i", data, 4)[0]
    if version < 44 or version > 49:
        raise ValueError(f"Source model version {version} is not supported (44 - 49)")
    name = data[12:76].split(b"\0")[0].decode("latin-1", "replace")
    flags = struct.unpack_from("<i", data, 152)[0]
    (ntex, tex_at, ncd, cd_at, nskinref, nfam, skin_at, nbp, bp_at) = struct.unpack_from("<9i", data, 204)
    textures = [_cstr(data, tex_at + 64 * i + struct.unpack_from("<i", data, tex_at + 64 * i)[0]) for i in range(ntex)]
    cd_paths = [_cstr(data, struct.unpack_from("<i", data, cd_at + 4 * i)[0]) for i in range(ncd)]
    skins = [list(struct.unpack_from(f"<{nskinref}h", data, skin_at + 2 * nskinref * f)) for f in range(nfam)] \
        if nskinref and nfam else []
    # the files next to it
    folder, base = os.path.split(os.path.abspath(path))
    stem = os.path.splitext(base)[0]
    vvd = _find_ci(folder, stem + ".vvd")
    if vvd is None:
        raise ValueError(f"{stem}.vvd (the model's vertices) is not next to the .mdl")
    vtx = next((p for p in (_find_ci(folder, stem + e) for e in VTX_ORDER) if p), None)
    if vtx is None:
        raise ValueError(f"{stem}.dx90.vtx (the model's triangles) is not next to the .mdl")
    pos, nrm, uv = _vvd(open(vvd, "rb").read())
    vt = _vtx(open(vtx, "rb").read(), version, lod)
    bodyparts = []
    for b in range(nbp):
        bp = bp_at + 16 * b
        _nm, nmodels, _base, m_at = struct.unpack_from("<4i", data, bp)
        models = []
        for m in range(nmodels):
            mo = bp + m_at + 148 * m
            nmesh, mesh_at, nverts, vert_at = struct.unpack_from("<4i", data, mo + 72)
            first = vert_at // 48
            meshes = []
            for k in range(nmesh):
                me = mo + mesh_at + 116 * k
                mat, _mi, mnv, moff = struct.unpack_from("<4i", data, me)
                try:
                    local = vt[b][m][k]
                except IndexError:
                    continue
                tris = np.asarray(local, np.int64).reshape(-1, 3) + first + moff
                tris = tris[(tris < len(pos)).all(1)]
                meshes.append((mat, tris))
            models.append(meshes)
        bodyparts.append(models)
    return SourceModel(path, version, name, textures, cd_paths, skins, bodyparts, pos, nrm, uv, flags)


def is_source_mdl(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            head = f.read(8)
        return head[:4] == b"IDST" and 44 <= struct.unpack("<i", head[4:8])[0] <= 49
    except OSError:
        return False
