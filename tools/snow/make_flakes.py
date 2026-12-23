"""Draws vtoy/assets/flakes.tex: four snow crystals (512 x 512, 2 x 2), white with a soft glow, for tools/snow/flakes.c.
Needs OpenCV (only to make the picture again)."""
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from vtoy.tex import Texture  # noqa: E402

N, SS = 256, 4
# one arm of each: (width of the arm, its length, [(where, length, width) of the pairs of branches], plate, end)
KINDS = [(0.075, 0.92, [(0.34, 0.20, 0.055), (0.52, 0.27, 0.055), (0.70, 0.17, 0.05)], 0.17, 0.0),
         (0.085, 0.90, [(0.45, 0.33, 0.065), (0.72, 0.20, 0.06)], 0.24, 0.0),
         (0.10, 0.84, [(0.58, 0.20, 0.08)], 0.33, 0.12),
         (0.07, 0.93, [(0.26, 0.13, 0.05), (0.40, 0.21, 0.05), (0.54, 0.25, 0.05), (0.68, 0.19, 0.05), (0.81, 0.11, 0.045)], 0.13, 0.0)]


def crystal(kind):
    n = N * SS
    im = np.zeros((n, n), np.uint8)
    c, R = n / 2.0, n / 2.0 * 0.94
    w0, length, branches, plate, end = kind

    def line(a, b, w):
        f = 16
        p = [tuple(int(round((c + v * R) * f)) for v in q) for q in (a, b)]
        cv2.line(im, p[0], p[1], 255, max(1, int(round(w * R))), cv2.LINE_AA, 4)
    hexagon = lambda r, at=(0, 0), turn=0.0: cv2.fillPoly(im, [np.array(                                   # noqa: E731
        [[(c + (at[0] + r * np.cos(turn + k * np.pi / 3)) * R) * 16, (c + (at[1] + r * np.sin(turn + k * np.pi / 3)) * R) * 16]
         for k in range(6)]).round().astype(np.int32)], 255, cv2.LINE_AA, 4)
    for k in range(6):
        a = k * np.pi / 3 + np.pi / 6
        d = np.array([np.cos(a), np.sin(a)])
        line((0, 0), d * length, w0)
        for at, ln, w in branches:
            for s in (1, -1):
                e = np.array([np.cos(a + s * np.pi / 3), np.sin(a + s * np.pi / 3)])
                line(d * at, d * at + e * ln, w)
        if end:
            hexagon(end, d * (length - end * 0.4), np.pi / 6)
    hexagon(plate, turn=np.pi / 6)
    im = cv2.resize(im, (N, N), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    yy, xx = np.mgrid[0:N, 0:N]
    r = np.hypot(xx - N / 2 + 0.5, yy - N / 2 + 0.5) / (N / 2)
    glow = cv2.GaussianBlur(im, (0, 0), N * 0.045) * 0.75 + 0.30 * np.clip(1 - r / 0.8, 0, 1)      # reads far away too
    a = np.maximum(im, np.clip(glow, 0, 0.75)) * np.clip((0.99 - r) / 0.06, 0, 1)
    light = 0.86 + 0.14 * im
    rgba = np.zeros((N, N, 4), np.uint8)
    for ch, v in enumerate((240, 247, 255)):
        rgba[..., ch] = np.clip(v * light + (1 - light) * 40, 0, 255)
    rgba[..., 3] = np.clip(a * 255, 0, 255)
    return rgba


def main():
    q = [crystal(k) for k in KINDS]
    rgba = np.vstack([np.hstack(q[:2]), np.hstack(q[2:])])
    dst = os.path.join(HERE, "..", "..", "vtoy", "assets", "flakes.tex")
    Texture.from_rgba(rgba, None, mipmaps=False).save(dst)        # (one level: the game makes the smaller ones)
    return rgba


if __name__ == "__main__":
    import PIL.Image
    a = main().astype(np.float32)
    if len(sys.argv) > 1:
        al = a[..., 3:] / 255
        PIL.Image.fromarray((a[..., :3] * al + np.array([110, 112, 120]) * (1 - al)).astype(np.uint8)).resize((1024, 1024)).save(sys.argv[1])
