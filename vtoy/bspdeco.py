"""Decorations taken out of a Counter-Strike 1.6 map (.bsp): the pieces of the map drawn with a texture - graffiti,
signs and posters, strings of lights, garlands, letters - become models of the game (.nfo), and any picture (a
poster, a sign) can be made a flat card.

    candidates(bsp)                        -> [(texture, faces, area cm2, why)] textures that look decorative
    pieces(bsp, texture, pictures)         -> [(Model, {texture name: RGBA})] one per connected piece
    card(rgba, name, width_cm)             -> (Model, pics) a picture standing up (posters, signs, pictures)
    map_pictures(bsp_path)                 -> {texture: Mip} the textures the map carries or its .wad files hold
"""
from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Tuple

import numpy as np

from .nfobuild import Model, ModelMaterial, ModelPart, bleed_alpha, merge, orient, weld

INCH = 2.54
DECO_WORDS = ("xmas", "christ", "merry", "navid", "santa", "snow", "noel", "gift", "present", "garl", "kranz", "wreath",
              "light", "lite", "lightiki", "lamp", "neon", "hallo", "pump", "spider", "web", "skull", "ghost", "witch",
              "graf", "decal", "sign", "poster", "picture", "pic", "logo", "flag", "text", "banner", "star", "candle",
              "bell", "tree", "deco", "let_it")
SKIP_WORDS = ("invisible", "ladder", "clip", "sky", "trigger", "origin", "null", "aaatrigger", "hint", "skip", "rail",
              "grate", "fence", "vent", "duct", "gate", "door", "chain", "grass", "canopy")


def map_pictures(bsp_path: str, extra_dirs=()) -> Dict[str, object]:
    """name (lower case) -> Mip: the textures inside the .bsp, then those of the .wad files it names (looked for next to
    the map, in its game folder and in ``extra_dirs``)."""
    from . import wad
    data = open(bsp_path, "rb").read()
    out = {k.lower(): v for k, v in wad.bsp_embedded(data).items()}
    try:
        from .bsp import BspMap
        b = BspMap.parse(data)
        ws = next((e for e in b.entities if e.get("classname") == "worldspawn"), {})
        names = wad.listed_wads(ws)
        found = wad.find_wads(names, wad.search_dirs(bsp_path, extra_dirs))
        for _n, p in (found.items() if isinstance(found, dict) else []):
            try:
                for k, v in wad.read_wad(p).items():
                    out.setdefault(k.lower(), v)
            except Exception:
                pass
    except Exception:
        pass
    return out


def _area(P: np.ndarray) -> float:
    return float(0.5 * np.linalg.norm(np.cross(P[1:-1] - P[0], P[2:] - P[0]), axis=1).sum())


def candidates(bsp, all_textures: bool = False) -> List[Tuple[str, int, float, str]]:
    """Textures of the map that look like decorations: see-through ones ({name: garlands, lights, graffiti, letters)
    and names that say so (xmas, light, sign, poster, graffiti, halloween...).  Tool textures, ladders, fences, grates
    are left out.  ``all_textures``: every drawn texture."""
    from .bspimport import skipped
    stats: Dict[str, list] = {}
    for f in bsp.faces:
        if skipped(f.texture) or len(f.points) < 3:
            continue
        s = stats.setdefault(f.texture, [0, 0.0])
        s[0] += 1
        s[1] += _area(f.points) * INCH * INCH
    out = []
    for t, (n, a) in stats.items():
        low = t.lower().lstrip("{+~0123456789!-")
        if any(w in low for w in SKIP_WORDS) and not any(w in low for w in ("xmas", "hallo", "light")):
            if not all_textures:
                continue
        why = ""
        if t.startswith("{"):
            why = "see-through"
        hit = next((w for w in DECO_WORDS if w in low), None)
        if hit:
            why = (why + ", " if why else "") + hit
        if why or all_textures:
            out.append((t, n, a, why or "-"))
    return sorted(out, key=lambda r: r[0].lower())


