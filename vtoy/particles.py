"""Preview of particle emitters (CParticleSystem) and rain in the editor.

The motion model comes from the numbers of the 155 emitters of the shipped maps (see vtoy.modules.CParticleSystem), not from
the game's code: a particle is born inside ``radius`` of the emitter with ``velocity`` (spread by ``spread``), is pushed by
``acceleration`` and slowed by ``damping`` (per frame at ~30 fps), lives ``life`` seconds and goes from the start colour /
size to the end ones.  Good enough to see where the smoke goes, how high a fountain reaches and how big it is; the exact look
(blending, texture animation) is the game's.

Everything is a pure function of time, so the preview does not keep state: ``emit(ps, t)`` gives the particles alive at t."""
from __future__ import annotations

import math
from typing import Tuple

import numpy as np

FPS = 30.0


def _hash(j: np.ndarray, cycle: np.ndarray, k: int) -> np.ndarray:
    """Repeatable pseudo-random numbers in [0, 1) for particle j in its ``cycle``-th life."""
    v = np.sin(j * 12.9898 + cycle * 78.233 + k * 37.719) * 43758.5453
    return v - np.floor(v)


def displacement(v0: np.ndarray, acc: np.ndarray, damping: float, age: np.ndarray) -> np.ndarray:
    """Where a particle is ``age`` seconds after its birth (relative to it)."""
    age = np.asarray(age, np.float64)[:, None]
    acc = np.asarray(acc, np.float64)[None, :]
    d = float(damping)
    if d <= 0.0 or d >= 0.99999:
        return v0 * age + 0.5 * acc * age * age
    k = -math.log(d) * FPS                               # dv/dt = a - k v
    term = acc / k
    return term * age + (v0 - term) * (1.0 - np.exp(-k * age)) / k


