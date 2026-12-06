"""A minimap in the DO radar: the map seen from above, turning with the player, as in CS:GO.

The game's radar (``mp_Radar.dll``, class Radar, made by the DO mode DLLs) is a see-through circle at the top left
(800 x 600 screen: (5, 5), 121 across) with two points (the targets in range) and an arrow to the target.  A copy of it
gets a new section with code (``minimap_code.py``, made by tools/build_minimap_asm.py) hooked into the Radar's vtable:

* Run: after the radar's own Run, the map's texture is drawn in the circle, turned so that where the player looks is
  up.  A sprite can only turn as a whole, round its centre, and shows a rectangle of its texture: so the disc is made
  of horizontal strips (bands of the disc in the map's own frame), each turned with the map round the radar's centre,
  each showing its part of the texture; a ring sprite covers the strips' corners that stick out.  The radar's points
  are put where the targets are on this map, its arrow on the edge of the disc, pointing to the target; the player is
  an arrow in the middle.
* destructor: the minimap's sprites go first.

The sprite returned by vtKernel's AddSprite is the vtSprite itself, so the code writes its fields: x, y, w, h at +0x20..,
angle +0x38, the texture's rectangle u0 v0 u1 v1 at +0x3C.., colour +0x34, shown +0x1C.

The mode DLL (a copy, for the map) loads this radar instead of the game's: its import of ``mp_Radar.dll`` is pointed at
the new name.  Neither DLL of the game is changed."""
from __future__ import annotations

import math
import os
import struct
from typing import List, Optional, Tuple

import numpy as np

from . import minimap_code as mc

RADAR_SIZE = 24576                     # the stock mp_Radar.dll
VTABLE_RVA = 0x30C0                    # Radar's vtable: [0] scalar deleting destructor, [1] Run
DTOR_VA, RUN_VA = 0x10002160, 0x100016C0
R800 = 60.0                            # the radar's circle (800 x 600 screen): centre and radius
CX800 = CY800 = 65.5
RING = 1.10                            # the ring covers the disc's radius to this (the strips stick out to < RING_FIT)
RING_FIT = 1.07
MARK_HALF = 6.0                        # the player's arrow, half its size (800 px)
DOT_R = 0.94                           # targets beyond this part of the radius: not shown as points
ZOOM = 3000.0                          # cm of the world from the centre to the edge of the disc
RING_TEX = "vtoy_radar_aro.tex"
MARK_TEX = "radar-flecha.tex"          # the game's (a white arrow pointing up), named as mp_Radar.dll names it


def radar_name(map_name: str) -> str:
    return f"mp_Radar_{map_name}.dll"


def texture_name(map_name: str) -> str:
    return f"{map_name}-radar.tex"


def strips(fit: float = RING_FIT, r: float = R800, overlap: float = 0.6) -> List[Tuple[float, float, float]]:
    """Bands of the disc of radius ``r`` (800 px): (y of the middle, half height, half width), the middle one the
    widest; each band as wide as the disc at its edge nearer the centre, so its corners stick out to at most
    ``fit`` x r.  ``overlap``: px added to each band's half height (no gaps between them on the screen)."""
    step = fit * fit - 1.0
    ys = [0.0]
    k = 1
    while ys[-1] < 1.0:
        ys.append(min(1.0, math.sqrt(k * step)))
        k += 1
    out = [(0.0, ys[1] * r + overlap, r)]
    for a, b in zip(ys[1:-1], ys[2:]):
        w = math.sqrt(max(0.0, 1.0 - a * a)) * r
        for sgn in (-1.0, 1.0):
            out.append((sgn * (a + b) / 2 * r, (b - a) / 2 * r + overlap, w))
    if len(out) > mc.MAXSTRIPS:
        raise ValueError("too many strips")
    return out


