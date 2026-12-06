"""Reading Half-Life / Counter-Strike 1.6 source maps in text (.map: what Hammer / J.A.C.K. / TrenchBroom save and the
compilers read), into the same brushes as a Hammer .rmf (``rmf.RmfMap``): ``rmf.to_bsp_like`` makes a compiled-like map of
it for the importer.

A .map is a list of entities ``{ "key" "value" ... brushes }``; the first one is worldspawn.  A brush ``{ ... }`` is one
plane per line, three points on it and the texture:

    ( x y z ) ( x y z ) ( x y z ) TEXTURE [ ux uy uz ushift ] [ vx vy vz vshift ] rotation uscale vscale   (Valve 220)
    ( x y z ) ( x y z ) ( x y z ) TEXTURE xshift yshift rotation xscale yscale                            (Quake)

The brush is what lies behind all its planes; each face's corners come from cutting its plane by the others.

    load(path) -> rmf.RmfMap
"""
from __future__ import annotations

import math
import re
from typing import List, Optional, Tuple

import numpy as np

from . import rmf
from .rmf import Face, RmfMap, Solid

_TOKEN = re.compile(r'"[^"]*"|//[^\n]*|[()\[\]]|[{}](?=\s|$)|[^\s()\[\]"]+')   # "{fence": a texture, not a brace

# Quake's texture axes per plane direction: (normal, s axis, t axis)
_BASE_AXES = [((0, 0, 1), (1, 0, 0), (0, -1, 0)), ((0, 0, -1), (1, 0, 0), (0, -1, 0)),
              ((1, 0, 0), (0, 1, 0), (0, 0, -1)), ((-1, 0, 0), (0, 1, 0), (0, 0, -1)),
              ((0, 1, 0), (1, 0, 0), (0, 0, -1)), ((0, -1, 0), (1, 0, 0), (0, 0, -1))]
BIG = 131072.0


def _tokens(text: str) -> List[str]:
    return [t for t in _TOKEN.findall(text) if not t.startswith("//")]


def _quake_axes(normal: np.ndarray, rotation: float):
    best, k = -1.0, 0
    for i, (n, _s, _t) in enumerate(_BASE_AXES):
        d = float(np.dot(normal, n))
        if d > best + 1e-9:
            best, k = d, i
    s = np.array(_BASE_AXES[k][1], np.float64)
    t = np.array(_BASE_AXES[k][2], np.float64)
    a = math.radians(rotation)
    c, sn = math.cos(a), math.sin(a)
    sv = int(np.argmax(np.abs(s)))
    tv = int(np.argmax(np.abs(t)))
    for v in (s, t):
        x, y = v[sv], v[tv]
        v[sv], v[tv] = c * x - sn * y, sn * x + c * y
    return s, t