def emit(ps, t: float, max_particles: int = 300) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Particles of emitter ``ps`` alive at time ``t``: (positions (n, 3) engine, sizes (n,), age fraction (n,) 0..1)."""
    life = max(float(ps.life), 0.05)
    n = int(min(max(float(ps.rate) * life, 1.0), max_particles))
    j = np.arange(n, dtype=np.float64)
    phase = t / life + j / n
    cycle = np.floor(phase)
    frac = phase - cycle
    age = frac * life
    r = [_hash(j, cycle, k) for k in range(6)]
    # birth place: a disc of ``radius`` around the emitter
    ang = r[0] * 2 * math.pi
    rad = np.sqrt(r[1]) * float(ps.radius)
    start = np.stack([np.cos(ang) * rad, np.zeros(n), np.sin(ang) * rad], 1)
    # start speed: the emitter's velocity turned / stretched by ``spread``
    v = np.asarray(ps.velocity, np.float64)
    speed = float(np.linalg.norm(v))
    dirn = np.stack([r[2] * 2 - 1, r[3] * 2 - 1, r[4] * 2 - 1], 1)
    dirn /= np.maximum(np.linalg.norm(dirn, axis=1, keepdims=True), 1e-6)
    v0 = v[None, :] + dirn * (float(ps.spread) * speed * r[5])[:, None]
    pos = np.asarray(ps.position, np.float64)[None, :] + start + displacement(v0, np.asarray(ps.acceleration, np.float64), ps.damping, age)
    size = float(ps.size_start) + (float(ps.size_end) - float(ps.size_start)) * frac
    return pos, size, frac


def colour_at(ps, frac: float) -> Tuple[float, float, float, float]:
    """(r, g, b, a) 0..1 of a particle at ``frac`` of its life.  Emitters whose colour is pure black (water, blood) keep the
    colours of their texture."""
    c0, c1 = np.asarray(ps.color_start, np.float64), np.asarray(ps.color_end, np.float64)
    c = (c0 + (c1 - c0) * frac) / 255.0
    if max(ps.color_start[:3]) == 0 and max(ps.color_end[:3]) == 0:
        c[:3] = 1.0
    return float(c[0]), float(c[1]), float(c[2]), float(c[3])


def billboards(pos_display: np.ndarray, size: np.ndarray, right, up) -> Tuple[np.ndarray, np.ndarray]:
    """Camera facing quads: (vertices (n*4, 8) pos3 nrm3 uv2, indices (n*6,)) for points already in display space."""
    n = len(pos_display)
    if n == 0:
        return np.zeros((0, 8), np.float32), np.zeros(0, np.uint32)
    right, up = np.asarray(right, np.float64), np.asarray(up, np.float64)
    h = (np.asarray(size, np.float64) / 2)[:, None]
    v = np.zeros((n, 4, 8), np.float32)
    for k, (sx, sy, u, w) in enumerate(((-1, 1, 0, 0), (1, 1, 1, 0), (1, -1, 1, 1), (-1, -1, 0, 1))):
        v[:, k, :3] = pos_display + right * sx * h + up * sy * h
        v[:, k, 3:6] = (0.0, 1.0, 0.0)
        v[:, k, 6:8] = (u, w)
    base = (np.arange(n, dtype=np.uint32) * 4)[:, None]
    idx = (base + np.array([0, 2, 1, 0, 3, 2], np.uint32)[None, :]).reshape(-1)
    return v.reshape(-1, 8), idx


def reach(ps, samples: int = 24) -> Tuple[np.ndarray, np.ndarray]:
    """Bounding box (lo, hi) engine of where the particles of an emitter go during their life (its 'range')."""
    pts = np.concatenate([emit(ps, t)[0] for t in np.linspace(0.0, max(float(ps.life), 0.05), samples)])
    pad = max(float(ps.size_start), float(ps.size_end)) / 2
    return pts.min(0) - pad, pts.max(0) + pad


def weather(cam_pos, right, up, t: float, count: int, speed, size: float, shape: dict, flip: float = 1.0) -> list:
    """The snow, rain or sand of the weather copies (tools/snow/flakes.c) for the editor's view: ``count`` flakes in a box of 20 x 11 x
    20 m that goes with the camera, each with its place, its sway, its size and one of the four of the picture; they turn, or
    (shape['length'] > 0: weatherlooks.shape) lie along their way.  ``speed`` cm per second (x, y, z) engine; ``flip`` -1: the view is
    mirrored along z.  -> [(alpha 0..1, vertices, indices)] as billboards(), the clouds of dust apart."""
    from .weatherlooks import BOX
    j = np.arange(count, dtype=np.float64)
    h = [_hash(j, np.zeros(count), 11 + k) for k in range(9)]
    vel = np.asarray(speed, np.float64) * [1.0, 1.0, flip]
    a = (1 + (h[3] - 0.5) * shape["var"]) * t
    sway = np.sin(np.where(h[4] < 0.5, t, t * 0.5) + h[5] * 64) * shape["sway"]
    w, tall, over = BOX
    x = (h[0] * w + vel[0] * a + sway - cam_pos[0]) % w - w / 2
    z = (h[1] * w + vel[2] * a + sway * flip - cam_pos[2]) % w - w / 2
    y = (h[2] * tall + vel[1] * a - cam_pos[1]) % tall - tall / 2 + over
    big = h[8] < shape["bign"] / 64
    r2 = (x * x + y * y + z * z) / shape["near"] ** 2 * np.where(big, 0.125, 1.0)
    fade = np.clip((0.5 - np.maximum(np.abs(x), np.abs(z)) / w) * shape["edge"], 0, 1) * np.minimum(1, r2)
    ahead = np.cross(up, right)
    if np.dot(ahead, ahead) < 0.5:
        return []
    P = np.stack([x, y, z], 1)
    d = np.abs(P @ ahead)
    out = []
    for cloud in (False, True):
        keep = (fade > 0.05) & (d > 40) & (big == cloud)
        p, n = P[keep], int(keep.sum())
        if not n:
            continue
        s = ((shape["smin"] + shape["svar"] * h[6]) * size / 2 * np.sqrt(fade))[keep] * (shape["bigs"] if cloud else 1.0)     # (it fades by its
        if shape["length"] > 0 and not cloud:                                                                    # size: the view draws them all alike)
            e = vel - p * ((p @ ahead) * (vel @ ahead) / np.maximum((p @ ahead) ** 2, 1e-6))[:, None]            # how its place on the screen moves
            sx, sy = e @ right, e @ up
            f = np.hypot(sx, sy) + 1e-3
            ln = (s * (1 + shape["length"] * np.minimum(1, f / (np.linalg.norm(vel) + 1e-3))))
            ey = -(right * (sx / f * ln)[:, None] + up * (sy / f * ln)[:, None])
            ex = right * (-sy / f * s)[:, None] + up * (sx / f * s)[:, None]
        else:
            turn = (h[7] * 6.28 + t * shape["spin"] * (h[5] - 0.5))[keep]
            c, q = (np.cos(turn) * s)[:, None], (np.sin(turn) * s)[:, None]
            ex, ey = right * c + up * q, up * c - right * q
        u0 = (h[3][keep] * 1024 % 1 > 0.5) * 0.5
        v0 = np.full(n, 0.0 if cloud else 0.5) if shape["bign"] > 0 else (h[4][keep] * 512 % 1 > 0.5) * 0.5
        v = np.zeros((n, 4, 8), np.float32)
        p = p + np.asarray(cam_pos, np.float64)
        down = shape["length"] > 0 and not cloud               # (the top of the picture ahead)
        for k, (sx, sy) in enumerate(((-1, 1), (1, 1), (1, -1), (-1, -1))):
            v[:, k, :3] = p + ex * sx + ey * sy
            v[:, k, 4] = 1.0
            if shape.get("whole"):                             # (the game's drop: one, not four in a picture)
                v[:, k, 6], v[:, k, 7] = 0.5 + 0.49 * sx, 0.5 + (0.49 if down else -0.49) * sy
            else:
                v[:, k, 6], v[:, k, 7] = u0 + 0.25 + 0.246 * sx, v0 + 0.25 + (0.246 if down else -0.246) * sy
        idx = ((np.arange(n, dtype=np.uint32) * 4)[:, None] + np.array([0, 2, 1, 0, 3, 2], np.uint32)[None]).reshape(-1)
        out.append((shape["alpha"] / 255.0 * (shape["biga"] if cloud else 1.0), v.reshape(-1, 8), idx))
    return out[::-1]


def snow(cam_pos, right, up, t: float, count: int = 8000, fall: float = 120.0, wind: float = 0.0, size: float = 8.0,
         flip: float = 1.0) -> Tuple[np.ndarray, np.ndarray]:
    """The snow alone (weather()): (vertices, indices)."""
    from . import weatherlooks as wl
    got = weather(cam_pos, right, up, t, count, wl.wind_vector(fall, wind), size, wl.shape("snow"), flip)
    return got[0][1:] if got else (np.zeros((0, 8), np.float32), np.zeros(0, np.uint32))


def rain(cam_pos, t: float, count: int = 600, radius: float = 1600.0, height: float = 1400.0, speed: float = 2600.0,
         length: float = 140.0) -> np.ndarray:
    """Falling streaks around the camera: (count, 2, 3) segments in the same space as ``cam_pos``."""
    j = np.arange(count, dtype=np.float64)
    z = np.zeros(count)
    ang = _hash(j, z, 1) * 2 * math.pi
    rad = np.sqrt(_hash(j, z, 2)) * radius
    # the streaks live in a grid fixed to the world, so they do not follow the camera when it moves
    cx = np.floor(cam_pos[0] / radius) * radius
    cz = np.floor(cam_pos[2] / radius) * radius
    x = cx + ((np.cos(ang) * rad - (cam_pos[0] - cx) + radius) % (2 * radius)) - radius + (cam_pos[0] - cx)
    zz = cz + ((np.sin(ang) * rad - (cam_pos[2] - cz) + radius) % (2 * radius)) - radius + (cam_pos[2] - cz)
    fall = (t * speed + _hash(j, z, 3) * height) % height
    y = cam_pos[1] + height / 2 - fall
    a = np.stack([x, y, zz], 1)
    b = a - [0.0, length, 0.0]
    return np.stack([a, b], 1).astype(np.float32)


def sphere_circles(centre, radius: float, segments: int = 48) -> np.ndarray:
    """Three circles (one per plane) of a sphere as (n, 2, 3) line segments - how the range of a sound / light is drawn."""
    a = np.linspace(0.0, 2 * math.pi, segments + 1)
    c, s = np.cos(a) * radius, np.sin(a) * radius
    o = np.zeros_like(c)
    out = []
    for ring in (np.stack([c, o, s], 1), np.stack([c, s, o], 1), np.stack([o, c, s], 1)):
        ring = ring + np.asarray(centre, np.float64)
        out.append(np.stack([ring[:-1], ring[1:]], 1))
    return np.concatenate(out).astype(np.float32)
