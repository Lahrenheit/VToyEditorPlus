"""Draws the snow that looks as filmed, vtoy/assets/flakes_*.tex (512 x 512, 2 x 2 flakes, as flakes.tex): what falls is hardly ever
one perfect crystal but a clump of dozens of small, broken ones, each tilted its own way, that lets some light through.
Needs OpenCV (only to make the pictures again)."""
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), HERE]
from make_flakes import KINDS, N  # noqa: E402
from vtoy.tex import Texture  # noqa: E402

SS = 4
M = N * SS


def one(rng, size=360):
    """A small crystal seen from the front, thin and with arms missing or broken: coverage 0 .. 1."""
    im = np.zeros((size, size), np.float32)
    w0, length, branches, plate, _end = KINDS[rng.integers(len(KINDS))]
    c, R = size / 2.0, size / 2.0 * 0.94

    def line(a, b, w, v):
        lay = np.zeros((size, size), np.uint8)
        p = [tuple(int(round((c + q * R) * 16)) for q in e) for e in (a, b)]
        cv2.line(lay, p[0], p[1], 255, max(1, int(round(w * R))), cv2.LINE_AA, 4)
        np.maximum(im, lay.astype(np.float32) / 255 * v, out=im)
    for k in range(6):
        if rng.random() < 0.13:
            continue
        a = k * np.pi / 3 + rng.normal(0, 0.03)
        d = np.array([np.cos(a), np.sin(a)])
        end = length * (1.0 if rng.random() < 0.7 else rng.uniform(0.4, 0.85))
        v = rng.uniform(0.75, 1.0)
        line((0, 0), d * end, w0 * 0.8, v)
        for at, ln, w in branches:
            if at > end:
                continue
            for s in (1, -1):
                if rng.random() < 0.15:
                    continue
                e = np.array([np.cos(a + s * np.pi / 3), np.sin(a + s * np.pi / 3)])
                line(d * at, d * at + e * ln * rng.uniform(0.6, 1.1), w * 0.75, v * rng.uniform(0.7, 1))
    hexagon = np.array([[(c + plate * 0.8 * np.cos(k * np.pi / 3) * R) * 16, (c + plate * 0.8 * np.sin(k * np.pi / 3) * R) * 16] for k in range(6)])
    lay = np.zeros((size, size), np.uint8)
    cv2.fillPoly(lay, [hexagon.round().astype(np.int32)], 255, cv2.LINE_AA, 4)
    return np.maximum(im, lay.astype(np.float32) / 255 * 0.8)


def clump(seed, count, reach, crystal=(0.17, 0.30), veil=0.62, soft=0.9, stretch=1.0):
    """``count`` crystals stuck one on another, out to ``reach`` of the cell: rgba."""
    rng = np.random.default_rng(seed)
    through = np.ones((M, M), np.float32)                  # what light still passes
    light = np.full((M, M), 0.9, np.float32)
    stock = [one(rng) for _ in range(12)]
    at, rad = [np.zeros(2)], [rng.uniform(*crystal) * reach]
    while len(at) < count:                                 # each one catches on another, near its edge
        k = rng.integers(len(at))
        a = rng.uniform(0, 2 * np.pi)
        r = rng.uniform(*crystal) * reach
        p = at[k] + np.array([np.cos(a), np.sin(a) * stretch]) * (rad[k] + r) * rng.uniform(0.35, 0.75)
        if np.hypot(*p) + r > reach * rng.uniform(0.75, 1.0):
            continue
        at.append(p)
        rad.append(r)
    mid = np.mean(at, 0)
    for p, r in sorted(zip(at, rad), key=lambda q: rng.random()):
        src = stock[rng.integers(len(stock))]
        n = src.shape[0]
        t, u, tilt = rng.uniform(0, 2 * np.pi), rng.uniform(0, 2 * np.pi), np.cos(rng.uniform(0, 1.25))
        rot = lambda x: np.array([[np.cos(x), -np.sin(x)], [np.sin(x), np.cos(x)]])                      # noqa: E731
        A = rot(u) @ np.diag([1.0, max(0.22, tilt)]) @ rot(t) * (r * M / n)
        c = (p - mid) * M / 2 + M / 2
        lay = cv2.warpAffine(src, np.c_[A, c - A @ [n / 2, n / 2]].astype(np.float32), (M, M), flags=cv2.INTER_AREA)
        far = rng.random()                                 # (deeper in the clump: a little blurred and greyer)
        if far > 0.5:
            lay = cv2.GaussianBlur(lay, (0, 0), SS * (0.5 + 1.6 * (far - 0.5)))
        a = lay * veil * rng.uniform(0.7, 1.0)
        light = light * (1 - a) + a * (1.0 - 0.17 * far)
        through *= 1 - a
    al = 1 - through
    body = cv2.GaussianBlur(al, (0, 0), M * 0.020)         # the fine fuzz between the crystals
    al = np.maximum(al, np.clip(body * 1.05 - 0.05, 0, 0.8))
    al, light = (cv2.resize(cv2.GaussianBlur(x, (0, 0), SS * soft), (N, N), interpolation=cv2.INTER_AREA) for x in (al, light))
    shade = cv2.GaussianBlur(al, (0, 0), N * 0.05)         # its underside a little darker (the light comes from above)
    light = light * (1 - 0.13 * np.clip(shade - np.roll(shade, 14, 0) * 0.98, 0, 1) * 2)
    return np.clip(al, 0, 1) ** 0.62, np.clip(light, 0, 1) ** 0.6