def _plane_polygon(n: np.ndarray, d: float) -> np.ndarray:
    """A huge square on the plane n.p = d."""
    a = np.array([0.0, 0.0, 1.0]) if abs(n[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = np.cross(n, a)
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    c = n * d
    return np.array([c + (u + v) * BIG, c + (u - v) * BIG, c + (-u - v) * BIG, c + (-u + v) * BIG])


def _brush_faces(planes) -> List[Face]:
    """Faces of a brush given its planes [(normal outward, d, texture data)]: each plane cut by all the others."""
    faces = []
    for i, (n, d, tex) in enumerate(planes):
        poly = _plane_polygon(n, d)
        for j, (n2, d2, _t) in enumerate(planes):
            if j == i or poly is None:
                continue
            if np.allclose(n2, n, atol=1e-6) and abs(d2 - d) < 1e-6:
                continue                                  # the same plane twice
            _front, poly = rmf._split(poly, n2, d2)       # keep what is behind the other plane
        if poly is None or len(poly) < 3:
            continue
        p = np.asarray(poly, np.float64)
        if rmf._area(p) < 1e-4:
            continue
        if float(rmf._newell(p) @ n) < 0:                 # wound to look out of the brush
            p = p[::-1].copy()
        name, u, v, us, vs, sx, sy = tex
        faces.append(Face(name, p, u, v, us, vs, sx or 1.0, sy or 1.0, n.copy(), float(d)))
    return faces


class _Parser:
    def __init__(self, toks: List[str]):
        self.t = toks
        self.i = 0

    def peek(self) -> Optional[str]:
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self) -> str:
        if self.i >= len(self.t):
            raise ValueError("the .map ends too early")
        self.i += 1
        return self.t[self.i - 1]

    def expect(self, s: str) -> None:
        got = self.take()
        if got != s:
            raise ValueError(f"the .map is not as expected: {s!r} wanted, {got!r} found (token {self.i})")

    def number(self) -> float:
        return float(self.take())

    def point(self) -> np.ndarray:
        self.expect("(")
        p = np.array([self.number(), self.number(), self.number()], np.float64)
        self.expect(")")
        return p

    def brush(self):
        planes = []
        while self.peek() != "}":
            if self.peek() is None:
                raise ValueError("a brush of the .map is not closed")
            if self.peek() != "(":                         # (brushDef / patchDef of other games: not Half-Life)
                raise ValueError(f"this .map is not a Half-Life one (found {self.peek()!r} in a brush)")
            p0, p1, p2 = self.point(), self.point(), self.point()
            name = self.take().strip('"')
            if self.peek() == "[":                          # Valve 220
                self.expect("[")
                u = np.array([self.number(), self.number(), self.number()])
                us = self.number()
                self.expect("]")
                self.expect("[")
                v = np.array([self.number(), self.number(), self.number()])
                vs = self.number()
                self.expect("]")
                _rot = self.number()
                sx, sy = self.number(), self.number()
                quake = False
            else:                                           # Quake: shift, rotation, scale
                us, vs, rot, sx, sy = (self.number() for _ in range(5))
                u = v = None
                quake = True
            while self.peek() not in ("(", "}", None):     # extra values some editors write (flags ...)
                self.take()
            n = np.cross(p0 - p1, p2 - p1)
            ln = float(np.linalg.norm(n))
            if ln < 1e-9:
                continue
            n /= ln
            d = float(n @ p1)
            if quake:
                u, v = _quake_axes(n, rot)
            planes.append((n, d, (name, np.asarray(u, np.float64), np.asarray(v, np.float64), float(us), float(vs),
                                  float(sx), float(sy))))
        self.expect("}")
        if len(planes) < 4:
            return []
        faces = _brush_faces(planes)
        if len(faces) < 4:                                  # planes written the other way round: flip them all
            flipped = [(-n, -d, t) for n, d, t in planes]
            faces = _brush_faces(flipped)
        return faces if len(faces) >= 4 else []

    def entity(self):
        self.expect("{")
        kv, brushes = {}, []
        while self.peek() != "}":
            tok = self.peek()
            if tok is None:
                raise ValueError("an entity of the .map is not closed")
            if tok == "{":
                self.take()
                brushes.append(self.brush())
            else:
                k = self.take().strip('"')
                v = self.take().strip('"')
                kv[k] = v
        self.expect("}")
        return kv, [b for b in brushes if b]


def parse(text: str) -> RmfMap:
    p = _Parser(_tokens(text))
    out = RmfMap()
    first = True
    while p.peek() is not None:
        kv, brushes = p.entity()
        if first:
            first = False
            if kv.get("classname", "").lower() != "worldspawn":
                raise ValueError("the .map does not start with worldspawn")
            out.world = kv
            owner = -1
        else:
            owner = len(out.entities)
            out.entities.append(kv)
        for faces in brushes:
            out.solids.append(Solid(faces, owner))
    if first:
        raise ValueError("the .map is empty")
    return out


def load(path: str) -> RmfMap:
    with open(path, "rb") as f:
        data = f.read()
    return parse(data.decode("latin-1"))


def wad_names(m: RmfMap) -> List[str]:
    """The .wad files worldspawn names (its "wad" key: paths separated by ';')."""
    w = m.world.get("wad", "")
    return [x.strip().replace("\\", "/").split("/")[-1] for x in w.split(";") if x.strip()]