# ------------------------------------------------------------------------------------------ the DLLs
def _write_data(blob: bytearray, map_tex: str, x0: float, z1: float, span: float, zoom: float, color: int,
                rot_sign: float, rot_add: float) -> None:
    F, D = mc.FIELDS, mc.DATA
    f32 = lambda name, v: struct.pack_into("<f", blob, D + F[name], float(v))
    i32 = lambda name, v: struct.pack_into("<I", blob, D + F[name], int(v) & 0xFFFFFFFF)
    blob[D:D + 4] = b"VTMM"
    i32("version", 1)
    for cs, sf, text in (("cs_map", "s_map", map_tex), ("cs_ring", "s_ring", RING_TEX), ("cs_mark", "s_mark", MARK_TEX)):
        raw = text.encode("latin-1") + b"\0"
        lim = {"s_map": 0x60, "s_ring": 0x40, "s_mark": 0x20}[sf]
        if len(raw) > lim:
            raise ValueError(f"texture name too long: {text}")
        blob[D + F[sf]:D + F[sf] + len(raw)] = raw
        struct.pack_into("<II", blob, D + F[cs], 0, len(raw))      # (the pointer is set when the game runs it)
    f32("x0", x0)
    f32("z1", z1)
    f32("inv_sx", 1.0 / span)
    f32("inv_sz", 1.0 / span)
    k = zoom / R800
    f32("k", k)
    f32("r800", R800)
    f32("cx800", CX800)
    f32("cy800", CY800)
    f32("rot_sign", rot_sign)
    f32("rot_add", rot_add)
    i32("map_color", color)
    f32("ring_r", R800 * RING)
    f32("mark_half", MARK_HALF)
    f32("dot_r2", (R800 * DOT_R) ** 2)
    f32("c800", 800.0)
    f32("c600", 600.0)
    f32("arrow_r", R800 - 9.0)
    st = strips()
    i32("nstrips", len(st))
    for j, (ym, hh, hw) in enumerate(st):
        struct.pack_into("<fff", blob, D + F["strips"] + 12 * j, ym, hh, hw)


def make_radar_dll(src: str, dst: str, map_tex: str, x0: float, z1: float, span: float, zoom: float = ZOOM,
                   color: int = 0xFFFFFFFF, rot_sign: float = 1.0, rot_add: float = 0.0) -> None:
    """``dst``: a copy of the game's mp_Radar.dll (``src``, never changed) that draws the texture ``map_tex`` - the map
    from above, its left edge at x = ``x0``, its top edge at z = ``z1``, ``span`` cm across - as the radar's disc,
    ``zoom`` cm of the world from its centre to its edge.  ``rot_sign`` -1 / ``rot_add`` pi: if it turns the wrong way."""
    from .dllpatch import _PE, _add_section
    data = bytearray(open(src, "rb").read())
    if len(data) != RADAR_SIZE:
        raise ValueError(f"{os.path.basename(src)} is not the game's mp_Radar.dll ({len(data)} bytes)")
    pe = _PE(data)
    vt = next(s for s in pe.secs if s["va"] <= VTABLE_RVA < s["va"] + s["vs"])
    vo = vt["ro"] + VTABLE_RVA - vt["va"]
    if struct.unpack_from("<II", data, vo) != (DTOR_VA, RUN_VA):
        raise ValueError("this mp_Radar.dll is not the one the minimap was made for (or it is already a minimap)")
    size = 0x1000
    _add_section(data, b".vtmm", size)
    pe = _PE(data)
    sec = next(s for s in pe.secs if s["name"] == b".vtmm")
    if pe.base + sec["va"] != mc.SEC_VA:
        raise ValueError("unexpected place for the minimap's section")
    blob = bytearray(size)
    blob[:len(mc.CODE)] = mc.CODE
    _write_data(blob, map_tex, x0, z1, span, zoom, color, rot_sign, rot_add)
    data[sec["ro"]:sec["ro"] + size] = blob
    struct.pack_into("<II", data, vo, mc.SEC_VA + mc.ENTRY_DTOR, mc.SEC_VA + mc.ENTRY_RUN)
    with open(dst, "wb") as f:
        f.write(data)


