"""The tornado (tools/bolt/tornado.c) for the editor's 3D view: the same one the map's DLL draws, from the same number.  All in the
engine's own coordinates (cm)."""
from __future__ import annotations

from typing import Callable, List, Optional, Tuple

import numpy as np

from . import lightning
from .boltview import TAU, clip, mix, part

RINGS, SIDES = 15, 20
GROW = 3000                         # ms: one takes another one in (tornado.c)


class Tornado:
    """One born at x, z (moved to the middle of its 64 cm square, as in the game); ``height``(x, z) -> the first thing under the sky.
    ``force`` 1 to 5 (6: the giant one), ``look``: one of lightning.LOOKS, ``lasts``: seconds; ``stay``: it does not go about (to look at it)."""

    def __init__(self, x: float, z: float, height: Callable[[float, float], Optional[float]], force: int = 3, look: str = "earth", lasts: float = 40.0, stay: bool = False):
        xi, zi = (int(max(0, min(2047, (v + 65536) // 64))) for v in (x, z))
        self.a = xi * 64 + 32 - 65536.0, zi * 64 + 32 - 65536.0
        self.height, self.force, self.look, self.last, self.stay = height, force, look, int(lasts * 1000), stay
        self.l = self.l0 = lightning.LEVELS[force - 1]
        self.grew = self.into = self.goes = None             # when it took another one in; (by which one, since when, from where); (to where, from ms, to ms)
        self.seed = mix(xi << 11 | zi)
        y = height(*self.a)
        if y is None:
            raise ValueError("there is no floor there")
        self.y, self.at = float(y), 0.0
        self.texture, tint = lightning.LOOKS[look]
        self.tint = np.array([tint >> 16, tint >> 8 & 255, tint & 255]) / 255.0

    def left(self, t: float) -> float:
        """ms until it is over (tornado.c, left)."""
        return min(self.last - t, GROW - (t - self.into[1])) if self.into else self.last - t

    def over(self, t: float) -> bool:
        return self.left(t) <= 0

    def take_in(self, other: "Tornado", t: float) -> None:
        """The two met at ``t`` ms (both counted from the same moment): this one, not the weaker, becomes one strength more (tornado.c, merge)."""
        a, b = self.place(t), other.place(t)
        self.force, self.grew = min(max(self.force, other.force) + 1, lightning.GIANT), t
        other.into = (self, t, (b[0] - a[0], b[1] - a[1]))

    def level(self, t: float) -> tuple:
        if self.grew is None:
            return self.l0
        f = clip((t - self.grew) / GROW)
        f = f * f * (3 - 2 * f)
        return tuple(a + (b - a) * f for a, b in zip(self.l0, lightning.LEVELS[self.force - 1]))

    def place(self, t: float) -> Tuple[float, float]:
        """x, z at ``t`` ms (tornado.c, track)."""
        if self.into:                                        # round the one that takes it in
            o, since, (dx, dz) = self.into
            f = clip((t - since) / GROW)
            c, s, k, (x, z) = np.cos(f * f * 7), np.sin(f * f * 7), 1 - f * f * (3 - 2 * f), o.place(t)
            return x + (dx * c - dz * s) * k, z + (dx * s + dz * c) * k
        if self.goes:
            (x, z), t0, t1 = self.goes
            f = clip((t - t0) / (t1 - t0))
            return self.a[0] + (x - self.a[0]) * f, self.a[1] + (z - self.a[1]) * f
        if self.stay:
            return self.a
        h, t = self.seed, t * 0.001
        speed, roam = self.l0[12] * 100, self.l0[13] * 100
        r = roam * (0.55 + 0.45 * part(h >> 3))
        w, q, a, e = speed / r, r * 0.3, part(h >> 13) * TAU, part(mix(h) >> 5) * TAU
        if h & 1:
            w = -w
        f = part(h >> 7) * TAU
        return (self.a[0] + r * (np.cos(a + w * t) - np.cos(a)) + q * (np.sin(e + w * t * 1.7) - np.sin(e)),
                self.a[1] + r * (np.sin(a + w * t) - np.sin(a)) + q * (np.sin(f + w * t * 2.3) - np.sin(f)))

    def foot(self, t: float) -> np.ndarray:
        """Where it stands at ``t`` ms: its height follows the street, little by little (tornado.c, blow)."""
        x, z = self.place(t)
        dt, self.at = (t - self.at) * 0.001, t
        y = self.height(x, z)
        if y is not None and dt > 0:
            low, r = y, min(1200.0, self.l[1] * 60)
            for i, j in ((-r, 0), (r, 0), (0, -r), (0, r)):
                h = self.height(x + i, z + j)
                if h is not None and h < low and y - h < 900:
                    low = h
            self.y += (low - self.y) * min(1.0, 2 * dt)
        return np.array([x, self.y, z])

    def frame(self, t: int, cam, right, up, far: float = 17000.0, P: Optional[np.ndarray] = None) -> List[np.ndarray]:
        """What is seen ``t`` ms after it was born, in the order it is drawn: quads n x 4 x 9 (place, u, v, r, g, b, a), all laid over."""
        t = int(t)
        if t < 0 or self.over(t):
            return []
        self.l = self.level(t)
        P = self.foot(t) if P is None else np.asarray(P, float)
        wide, tall, dark = self.l[10] * 100, self.l[11] * 100, self.l[14]
        s = t * 0.001
        cam, right, up = (np.asarray(v, float) for v in (cam, right, up))
        grow = min(clip(s * 0.3), clip(self.left(t) / 3000.0)) * 1.25
        dist = float(np.hypot(P[0] - cam[0], P[2] - cam[2]))
        clear = clip((far * 1.05 - dist) / (far * 0.3))
        if clear <= 0:
            return []

        def wide_at(h):
            return wide * (0.42 + 0.9 * h + 2.4 * h * h * h)

        def bent(h):
            a, b, c = h * wide * 1.6, s * 0.8 - h * 3.2, s * 1.9 + h * 7
            return np.sin(b) * a + np.sin(c) * wide * 0.16, np.cos(b) * a * 0.8 + np.cos(c) * wide * 0.16

        def P_(h, k):                                      # part(h >> k) of many
            return (h >> k & 1023) / 1024.0

        def seeds(n, make):
            return np.array([mix(make(i) & 0xFFFFFFFF) for i in range(n)], np.int64), np.arange(n, dtype=float)

        def faces(q, r, spin, u, v, size, f, a, white=False):
            """Squares that look at the camera."""
            n = len(q)
            sn, cs = np.sin(spin) * r, np.cos(spin) * r
            out = np.zeros((n, 4, 9), np.float32)
            for c, (x, y) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
                out[:, c, :3] = q + right * (x * cs - y * sn)[:, None] + up * (x * sn + y * cs)[:, None]
                out[:, c, 3] = (u + 2 + (size - 4 if x > 0 else 0)) / 512.0
                out[:, c, 4] = (v + 2 + (0 if y > 0 else size - 4)) / 512.0
            col = np.ones(3) if white else self.tint
            out[..., 5:8] = np.minimum(1.0, col * np.broadcast_to(np.asarray(f, float), (n,))[:, None])[:, None]
            out[..., 8] = np.clip(np.broadcast_to(a, (n,)), 0, 1)[:, None]
            return out

        def near(q):
            return np.clip((np.linalg.norm(q - cam, axis=1) - 120) / 350.0, 0, 1)
        def seen(q):
            return np.clip((far - np.linalg.norm(q - cam, axis=1)) / (far * 0.15), 0, 1)
        out = []
        h, i = seeds(12, lambda i: self.seed + i * 131)    # the cloud it hangs from
        x, z = bent(1.0)
        r, a = wide * (1 + 3.5 * P_(h, 4)), i * 0.5236 + s * 0.5
        q = P + np.stack([x + np.cos(a) * r, tall * (0.93 + 0.1 * P_(h, 14)), z + np.sin(a) * r], 1)
        out.append(faces(q, wide * (2.2 + 1.4 * P_(h, 0)), s * 0.35 + i, 0, 256, 256, dark * 0.55, clear * seen(q) * clip(grow * 2) * 0.55))
        k = np.arange(RINGS + 1)
        H = k / RINGS
        ox, oz = bent(H)
        ox, oz = ox + P[0], oz + P[2]
        y = P[1] - 20 + tall * H * (0.45 + 0.55 * H)
        m = np.where(H > 0.72, (1 - H) / 0.28, 1.0)
        m = np.where(H < 0.16, 0.15 + H * 5.3, m)
        skin = []
        for coat in (0, 1):
            an = (np.arange(SIDES + 1) % SIDES) * 0.314159 + s * (2.1 if coat else 3.6)
            cs, sn = np.cos(an), np.sin(an)
            R = wide_at(H) * (1.3 if coat else 1.0)
            al = np.clip((grow - (1 - H)) * 4, 0, 1) * m * clear * (0.55 if coat else 0.95) * seen(np.stack([ox, y, oz], 1))
            X, Z = ox[:, None] + cs * R[:, None], oz[:, None] + sn * R[:, None]
            gx, gz = cam[0] - X, cam[2] - Z
            f = np.abs((cs * gx + sn * gz) / (np.sqrt(gx * gx + gz * gz) + 1)) * 1.6 - 0.06
            v = np.zeros((RINGS + 1, SIDES + 1, 9), np.float32)
            v[..., 0], v[..., 1], v[..., 2] = X, y[:, None], Z
            v[..., 3] = np.arange(SIDES + 1) * 512 // SIDES / 512.0
            v[..., 5:8] = np.minimum(1.0, self.tint * (dark * (0.86 + 0.2 * cs))[:, None])
            v[..., 8] = al[:, None] * np.clip(f, 0, 1)
            quads = np.stack([v[:-1, :-1], v[:-1, 1:], v[1:, :-1], v[1:, 1:]], 2).reshape(RINGS, SIDES, 4, 9)
            v0 = 4 + (np.arange(RINGS) % 5) * 49.6
            quads[..., :2, 4] = v0.astype(int)[:, None, None] / 512.0
            quads[..., 2:, 4] = (v0 + 49.6).astype(int)[:, None, None] / 512.0
            ex, ez = cam[0] - ox[:-1], cam[2] - oz[:-1]
            front = cs[:-1] * ex[:, None] + sn[:-1] * ez[:, None] > 0
            back = quads[~front]
            back[..., 5:8] = np.minimum(1.0, self.tint * (dark * 0.7 * (0.86 + 0.2 * np.stack([cs[:-1], cs[1:], cs[:-1], cs[1:]], 1)))[..., None])[np.nonzero(~front)[1]]
            skin += [back, quads[front]]
        out += skin
        h, i = seeds(64, lambda i: self.seed ^ (i * 7919))      # the dust at its foot
        r, f = wide * (0.2 + 2.0 * P_(h, 3)), P_(h, 13)
        a = f * TAU + s * (3.2 - r / wide * 0.8)
        f = (s * (0.35 + 0.3 * f) + P_(h, 20)) % 1.0
        q = P + np.stack([np.cos(a) * r, wide * (0.15 + 1.3 * f), np.sin(a) * r], 1)
        out.append(faces(q, wide * (0.55 + 0.75 * f), s * np.where(h & 1, 0.9, -0.9) + i, 0, 256, 256, dark * 0.9,
                         clear * near(q) * clip(grow * 2 - 1) * 0.6 * np.clip(f * 5, 0, 1) * (1 - f)))
        h, i = seeds(40, lambda i: self.seed ^ (i * 3571))      # and torn off its sides
        f = (s * (0.05 + 0.05 * P_(h, 3)) + P_(h, 11)) % 1.0
        x, z = bent(f)
        r = wide_at(f) * 1.02
        a = P_(h, 0) * TAU + s * (3.0 - f)
        q = P + np.stack([x + np.cos(a) * r, tall * f * (0.45 + 0.55 * f), z + np.sin(a) * r], 1)
        out.append(faces(q, wide * 0.35 + r * 0.55, s * 0.8 + i, 0, 256, 256, dark * (0.75 + 0.25 * np.cos(a)),
                         clear * near(q) * seen(q) * np.clip((grow - (1 - f)) * 4, 0, 1) * np.clip(f * 8, 0, 1) * np.clip((1 - f) * 5, 0, 1) * 0.42))
        h, i = seeds(46, lambda i: self.seed ^ (i * 104729))    # what it carries
        f = (s * (0.10 + 0.12 * P_(h, 3)) + P_(h, 11)) % 1.0
        x, z = bent(f * 0.7)
        r = wide_at(f * 0.7) * (1.0 + 0.5 * P_(h, 17)) + 60
        a = P_(h, 0) * TAU + s * (3.4 - f * 1.6)
        q = P + np.stack([x + np.cos(a) * r, 30 + tall * f * 0.5, z + np.sin(a) * r], 1)
        c = h >> 5 & 15
        out.append(faces(q, (16 + 44 * P_(h, 9) ** 2) * (0.6 + wide / 900.0), s * (3 + (h & 3)) + i, 256 + (c & 3) * 64, 256 + (c >> 2) * 64, 64, 0.8,
                         clear * clip(grow * 2 - 1) * np.clip(f * 8, 0, 1) * np.clip((1 - f) * 5, 0, 1), white=True))
        return [np.ascontiguousarray(q) for q in out if len(q)]
