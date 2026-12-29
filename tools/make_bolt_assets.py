"""Makes the lightning's picture and sounds (vtoy/assets/vtoy_rayo.tex, vtoy/assets/sounds/vtoy_rayo_*.ogg), all drawn and computed
here (needs numpy and ffmpeg with libvorbis; the editor only copies them).  The places of the picture: tools/bolt/bolt.c."""
import os
import subprocess
import sys
import tempfile

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from vtoy import audio, weather_sounds  # noqa: E402
from vtoy.tex import Texture  # noqa: E402

N = 512
rng = np.random.default_rng(5)


def noise(n, e, seed):
    r = np.random.default_rng(seed)
    fy, fx = np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n), indexing="ij")
    a = np.real(np.fft.ifft2(np.fft.fft2(r.standard_normal((n, n))) / np.maximum(np.hypot(fx, fy), 1.0 / n) ** e))
    return (a - a.min()) / np.ptp(a)


def picture():
    a = np.zeros((N, N, 4), float)
    # the bolt across: a white core, blue round it
    y = np.abs((np.arange(128) + 0.5) / 64 - 1)
    core, glow = np.exp(-(y / 0.075) ** 2), np.exp(-(y / 0.30) ** 1.5) * np.clip((1 - y) / 0.2, 0, 1)
    for c, (v, w) in enumerate(((255, 105), (255, 145), (255, 255))):
        a[:128, :256, c] = (np.minimum(1, core * 1.5) * v + (1 - np.minimum(1, core * 1.5)) * w)[:, None]
    a[:128, :256, 3] = 255 * np.clip(core + 0.42 * glow, 0, 1)[:, None]
    # a round glow
    yy, xx = np.mgrid[0:256, 0:256]
    r = np.hypot(xx - 127.5, yy - 127.5) / 127.5
    g = np.clip(0.75 * np.exp(-(r / 0.16) ** 2) + 0.55 * np.exp(-(r / 0.42) ** 1.4), 0, 1) * np.clip((1 - r) / 0.25, 0, 1)
    a[:256, 256:, :3] = 255
    a[:256, 256:, 3] = 255 * g
    # the burnt mark: a black middle, soot thrown outwards in streaks, forked burns
    n = 256
    yy, xx = np.mgrid[0:n, 0:n]
    dx, dy = (xx - 127.5) / 127.5, (yy - 127.5) / 127.5
    r, th = np.hypot(dx, dy), np.arctan2(dy, dx)
    k = np.random.default_rng(12)
    ray = np.zeros(720)
    for _ in range(46):
        ray = np.maximum(ray, k.uniform(0.25, 1) * np.exp(-(((np.arange(720) - k.integers(720) + 360) % 720 - 360) / k.uniform(3, 14)) ** 2))
    ray = ray[((th + np.pi) / (2 * np.pi) * 719).astype(int)]
    cloud, fine = noise(n, 1.8, 3), noise(n, 1.0, 4)
    reach = 0.30 + 0.12 * cloud + 0.42 * ray
    soot = np.clip(1.25 * (1 - r / np.maximum(reach, 0.05)), 0, 1) ** 0.8 * (0.62 + 0.5 * fine)
    hole = np.exp(-(r / (0.15 + 0.05 * cloud)) ** 4)
    forks = np.zeros((n, n))

    def go(x, y, d, w, left):
        while left > 0 and 3 < x < n - 4 and 3 < y < n - 4:
            d += k.normal(0, 0.30)
            x, y, left = x + np.cos(d) * 1.5, y + np.sin(d) * 1.5, left - 1.5
            x0, y0 = int(x), int(y)
            s = np.s_[max(0, y0 - 5):y0 + 6, max(0, x0 - 5):x0 + 6]
            forks[s] = np.maximum(forks[s], np.exp(-((xx[s] - x) ** 2 + (yy[s] - y) ** 2) / (w * w)) * min(1, left / 25))
            if k.random() < 0.05 and w > 0.8:
                go(x, y, d + k.choice((-1, 1)) * k.uniform(0.4, 1.0), w * 0.72, left * 0.6)
    for q in range(9):
        go(127.5, 127.5, q * 2 * np.pi / 9 + k.normal(0, 0.2), 2.3, k.uniform(60, 118))
    al = np.clip(0.86 * soot + hole + 0.8 * forks, 0, 0.94) * np.clip((1 - r) / 0.08, 0, 1)
    tone = 14 + 26 * fine * (1 - hole)
    for c, f in enumerate((1.05, 0.95, 0.85)):
        a[256:, :256, c] = tone * f
    a[256:, :256, 3] = 255 * al
    # its embers: the forks and the middle, red hot
    half = lambda v: v.reshape(128, 2, 128, 2).mean((1, 3))                                   # noqa: E731
    e = np.clip(half(forks) * 1.1 * np.exp(-(half(r) / 0.55) ** 2) + 0.75 * half(np.exp(-(r / 0.17) ** 2) * (0.45 + fine)), 0, 1)
    a[128:256, :128, 0], a[128:256, :128, 1], a[128:256, :128, 2] = 255, 70 + 170 * e ** 1.5, 18 + 150 * e ** 3
    a[128:256, :128, 3] = 255 * e
    # a spark
    yy, xx = np.mgrid[0:128, 0:128]
    r = np.hypot(xx - 63.5, yy - 63.5) / 63.5
    a[128:256, 128:256, :3] = 255
    a[128:256, 128:256, 3] = 255 * np.clip(np.exp(-(r / 0.22) ** 2) + 0.35 * np.exp(-(r / 0.5) ** 2), 0, 1) * np.clip((1 - r) / 0.2, 0, 1)
    # smoke
    yy, xx = np.mgrid[0:n, 0:n]
    r = np.hypot(xx - 127.5, yy - 127.5) / 127.5
    s = np.clip(1.15 - (r + 0.45 * (noise(n, 1.9, 8) - 0.5)) / 0.82, 0, 1) ** 1.3 * (0.45 + 0.75 * noise(n, 1.6, 9)) * np.clip((1 - r) / 0.1, 0, 1)
    a[256:, 256:, :3] = (190 + 65 * noise(n, 1.7, 10))[..., None]
    a[256:, 256:, 3] = 255 * np.clip(s, 0, 1)
    return np.clip(a, 0, 255).astype(np.uint8)