def radar_import(data: bytes) -> Optional[str]:
    """The name the mode DLL ``data`` loads the radar from (``mp_Radar.dll`` or a minimap's), or None."""
    from .dllpatch import _PE
    try:
        pe = _PE(bytearray(data))
        names = list(_import_names(bytearray(data), pe))
    except (ValueError, struct.error, IndexError, UnicodeDecodeError):
        return None                                          # not a DLL one can read
    for _o, name in names:
        if name.lower().startswith("mp_radar"):
            return name
    return None


def _off_of(pe, rva: int) -> int:
    for s in pe.secs:
        if s["va"] <= rva < s["va"] + max(s["vs"], s["rs"]):
            return s["ro"] + rva - s["va"]
    raise ValueError("bad address in the DLL")


def _import_names(data: bytearray, pe):
    imp_rva = struct.unpack_from("<I", data, pe.pe + 24 + 104)[0]
    o = _off_of(pe, imp_rva)
    while True:
        name_rva = struct.unpack_from("<I", data, o + 12)[0]
        if not name_rva:
            break
        no = _off_of(pe, name_rva)
        yield o, data[no:data.index(b"\0", no)].decode("latin-1")
        o += 20


def retarget_radar(src: str, dst: str, radar_dll: str) -> None:
    """``dst``: a copy of the mode DLL ``src`` that loads the radar from ``radar_dll`` (a name in the game's folder)
    instead of mp_Radar.dll.  The new name goes in a small new section; nothing else changes."""
    from .dllpatch import _PE, _add_section
    data = bytearray(open(src, "rb").read())
    pe = _PE(data)
    desc = next((o for o, n in _import_names(data, pe) if n.lower().startswith("mp_radar")), None)
    if desc is None:
        raise ValueError(f"{os.path.basename(src)} does not use the radar (mp_Radar.dll)")
    raw = radar_dll.encode("latin-1") + b"\0"
    sec = next((s for s in pe.secs if s["name"] == b".vtrn"), None)
    if sec is None:
        _add_section(data, b".vtrn", 0x200)
        pe = _PE(data)
        sec = next(s for s in pe.secs if s["name"] == b".vtrn")
    if len(raw) > sec["rs"]:
        raise ValueError("radar DLL name too long")
    data[sec["ro"]:sec["ro"] + sec["rs"]] = b"\0" * sec["rs"]
    data[sec["ro"]:sec["ro"] + len(raw)] = raw
    struct.pack_into("<I", data, desc + 12, sec["va"])
    with open(dst, "wb") as f:
        f.write(data)


# ------------------------------------------------------------------------------------------ the pictures
def ring_rgba(size: int = 256) -> np.ndarray:
    """The ring round the disc: dark, a light line on its inner edge, see-through inside and outside."""
    c = (np.arange(size) + 0.5) / size * 2.0 - 1.0
    X, Y = np.meshgrid(c, c)
    r = np.sqrt(X * X + Y * Y) * RING                      # in units of the disc's radius
    px = RING * 2.0 / size                                # one texel in those units
    img = np.zeros((size, size, 4), np.float64)
    inside = np.clip((r - 1.0) / px + 0.5, 0, 1)          # 0 in the disc, 1 on the ring
    outside = np.clip((r - RING) / px + 0.5, 0, 1)
    a = inside * (1 - outside)
    img[..., 0] = 28
    img[..., 1] = 30
    img[..., 2] = 34
    line = np.clip(1.0 - np.abs(r - 1.0 - 1.5 * px) / (1.2 * px), 0, 1)
    for ch, v in enumerate((205, 210, 215)):
        img[..., ch] = img[..., ch] * (1 - line) + v * line
    img[..., 3] = 235 * np.maximum(a, line * (1 - outside))
    return np.clip(img, 0, 255).astype(np.uint8)


