"""Source engine textures (.vtf, Counter-Strike: Source / Garry's Mod / HL2) and their material files (.vmt).

    load_rgba(path)          -> (h, w, 4) uint8, the biggest mip level of the first frame
    vmt_fields(path)         -> {"$basetexture": ..., "$translucent": ...} (keys lower case)

Formats read: RGBA8888, ABGR8888, RGB888, BGR888, RGB565, BGR565, I8, IA88, A8, ARGB8888, BGRA8888, BGRX8888,
BGRA4444, BGRA5551, BGRX5551, UV88, DXT1, DXT1 one-bit alpha, DXT3, DXT5 (versions 7.0 - 7.5).
"""
from __future__ import annotations

import re
import struct
from typing import Dict

import numpy as np

from .tex import DXT1 as _TEX_DXT1, DXT5 as _TEX_DXT5, decode_dxt

RGBA8888, ABGR8888, RGB888, BGR888, RGB565, I8, IA88, P8, A8, RGB888_BLUESCREEN, BGR888_BLUESCREEN, ARGB8888, \
    BGRA8888, DXT1, DXT3, DXT5, BGRX8888, BGR565, BGRX5551, BGRA4444, DXT1_ONEBITALPHA, BGRA5551, UV88 = range(23)

_BPP = {RGBA8888: 4, ABGR8888: 4, RGB888: 3, BGR888: 3, RGB565: 2, I8: 1, IA88: 2, P8: 1, A8: 1, RGB888_BLUESCREEN: 3,
        BGR888_BLUESCREEN: 3, ARGB8888: 4, BGRA8888: 4, BGRX8888: 4, BGR565: 2, BGRX5551: 2, BGRA4444: 2, BGRA5551: 2,
        UV88: 2}
_HIRES_TAG = b"\x30\x00\x00"
NAMES = {DXT1: "DXT1", DXT3: "DXT3", DXT5: "DXT5", DXT1_ONEBITALPHA: "DXT1a", BGR888: "BGR888", BGRA8888: "BGRA8888",
         RGBA8888: "RGBA8888", RGB888: "RGB888"}


def image_size(fmt: int, w: int, h: int) -> int:
    if fmt in (DXT1, DXT1_ONEBITALPHA):
        return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * 8
    if fmt in (DXT3, DXT5):
        return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * 16
    if fmt not in _BPP:
        raise ValueError(f"VTF image format {fmt} is not supported")
    return w * h * _BPP[fmt]


