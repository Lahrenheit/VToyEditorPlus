"""Seasonal decorations made by the editor itself (no files needed): Halloween pumpkins, Christmas trees, bells, garlands,
presents ...  Each one is a ``nfobuild.Model`` (geometry in cm, its 0 the middle of its bottom) and its pictures
({texture name: RGBA}), drawn here with numpy / Pillow.

    model, pics = make("pumpkin")
"""
from __future__ import annotations

import json
import math
import os
from typing import Callable, Dict, List, Tuple

import numpy as np

from .nfobuild import Model, ModelMaterial, ModelPart

# kind -> (label, group, function)
KINDS: Dict[str, Tuple[str, str, Callable]] = {}


def _kind(name: str, label: str, group: str):
    def deco(fn):
        KINDS[name] = (label, group, fn)
        return fn
    return deco


# ---------------------------------------------------------------------------------------------- geometry helpers
class Builder:
    """Triangles collected per material; the winding is made the engine's (visible side = -cross(b - a, c - a)) from the
    normals, so the shapes below only say where the outside is."""

    def __init__(self):
        self.mats: List[ModelMaterial] = []
        self.pos, self.nrm, self.uv, self.tris, self.mat = [], [], [], [], []

    def material(self, name: str, texture: str, alpha: bool = False) -> int:
        for k, m in enumerate(self.mats):
            if m.texture == texture:
                return k
        self.mats.append(ModelMaterial(name, texture, alpha))
        return len(self.mats) - 1

    def grid(self, P, N, UV, mat: int, closed_u: bool = False) -> None:
        """A (rows, cols) grid of points as quads."""
        P = np.asarray(P, np.float64); N = np.asarray(N, np.float64); UV = np.asarray(UV, np.float64)
        r, c = P.shape[:2]
        base = len(self.pos)
        self.pos += list(P.reshape(-1, 3)); self.nrm += list(N.reshape(-1, 3)); self.uv += list(UV.reshape(-1, 2))
        for i in range(r - 1):
            for j in range(c - 1):
                a, b = base + i * c + j, base + i * c + j + 1
                d, e = base + (i + 1) * c + j, base + (i + 1) * c + j + 1
                self._tri(a, b, e, mat); self._tri(a, e, d, mat)

    def _tri(self, a, b, c, mat) -> None:
        P = self.pos
        n = self.nrm[a] + self.nrm[b] + self.nrm[c]
        cr = np.cross(P[b] - P[a], P[c] - P[a])
        if np.linalg.norm(cr) < 1e-9:
            return
        if cr @ n > 0:
            b, c = c, b
        self.tris.append((a, b, c)); self.mat.append(mat)

    def poly(self, pts, normal, uvs, mat: int) -> None:
        """A flat convex polygon."""
        base = len(self.pos)
        n = np.asarray(normal, np.float64)
        for p, t in zip(pts, uvs):
            self.pos.append(np.asarray(p, np.float64)); self.nrm.append(n); self.uv.append(np.asarray(t, np.float64))
        for k in range(1, len(pts) - 1):
            self._tri(base, base + k, base + k + 1, mat)

    # ---- shapes
    def lathe(self, profile, mat: int, at=(0, 0, 0), segs: int = 24, squash=None, u_tiles: float = 1.0) -> None:
        """A surface of revolution about the vertical: ``profile`` [(radius, height)] from bottom to top.
        ``squash(angle) -> radius factor`` makes ribs (a pumpkin)."""
        prof = np.asarray(profile, np.float64)
        at = np.asarray(at, np.float64)
        ang = np.linspace(0, 2 * math.pi, segs + 1)
        k = np.array([squash(a) for a in ang]) if squash else np.ones(len(ang))
        P = np.zeros((len(prof), len(ang), 3)); N = np.zeros_like(P); UV = np.zeros((len(prof), len(ang), 2))
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
        L = L / max(L[-1], 1e-9)
        for i, (r, h) in enumerate(prof):
            i0, i1 = max(i - 1, 0), min(i + 1, len(prof) - 1)
            dr, dh = prof[i1, 0] - prof[i0, 0], prof[i1, 1] - prof[i0, 1]
            for j, a in enumerate(ang):
                rr = r * k[j]
                P[i, j] = at + [rr * math.cos(a), h, rr * math.sin(a)]
                n = np.array([dh * math.cos(a), -dr, dh * math.sin(a)])
                N[i, j] = n / max(np.linalg.norm(n), 1e-9)
                UV[i, j] = (j / segs * u_tiles, 1.0 - L[i])
        self.grid(P, N, UV, mat)

    def sphere(self, r: float, at, mat: int, segs: int = 16) -> None:
        prof = [(r * math.sin(t), r - r * math.cos(t)) for t in np.linspace(0, math.pi, max(6, segs // 2) + 1)]
        self.lathe(prof, mat, (at[0], at[1] - r, at[2]), segs)

    def box(self, lo, hi, mat: int, tile: float = 0.0) -> None:
        lo = np.asarray(lo, np.float64); hi = np.asarray(hi, np.float64)
        x0, y0, z0 = lo; x1, y1, z1 = hi
        faces = [((0, 1, 0), [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)]),
                 ((0, -1, 0), [(x0, y0, z0), (x0, y0, z1), (x1, y0, z1), (x1, y0, z0)]),
                 ((1, 0, 0), [(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)]),
                 ((-1, 0, 0), [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)]),
                 ((0, 0, 1), [(x0, y0, z1), (x0, y1, z1), (x1, y1, z1), (x1, y0, z1)]),
                 ((0, 0, -1), [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)])]
        for n, q in faces:
            self.poly(q, n, [(0, 1), (1, 1), (1, 0), (0, 0)], mat)

    def tube(self, path, radius: float, mat: int, segs: int = 8, closed: bool = False, u_tiles: float = 1.0) -> None:
        """A round tube along ``path`` (points)."""
        path = np.asarray(path, np.float64)
        if closed:
            path = np.vstack([path, path[:1]])
        n = len(path)
        T = np.gradient(path, axis=0)
        P = np.zeros((n, segs + 1, 3)); N = np.zeros_like(P); UV = np.zeros((n, segs + 1, 2))
        ref = np.array([0.0, 1.0, 0.0])
        for i in range(n):
            t = T[i] / max(np.linalg.norm(T[i]), 1e-9)
            a = np.cross(t, ref)
            if np.linalg.norm(a) < 1e-6:
                a = np.cross(t, [1.0, 0.0, 0.0])
            a /= np.linalg.norm(a)
            b = np.cross(t, a)
            for j in range(segs + 1):
                th = 2 * math.pi * j / segs
                d = a * math.cos(th) + b * math.sin(th)
                P[i, j] = path[i] + d * radius; N[i, j] = d
                UV[i, j] = (i / max(n - 1, 1) * u_tiles, j / segs)
        self.grid(P, N, UV, mat)

    def card(self, centre, w: float, h: float, mat: int, yaw: float = 0.0) -> None:
        """An upright picture seen from both sides (two faces)."""
        c = np.asarray(centre, np.float64)
        r = np.array([math.cos(math.radians(yaw)), 0.0, math.sin(math.radians(yaw))])
        n = np.cross(r, [0.0, 1.0, 0.0])
        q = [c - r * w / 2, c + r * w / 2, c + r * w / 2 + [0, h, 0], c - r * w / 2 + [0, h, 0]]
        uv = [(0, 1), (1, 1), (1, 0), (0, 0)]
        self.poly(q, n, uv, mat)
        self.poly(q[::-1], -n, uv[::-1], mat)

    def raw(self, pos, nrm, uv, tris, mat: int) -> None:
        base = len(self.pos)
        self.pos += list(np.asarray(pos, np.float64)); self.nrm += list(np.asarray(nrm, np.float64))
        self.uv += list(np.asarray(uv, np.float64))
        for t in np.asarray(tris, np.int64):
            self._tri(base + t[0], base + t[1], base + t[2], mat)

    def model(self, name: str) -> Model:
        if not self.tris:
            raise ValueError("nothing was built")
        part = ModelPart(name, np.array(self.pos), np.array(self.nrm), np.array(self.uv),
                         np.array(self.tris, np.int64), np.array(self.mat, np.int64))
        m = Model(self.mats, [part])
        m.boxes = [m.bounds()]
        return m