def warning(rate=44100):
    """1.2 s of electricity on the floor: crackles that come closer and closer together, over a hum that goes up."""
    n = int(1.2 * rate)
    t = np.arange(n) / rate
    k = np.random.default_rng(21)
    out = np.zeros(n)
    at = 0.02
    while at < 1.05:
        i, m = int(at * rate), int(k.uniform(0.0015, 0.009) * rate)
        burst = k.standard_normal(m) * np.exp(-np.arange(m) / (m * 0.25)) * k.uniform(0.3, 1) * (0.35 + 0.65 * at)
        out[i:i + m] += burst[:max(0, n - i)]
        at += k.exponential(0.045 * (1.25 - at) + 0.004)
    f = np.fft.rfftfreq(n, 1 / rate)
    w = np.fft.rfft(out)
    out = np.fft.irfft(w * np.clip(f / 1500, 0, 1), n)
    out /= np.abs(out).max()
    buzz = np.sign(np.sin(2 * np.pi * (100 * t + 25 * t ** 2))) * 0.5 + 0.5 * k.standard_normal(n) * (np.sin(2 * np.pi * 100 * t) > 0.6)
    b = np.fft.rfft(buzz)
    buzz = np.fft.irfft(b * np.exp(-((f - 2600) / 2200) ** 2), n)
    buzz /= np.abs(buzz).max()
    v = 0.85 * out + 0.38 * buzz * (t / 1.0) ** 1.6
    return v * np.clip((1.18 - t) / 0.08, 0, 1) * 0.8


def crack(rate=44100):
    """The bolt right here: a snap, the boom, and its rumble going away (3.6 s)."""
    v = np.asarray(weather_sounds.thunder_wave("dry_1", 33)).mean(1)
    n = len(v)
    t = np.arange(n) / rate
    k = np.random.default_rng(4)
    i = int(np.argmax(np.abs(v) > 0.2 * np.abs(v).max()))
    v = np.roll(v, -max(0, i - 40))
    v[-i or n:] = 0
    snap = np.r_[k.standard_normal(int(0.05 * rate)) * np.exp(-np.arange(int(0.05 * rate)) / (0.006 * rate)), np.zeros(n)][:n]
    boom = np.sin(2 * np.pi * (34 * t + 40 * (1 - np.exp(-t * 9)) / 9 * 1.6)) * np.exp(-t * 2.6) * np.clip(t / 0.004, 0, 1)
    v = v / np.abs(v).max() + 0.75 * snap / np.abs(snap).max() + 0.6 * boom
    v = np.tanh(1.7 * v)
    return v / np.abs(v).max() * 0.97 * np.clip((t[-1] - t) / 0.6, 0, 1)


if __name__ == "__main__":
    out = os.path.join(ROOT, "vtoy", "assets")
    p = picture()
    Texture.from_rgba(p, None, mipmaps=True).save(os.path.join(out, "vtoy_rayo.tex"))
    np.save("/tmp/rayo.npy", p) if "--look" in sys.argv else None
    with tempfile.TemporaryDirectory() as tmp:
        for wave, name in ((warning, "vtoy_rayo_aviso"), (crack, "vtoy_rayo_cae")):
            wav = audio.write_wav(wave(), os.path.join(tmp, name + ".wav"), 44100)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ar", "44100", "-ac", "1", "-c:a", "libvorbis", "-q:a", "5",
                            "-map_metadata", "-1", os.path.join(out, "sounds", name + ".ogg")], check=True)
