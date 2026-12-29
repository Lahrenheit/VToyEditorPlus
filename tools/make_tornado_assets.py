"""Makes the tornado's pictures (vtoy/assets/vtoy_tornado*.tex: earth, cloud, sand, water, snow) and its sounds, one for each strength
(vtoy/assets/sounds/vtoy_tornado*.ogg), all drawn and computed
here (needs numpy and ffmpeg with libvorbis; the editor only copies them).  The places of the picture: tools/bolt/tornado.c."""
import os
import subprocess
import sys
import tempfile

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from vtoy import audio  # noqa: E402
from vtoy.tex import Texture  # noqa: E402


def noise(h, w, e, seed, sx=1.0, sy=1.0):
    """Clouds that go on from one side to the other; sx, sy: how much they are stretched."""
    r = np.random.default_rng(seed)
    fy, fx = np.meshgrid(np.fft.fftfreq(h), np.fft.fftfreq(w), indexing="ij")
    a = np.real(np.fft.ifft2(np.fft.fft2(r.standard_normal((h, w))) / np.maximum(np.hypot(fx * sx, fy * sy), 1.0 / max(h, w)) ** e))
    lo, hi = np.percentile(a, (1, 99))
    return np.clip((a - lo) / (hi - lo), 0, 1)


def skin(kind=""):
    """512 x 256: dust dragged round it, long streaks a little askew; it goes on over its four sides (the rows inside 4 .. 252)."""
    h, w = 248, 512
    long_, mid, fine = noise(h, w, 1.7, 1, 7, 1), noise(h, w, 1.35, 2, 9, 1), noise(h, w, 0.9, 3, 12, 1)
    lumps = noise(h, w, 2.0, 4, 1.6, 1)
    for a in (long_, mid, fine):                          # askew: one turn of the picture up for each four rounds
        for x in range(w):
            a[:, x] = np.roll(a[:, x], x * h // w)
    v = 0.45 * long_ + 0.35 * mid + 0.20 * fine
    al = np.clip(0.30 + 1.15 * (v - 0.28) + 0.35 * (lumps - 0.5), 0.10, 1)
    tone = np.clip(0.52 + 0.75 * (v - 0.35) + 0.35 * (lumps - 0.5), 0.2, 1)
    warm = 0.5 + 0.5 * lumps
    if kind == "nube":                                    # mist: hardly any streaks, soft
        soft = noise(h, w, 2.2, 14, 3.2, 1)
        for x in range(w):
            soft[:, x] = np.roll(soft[:, x], x * h // w)
        v = 0.62 * soft + 0.28 * long_ + 0.10 * mid
        al, tone = np.clip(0.38 + 1.0 * (v - 0.30), 0.12, 1), np.clip(0.70 + 0.50 * (v - 0.35), 0.4, 1)
    elif kind == "arena":                                 # grains drawn out in fine threads
        grain = noise(h, w, 0.35, 15, 14, 1)
        for x in range(w):
            grain[:, x] = np.roll(grain[:, x], x * h // w)
        v = 0.34 * long_ + 0.26 * fine + 0.40 * grain
        al, tone = np.clip(0.30 + 1.35 * (v - 0.33) + 0.3 * (lumps - 0.5), 0.10, 1), np.clip(0.62 + 0.80 * (v - 0.38), 0.3, 1)
    elif kind == "agua":                                  # ropes of water with foam on them, one sees through between them
        rope = np.clip((mid - 0.52) * 4.0, 0, 1) ** 1.2
        foam = np.clip((noise(h, w, 0.8, 16, 3, 1) - 0.62) * 4, 0, 1) * (0.35 + rope)
        al = np.clip(0.24 + 0.30 * long_ + 0.42 * rope + 0.55 * foam, 0, 1)
        tone = np.clip(0.50 + 0.20 * long_ + 0.25 * rope + 0.5 * foam, 0, 1)
    elif kind == "nieve":                                 # powder, clean and light
        soft = np.clip((noise(h, w, 1.0, 17, 5, 1) - 0.45) * 2.2, 0, 1)
        al, tone = np.clip(0.26 + 0.95 * (v - 0.30) + 0.30 * soft, 0.08, 1), np.clip(0.80 + 0.35 * (v - 0.35) + 0.12 * soft, 0.6, 1)
    if kind in ("nube", "agua", "nieve"):
        return np.stack([tone, tone, tone, al], -1)[np.arange(-4, 252) % h]
    p = np.stack([tone * (0.97 + 0.03 * warm), tone * 0.98, tone * (1.0 - 0.05 * warm), al], -1)
    return p[np.arange(-4, 252) % h]


def puff(kind=""):
    n = 256
    yy, xx = np.mgrid[0:n, 0:n]
    r = np.hypot(xx - 127.5, yy - 127.5) / 127.5
    a = np.clip(1.12 - (r + 0.55 * (noise(n, n, 1.9, 8) - 0.5)) / 0.80, 0, 1) ** 1.2 * (0.40 + 0.75 * noise(n, n, 1.5, 9)) * np.clip((1 - r) / 0.12, 0, 1)
    t = 0.62 + 0.38 * noise(n, n, 1.6, 10) - 0.12 * (yy / n)
    if kind == "arena":
        a = a * (0.72 + 0.56 * noise(n, n, 0.2, 18))
    elif kind == "agua":                                  # spray: drops in a haze
        k = np.random.default_rng(19)
        drops = np.zeros((n, n))
        for _ in range(520):
            x, y, w = k.uniform(24, 232), k.uniform(24, 232), k.uniform(0.6, 2.0)
            s = np.s_[int(y) - 6:int(y) + 7, int(x) - 6:int(x) + 7]
            drops[s] = np.maximum(drops[s], np.exp(-((xx[s] - x) ** 2 + (yy[s] - y) ** 2) / (w * w)) * k.uniform(0.35, 1))
        a = 0.62 * a + 0.8 * drops * np.clip((0.95 - r) / 0.35, 0, 1)
        t = 0.75 + 0.25 * drops
    elif kind == "nieve":
        t = 0.86 + 0.14 * t
        a = a * (0.8 + 0.4 * noise(n, n, 0.6, 20))
    if kind in ("nube", "agua", "nieve"):
        return np.stack([t, t, t, np.clip(a, 0, 1)], -1)
    return np.stack([t, t * 0.99, t * 0.97, np.clip(a, 0, 1)], -1)


def flying():
    """4 x 4 pictures of what it carries: leaves, twigs, planks, roof tiles, paper, a branch."""
    from PIL import Image, ImageDraw
    k = np.random.default_rng(6)
    S = 4
    out = Image.new("RGBA", (256 * S, 256 * S), (90, 80, 66, 0))
    for i in range(16):
        im = Image.new("RGBA", (64 * S, 64 * S), (90, 80, 66, 0))
        g = ImageDraw.Draw(im)
        c = 32 * S
        kind = ("leaf", "plank", "tile", "leaf", "twig", "paper", "plank", "leaf", "tile", "twig", "branch", "leaf", "plank", "paper", "leaf", "tile")[i]
        j = lambda a, b: float(k.uniform(a, b)) * S                                                   # noqa: E731
        if kind == "leaf":
            col = [(92, 84, 40), (110, 72, 36), (70, 86, 44), (128, 98, 48)][i % 4]
            L, W = j(17, 24), j(8, 12)
            t = np.linspace(0, np.pi, 24)
            up = [(c - L * np.cos(a), c - W * np.sin(a) ** 1.3) for a in t]
            dn = [(c + L * np.cos(a), c + W * np.sin(a) ** 1.3) for a in t]
            g.polygon(up + dn, fill=col + (255,))
            g.line([(c - L * 1.25, c), (c + L, c)], fill=tuple(int(v * 0.6) for v in col) + (255,), width=S)
        elif kind == "plank":
            col = [(112, 88, 62), (96, 78, 60), (124, 104, 80)][i % 3]
            L, W = j(24, 29), j(3.5, 6)
            g.polygon([(c - L, c - W), (c + L * 0.93, c - W), (c + L, c - W * 0.2), (c + L * 0.9, c + W), (c - L * 0.96, c + W)], fill=col + (255,))
            for q in (-0.35, 0.3):
                g.line([(c - L * 0.9, c + W * q), (c + L * 0.85, c + W * q)], fill=tuple(int(v * 0.72) for v in col) + (255,), width=S // 2)
        elif kind == "tile":
            col = [(142, 76, 52), (124, 66, 48), (150, 90, 64)][i % 3]
            L, W = j(13, 17), j(9, 12)
            g.polygon([(c - L, c - W), (c + L * 0.7, c - W * 0.95), (c + L, c + W * 0.1), (c + L * 0.55, c + W), (c - L * 0.92, c + W * 0.9)], fill=col + (255,))
            g.rectangle([c - L * 0.8, c + W * 0.2, c + L * 0.5, c + W * 0.5], fill=tuple(int(v * 0.75) for v in col) + (255,))
        elif kind == "paper":
            L, W = j(12, 15), j(9, 11)
            g.polygon([(c - L, c - W), (c + L * 0.8, c - W * 1.1), (c + L, c + W * 0.9), (c - L * 0.8, c + W)], fill=(196, 194, 184, 255))
            g.polygon([(c + L * 0.1, c - W), (c + L * 0.8, c - W * 1.1), (c + L, c + W * 0.9), (c + L * 0.2, c + W * 0.9)], fill=(160, 158, 150, 255))
        else:
            col = (74, 60, 44, 255)
            n = 2 if kind == "twig" else 5
            g.line([(c - 26 * S, c + j(-4, 4)), (c, c + j(-2, 2)), (c + 26 * S, c + j(-5, 5))], fill=col, width=int(S * (2 if n == 2 else 4)))
            for q in range(n):
                x = c + j(-18, 16)
                g.line([(x, c), (x + j(4, 12), c + j(6, 18) * (-1) ** q)], fill=col, width=int(S * 1.6))
        out.paste(im, ((i % 4) * 64 * S, (i // 4) * 64 * S))
    a = np.asarray(out, float).reshape(256, S, 256, S, 4)
    w = a[..., 3:] / 255
    rgb = (a[..., :3] * w).sum((1, 3)) / np.maximum(w.sum((1, 3)), 1e-6)
    al = w.mean((1, 3))
    rgb = np.where(al > 0, rgb, (90, 80, 66))
    return np.concatenate([rgb / 255, al], -1)


def splashes(snow=False):
    """4 x 4 bits of water (or lumps of snow) in the air."""
    k = np.random.default_rng(23)
    out = np.zeros((256, 256, 4))
    out[..., :3] = 1
    yy, xx = np.mgrid[0:64, 0:64]
    for i in range(16):
        a, hi = np.zeros((64, 64)), np.zeros((64, 64))
        for _ in range(int(k.integers(3, 9)) if not snow else int(k.integers(4, 8))):
            x, y = 32 + k.normal(0, 7 if not snow else 4), 32 + k.normal(0, 7 if not snow else 4)
            rx = k.uniform(2, 9) if not snow else k.uniform(5, 10)
            ry = rx * (k.uniform(0.35, 1) if not snow else k.uniform(0.75, 1))
            an = k.uniform(0, np.pi)
            u, v = (xx - x) * np.cos(an) + (yy - y) * np.sin(an), -(xx - x) * np.sin(an) + (yy - y) * np.cos(an)
            d = np.hypot(u / rx, v / ry)
            a = np.maximum(a, np.clip((1.05 - d) * 5, 0, 1) * (0.62 + 0.38 * np.clip(d, 0, 1) if not snow else 1))
            hi = np.maximum(hi, np.exp(-((u + rx * 0.35) ** 2 + (v + ry * 0.35) ** 2) / (0.09 * rx * rx + 0.3)))
        edge = np.clip((31.5 - np.maximum(abs(xx - 31.5), abs(yy - 31.5))) / 4, 0, 1)
        y0, x0 = i // 4 * 64, i % 4 * 64
        base = np.array([0.70, 0.80, 0.86]) if not snow else np.array([0.90, 0.93, 0.97])
        out[y0:y0 + 64, x0:x0 + 64, :3] = base + (1 - base) * hi[..., None]
        out[y0:y0 + 64, x0:x0 + 64, 3] = np.clip(a, 0, 1) * edge
    return out


def picture(kind=""):
    a = np.zeros((512, 512, 4))
    a[:256] = skin(kind)
    a[256:, :256] = puff(kind)
    a[256:, 256:] = splashes(kind == "nieve") if kind in ("agua", "nieve") else flying()
    if kind == "arena":                                   # what it carries, faded and dusty
        a[256:, 256:, :3] = 0.55 * a[256:, 256:, :3] + 0.45 * np.array([0.72, 0.60, 0.42])
    return np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)


# each strength: where the roar, the body and the hiss are (Hz), how loud each one is, turns in 7 seconds, howl (Hz, loudness), knocks, how much it is pressed
VOICES = {"_f1": (150, 420, 2600, 0.35, 0.55, 0.62, 16, 620, 0.30, 8, 1.0), "_f2": (100, 300, 1900, 0.65, 0.70, 0.45, 13, 450, 0.24, 20, 1.2),
          "": (62, 210, 1300, 1.00, 0.85, 0.30, 10, 330, 0.16, 38, 1.4), "_f4": (46, 150, 950, 1.25, 0.95, 0.24, 8, 240, 0.14, 60, 1.9),
          "_f5": (34, 105, 700, 1.60, 1.00, 0.20, 6, 165, 0.13, 90, 2.6),
          "_gigante": (26, 74, 520, 2.10, 1.10, 0.16, 4, 112, 0.14, 130, 3.4)}


def roar(voice="", rate=44100, secs=7.0):
    """It goes on from its end to its start: a deep roar that turns, the howl over it, gusts, what it carries hitting."""
    lo_, mid_, hi_, a_low, a_body, a_air, turns, howl, a_howl, knocks, press = VOICES[voice]
    n = int(rate * secs)
    f = np.fft.rfftfreq(n, 1 / rate)
    t = np.arange(n) / n
    off = 0 if not voice else 100 * (int(voice[-1]) if voice[-1].isdigit() else 6)        # (each its own noise)

    def band(seed, shape):
        r = np.random.default_rng(seed + off)
        v = np.fft.irfft(np.fft.rfft(r.standard_normal(n)) * shape, n)
        return v / np.abs(v).max()

    def slow(seed, top):                                   # 0 .. 1, up and down up to ``top`` times each round
        r = np.random.default_rng(seed + off)
        v = sum(np.sin(2 * np.pi * (k * t + r.random())) / k ** 0.6 for k in range(1, top))
        return (v - v.min()) / np.ptp(v)

    def round_(hz, wide):
        return np.exp(-((np.log2(np.maximum(f, 1)) - np.log2(hz)) / wide) ** 2)
    low, body, air = band(1, round_(lo_, 0.9)), band(2, round_(mid_, 1.1)), band(3, round_(hi_, 1.2))
    turn = 0.68 + 0.32 * np.sin(2 * np.pi * turns * t + 0.8 * np.sin(2 * np.pi * 2 * t))
    out = a_low * low * (0.75 + 0.25 * slow(4, 5)) + a_body * body * turn * (0.6 + 0.4 * slow(5, 7)) + a_air * air * (0.25 + 0.75 * slow(6, 12)) * turn
    for k, (m, q, amp) in enumerate(((1, 0.05, 1), (1.5, 0.045, 0.75), (2.25, 0.04, 0.44))):      # the howl: narrow bands that swell
        out += amp * a_howl * band(10 + k, np.exp(-((f - howl * m) / (howl * m * q)) ** 2)) * slow(20 + k, 6) ** 1.5
    r = np.random.default_rng(30 + off)
    for _ in range(knocks):                                # bits of wood and tiles
        i, m = int(r.integers(n)), int(r.uniform(0.01, 0.05) * rate)
        hz = r.uniform(300, 1700)
        knock = (0.6 * np.sin(2 * np.pi * hz * np.arange(m) / rate) + 0.4 * r.standard_normal(m)) * np.exp(-np.arange(m) / (m * 0.18)) * r.uniform(0.03, 0.14)
        out[(i + np.arange(m)) % n] += knock
    out = np.tanh(1.5 * out / np.abs(out).max() * press)
    return out / np.abs(out).max() * 0.95


def siren(rate=44100, secs=9.5):
    """The town's siren, far over the roofs: a motor that picks up speed, holds, slows down, and once more; two rows of holes (6 : 5) and its echo."""
    n = int(rate * secs)
    t = np.arange(n) / rate
    speed = np.interp(t, (0, 2.2, 3.6, 5.2, 6.4, 7.2, 9.5), (0.18, 0.97, 1.0, 0.62, 0.98, 1.0, 0.20))
    for _ in range(2):                                     # (a heavy wheel: no corners)
        w = np.hanning(int(rate * 0.5))
        speed = np.convolve(np.pad(speed, len(w) // 2, mode="edge"), w / w.sum(), "same")[len(w) // 2:len(w) // 2 + n]
    out = np.zeros(n)
    for top, amp in ((470.0, 1.0), (392.0, 0.8)):
        ph = 2 * np.pi * np.cumsum(speed * top * (1 + 0.002 * np.sin(2 * np.pi * 5.3 * t))) / rate
        out += amp * sum(np.sin(k * ph) / k ** 1.25 for k in (1, 2, 3, 4, 5, 7))
    out *= speed ** 1.2 * (0.9 + 0.1 * np.sin(2 * np.pi * 0.7 * t))
    wet = out.copy()
    for ms, amp in ((170, 0.34), (290, 0.26), (460, 0.20), (710, 0.13), (980, 0.08)):
        d = int(rate * ms / 1000)
        wet[d:] += amp * out[:-d]
    f = np.fft.rfftfreq(n, 1 / rate)                       # heard from some streets away
    wet = np.fft.irfft(np.fft.rfft(wet) / (1 + (f / 2300) ** 2), n)
    wet *= np.clip(t / 0.4, 0, 1) * np.clip((secs - t) / 1.6, 0, 1)
    wet = np.tanh(1.3 * wet / np.abs(wet).max())
    return wet / np.abs(wet).max() * 0.85


if __name__ == "__main__":
    out = os.path.join(ROOT, "vtoy", "assets")
    keep = "--all" not in sys.argv                         # (F3 with earth is the one that was tried in the game: it stays as it is)
    for kind in ("", "nube", "arena", "agua", "nieve"):
        name = "vtoy_tornado" + ("_" + kind if kind else "")
        p = picture(kind)
        if "--look" in sys.argv:
            np.save(f"/tmp/{name}.npy", p)
        if kind or not keep:
            Texture.from_rgba(p, None, mipmaps=True).save(os.path.join(out, name + ".tex"))
    with tempfile.TemporaryDirectory() as tmp:
        for name in ["vtoy_tornado" + v for v in VOICES] + ["vtoy_sirena"]:
            if not keep or not os.path.isfile(os.path.join(out, "sounds", name + ".ogg")):
                wav = audio.write_wav(siren() if name == "vtoy_sirena" else roar(name[len("vtoy_tornado"):]), os.path.join(tmp, "t.wav"), 44100)
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ar", "44100", "-ac", "1", "-c:a", "libvorbis", "-q:a", "5",
                                "-map_metadata", "-1", os.path.join(out, "sounds", name + ".ogg")], check=True)