# ---------------------------------------------------------------------------------------------- pictures
def _img(w=128, h=128, color=(128, 128, 128)):
    a = np.zeros((h, w, 4), np.uint8)
    a[..., :3] = color
    a[..., 3] = 255
    return a


def _noise(a, amount=18, seed=1):
    rng = np.random.default_rng(seed)
    n = rng.integers(-amount, amount + 1, a.shape[:2])[..., None]
    a[..., :3] = np.clip(a[..., :3].astype(int) + n, 0, 255)
    return a


def _spots(a, spot, n=14, rmin=5, rmax=11, seed=3):
    rng = np.random.default_rng(seed)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    for _ in range(n):
        cx, cy, r = rng.integers(0, w), rng.integers(0, h), rng.integers(rmin, rmax + 1)
        for ox in (-w, 0, w):                         # tiles without seams
            m = (xx - cx - ox) ** 2 + (yy - cy) ** 2 <= r * r
            a[m, :3] = spot
    return a


def pic_pumpkin(face: bool = False):
    a = _img(256, 128, (226, 112, 18))
    x = np.arange(256)
    rib = (np.cos(x / 256 * 2 * math.pi * 8) + 1) / 2
    a[..., :3] = np.clip(a[..., :3] * (0.62 + 0.38 * rib[None, :, None]), 0, 255).astype(np.uint8)
    a[100:, :, :3] = (a[100:, :, :3] * 0.8).astype(np.uint8)
    if face:                                           # a jack-o'-lantern: eyes, nose, a mouth with teeth, lit inside
        from PIL import Image, ImageDraw
        im = Image.fromarray(a, "RGBA")
        d = ImageDraw.Draw(im)
        glow = (255, 214, 60, 255)
        cx = 64                                        # on the front (u 0.25)
        d.polygon([(cx - 26, 52), (cx - 10, 52), (cx - 18, 36)], fill=glow)
        d.polygon([(cx + 10, 52), (cx + 26, 52), (cx + 18, 36)], fill=glow)
        d.polygon([(cx - 5, 64), (cx + 5, 64), (cx, 56)], fill=glow)
        d.polygon([(cx - 34, 72), (cx + 34, 72), (cx + 24, 90), (cx - 24, 90)], fill=glow)
        for tx in (-18, 0, 18):
            d.rectangle([cx + tx - 4, 72, cx + tx + 4, 78], fill=(226, 112, 18, 255))
        a = np.array(im)
    return _noise(a, 10)


