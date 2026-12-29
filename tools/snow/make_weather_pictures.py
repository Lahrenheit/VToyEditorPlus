"""Makes the pictures of the rain's drops and of the sandstorm: vtoy/assets/rain_*.tex and sand_*.tex (needs OpenCV).

A picture is four in one, 2 x 2, as the snow's (512 x 512, DXT5, one level).  tools/snow/flakes.c lays each drop and each handful
of grains along its way, the TOP of the picture ahead, and stretches it (rain: some ten times as long as wide).  The sand's
upper two are clouds of dust (they turn slowly, big), the lower two handfuls of grains.

    python3 tools/snow/make_weather_pictures.py [sheet.png]"""
import os
import sys

import cv2
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from vtoy.tex import Texture  # noqa: E402

N, SS = 256, 4
M = N * SS


def grid():
    a = (np.arange(M, dtype=np.float32) + 0.5) / M
    return np.meshgrid(a * 2 - 1, a)                       # x -1 .. 1, y 0 (ahead) .. 1 (behind)


X, Y = grid()


def small(col, al):
    """Colour (premultiplied by its alpha while it is made small) and alpha at N x N, nothing at the edges."""
    e = np.clip(np.minimum(np.minimum(X + 1, 1 - X) / 2, np.minimum(Y, 1 - Y)) * 26 - 0.6, 0, 1)
    al = np.clip(al, 0, 1) * e
    a = cv2.resize(al, (N, N), interpolation=cv2.INTER_AREA)
    c = np.stack([cv2.resize(col[..., k] * al, (N, N), interpolation=cv2.INTER_AREA) for k in range(3)], 2)
    mean = (col * al[..., None]).reshape(-1, 3).sum(0) / max(float(al.sum()), 1e-6)
    c = np.where(a[..., None] > 1e-3, c / np.maximum(a, 1e-3)[..., None], mean)
    return np.dstack([np.clip(c, 0, 255), a * 255])


def noise(rng, cells, oct_=5, fall=0.55, aspect=1.0):
    t, k, a = 0, 0, 1.0
    for o in range(oct_):
        n = max(2, int(cells * 2 ** o))
        g = rng.random((max(2, int(n * aspect)) + 3, n + 3)).astype(np.float32)
        t = t + a * cv2.resize(g, (M, M), interpolation=cv2.INTER_CUBIC)
        k += a
        a *= fall
    t = t / k
    return (t - t.min()) / np.ptp(t)


def tint(rgb, light):
    return np.asarray(rgb, np.float32)[None, None] * light[..., None]


# ------------------------------------------------------------------ rain
def streak(x0, w, top, end, head=0.05):
    """One drop drawn long by its fall: rounded ahead, thinner and fainter behind."""
    v = np.clip((Y - top) / (end - top), 0, 1)
    ww = w * np.sqrt(np.clip(v / head, 0, 1)) * (1 - 0.65 * v)
    body = np.exp(-np.abs((X - x0) / np.maximum(ww, 1e-3)) ** 2.4)
    return body * np.clip((Y - top) / 0.01, 0, 1) * np.clip((end - Y) / 0.35, 0, 1) ** 1.2, v, (X - x0) / np.maximum(ww, 1e-3)


def rain_real(rng, k):                                     # water bends the light: bright rims, a darker heart, sky at its head
    a, v, u = streak(0, 0.42, 0.05, 0.95)
    beat = 0.95 + 0.05 * np.sin(v * rng.uniform(16, 26) + rng.uniform(0, 6))      # (it shakes as it falls)
    rim = np.clip(np.abs(u), 0, 1.4)
    light = (0.62 + 0.42 * rim ** 2 + 0.55 * np.exp(-((u + 0.35) / 0.22) ** 2) * (1 - v)) * beat
    return tint((206, 218, 232), np.clip(light, 0, 1.23)), a * (0.30 + 0.38 * rim ** 1.5 + 0.30 * np.exp(-v * 7)) * (1 - 0.35 * v)