def grain(seed, reach, soft):
    """A small lump with no arms to be seen: powder, or a flake out of focus."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    xx, yy = (xx - N / 2 + 0.5) / (N / 2), (yy - N / 2 + 0.5) / (N / 2)
    al = np.zeros((N, N), np.float32)
    for _ in range(int(rng.integers(5, 10))):
        p, r = rng.normal(0, 0.30, 2) * reach, rng.uniform(0.35, 0.65) * reach
        q = rng.uniform(0.7, 1.0)
        a = rng.uniform(0, np.pi)
        u, v = (xx - p[0]) * np.cos(a) + (yy - p[1]) * np.sin(a), (yy - p[1]) * np.cos(a) - (xx - p[0]) * np.sin(a)
        al = 1 - (1 - al) * (1 - 0.75 * np.clip(1.25 - np.hypot(u, v / q) / r, 0, 1))
    rough = cv2.GaussianBlur(rng.standard_normal((N, N)).astype(np.float32), (0, 0), N * 0.022)
    al = np.clip(al * (1 + 0.28 * rough / rough.std() * (1 - soft)), 0, 1)
    al = cv2.GaussianBlur(al, (0, 0), N * (0.012 + 0.075 * soft))
    return al, 0.95 - 0.07 * np.clip(yy / reach, -1, 1) * (1 - soft)


def fill(al, light, size):
    """The flake in the middle of its cell, reaching ``size`` of the way to the edge."""
    yy, xx = np.nonzero(al > 0.06)
    c = np.array([(xx.min() + xx.max()) / 2, (yy.min() + yy.max()) / 2])
    k = size * N / 2 / np.hypot(xx - c[0], yy - c[1]).max()
    A = np.array([[k, 0, N / 2 - k * c[0]], [0, k, N / 2 - k * c[1]]], np.float32)
    return cv2.warpAffine(al.astype(np.float32), A, (N, N), flags=cv2.INTER_CUBIC), \
        cv2.warpAffine(light.astype(np.float32), A, (N, N), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def cell(al, light, size):
    al, light = fill(al, light, size)
    yy, xx = np.mgrid[0:N, 0:N]
    r = np.hypot(xx - N / 2 + 0.5, yy - N / 2 + 0.5) / (N / 2)
    al = np.clip(al, 0, 1) * np.clip((0.98 - r) / 0.08, 0, 1)
    out = np.zeros((N, N, 4), np.uint8)
    for ch, tint in enumerate((0.985, 0.992, 1.0)):
        out[..., ch] = np.clip(255 * light * tint, 0, 255)
    out[..., 3] = np.clip(al * 255, 0, 255)
    return out


SETS = {
    "real": [lambda: clump(3, 16, 0.80, (0.24, 0.40)), lambda: clump(14, 26, 0.88), lambda: clump(8, 9, 0.62, (0.34, 0.50)), lambda: clump(21, 20, 0.74, stretch=0.6)],
    "big": [lambda: clump(31, 46, 0.97, (0.13, 0.25)), lambda: clump(35, 58, 0.97, (0.12, 0.22), stretch=0.7), lambda: clump(39, 38, 0.92, (0.15, 0.27)),
            lambda: clump(44, 50, 0.95, (0.12, 0.24), stretch=1.4)],
    "fine": [lambda: grain(1, 0.46, 0.15), lambda: grain(2, 0.38, 0.15), lambda: grain(5, 0.52, 0.2), lambda: grain(9, 0.33, 0.1)],
    "soft": [lambda: grain(11, 0.72, 0.7), lambda: grain(12, 0.62, 1.0), lambda: grain(15, 0.58, 0.85), lambda: grain(18, 0.55, 0.55)],
}


SIZES = {"real": (0.80, 0.92, 0.60, 0.72), "big": (0.95, 0.90, 0.95, 0.84), "fine": (0.55, 0.42, 0.60, 0.36), "soft": (0.90, 0.78, 0.94, 0.66)}


def make(name):
    q = [cell(*f(), size) for f, size in zip(SETS[name], SIZES[name])]
    return np.vstack([np.hstack(q[:2]), np.hstack(q[2:])])


if __name__ == "__main__":
    import PIL.Image
    shots = []
    for name in SETS:
        a = make(name)
        Texture.from_rgba(a, None, mipmaps=False).save(os.path.join(HERE, "..", "..", "vtoy", "assets", f"flakes_{name}.tex"))
        al = a[..., 3:].astype(np.float32) / 255
        shots.append((a[..., :3] * al + np.array([62, 70, 84]) * (1 - al)).astype(np.uint8))
    if len(sys.argv) > 1:
        PIL.Image.fromarray(np.vstack([np.hstack(shots[:2]), np.hstack(shots[2:])])).save(sys.argv[1])