def _dxt3(data: bytes, w: int, h: int) -> np.ndarray:
    bw, bh = max(1, (w + 3) // 4), max(1, (h + 3) // 4)
    buf = np.frombuffer(data[:bw * bh * 16].ljust(bw * bh * 16, b"\0"), np.uint8).reshape(-1, 16)
    colour = decode_dxt(np.ascontiguousarray(buf[:, 8:]).tobytes(), w, h, _TEX_DXT1)
    a4 = np.stack([buf[:, :8] & 15, buf[:, :8] >> 4], -1).reshape(-1, 16) * 17            # (n, 16)
    a = a4.reshape(bh, bw, 4, 4).transpose(0, 2, 1, 3).reshape(bh * 4, bw * 4)[:h, :w]
    out = colour.copy()
    out[..., 3] = a
    return out


def _unpack16(v: np.ndarray, layout) -> np.ndarray:
    """layout: [(channel, shift, bits)] -> channels expanded to 8 bits."""
    out = np.zeros(v.shape + (4,), np.uint8)
    out[..., 3] = 255
    for ch, shift, bits in layout:
        x = (v >> shift) & ((1 << bits) - 1)
        out[..., ch] = (x * 255 // ((1 << bits) - 1)).astype(np.uint8)
    return out


def decode(data: bytes, fmt: int, w: int, h: int) -> np.ndarray:
    """One image of a VTF -> (h, w, 4) uint8 RGBA."""
    if fmt in (DXT1, DXT1_ONEBITALPHA):
        return decode_dxt(data, w, h, _TEX_DXT1)
    if fmt == DXT5:
        return decode_dxt(data, w, h, _TEX_DXT5)
    if fmt == DXT3:
        return _dxt3(data, w, h)
    n = image_size(fmt, w, h)
    raw = np.frombuffer(data[:n].ljust(n, b"\0"), np.uint8)
    out = np.full((h * w, 4), 255, np.uint8)
    if fmt in (RGBA8888, ABGR8888, ARGB8888, BGRA8888, BGRX8888):
        px = raw.reshape(-1, 4)
        order = {RGBA8888: (0, 1, 2, 3), ABGR8888: (3, 2, 1, 0), ARGB8888: (1, 2, 3, 0), BGRA8888: (2, 1, 0, 3),
                 BGRX8888: (2, 1, 0, None)}[fmt]
        for i, src in enumerate(order):
            if src is not None:
                out[:, i] = px[:, src]
    elif fmt in (RGB888, BGR888, RGB888_BLUESCREEN, BGR888_BLUESCREEN):
        px = raw.reshape(-1, 3)
        out[:, :3] = px if fmt in (RGB888, RGB888_BLUESCREEN) else px[:, ::-1]
        if fmt in (RGB888_BLUESCREEN, BGR888_BLUESCREEN):
            out[(out[:, 0] == 0) & (out[:, 1] == 0) & (out[:, 2] == 255), 3] = 0
    elif fmt in (I8, P8):
        out[:, :3] = raw[:, None]
    elif fmt == A8:
        out[:, :3] = 255
        out[:, 3] = raw
    elif fmt == IA88:
        px = raw.reshape(-1, 2)
        out[:, :3] = px[:, :1]
        out[:, 3] = px[:, 1]
    elif fmt == UV88:
        px = raw.reshape(-1, 2)
        out[:, 0], out[:, 1], out[:, 2] = px[:, 0], px[:, 1], 255
    else:
        v = raw.view("<u2").astype(np.uint32)
        lay = {RGB565: [(0, 11, 5), (1, 5, 6), (2, 0, 5)], BGR565: [(2, 11, 5), (1, 5, 6), (0, 0, 5)],
               BGRX5551: [(2, 10, 5), (1, 5, 5), (0, 0, 5)], BGRA5551: [(3, 15, 1), (2, 10, 5), (1, 5, 5), (0, 0, 5)],
               BGRA4444: [(3, 12, 4), (2, 8, 4), (1, 4, 4), (0, 0, 4)]}[fmt]
        out = _unpack16(v, lay).reshape(-1, 4)
    return out.reshape(h, w, 4)


def info(data: bytes) -> dict:
    if data[:4] != b"VTF\0":
        raise ValueError("not a VTF texture")
    major, minor, header = struct.unpack_from("<III", data, 4)
    w, h, flags, frames, first = struct.unpack_from("<HHIHH", data, 16)
    fmt = struct.unpack_from("<i", data, 52)[0]
    mips = data[56]
    lofmt = struct.unpack_from("<i", data, 57)[0]
    low_w, low_h = data[61], data[62]
    depth = struct.unpack_from("<H", data, 63)[0] if minor >= 2 else 1
    faces = 6 if flags & 0x4000 else 1                   # an environment map (cube)
    hires_at = None
    if minor >= 3:
        nres = struct.unpack_from("<I", data, 68)[0]
        for i in range(nres):
            tag, fl, off = struct.unpack_from("<3sBI", data, 80 + 8 * i)
            if tag == _HIRES_TAG:
                hires_at = off
    return dict(version=(major, minor), header=header, width=w, height=h, flags=flags, frames=max(1, frames),
                format=fmt, mips=max(1, mips), lowformat=lofmt, low=(low_w, low_h), depth=max(1, depth), faces=faces,
                hires_at=hires_at)


def load_rgba(path_or_bytes) -> np.ndarray:
    data = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) else open(path_or_bytes, "rb").read()
    i = info(data)
    w, h, fmt = i["width"], i["height"], i["format"]
    big = image_size(fmt, w, h) * i["depth"]
    if i["hires_at"] is not None:                         # 7.3+: the mips run from the smallest to the biggest
        start = i["hires_at"]
        per_mip = []
        for m in range(i["mips"] - 1, -1, -1):
            per_mip.append(image_size(fmt, max(1, w >> m), max(1, h >> m)) * max(1, i["depth"] >> m)
                           * i["frames"] * i["faces"])
        off = start + sum(per_mip[:-1])
    else:                                                 # 7.0 - 7.2: the biggest level is the last thing in the file
        off = len(data) - big * i["frames"] * i["faces"]
    if off < 0 or off + big > len(data):
        raise ValueError("VTF data is cut short")
    return decode(bytes(data[off:off + big]), fmt, w, h)


def vmt_fields(path: str) -> Dict[str, str]:
    """The "$key" "value" pairs of a material file (the first block; keys lower case, quotes taken off)."""
    return vmt_text_fields(open(path, "rb").read().decode("latin-1", "replace"))


def vmt_text_fields(txt: str) -> Dict[str, str]:
    """vmt_fields of the text of a material."""
    txt = re.sub(r"//[^\n]*", "", txt)
    out = {"shader": (re.match(r'\s*"?([A-Za-z0-9_]+)"?', txt) or [None, ""])[1].lower()}
    for m in re.finditer(r'"?(\$?[A-Za-z0-9_%]+)"?\s+"([^"]*)"|"?(\$[A-Za-z0-9_]+)"?\s+([^\s"{}]+)', txt):
        k, v = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        out.setdefault(k.lower(), v)
    return out