def _font(size: int):
    from PIL import ImageFont
    for name in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "C:/Windows/Fonts/arialbd.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def radar_picture(faces, tris, nodes, cell_nav: float, zones=(), zoom: float = ZOOM, most: int = 2048,
                  mirror_x: bool = False, mirror_z: bool = False):
    """The map from above as CS:GO draws it: where one walks, lighter the higher; the rest dark; the edges light; the
    bomb zones (``zones``: [(letter, (x, y, z), radius)]) marked.  ``faces``: the height map's; ``tris``: what one
    sees; ``nodes``: [(x, y, z)] of the floor one can walk to (navgrid), ``cell_nav`` apart.
    -> (rgba, x0, z1, span): the picture's left edge x, top edge z and size (cm)."""
    from PIL import Image, ImageDraw
    from . import floorholes
    from .ndi import binary_dilation
    nodes = np.asarray(nodes, np.float64).reshape(-1, 3)
    if not len(nodes):
        raise ValueError("no floor one can walk to (no start points?)")
    lo = nodes[:, [0, 2]].min(0) - cell_nav
    hi = nodes[:, [0, 2]].max(0) + cell_nav
    margin = zoom * 1.2
    span = float(max(hi - lo)) + 2 * margin
    size = 256
    while size < most and span / size > 24.0:
        size *= 2
    c = (lo + hi) / 2
    x0, z0 = c[0] - span / 2, c[1] - span / 2
    g = floorholes.Grid((x0, z0), (x0 + span, z0 + span), span / size)
    g.nx = g.nz = size
    g.xs = g.x0 + (np.arange(size) + 0.5) * g.d
    g.zs = g.z0 + (np.arange(size) + 0.5) * g.d
    # the floors, one layer at a time (a floor over a floor)
    deadly = {i for i, _r in floorholes.deadly_faces(faces, tris, strict=False)} if len(tris) else set()
    FT = floorholes.face_triangles([f for i, f in enumerate(faces) if i not in deadly])
    layers, cap = [], None
    for _ in range(4):
        L = floorholes.raster_max(FT, g, cap=cap)
        if not np.isfinite(L).any():
            break
        layers.append(L)
        cap = np.where(np.isfinite(L), L - 150.0, -np.inf)
    # the walkable heights near each cell: the navgrid's nodes in its cell and round it
    ci = np.floor(nodes[:, 0] / cell_nav).astype(np.int64)
    cj = np.floor(nodes[:, 2] / cell_nav).astype(np.int64)
    gi = np.floor(g.xs / cell_nav).astype(np.int64)
    gj = np.floor(g.zs / cell_nav).astype(np.int64)
    i0, j0 = min(ci.min(), gi.min()) - 2, min(cj.min(), gj.min()) - 2
    ni, nj = max(ci.max(), gi.max()) - i0 + 3, max(cj.max(), gj.max()) - j0 + 3
    K = 4
    hs = np.full((ni, nj, K), np.nan)
    cnt = np.zeros((ni, nj), np.int64)
    for a, b, y in zip(ci - i0, cj - j0, nodes[:, 1]):
        if cnt[a, b] < K:
            hs[a, b, cnt[a, b]] = y
            cnt[a, b] += 1
    near = [hs]
    for da in (-1, 0, 1):
        for db in (-1, 0, 1):
            if da or db:
                near.append(np.roll(np.roll(hs, da, 0), db, 1))
    near = np.concatenate(near, axis=2)                 # (ni, nj, 9K)
    NI, NJ = np.meshgrid(gi - i0, gj - j0, indexing="ij")
    cand = near[NI, NJ]                                  # (size, size, 9K)
    floor = np.full((size, size), np.nan)
    for L in reversed(layers):                           # lowest first: the upper ones win
        with np.errstate(invalid="ignore"):
            ok = np.isfinite(L) & np.any(np.abs(cand - L[..., None]) < 90.0, axis=2)
        floor = np.where(ok, L, floor)
    walk = np.isfinite(floor)
    # colours: the walkable floor lighter the higher, the rest dark
    hv = floor[walk]
    if len(hv):
        a, b = np.percentile(hv, 2), np.percentile(hv, 98)
    else:
        a, b = 0.0, 1.0
    t = np.clip((np.nan_to_num(floor, nan=a) - a) / max(b - a, 1.0), 0, 1)
    low, high = np.array([62.0, 72.0, 84.0]), np.array([196.0, 198.0, 190.0])
    rgb = low[None, None] + (high - low)[None, None] * t[..., None]
    img = np.zeros((size, size, 4), np.float64)
    img[..., :3] = np.where(walk[..., None], rgb, np.array([24.0, 26.0, 30.0]))
    img[..., 3] = 255.0                                  # opaque: the strips overlap a little
    # the edges: where the walkable floor ends (light), where it steps (darker)
    edge = walk & binary_dilation(~walk, full=True, iterations=1)
    img[edge, :3] = (235, 235, 228)
    with np.errstate(invalid="ignore"):
        dy = np.zeros((size, size))
        for ax in (0, 1):
            d = np.abs(np.diff(np.nan_to_num(floor, nan=-1e6), axis=ax))
            d = np.where(d > 1e5, 0, d)
            if ax == 0:
                dy[1:] = np.maximum(dy[1:], d)
            else:
                dy[:, 1:] = np.maximum(dy[:, 1:], d)
    step = walk & ~edge & (dy > 40.0)
    img[step, :3] *= 0.6
    # rows: the top is the far +z; columns: +x to the right
    img = img.transpose(1, 0, 2)[::-1]                   # [i=x, j=z] -> [row = z from the top, col = x]
    z1 = z0 + span
    pic = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(pic)
    px = size / span
    for letter, pos, radius in zones:
        u, v = (pos[0] - x0) * px, (z1 - pos[2]) * px
        rr = max(radius, 200.0) * px
        ov = Image.new("RGBA", pic.size, (0, 0, 0, 0))
        do = ImageDraw.Draw(ov)
        do.ellipse([u - rr, v - rr, u + rr, v + rr], fill=(230, 110, 30, 110), outline=(255, 150, 60, 255),
                   width=max(1, int(round(2 * size / 1024))))
        pic = Image.alpha_composite(pic, ov)
        d = ImageDraw.Draw(pic)
        f = _font(max(10, int(round(max(rr * 1.1, 650.0 * px)))))
        bb = d.textbbox((0, 0), letter, font=f)
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        d.text((u - w / 2 - bb[0], v - h / 2 - bb[1]), letter, font=f, fill=(255, 245, 230, 255),
               stroke_width=max(1, int(round(h * 0.08))), stroke_fill=(60, 30, 10, 255))
    out = np.array(pic)
    if mirror_x:
        out = out[:, ::-1]
    if mirror_z:
        out = out[::-1]
    return out, float(x0), float(z1), float(span)