def pic_solid(color, noise=14, seed=1):
    return _noise(_img(64, 64, color), noise, seed)


def pic_tree():
    a = _img(128, 128, (24, 92, 38))
    rng = np.random.default_rng(5)
    for _ in range(900):                               # needles
        x, y = rng.integers(0, 128), rng.integers(0, 128)
        L = rng.integers(3, 9)
        c = (20 + rng.integers(0, 30), 100 + rng.integers(0, 60), 30 + rng.integers(0, 30))
        for k in range(L):
            a[(y + k) % 128, (x + k // 2) % 128, :3] = c
    return a


def pic_gold():
    a = _img(64, 64, (222, 176, 46))
    y = np.arange(64)
    a[..., :3] = np.clip(a[..., :3] * (0.75 + 0.35 * np.sin(y / 64 * math.pi))[:, None, None], 0, 255).astype(np.uint8)
    return _noise(a, 8)


def pic_gift(base, spot):
    a = _img(128, 128, base)
    return _spots(_noise(a, 6), spot, n=22, rmin=5, rmax=10)


def pic_ribbon(color):
    a = _noise(_img(64, 64, color), 6)
    a[:, ::8, :3] = np.clip(a[:, ::8, :3].astype(int) + 30, 0, 255)
    return a


def pic_star():
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = []
    for k in range(10):
        r = 60 if k % 2 == 0 else 25
        t = -math.pi / 2 + k * math.pi / 5
        pts.append((64 + r * math.cos(t), 64 + r * math.sin(t)))
    d.polygon(pts, fill=(255, 220, 60, 255), outline=(255, 245, 160, 255))
    return np.array(im)


def pic_snow():
    return _noise(_img(64, 64, (236, 240, 246)), 6)


# ---------------------------------------------------------------------------------------------- the decorations
@_kind("pumpkin", "Pumpkin", "Halloween")
def pumpkin(size: float = 50.0, face: bool = False):
    b = Builder()
    tex = "vtoy_calabaza_cara" if face else "vtoy_calabaza"
    body = b.material("calabaza", tex)
    stem = b.material("tallo", "vtoy_tallo")
    r = size / 2
    prof = [(0.01, 0.0), (r * 0.55, r * 0.06), (r * 0.9, r * 0.35), (r, r * 0.75), (r * 0.92, r * 1.15),
            (r * 0.6, r * 1.42), (r * 0.12, r * 1.5)]
    b.lathe(prof, body, segs=32, squash=lambda a: 1.0 - 0.07 * (1 - math.cos(8 * a)) / 2)
    b.lathe([(r * 0.1, r * 1.45), (r * 0.08, r * 1.7), (r * 0.05, r * 1.85), (0.01, r * 1.88)], stem,
            at=(r * 0.04, 0, 0), segs=8)
    return b.model("pumpkin"), {tex: pic_pumpkin(face), "vtoy_tallo": pic_solid((92, 70, 30))}


@_kind("jack_o_lantern", "Jack-o'-lantern (pumpkin with a face)", "Halloween")
def jack(size: float = 55.0):
    return pumpkin(size, face=True)


@_kind("pumpkin_pile", "Pile of pumpkins", "Halloween")
def pumpkin_pile():
    b = Builder()
    body = b.material("calabaza", "vtoy_calabaza")
    face = b.material("cara", "vtoy_calabaza_cara")
    stem = b.material("tallo", "vtoy_tallo")
    for (x, z, s, m, h) in ((0, 0, 60, face, 0), (45, 25, 42, body, 0), (-40, 30, 38, body, 0), (10, -45, 34, body, 0),
                            (5, 10, 30, body, 55)):
        r = s / 2
        prof = [(0.01, 0.0), (r * 0.55, r * 0.06), (r * 0.9, r * 0.35), (r, r * 0.75), (r * 0.92, r * 1.15),
                (r * 0.6, r * 1.42), (r * 0.12, r * 1.5)]
        b.lathe(prof, m, at=(x, h, z), segs=24, squash=lambda a: 1.0 - 0.07 * (1 - math.cos(8 * a)) / 2)
        b.lathe([(r * 0.1, r * 1.45), (r * 0.08, r * 1.7), (0.01, r * 1.85)], stem, at=(x, h, z), segs=6)
    return b.model("pumpkins"), {"vtoy_calabaza": pic_pumpkin(), "vtoy_calabaza_cara": pic_pumpkin(True),
                                 "vtoy_tallo": pic_solid((92, 70, 30))}


@_kind("christmas_tree", "Christmas tree", "Christmas")
def christmas_tree(height: float = 260.0):
    b = Builder()
    leaves = b.material("pino", "vtoy_pino")
    trunk = b.material("tronco", "vtoy_tronco")
    gold = b.material("oro", "vtoy_oro")
    reds = [b.material("bola_roja", "vtoy_bola_roja"), b.material("bola_azul", "vtoy_bola_azul"), gold]
    star = b.material("estrella", "vtoy_estrella", alpha=True)
    H = height
    b.lathe([(H * 0.06, 0), (H * 0.06, H * 0.12)], trunk, segs=10)
    tiers = [(0.10, 0.42, 0.40), (0.32, 0.36, 0.62), (0.52, 0.28, 0.82), (0.70, 0.18, 0.97)]
    rng = np.random.default_rng(7)
    for (y0, rad, y1) in tiers:
        b.lathe([(0.01, H * y0), (H * rad, H * y0 + 2), (0.01, H * y1)], leaves, segs=20, u_tiles=3,
                squash=lambda a: 1.0 + 0.06 * math.cos(10 * a))
        for k in range(9):                              # ornaments round the edge of each tier
            a = rng.uniform(0, 2 * math.pi)
            t = rng.uniform(0.1, 0.45)
            rr = H * rad * (1 - t) * 0.98
            y = H * y0 + (H * y1 - H * y0) * t
            b.sphere(H * 0.022, (rr * math.cos(a), y - H * 0.03, rr * math.sin(a)), reds[k % 3], segs=8)
    b.card((0, H * 0.95, 0), H * 0.16, H * 0.16, star)
    b.card((0, H * 0.95, 0), H * 0.16, H * 0.16, star, yaw=90)
    return b.model("tree"), {"vtoy_pino": pic_tree(), "vtoy_tronco": pic_solid((88, 58, 30)), "vtoy_oro": pic_gold(),
                             "vtoy_bola_roja": pic_solid((200, 20, 24), 8), "vtoy_bola_azul": pic_solid((40, 90, 220), 8),
                             "vtoy_estrella": pic_star()}


@_kind("bell", "Christmas bell (with a bow)", "Christmas")
def bell(size: float = 40.0):
    b = Builder()
    gold = b.material("campana", "vtoy_oro")
    bow = b.material("lazo", "vtoy_lazo_rojo")
    s = size
    prof = [(s * 0.5, 0.0), (s * 0.46, s * 0.06), (s * 0.34, s * 0.3), (s * 0.28, s * 0.6), (s * 0.24, s * 0.8),
            (s * 0.14, s * 0.95), (0.01, s)]
    b.lathe(prof, gold, segs=24)
    b.lathe([(s * 0.47, 0.0), (s * 0.30, 0.0)], gold, segs=24)                     # the rim (seen from below)
    b.sphere(s * 0.09, (0, -s * 0.05, 0), gold, segs=10)                              # the clapper
    for side in (-1, 1):                                                              # bow loops
        loop = [(side * s * (0.12 + 0.22 * (1 - math.cos(t))), s * (1.05 + 0.18 * math.sin(t)), 0)
                for t in np.linspace(0, 2 * math.pi, 14)]
        b.tube(loop, s * 0.035, bow, segs=6)
    b.tube([(0, s * 1.02, 0), (-s * 0.1, s * 0.7, s * 0.05), (-s * 0.18, s * 0.45, s * 0.08)], s * 0.03, bow, segs=6)
    b.tube([(0, s * 1.02, 0), (s * 0.1, s * 0.7, s * 0.05), (s * 0.18, s * 0.45, s * 0.08)], s * 0.03, bow, segs=6)
    return b.model("bell"), {"vtoy_oro": pic_gold(), "vtoy_lazo_rojo": pic_ribbon((196, 18, 30))}


@_kind("garland", "Garland (hangs between two points)", "Christmas")
def garland(length: float = 400.0, sag: float = 60.0):
    b = Builder()
    green = b.material("guirnalda", "vtoy_pino")
    balls = [b.material("bola_roja", "vtoy_bola_roja"), b.material("oro", "vtoy_oro"),
             b.material("bola_azul", "vtoy_bola_azul")]
    xs = np.linspace(-length / 2, length / 2, 40)
    path = np.stack([xs, sag * ((2 * xs / length) ** 2 - 1) + sag, np.zeros_like(xs)], 1)
    b.tube(path, 7.0, green, segs=8, u_tiles=length / 40)
    for k, i in enumerate(range(3, len(path) - 2, 4)):
        p = path[i] - [0, 11, 0]
        b.sphere(5.5, p, balls[k % 3], segs=8)
    return b.model("garland"), {"vtoy_pino": pic_tree(), "vtoy_bola_roja": pic_solid((200, 20, 24), 8),
                                "vtoy_oro": pic_gold(), "vtoy_bola_azul": pic_solid((40, 90, 220), 8)}


def _gift(name, base, spot, bow_color, tex, bow_tex, size=(60.0, 45.0, 60.0)):
    b = Builder()
    paper = b.material("papel", tex)
    ribbon = b.material("cinta", bow_tex)
    w, h, d = size
    b.box((-w / 2, 0, -d / 2), (w / 2, h, d / 2), paper)
    t = 0.6                                                                           # ribbons round the box
    b.box((-w / 2 - t, -t, -4), (w / 2 + t, h + t, 4), ribbon)
    b.box((-4, -t, -d / 2 - t), (4, h + t, d / 2 + t), ribbon)
    for side in (-1, 1):                                                              # the bow on top
        loop = [(side * (2 + 12 * (1 - math.cos(a))), h + 2 + 9 * math.sin(a), 0) for a in np.linspace(0, 2 * math.pi, 16)]
        b.tube(loop, 2.2, ribbon, segs=6)
        loop2 = [(0, h + 2 + 7 * math.sin(a), side * (2 + 10 * (1 - math.cos(a)))) for a in np.linspace(0, 2 * math.pi, 16)]
        b.tube(loop2, 2.0, ribbon, segs=6)
    b.sphere(3.5, (0, h + 4, 0), ribbon, segs=8)
    return b.model(name), {tex: pic_gift(base, spot), bow_tex: pic_ribbon(bow_color)}


@_kind("gift_red", "Present: red, light-blue spots, green bow", "Christmas")
def gift_red():
    return _gift("gift_red", (196, 22, 30), (120, 200, 255), (30, 150, 50), "vtoy_regalo_rojo", "vtoy_cinta_verde")


@_kind("gift_yellow", "Present: yellow, white spots, light-blue bow", "Christmas")
def gift_yellow():
    return _gift("gift_yellow", (238, 200, 30), (255, 255, 255), (110, 195, 255), "vtoy_regalo_amarillo",
                 "vtoy_cinta_celeste", size=(50.0, 50.0, 50.0))


@_kind("gift_pile", "Pile of presents", "Christmas")
def gift_pile():
    m1, p1 = gift_red()
    m2, p2 = gift_yellow()
    model = Model(m1.materials + m2.materials, [])
    for (m, off, k) in ((m1, (0, 0, 0), 0), (m2, (55, 0, 20), len(m1.materials))):
        for p in m.parts:
            model.parts.append(ModelPart(p.name, p.pos + off, p.nrm, p.uv, p.tris, p.mat + k))
    model.boxes = [model.bounds()]
    return model, {**p1, **p2}


@_kind("snowman", "Snowman", "Christmas")
def snowman(height: float = 160.0):
    b = Builder()
    snow = b.material("nieve", "vtoy_nieve")
    coal = b.material("carbon", "vtoy_carbon")
    carrot = b.material("zanahoria", "vtoy_zanahoria")
    H = height
    b.sphere(H * 0.22, (0, H * 0.22, 0), snow, 20)
    b.sphere(H * 0.16, (0, H * 0.55, 0), snow, 18)
    b.sphere(H * 0.11, (0, H * 0.79, 0), snow, 16)
    for x in (-0.04, 0.04):
        b.sphere(H * 0.012, (H * x, H * 0.82, H * 0.1), coal, 6)
    for y in (0.62, 0.55, 0.48):
        b.sphere(H * 0.014, (0, H * y, H * 0.155), coal, 6)
    pos, nrm, uv, tri = _cone_z(H * 0.02, H * 0.09, (0, H * 0.79, H * 0.1))       # the nose, pointing forward
    b.raw(pos, nrm, uv, tri, carrot)
    m = b.model("snowman")
    return m, {"vtoy_nieve": pic_snow(), "vtoy_carbon": pic_solid((25, 25, 28), 6),
               "vtoy_zanahoria": pic_solid((240, 120, 30), 10)}


def _cone_z(r, length, at, segs=10):
    """A cone lying along +z (a snowman's nose)."""
    at = np.asarray(at, np.float64)
    pos, nrm, uv, tri = [], [], [], []
    tip = at + [0, 0, length]
    for j in range(segs):
        a0, a1 = 2 * math.pi * j / segs, 2 * math.pi * (j + 1) / segs
        p0 = at + [r * math.cos(a0), r * math.sin(a0), 0]
        p1 = at + [r * math.cos(a1), r * math.sin(a1), 0]
        n = np.cross(p1 - p0, tip - p0)
        n = n / max(np.linalg.norm(n), 1e-9)
        if n @ (p0 - at) < 0:
            n = -n
        base = len(pos)
        pos += [p0, p1, tip]; nrm += [n, n, n]; uv += [(0, 1), (1, 1), (0.5, 0)]
        a, b, c = base, base + 1, base + 2
        if np.cross(pos[b] - pos[a], pos[c] - pos[a]) @ n > 0:
            b, c = c, b
        tri.append((a, b, c))
    return np.array(pos), np.array(nrm), np.array(uv), np.array(tri, np.int64)


def make(kind: str, variant: int = 0):
    """(Model, {texture name: RGBA}) of a decoration (``KINDS``); for a model of the Christmas pack the pictures are
    the paths of its .tex files, and ``variant`` picks its wrapping paper (``variants``)."""
    if kind not in KINDS:
        raise ValueError(f"unknown decoration {kind}")
    if kind in _PACK:
        return KINDS[kind][2](variant)
    return KINDS[kind][2]()


# ------------------------------------------------------------------------- Christmas models that come with the editor
# Converted once from GoldSrc / Source packs (tools/build_xmas_pack.py) into vtoy/assets/xmas: one .npz of geometry per
# model, its textures as the game's .tex (tex/), and index.json (label, size, variants = wrapping papers).
# The download for GitHub brings them in one file, assets/xmas.7z: it is opened the first time.
PACK_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "xmas")
PACK_7Z = PACK_DIR + ".7z"
_PACK: Dict[str, dict] = {}
_PACK_CACHE: Dict[Tuple[str, int], tuple] = {}


def _open_pack() -> None:
    """assets/xmas.7z -> assets/xmas (or a folder of the computer's temporary ones when the program's cannot be written), when
    that was not done yet with this very file."""
    global PACK_DIR
    if not os.path.isfile(PACK_7Z):
        return
    import tempfile
    import zlib
    try:
        with open(PACK_7Z, "rb") as f:
            tag = f"{os.path.getsize(PACK_7Z)}-{zlib.crc32(f.read(1 << 16)):08x}"
    except OSError:
        return
    places = (PACK_DIR, os.path.join(tempfile.gettempdir(), "vtoy_xmas_" + tag))
    for d in places:
        try:
            with open(os.path.join(d, "opened.txt")) as f:
                if f.read().strip() == tag:
                    PACK_DIR = d
                    return
        except OSError:
            pass
    for d in places:
        try:
            os.makedirs(d, exist_ok=True)
            from . import sevenzip
            sevenzip.extract(PACK_7Z, d)
            with open(os.path.join(d, "opened.txt"), "w") as f:
                f.write(tag)
            PACK_DIR = d
            return
        except Exception as e:
            print(f"decorations: {PACK_7Z} -> {d}: {e!r}")


def _load_pack() -> None:
    _open_pack()
    try:
        with open(os.path.join(PACK_DIR, "index.json"), encoding="utf-8") as f:
            idx = json.load(f)
    except (OSError, ValueError):
        return
    for key, e in idx.items():
        if not os.path.isfile(os.path.join(PACK_DIR, key + ".npz")):
            continue
        _PACK[key] = e
        KINDS[key] = (e["label"], e.get("group", "Christmas (models)"), (lambda k: (lambda variant=0: _pack_make(k, variant)))(key))


def variants(kind: str) -> List[str]:
    """The labels of a decoration's variants (the wrapping papers of a present); [] when it has one look."""
    e = _PACK.get(kind)
    if not e or len(e.get("variants", [])) < 2:
        return []
    return [v.get("label") or f"{i + 1}" for i, v in enumerate(e["variants"])]


def is_pack(kind: str) -> bool:
    return kind in _PACK


def _pack_make(key: str, variant: int = 0):
    """(Model, {texture name: path of its .tex}) of a model of the pack."""
    e = _PACK[key]
    vs = e["variants"]
    variant = max(0, min(int(variant), len(vs) - 1))
    got = _PACK_CACHE.get((key, variant))
    if got is not None:
        return got
    z = np.load(os.path.join(PACK_DIR, key + ".npz"))
    names = vs[variant]["textures"]
    alpha = e.get("alpha", [False] * len(names))
    mats = [ModelMaterial(f"m{i}", t, alpha=bool(alpha[i]) if i < len(alpha) else False) for i, t in enumerate(names)]
    part = ModelPart(key, z["pos"].astype(np.float64), z["nrm"].astype(np.float64), z["uv"].astype(np.float64),
                     z["tris"].astype(np.int64), z["mat"].astype(np.int64))
    model = Model(mats, [part])
    model.boxes = [model.bounds()]
    pics = {t: os.path.join(PACK_DIR, "tex", t + ".tex") for t in dict.fromkeys(names)}
    _PACK_CACHE[(key, variant)] = (model, pics)
    return model, pics


def model_name(kind: str, variant: int = 0) -> str:
    """The file name (without .NFO) a decoration is written with in nfos/Objetos_vtoy."""
    return kind if not variants(kind) or int(variant) <= 0 else f"{kind}_v{int(variant) + 1}"


_load_pack()
