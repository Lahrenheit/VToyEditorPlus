"""The lightning that falls (tools/bolt/bolt.c) for the editor's 3D view: the same bolt the map's DLL draws, from the same number.
All in the engine's own coordinates (cm)."""
from __future__ import annotations

from typing import Callable, List, Optional, Tuple

import numpy as np

GRID = 5
M = 0xFFFFFFFF
TAU = 6.2832


def mix(h: int) -> int:
    h = (h + 1) * 0x9E3779B1 & M
    h ^= h >> 15
    h = h * 0x85EBCA77 & M
    return h ^ (h >> 13)


def part(h: int) -> float:
    return (h & 1023) / 1024.0


def side(h: int) -> float:
    return (h & 1023) / 512.0 - 1


def clip(v: float) -> float:
    return min(1.0, max(0.0, v))


class Bolt:
    """One bolt at x, z (moved to the middle of its 64 cm square, as in the game); ``height``(x, z) -> the first thing under the sky."""

    def __init__(self, x: float, z: float, height: Callable[[float, float], Optional[float]], warn: float = 1.0, mark: float = 40.0, sparks: bool = True):
        xi, zi = (int(max(0, min(2047, (v + 65536) // 64))) for v in (x, z))
        self.x, self.z = xi * 64 + 32 - 65536.0, zi * 64 + 32 - 65536.0
        y = height(self.x, self.z)
        if y is None:
            raise ValueError("there is no floor there")
        self.y = float(y)
        self.seed = mix(xi << 11 | zi)
        self.warn, self.mark, self.sparks = int(warn * 1000), int(mark * 1000), sparks
        self.h = np.zeros((GRID, GRID))
        for i in range(GRID * GRID):
            h = height(self.x + (i % GRID - 2) * 80, self.z + (i // GRID - 2) * 80)
            self.h[i // GRID, i % GRID] = h if h is not None and abs(h - self.y) <= 50 else self.y

    def over(self, t: float) -> bool:
        return t >= self.warn + self.mark

    def frame(self, t: int, cam, right, up, ahead, near: float = 10.0) -> List[Tuple[str, np.ndarray]]:
        """What is seen ``t`` ms after it was announced: [("over" / "add" / "flash", quads n x 4 x 9: place, u, v, r, g, b, a)]."""
        d = _Draw(np.asarray(cam, float), np.asarray(right, float), np.asarray(up, float))
        t = int(t)
        P = np.array([self.x, self.y, self.z])
        dist = float(np.linalg.norm(P - d.cam))
        lift = 3 + dist * 0.004
        if t < 0 or self.over(t):
            return []
        if t < self.warn and not self.sparks:
            return []
        if t < self.warn:
            a = t / self.warn
            for i in range(3 + int(a * 5)):
                h = mix(self.seed ^ (t // 60 * 8 + i))
                r = 40 + a * 90
                if h >> 28 < 4:
                    continue
                an = part(h) * TAU
                q = np.zeros((5, 3))
                q[0] = P + [0, 4, 0]
                q[4] = q[0] + [np.sin(an) * r, r * (0.4 + a) * part(h >> 10) if i & 1 else 2, np.cos(an) * r]
                _crooked(q, 0.3, h)
                d.ribbon(q, 7, 3, (0xFFFFFF, 1.0), (0xC0D0FF, 160 / 255))
            d.face(P + [0, 12, 0], 50 + a * 130, 0, 256, 0, 256, 0x90B0FF, (0.3 + 0.6 * a) * (1 if t // 60 & 1 else 0.7))
            d.carpet(self, 80, lift, 256, 0, 256, 0x80A4FF, 0.5 * a)
            return d.take("add")
        t -= self.warn
        out = []
        a = clip((self.mark - t) / 6000.0) * clip((9000 - dist) / 4000.0)
        if a > 0:
            d.carpet(self, 80, lift, 0, 256, 256, 0xFFFFFF, a)
        for i in range(8 if t < 10000 else 0):
            k = t - 150 - i * 700
            if not 0 < k < 4000:
                continue
            f, h = k / 4000.0, mix(self.seed + i & M)
            d.face(P + [side(h) * 40 + f * 60, 25 + f * 260, side(h >> 10) * 40], 35 + f * 90, part(h >> 20) * 6 + f, 256, 256, 256, 0x8C8C90,
                   0.5 * clip(f * 6) * (1 - f))
        out += d.take("over")
        light = 1.0 if t < 70 else 0.3 if t < 110 else 0.95 if t < 180 else (480 - t) / 320.0 if t < 480 else 0.0
        if light > 0:
            self._channel(d, light, dist)
            d.face(P + [0, 90, 0], 480, 0, 256, 0, 256, 0xC8D8FF, light)
            d.face(P + [0, 90, 0], 180, 0, 256, 0, 256, 0xFFFFFF, light)
            d.carpet(self, 320, lift + 3, 256, 0, 256, 0xC0D2FF, light * 0.8)
        if t < 2800:
            d.carpet(self, 80, lift + 1, 0, 128, 128, 0xFFFFFF, (2800 - t) / 2200.0)
        for i in range(26 if t < 900 else 0):
            h = mix(self.seed ^ (i * 977))
            w, v, an = t * 0.001, 250 + 550 * part(h >> 6), part(h >> 16) * TAU
            q = P + [np.sin(an) * v * w, 5 + (200 + 500 * part(h)) * w - 490 * w * w, np.cos(an) * v * w]
            if q[1] >= self.y:
                d.face(q, 5 + 3 * part(h >> 3), part(h) * 6, 128, 128, 128, 0xFFD890 if i & 1 else 0xD8E8FF, 1 - t / 900.0)
        out += d.take("add")
        f = light * clip(1.1 - dist / 20000.0)
        if f > 0:
            n = near * 2 + 2
            c = d.cam + np.asarray(ahead, float) * n
            ex, ey = d.right * n * 3, d.up * n * 3
            d.quad([c - ex - ey, c + ex - ey, c - ex + ey, c + ex + ey], [(384, 128)] * 4, [(0xD8E4FF, f * 0.45)] * 4)
            out += d.take("flash")
        return out

    def _channel(self, d: "_Draw", light: float, dist: float) -> None:
        h, wide = self.seed, 70 + dist * 0.012
        q = np.zeros((65, 3))
        q[0] = [self.x + side(h >> 3) * 1300, self.y + 6500, self.z + side(h >> 13) * 1300]
        q[64] = [self.x, self.y, self.z]
        _crooked(q, 0.12, h)
        d.ribbon(q, wide * 1.3, wide, (0xFFFFFF, light), (0xFFFFFF, light))
        for k in range(6):
            h = mix(h)
            f = q[6 + 9 * k + (h & 7)]
            down = (f[1] - self.y) * (0.25 + 0.4 * part(h >> 4))
            an = part(h >> 14) * TAU
            e = np.zeros((17, 3))
            e[0], e[16] = f, f + [np.sin(an) * down * 0.7, -down, np.cos(an) * down * 0.7]
            _crooked(e, 0.16, h ^ 77)
            d.ribbon(e, wide * 0.6, wide * 0.2, (0xD8E4FF, light * 0.75), (0xC0D4FF, light * 0.35))


def _crooked(q: np.ndarray, amp: float, h: int) -> None:
    n = s = len(q) - 1
    size = float(np.linalg.norm(q[n] - q[0])) * amp
    while s > 1:
        for i in range(s // 2, n, s):
            for j in range(3):
                h = mix(h)
                q[i, j] = (q[i - s // 2, j] + q[i + s // 2, j]) * 0.5 + side(h >> 7) * (size * 0.35 if j == 1 else size)
        s >>= 1
        size *= 0.55


class _Draw:
    def __init__(self, cam, right, up):
        self.cam, self.right, self.up, self.v = cam, right, up, []

    def quad(self, pts, uv, col) -> None:
        self.v.append([[*p, u / 512.0, w / 512.0, (c >> 16) / 255.0, (c >> 8 & 255) / 255.0, (c & 255) / 255.0, clip(a)] for p, (u, w), (c, a) in zip(pts, uv, col)])

    def face(self, at, r, spin, u, v, size, rgb, a) -> None:
        s, k = np.sin(spin) * r, np.cos(spin) * r
        c = [(-1, -1), (1, -1), (-1, 1), (1, 1)]
        self.quad([at + self.right * (x * k - y * s) + self.up * (x * s + y * k) for x, y in c],
                  [(u + 2 + (size - 4 if x > 0 else 0), v + 2 + (0 if y > 0 else size - 4)) for x, y in c], [(rgb, a)] * 4)

    def ribbon(self, q, w0, w1, c0, c1) -> None:
        n = len(q)
        T = np.concatenate([q[1:], q[-1:]]) - np.concatenate([q[:1], q[:-1]])
        S = np.cross(T, q - self.cam)
        S *= ((w0 + (w1 - w0) * np.arange(n) / (n - 1)) / (np.linalg.norm(S, axis=1) + 0.001))[:, None]
        for i in range(1, n):
            a = c1 if i * 2 > n else c0
            u0 = 4 if i & 1 else 252
            self.quad([q[i - 1] + S[i - 1], q[i - 1] - S[i - 1], q[i] + S[i], q[i] - S[i]], [(u0, 2), (u0, 126), (256 - u0, 2), (256 - u0, 126)], [c0, c0, a, a])
            c0 = a

    def carpet(self, b: Bolt, cell, lift, u, v, size, rgb, a) -> None:
        for i in range((GRID - 1) ** 2):
            c = [(i % (GRID - 1) + (j & 1), i // (GRID - 1) + (j >> 1)) for j in range(4)]
            self.quad([(b.x + (x - 2) * cell, (b.y if cell > 80 else b.h[z, x]) + lift, b.z + (z - 2) * cell) for x, z in c],
                      [(u + 2 + x * (size - 4) // (GRID - 1), v + 2 + z * (size - 4) // (GRID - 1)) for x, z in c], [(rgb, a)] * 4)

    def take(self, kind: str) -> list:
        v, self.v = self.v, []
        return [(kind, np.array(v, np.float32))] if v else []


def top_of(tris) -> Callable[[float, float], Optional[float]]:
    """height(x, z) of a map's collision (HeightMap.triangles()): its highest face there, None: there is none."""
    T = np.asarray(tris, np.float64).reshape(-1, 3, 3)
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    d = (b[:, 2] - c[:, 2]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 2] - c[:, 2])
    ok = np.abs(d) > 1e-3
    a, b, c, d = a[ok], b[ok], c[ok], d[ok]

    def height(x: float, z: float) -> Optional[float]:
        k = ((b[:, 2] - c[:, 2]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (z - c[:, 2])) / d
        m = ((c[:, 2] - a[:, 2]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (z - c[:, 2])) / d
        n = 1 - k - m
        on = (k >= -1e-6) & (m >= -1e-6) & (n >= -1e-6)
        return float((k * a[:, 1] + m * b[:, 1] + n * c[:, 1])[on].max()) if on.any() else None
    return height