def rain_fine(rng, k):
    a, v, u = streak(0, 0.20, 0.04, 0.96, 0.02)
    return tint((222, 232, 242), 0.95 + 0.05 * u * 0), a * 0.62


def rain_glass(rng, k):                                    # a fat drop, hardly drawn long: it is seen
    cy, r = 0.36, 0.23
    tail = np.clip((Y - cy) / 0.56, 0, 1)
    w = np.where(Y < cy, np.sqrt(np.clip(1 - ((Y - cy) / r) ** 2, 0, 1)), (1 - tail) ** 1.15) * 0.46
    d = np.abs(X) / np.maximum(w, 1e-3)
    a = np.clip((1 - d) * w * 60, 0, 1) * (w > 0.01)
    up = np.clip((Y - 0.12) / 0.6, 0, 1)
    light = 0.45 + 0.35 * up + 0.35 * d ** 3
    hl = np.exp(-(((X + 0.16) / 0.07) ** 2 + ((Y - 0.27) / 0.05) ** 2)) + 0.45 * np.exp(-(((X - 0.18) / 0.05) ** 2 + ((Y - 0.46) / 0.10) ** 2))
    col = tint((186, 206, 226), light)
    return col + 150 * hl[..., None], np.clip(a * (0.34 + 0.45 * d ** 2.5) + hl * a * 0.9, 0, 1)


def rain_heavy(rng, k):                                    # some drops together, one near
    al, light = np.zeros_like(X), np.zeros_like(X)
    for i in range(4):
        big = i == 0
        a, v, u = streak(rng.uniform(-0.25, 0.25) if big else rng.uniform(-0.75, 0.75), 0.15 if big else rng.uniform(0.05, 0.09),
                         rng.uniform(0.04, 0.12) if big else rng.uniform(0.05, 0.45), 0.95 if big else rng.uniform(0.7, 0.96), 0.03)
        a = a * (0.8 if big else 0.5)
        light = np.maximum(light, a * (0.75 + 0.35 * np.clip(np.abs(u), 0, 1) ** 2))
        al = 1 - (1 - al) * (1 - a)
    return tint((206, 217, 230), np.clip(light / np.maximum(al, 0.05), 0.6, 1.15)), al


def rain_mist(rng, k):                                     # a veil: many far drops and the spray between them
    al = np.zeros_like(X)
    for _ in range(16):
        a, v, u = streak(rng.uniform(-0.8, 0.8), rng.uniform(0.012, 0.03), rng.uniform(0.04, 0.55), rng.uniform(0.5, 0.97), 0.02)
        al = 1 - (1 - al) * (1 - a * rng.uniform(0.25, 0.6))
    veil = np.clip(1 - X ** 2, 0, 1) * np.sin(np.pi * np.clip(Y, 0, 1)) * noise(rng, 5, 4, aspect=0.2) * 0.20
    return tint((208, 218, 230), 0.92 + 0 * X), 1 - (1 - al) * (1 - veil)


def rain_hail(rng, k):                                     # a grain of ice: white, lumpy, clear round the edge
    ang, r = np.arctan2(Y - 0.5, X / 2), np.hypot(X / 2, Y - 0.5)
    edge = 0.33 + sum(rng.uniform(0.004, 0.016) * np.sin(n * ang + rng.uniform(0, 6)) for n in (2, 3, 5, 7))
    d = r / edge
    nz = np.sqrt(np.clip(1 - d ** 2, 0, 1))
    li = np.clip(-(X / 2 / edge) * 0.45 - ((Y - 0.5) / edge) * 0.55 + nz * 0.7, 0, 1)
    milk = noise(rng, 5, 5)
    light = 0.50 + 0.42 * li + 0.16 * (milk - 0.5)
    hl = np.exp(-(((X / 2 + 0.11) / 0.035) ** 2 + ((Y - 0.38) / 0.03) ** 2))
    return tint((232, 240, 248), light) + 90 * hl[..., None], np.clip((edge - r) * 45, 0, 1) * np.clip(0.55 + 0.45 * nz + 0.2 * (milk - 0.5), 0, 1)


