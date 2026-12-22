"""Model packs as downloaded: archives (.zip / .7z / .rar) and maps whose models are inside them (.bsp).

    extract_archive(path, outdir, progress)   -> files written (zip, 7z, RAR 4 / 5)
    bsp_kind(path)                             -> "goldsrc" (CS 1.6, v30), "source" (CS: Source, VBSP) or ""
    extract_bsp(path, outdir)                  -> files written: the pak a Source map carries (its own models,
                                                  materials, sounds); a CS 1.6 map carries none
    bsp_model_refs(path)                       -> the .mdl files a map's entities use ("models/x.mdl")
    find_models(folder)                        -> the .mdl files under a folder that are models (not the
                                                  texture / sequence companions of another model)
"""
from __future__ import annotations

import io
import os
import re
import struct
import zipfile
from typing import Callable, List, Optional


def _safe_parts(name: str) -> List[str]:
    return [x for x in name.replace("\\", "/").split("/") if x not in ("", ".", "..")]


def extract_archive(path: str, outdir: str, progress: Optional[Callable[[float, str], None]] = None) -> List[str]:
    os.makedirs(outdir, exist_ok=True)
    with open(path, "rb") as f:
        head = f.read(8)
    out = []
    if head[:4] == b"PK\x03\x04" or path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            infos = [i for i in z.infolist() if not i.is_dir()]
            for k, i in enumerate(infos):
                dst = os.path.join(outdir, *_safe_parts(i.filename))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as f:
                    f.write(z.read(i))
                out.append(dst)
                if progress is not None:
                    progress((k + 1) / max(1, len(infos)), i.filename)
    elif head[:6] == b"7z\xbc\xaf\x27\x1c":
        from . import sevenzip
        before = set(_walk(outdir))
        sevenzip.extract(path, outdir)
        out = [p for p in _walk(outdir) if p not in before]
    elif head[:7] == b"Rar!\x1a\x07\x00" or head[:8] == b"Rar!\x1a\x07\x01\x00":
        from . import unrar
        out = unrar.extract(path, outdir, progress=progress)
    else:
        raise ValueError("not a .zip, .7z or .rar archive")
    # archives inside the archive (packs often hold one per map): opened too
    for p in list(out):
        if p.lower().endswith((".zip", ".7z", ".rar")):
            try:
                out += extract_archive(p, os.path.splitext(p)[0], progress)
            except Exception:
                pass
    return out


def _walk(folder: str) -> List[str]:
    res = []
    for root, _dirs, files in os.walk(folder):
        res += [os.path.join(root, f) for f in files]
    return res


def bsp_kind(path: str) -> str:
    with open(path, "rb") as f:
        head = f.read(8)
    if head[:4] == b"VBSP":
        return "source"
    if len(head) >= 4 and struct.unpack("<i", head[:4])[0] in (29, 30):
        return "goldsrc"
    return ""


def source_pak(path: str) -> Optional[zipfile.ZipFile]:
    """The zip a Source map (.bsp, lump 40) carries, or None."""
    with open(path, "rb") as f:
        d = f.read()
    if d[:4] != b"VBSP":
        return None
    ofs, ln, _v, _c = struct.unpack_from("<iiii", d, 8 + 16 * 40)
    if ln <= 0 or ofs + ln > len(d):
        return None
    return zipfile.ZipFile(io.BytesIO(d[ofs:ofs + ln]))


def extract_bsp(path: str, outdir: str) -> List[str]:
    z = source_pak(path)
    if z is None:
        return []
    out = []
    for i in z.infolist():
        if i.is_dir():
            continue
        dst = os.path.join(outdir, *_safe_parts(i.filename))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(z.read(i))
        out.append(dst)
    return out


def bsp_model_refs(path: str) -> List[str]:
    """The model files a map uses: its entities' "model" keys (CS 1.6) and its static props (CS: Source)."""
    with open(path, "rb") as f:
        d = f.read()
    names = set()
    if d[:4] == b"VBSP":
        gofs, _gl, _v, _c = struct.unpack_from("<iiii", d, 8 + 16 * 35)
        n = struct.unpack_from("<i", d, gofs)[0] if gofs else 0
        for i in range(max(0, min(n, 64))):
            gid, _fl, _ver, fo, _fl2 = struct.unpack_from("<4sHHii", d, gofs + 4 + 16 * i)
            if gid[::-1] == b"sprp":
                cnt = struct.unpack_from("<i", d, fo)[0]
                for k in range(cnt):
                    names.add(d[fo + 4 + 128 * k: fo + 4 + 128 * (k + 1)].split(b"\0")[0].decode("latin-1"))
        ofs, ln, _v, _c = struct.unpack_from("<iiii", d, 8)            # lump 0: entities
        ents = d[ofs:ofs + ln]
    else:
        ofs, ln = struct.unpack_from("<ii", d, 4)                       # GoldSrc lump 0: entities
        ents = d[ofs:ofs + ln]
    for m in re.finditer(rb'"model"\s+"([^"]+\.mdl)"', ents, re.I):
        names.add(m.group(1).decode("latin-1"))
    return sorted(n.replace("\\", "/") for n in names if n)


def find_models(folder: str) -> List[str]:
    """Model files (.mdl) under ``folder``: GoldSrc models with geometry and Source models (with their .vvd)."""
    out = []
    for p in sorted(_walk(folder), key=str.lower):
        if not p.lower().endswith(".mdl"):
            continue
        try:
            with open(p, "rb") as f:
                head = f.read(256)
        except OSError:
            continue
        if head[:4] != b"IDST":
            continue                                   # IDSQ: the animations of another model
        ver = struct.unpack_from("<i", head, 4)[0]
        if ver == 10:
            # a "<name>T.mdl" holds only the textures of <name>.mdl: no body parts
            nbody = struct.unpack_from("<i", head, 204)[0] if len(head) >= 208 else 0
            if nbody <= 0:
                continue
        elif 44 <= ver <= 49:
            stem = os.path.splitext(os.path.basename(p))[0].lower()
            if not any(f.lower() == stem + ".vvd" for f in os.listdir(os.path.dirname(p))):
                continue
        else:
            continue
        out.append(p)
    return out