def _clusters(faces) -> List[list]:
    parent = list(range(len(faces)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    owner: Dict[tuple, int] = {}
    for i, f in enumerate(faces):
        for p in np.round(f.points).astype(np.int64):
            k = (int(f.model),) + tuple(p)
            if k in owner:
                ra, rb = find(i), find(owner[k])
                if ra != rb:
                    parent[ra] = rb
            else:
                owner[k] = i
    groups: Dict[int, list] = {}
    for i in range(len(faces)):
        groups.setdefault(find(i), []).append(faces[i])
    return list(groups.values())


def _model_of(faces, tex: str, two_sided: bool, alpha: bool, name: str) -> Model:
    pos, nrm, uv = [], [], []
    for f in faces:
        P = np.asarray(f.points, np.float64)[:, [0, 2, 1]] * INCH          # CS (x, y, z) -> engine (x, z, y), cm
        n = np.asarray(f.normal, np.float64)[[0, 2, 1]]
        UV = np.asarray(f.uv, np.float64)
        for k in range(1, len(P) - 1):
            for side in ((0, k, k + 1), (0, k + 1, k)) if two_sided else ((0, k, k + 1),):
                pos += [P[i] for i in side]
                nrm += [n if side[1] == k else -n] * 3
                uv += [UV[i] for i in side]
    P = np.array(pos)
    N = np.array(nrm)
    T = np.arange(len(P)).reshape(-1, 3)
    T = T[np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) > 1e-3]   # no slivers
    lo, hi = P.min(0), P.max(0)
    P = P - np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
    T = orient(P, N, T)
    part = weld(ModelPart(name, P, N, np.array(uv), T, np.zeros(len(T), np.int64)))
    m = Model([ModelMaterial("m0", tex, alpha=alpha)], [part])
    m.boxes = [m.bounds()]
    return m


def safe_name(s: str, prefix: str = "bsp_") -> str:
    s = re.sub(r"[^A-Za-z0-9_\-]", "_", s.lstrip("{+~!-"))
    return (prefix + s)[:27]


def pieces(bsp, texture: str, pictures: Dict[str, object], max_pieces: int = 8, min_area_cm2: float = 400.0,
           tex_name: Optional[str] = None):
    """Each connected piece of the map drawn with ``texture`` as a model (biggest first): [(Model, {name: RGBA})].
    See-through textures ({name) are seen from both sides."""
    faces = [f for f in bsp.faces if f.texture == texture and len(f.points) >= 3]
    if not faces:
        return []
    mip = pictures.get(texture.lower())
    if mip is None:
        raise ValueError(f"the picture of {texture} is not in the map nor in its .wad files")
    rgba = mip.rgba()
    see = texture.startswith("{")
    if see:
        rgba = bleed_alpha(rgba)
    tname = tex_name or safe_name(texture)
    out = []
    groups = sorted(_clusters(faces), key=lambda g: -sum(_area(f.points) for f in g))
    seen_shapes = set()
    for g in groups:
        a = sum(_area(f.points) for f in g) * INCH * INCH
        if a < min_area_cm2 and out:
            break
        m = _model_of(g, tname, two_sided=see or len(g) <= 2, alpha=see, name=tname)
        lo, hi = m.bounds()
        shape = tuple(np.round((hi - lo) / 10.0).astype(int))
        if shape in seen_shapes:                       # the same piece again (a sign used on several walls)
            continue
        seen_shapes.add(shape)
        out.append((m, {tname: rgba}))
        if len(out) >= max_pieces:
            break
    return out


def glow_alpha(rgba: np.ndarray) -> np.ndarray:
    """A light drawn on black (lights strings, neon - CS adds them to what is behind): its black made see-through."""
    a = np.array(rgba, np.uint8, copy=True)
    m = a[..., :3].max(-1).astype(np.float64)
    a[..., 3] = np.minimum(a[..., 3], np.clip((m - 18.0) * 3.0, 0, 255)).astype(np.uint8)
    return a


def natural_size(bsp, texture: str) -> Tuple[float, float, float]:
    """(width cm of one repeat of the texture as the map draws it, height cm, repeats along u on its biggest face)."""
    faces = [f for f in bsp.faces if f.texture == texture and len(f.points) >= 3]
    if not faces:
        return 100.0, 100.0, 1.0
    f = max(faces, key=lambda f: _area(f.points))
    P = np.asarray(f.points, np.float64)
    UV = np.asarray(f.uv, np.float64)
    # world length per unit of u / v, from the face's points (least squares: P ~ a + u * du + v * dv)
    A = np.c_[np.ones(len(P)), UV]
    try:
        coef, *_ = np.linalg.lstsq(A, P, rcond=None)
        du, dv = np.linalg.norm(coef[1]), np.linalg.norm(coef[2])
    except Exception:
        du = dv = 64.0
    reps = float(UV[:, 0].max() - UV[:, 0].min())
    return float(np.clip(du * INCH, 10, 1200)), float(np.clip(dv * INCH, 10, 1200)), max(1.0, reps)


def card(rgba: np.ndarray, name: str, width_cm: float = 100.0, two_sided: bool = True, repeats: float = 1.0,
         height_cm: Optional[float] = None) -> Tuple[Model, dict]:
    """A picture standing up (facing -z, its bottom on the floor), ``width_cm`` wide (one repeat; ``repeats`` side by
    side for a strip: lights, garlands), its height by its proportions or ``height_cm``."""
    a = np.asarray(rgba, np.uint8)
    h_px, w_px = a.shape[:2]
    w = float(width_cm) * float(repeats)
    h = float(height_cm) if height_cm else float(width_cm) * h_px / max(w_px, 1)
    alpha = bool((a[..., 3] < 250).any())
    if alpha:
        a = bleed_alpha(a)
    P = np.array([[-w / 2, 0, 0], [w / 2, 0, 0], [w / 2, h, 0], [-w / 2, h, 0]], np.float64)
    UV = np.array([[0, 1], [repeats, 1], [repeats, 0], [0, 0]], np.float64)
    n = np.array([0.0, 0.0, -1.0])
    pos, nrm, uv, T = [], [], [], []
    for tri, sgn in (((0, 1, 2), 1), ((0, 2, 3), 1)) + ((((0, 2, 1), -1), ((0, 3, 2), -1)) if two_sided else ()):
        base = len(pos)
        pos += [P[i] for i in tri]; nrm += [n * sgn] * 3; uv += [UV[i] for i in tri]
        T.append((base, base + 1, base + 2))
    Pa, Na, Ta = np.array(pos), np.array(nrm), np.array(T)
    Ta = orient(Pa, Na, Ta)
    part = weld(ModelPart(name, Pa, Na, np.array(uv), Ta, np.zeros(len(Ta), np.int64)))
    m = Model([ModelMaterial("m0", name, alpha=alpha)], [part])
    m.boxes = [m.bounds()]
    return m, {name: a}
