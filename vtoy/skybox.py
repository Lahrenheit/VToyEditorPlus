"""Half-Life / Counter-Strike skies (6 pictures: <name>rt, bk, lf, ft, up, dn - .tga / .bmp in gfx/env, .vtf in a
Source game's materials/skybox) turned into one sky texture of the game: a panorama painted the way the game's skies are
(u = all round the horizon, v = 0 straight up, 0.5 the horizon, 1 straight down).

    faces = find_faces("cstrike/gfx/env/dm_halloweenft.tga")     # or the folder and the sky's name
    rgba  = panorama(faces, 1024, 1024)
    python -m vtoy.skybox <a face of the sky> out.png [size]
"""
from __future__ import annotations

import os
from typing import Dict, Optional

import numpy as np

SIDES = ("rt", "bk", "lf", "ft", "up", "dn")
EXTS = (".tga", ".bmp", ".png", ".jpg", ".jpeg", ".vtf", ".dds", ".tex")
# Quake 2 / Half-Life sky box: side -> (texture, how (s, t, 1) of the picture make a direction (x fwd, y left, z up))
_ST_TO_VEC = {"rt": (3, -1, 2), "lf": (-3, 1, 2), "bk": (1, 3, 2), "ft": (-1, -3, 2), "up": (-2, -1, 3), "dn": (2, -1, -3)}


def _read(path: str) -> np.ndarray:
    if path.lower().endswith(".vtf"):
        from .vtf import load_rgba
        return load_rgba(path)
    if path.lower().endswith(".tex"):
        from .tex import Texture
        return Texture.load(path).decode()
    from PIL import Image
    with Image.open(path) as im:
        return np.array(im.convert("RGBA"), np.uint8)


def find_faces(path: str, name: Optional[str] = None) -> Dict[str, str]:
    """The 6 pictures of a sky: ``path`` is one of them (or the folder, with ``name``)."""
    if os.path.isdir(path):
        folder, base = path, (name or "")
    else:
        folder = os.path.dirname(os.path.abspath(path))
        stem = os.path.splitext(os.path.basename(path))[0]
        base = name or (stem[:-2] if stem[-2:].lower() in SIDES else stem)
    files = {f.lower(): f for f in os.listdir(folder)}
    out = {}
    for side in SIDES:
        for ext in EXTS:
            f = files.get((base + side + ext).lower())
            if f:
                out[side] = os.path.join(folder, f)
                break
    missing = [s for s in SIDES if s not in out]
    if missing:
        twin = {"bk": "ft", "ft": "bk", "lf": "rt", "rt": "lf", "up": "dn", "dn": "up"}
        if len(missing) > 2 or any(twin[m] not in out for m in missing):
            raise ValueError(f"sky '{base}': missing {', '.join(missing)} in {folder}")
        for m in missing:                                # a side left out of the pack: its opposite stands in
            out[m] = out[twin[m]]
        out["_missing"] = ",".join(missing)
    return out


def sky_names(folder: str):
    """The skies in a folder (names with all 6 pictures)."""
    names = {}
    for f in os.listdir(folder):
        stem, ext = os.path.splitext(f)
        if ext.lower() in EXTS and stem[-2:].lower() in SIDES:
            names.setdefault(stem[:-2].lower(), set()).add(stem[-2:].lower())
    return sorted(n for n, s in names.items() if len(s) == 6)


def _bilinear(img: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    h, w = img.shape[:2]
    x = np.clip(u * w - 0.5, 0, w - 1)
    y = np.clip(v * h - 0.5, 0, h - 1)
    x0, y0 = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    f = img.astype(np.float32)
    top = f[y0, x0] * (1 - fx) + f[y0, x1] * fx
    bot = f[y1, x0] * (1 - fx) + f[y1, x1] * fx
    return top * (1 - fy) + bot * fy


def _upscale(img: np.ndarray, factor: int) -> np.ndarray:
    """Bigger and a little sharper (LANCZOS + unsharp mask): an 'HD' look for 256 px sky pictures."""
    if factor <= 1:
        return img
    from PIL import Image, ImageFilter
    im = Image.fromarray(img, "RGBA").resize((img.shape[1] * factor, img.shape[0] * factor), Image.LANCZOS)
    im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    return np.array(im, np.uint8)


def panorama(faces: Dict[str, str], width: int = 1024, height: int = 1024, yaw: float = 0.0,
             hd: bool = True) -> np.ndarray:
    """The game's sky picture (RGBA, ``height`` x ``width``) of a sky box.  ``yaw``: turns the sky (degrees)."""
    pics = {s: _read(p) for s, p in faces.items() if not s.startswith("_")}
    if hd:
        need = max(1, int(np.ceil(width / 4 / max(pics["ft"].shape[1], 1))))
        pics = {s: _upscale(p, need) for s, p in pics.items()}
    u = (np.arange(width) + 0.5) / width
    v = (np.arange(height) + 0.5) / height
    U, V = np.meshgrid(u, v)
    az = 2 * np.pi * U + np.radians(yaw)
    el = np.pi / 2 - np.pi * V
    # the editor's sky sphere: engine (x, y up, z) = (cos el cos az, sin el, cos el sin az); CS = (x, z, y) of it
    ex, ey, ez = np.cos(el) * np.cos(az), np.sin(el), np.cos(el) * np.sin(az)
    q = np.stack([ex, ez, ey], -1)                 # Half-Life axes: x forward, y left, z up
    out = np.zeros((height, width, 4), np.float32)
    best = np.full((height, width), -np.inf)
    for side, (a, b, c) in _ST_TO_VEC.items():
        codes = (a, b, c)
        k3 = next(i for i in range(3) if abs(codes[i]) == 3)
        k1 = next(i for i in range(3) if abs(codes[i]) == 1)
        k2 = next(i for i in range(3) if abs(codes[i]) == 2)
        depth = q[..., k3] * np.sign(codes[k3])
        sel = (depth > 0) & (depth >= best)
        if not sel.any():
            continue
        s = q[..., k1][sel] * np.sign(codes[k1]) / depth[sel]
        t = q[..., k2][sel] * np.sign(codes[k2]) / depth[sel]
        tu = (s + 1) * 0.5
        tv = 1.0 - (t + 1) * 0.5
        out[sel] = _bilinear(pics[side], tu, tv)
        best[sel] = depth[sel]
    res = np.clip(out + 0.5, 0, 255).astype(np.uint8)
    res[..., 3] = 255
    return res


def to_tex(rgba: np.ndarray, path: str) -> str:
    from .tex import Texture
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    Texture.from_rgba(rgba, None, mipmaps=True).save(path)
    return path


if __name__ == "__main__":
    import sys
    from PIL import Image
    f = find_faces(sys.argv[1])
    size = int(sys.argv[3]) if len(sys.argv) > 3 else 1024
    img = panorama(f, size, size)
    if sys.argv[2].lower().endswith(".tex"):
        to_tex(img, sys.argv[2])
    else:
        Image.fromarray(img).save(sys.argv[2])