# ------------------------------------------------------------------ sand
def cloud(rng, tone, dark, strength=1.0):
    """A cloud of dust: torn, thicker in the middle, no edge anywhere."""
    wx, wy = noise(rng, 2, 3) - 0.5, noise(rng, 2, 3) - 0.5
    U, V = ((X + 1) / 2 * M + wx * M * 0.16).astype(np.float32), (Y * M + wy * M * 0.16).astype(np.float32)
    bend = lambda q: cv2.remap(q, U, V, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)  # noqa: E731
    n, big = bend(noise(rng, 5, 7, 0.62)), bend(noise(rng, 2.4, 3, 0.5))
    r = np.hypot(X + (big - 0.5) * 0.5, Y * 2 - 1 + (bend(noise(rng, 2.4, 3, 0.5)) - 0.5) * 0.5)
    body = np.clip(1 - np.hypot(X, Y * 2 - 1), 0, 1) ** 0.6 * np.clip(1.08 - r, 0, 1)
    al = body * np.clip(0.25 + 1.5 * n * (0.45 + 0.75 * big), 0, 1.3)
    al = np.clip(al * 1.25, 0, 1) ** 1.15
    light = 0.93 + 0.20 * (n - 0.5) + 0.12 * (0.5 - Y)
    mix = np.clip(big * 0.6 + n * 0.5, 0, 1)[..., None]
    col = (np.asarray(tone, np.float32) * mix + np.asarray(dark, np.float32) * (1 - mix)) * light[..., None]
    return col, al * 0.9 * strength


def grains(rng, tones, many=150, size=(0.0022, 0.0075), long=(1.5, 6.0), veil=0.16, extra=None):
    """A handful of grains the wind carries, each drawn a little long, over a wisp of dust."""
    col = np.zeros((M, M, 3), np.float32)
    al = np.zeros((M, M), np.float32)
    tones = np.asarray(tones, np.float32)
    wisp = np.clip(1 - X ** 2, 0, 1) * np.sin(np.pi * np.clip(Y, 0, 1)) * noise(rng, 5, 5, aspect=0.35) ** 1.6 * veil * 2
    col[:] = tones.mean(0)
    al = np.maximum(al, wisp)
    for _ in range(many):
        s = rng.uniform(*size) * (1 + rng.pareto(3.0) * 0.8)
        s = min(s, size[1] * 2.0)
        ln = s * rng.uniform(*long)
        x, y = rng.uniform(-0.86, 0.86), rng.uniform(0.07, 0.93)
        q = ((X - x + 0.25 * (Y - y) * rng.uniform(-1, 1)) / (2 * s)) ** 2 + ((Y - y) / (2 * ln)) ** 2
        a = np.clip((1 - np.sqrt(q)) * 3.0, 0, 1) * rng.uniform(0.45, 1.0)
        t = tones[rng.integers(len(tones))] * rng.uniform(0.72, 1.18)
        col = col * (1 - a[..., None]) + t * a[..., None]
        al = 1 - (1 - al) * (1 - a)
    if extra:
        col, al = extra(rng, col, al)
    return np.clip(col, 0, 255), al