def radar_textures(data: bytes) -> List[str]:
    """The textures a minimap radar DLL draws (its map and its ring), [] if it is not one."""
    from .dllpatch import _PE
    pe = _PE(bytearray(data))
    sec = next((s for s in pe.secs if s["name"] == b".vtmm"), None)
    if sec is None:
        return []
    D, F = sec["ro"] + mc.DATA, mc.FIELDS
    if data[D:D + 4] != b"VTMM":
        return []
    out = []
    for f in ("s_map", "s_ring"):
        o = D + F[f]
        out.append(data[o:data.index(b"\0", o)].decode("latin-1"))
    return out


def radar_settings(data: bytes) -> Optional[dict]:
    """What a minimap radar DLL was made with: {'texture', 'zoom', 'turn_other', 'turn_back'}, or None."""
    from .dllpatch import _PE
    pe = _PE(bytearray(data))
    sec = next((s for s in pe.secs if s["name"] == b".vtmm"), None)
    if sec is None:
        return None
    D, F = sec["ro"] + mc.DATA, mc.FIELDS
    if data[D:D + 4] != b"VTMM":
        return None
    f = lambda n: struct.unpack_from("<f", data, D + F[n])[0]
    return {"texture": radar_textures(data)[0], "zoom": f("k") * R800, "turn_other": f("rot_sign") < 0,
            "turn_back": abs(f("rot_add")) > 1.0}