def straws(rng, col, al):                                  # dry straws, bits of leaf
    im = np.dstack([col, al * 255]).astype(np.float32).copy()
    for _ in range(7):
        x, y, t, ln = rng.uniform(0.18, 0.82) * M, rng.uniform(0.18, 0.82) * M, rng.normal(1.57, 0.5), rng.uniform(0.07, 0.17) * M
        c = np.array([(196, 168, 104), (168, 136, 78), (214, 190, 132), (140, 108, 62)][rng.integers(4)], float)
        u = np.linspace(-1, 1, 12)
        bend = rng.uniform(-0.18, 0.18) * ln
        p = np.stack([x + np.cos(t) * u * ln - np.sin(t) * bend * u ** 2, y + np.sin(t) * u * ln + np.cos(t) * bend * u ** 2], 1)
        cv2.polylines(im, [np.round(p * 16).astype(np.int32)], False, (*c, 245.0), int(rng.integers(6, 13)), cv2.LINE_AA, 4)
    for _ in range(3):
        x, y, t, s = rng.uniform(0.2, 0.8) * M, rng.uniform(0.2, 0.8) * M, rng.uniform(0, 6.28), rng.uniform(0.028, 0.05) * M
        u = np.linspace(0, 1, 16)
        w = np.sin(np.pi * u) ** 0.8 * 0.45
        e = np.concatenate([np.stack([u - .5, w], 1), np.stack([u - .5, -w], 1)[::-1]]) * 2 * s
        R = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
        c = np.array([(150, 104, 52), (120, 84, 44), (176, 132, 70)][rng.integers(3)], float)
        cv2.fillPoly(im, [np.round((e @ R.T + (x, y)) * 16).astype(np.int32)], (*c, 250.0), cv2.LINE_AA, 4)
        a, b = (np.array([-.5, 0]) * 2 * s) @ R.T + (x, y), (np.array([.5, 0]) * 2 * s) @ R.T + (x, y)
        cv2.line(im, tuple(np.round(a * 16).astype(int).tolist()), tuple(np.round(b * 16).astype(int).tolist()), (*(c * 0.7), 250.0), 4, cv2.LINE_AA, 4)
    return im[..., :3], im[..., 3] / 255.0


SANDS = {
    "earth": ((150, 116, 80), (112, 84, 58), ((128, 94, 62), (98, 70, 46), (160, 126, 88), (74, 54, 38)), {}),
    "desert": ((214, 178, 122), (182, 144, 94), ((222, 190, 138), (198, 158, 104), (236, 210, 164), (160, 122, 78)), {}),
    "red": ((186, 104, 66), (142, 74, 48), ((176, 92, 56), (142, 70, 44), (206, 126, 84), (104, 52, 36)), {}),
    "dust": ((206, 194, 174), (172, 160, 142), ((214, 204, 186), (184, 172, 152), (158, 146, 128)), {"many": 70, "size": (0.0018, 0.005), "veil": 0.34}),
    "straw": ((186, 156, 108), (146, 118, 80), ((178, 146, 98), (140, 110, 72), (206, 178, 126)), {"many": 90, "extra": straws}),
    "ash": ((120, 118, 116), (78, 76, 76), ((96, 94, 92), (62, 60, 60), (150, 148, 146), (40, 38, 38)), {"long": (1.0, 2.6), "many": 120, "size": (0.003, 0.009)}),
}
RAINS = {"real": rain_real, "fine": rain_fine, "heavy": rain_heavy, "glass": rain_glass, "mist": rain_mist, "hail": rain_hail}


def pictures():
    for i, (name, fn) in enumerate(RAINS.items()):
        rng = np.random.default_rng(300 + i)
        yield "rain_" + name, [small(*fn(rng, k)) for k in range(4)]
    for i, (name, (tone, dark, tones, more)) in enumerate(SANDS.items()):
        rng = np.random.default_rng(400 + i)
        yield "sand_" + name, [small(*cloud(rng, tone, dark)) for _ in range(2)] + [small(*grains(rng, tones, **more)) for _ in range(2)]


if __name__ == "__main__":
    rows = []
    for name, c in pictures():
        rgba = np.vstack([np.hstack(c[:2]), np.hstack(c[2:])]).astype(np.uint8)
        t = Texture.from_rgba(rgba, None, mipmaps=False)
        t.save(os.path.join(ROOT, "vtoy", "assets", name + ".tex"))
        d = np.asarray(t.decode(), np.float32)
        a = d[..., 3:] / 255
        rows.append((name, (d[..., :3] * a + np.array([70, 84, 104.0]) * (1 - a)).astype(np.uint8)))
        print(name, os.path.getsize(os.path.join(ROOT, "vtoy", "assets", name + ".tex")))
    if len(sys.argv) > 1:
        im = np.vstack([np.hstack([p for _n, p in rows[k:k + 6]]) for k in (0, 6)])
        cv2.imwrite(sys.argv[1], cv2.resize(im, None, fx=0.6, fy=0.6, interpolation=cv2.INTER_AREA)[..., ::-1])
