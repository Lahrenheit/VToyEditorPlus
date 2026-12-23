"""The sounds of the rain and the storm, made here (numpy only): loops of rain whose end meets their start exactly, and
thunder.  Stereo, 22050 Hz, as the game's own (hqwavs/LLUVIA_2.ogg, trueno*.ogg), and about as loud.
The editor listens to them with these functions; the game plays the .ogg of vtoy/assets/sounds (tools/make_wind_sounds.py)."""
from __future__ import annotations

RATE = 22050
RAINS = ("drizzle", "steady", "heavy", "roof", "leaves", "windy", "puddles")
THUNDERS = ("near_1", "near_2", "near_3", "far_1", "far_2", "far_3")


def rain_wave(kind: str, seconds: float = 14.0, seed: int = 40):
    """(n, 2) samples: 'drizzle' a fine one, 'steady' even rain, 'heavy' a downpour, 'roof' on a sheet metal roof, 'leaves' on
    trees and plants, 'windy' with gusts, 'puddles' little rain and what drips into the puddles."""
    import numpy as np
    n = int(seconds * RATE)
    rng = np.random.default_rng(seed + 13 * RAINS.index(kind))
    f = np.fft.rfftfreq(n, 1.0 / RATE)

    def shape(*bands):                                    # (Hz, octaves, dB) ...
        return sum(10 ** (g / 20.0) * np.exp(-(np.log2(np.maximum(f, 1.0) / c) / w) ** 2) for c, w, g in bands)

    def slow(top, low, high=1.0):
        a = np.zeros(len(f), complex)
        k = max(2, int(top * seconds))
        a[1:k + 1] = (rng.standard_normal(k) + 1j * rng.standard_normal(k)) / np.sqrt(np.arange(1, k + 1))
        y = np.fft.irfft(a, n)
        return low + (high - low) * (y - y.min()) / np.ptp(y)

    def wash(*bands, same=0.55):                          # the rain far away, all of it at once: loudness 1, wide
        c = rng.standard_normal(n)
        y = np.stack([np.fft.irfft(np.fft.rfft(np.sqrt(same) * c + np.sqrt(1 - same) * rng.standard_normal(n)) * shape(*bands), n)
                      for _ in range(2)], 1)
        return y / y.std()

    def drops(rate, kernels, spread=1.1, side=0.9):
        """``rate`` drops a second, each heard on its own: near ones loud and few, far ones faint and many."""
        out = np.zeros((n, 2))
        for ker in kernels:
            m = rng.poisson(rate * seconds / len(kernels))
            at, pan = rng.integers(0, n, m), rng.uniform(-side, side, m)
            amp = np.minimum(rng.pareto(1.0 + 1.0 / spread, m) + 0.15, 9.0)
            K = np.fft.rfft(ker, n)
            for ch, s in enumerate((-1, 1)):
                w = amp * np.sqrt((1 + s * pan) / 2)
                out[:, ch] += np.fft.irfft(np.fft.rfft(np.bincount(at, w, n)) * K, n)
        return out / out.std()

    def tick(hz, tau, width):                             # a drop on something hard: a burst of noise
        m = int(tau * 9 * RATE) + 8
        t = np.arange(m) / RATE
        x = rng.standard_normal(m)
        X = np.fft.rfft(x) * np.exp(-(np.log2(np.maximum(np.fft.rfftfreq(m, 1 / RATE), 1) / hz) / width) ** 2)
        return np.fft.irfft(X, m) * np.exp(-t / tau) / (np.abs(X).max() + 1e-9) * 6

    def plink(hz, tau, up):                               # a drop into water: the bubble it leaves sings and climbs a little
        m = int(tau * 7 * RATE)
        t = np.arange(m) / RATE
        return np.sin(2 * np.pi * (hz * t + up * hz * t * t / (2 * tau * 7))) * np.exp(-t / tau) * np.minimum(1, t / 0.0006)

    def sheet(hz):                                        # a drop on sheet metal: it rings, out of tune
        m = int(0.16 * RATE)
        t = np.arange(m) / RATE
        y = sum(a * np.exp(-t / tau) * np.sin(2 * np.pi * hz * r * t + p) for r, a, tau, p in zip(
            (1.0, 1.58, 2.24, 2.92, 3.71, 4.63), (0.7, 1.0, 0.8, 0.6, 0.45, 0.3), (0.030, 0.024, 0.017, 0.012, 0.009, 0.006),
            rng.uniform(0, 6.28, 6)))
        return y + 1.5 * np.exp(-t / 0.0012) * rng.standard_normal(m)
    hard = [tick(h, t, 0.8) for h, t in ((3200, .0011), (4300, .0009), (5600, .0008), (7200, .0006), (2500, .0016), (6300, .0010), (8300, .0005), (3700, .0014))]
    wet = [plink(h, t, u) for h, t, u in ((1700, .006, .3), (2300, .005, .25), (2900, .0042, .3), (3600, .0036, .2), (4400, .003, .2), (1350, .008, .35))]
    far = ((9000, 1.6, 0), (4200, 1.2, -5), (1900, 1.0, -11), (800, 1.0, -17), (320, 1.0, -23))
    if kind == "drizzle":
        y = 0.8 * wash((8500, 1.3, 0), (4300, 1.0, -7), (1800, 1.0, -16)) * slow(0.3, 0.75)[:, None] + 0.55 * drops(420, hard) + 0.16 * drops(26, wet)
        db = -31.0
    elif kind == "steady":
        y = wash(*far) * slow(0.3, 0.88)[:, None] + 0.62 * drops(1500, hard) + 0.22 * drops(160, wet)
        db = -25.0
    elif kind == "heavy":
        y = wash((7500, 1.8, 0), (3300, 1.2, -2), (1300, 1.1, -6), (520, 1.0, -11), (230, 0.9, -17)) * slow(0.5, 0.82)[:, None]
        y = y + 0.55 * drops(3600, hard + [tick(1500, .003, .9), tick(1100, .004, .9)]) + 0.25 * drops(520, wet)
        db = -20.5
    elif kind == "roof":
        tin = [sheet(h) for h in (410, 485, 560, 660, 745, 870, 980, 1130)]
        y = 0.75 * wash((2600, 1.3, 0), (5600, 1.3, -3), (1100, 1.0, -6), (500, 0.9, -14)) * slow(0.4, 0.8)[:, None] + 0.95 * drops(520, tin, 0.9)
        y = y + 0.25 * drops(700, hard)
        db = -23.0
    elif kind == "leaves":
        pat = [tick(h, t, 0.9) for h, t in ((900, .006), (1300, .0045), (1800, .0036), (2500, .0028), (3400, .002), (4700, .0014))]
        y = 0.85 * wash((3600, 1.4, 0), (7400, 1.1, -5), (1500, 1.0, -8), (600, 0.9, -18)) * slow(0.45, 0.7)[:, None] + 0.85 * drops(620, pat, 1.0)
        db = -26.0
    elif kind == "windy":
        g = slow(0.45, 0.35)[:, None]
        y = wash(*far) * (0.35 + 0.65 * g ** 1.3) + 0.5 * drops(1500, hard) * (0.4 + 0.6 * g) + 0.15 * drops(130, wet)
        y = y + 0.85 * wash((430, 0.8, 0), (900, 0.7, -5), (1900, 0.7, -14), same=0.7) * g ** 1.8
        db = -23.0
    else:                                                 # puddles
        run = [plink(h, .012, .5) for h in (420, 560, 700, 880, 1080)]
        big = [plink(h, t, u) for h, t, u in ((720, .020, .9), (980, .016, .7), (1240, .013, .6), (1560, .010, .5))]
        y = 0.55 * wash((8000, 1.4, 0), (3900, 1.1, -5), (1700, 1.0, -13)) * slow(0.3, 0.8)[:, None] + 0.35 * drops(260, hard)
        y = y + 0.22 * drops(240, run, 0.6) + 0.42 * drops(20, big, 0.7) + 0.25 * drops(70, wet)
        db = -28.0
    y = y / y.std() * 10 ** (db / 20.0)
    return np.tanh(y * 1.5) / 1.5


def thunder_wave(kind: str, seed: int = 90):
    """(n, 2) samples of one thunder.  The channel of a flash is a crooked line some kilometres long: each of its pieces sends
    its own small shock wave, and they arrive one after another, the far ones later, weaker and duller - that is the crack and
    the rumble.  'near_1' .. 'near_3': 200 - 600 m away; 'far_1' .. 'far_3': 3 - 6 km."""
    import numpy as np
    k = THUNDERS.index(kind)
    rng = np.random.default_rng(seed + 7 * k)
    near = k < 3
    dist = (210.0, 380.0, 620.0, 2900.0, 4200.0, 5900.0)[k]
    seconds = (6.5, 7.0, 7.5, 8.5, 9.0, 9.5)[k]
    n = int(seconds * RATE)
    pts = []
    for b, (steps, start) in enumerate(((1700, None), (420, 500), (380, 900), (320, 1200))):       # the channel and its branches
        d = np.array([0.0, 0.0, 1.0]) if b == 0 else rng.normal(size=3) * [1, 1, 0.35]
        d = d / np.linalg.norm(d)
        p = np.array([0.0, dist, 0.0]) if start is None else pts[0][start]
        turn = np.cumsum(rng.normal(0, 0.16, (steps, 3)), 0) * 0.55
        turn -= np.linspace(0, 1, steps)[:, None] * turn[-1] * 0.7
        step = d + turn + rng.normal(0, 0.55, (steps, 3))
        if b == 0:
            step[steps * 2 // 3:, 0] += (1.6, -1.8, 1.4, -1.2, 1.5, -1.6)[k]               # (it bends along the cloud)
        step = step / np.linalg.norm(step, axis=1)[:, None] * 2.6
        q = p + np.cumsum(step, 0)
        q[:, 2] = np.abs(q[:, 2])
        pts.append(q)
    out = np.zeros((n, 2))
    first = min(np.linalg.norm(q, axis=1).min() for q in pts)
    f = np.fft.rfftfreq(2 * n, 1.0 / RATE)
    for b, q in enumerate(pts):
        r = np.linalg.norm(q, axis=1)
        seg = np.gradient(q, axis=0)
        face = 1 - np.abs((seg * q).sum(1) / (np.linalg.norm(seg, axis=1) * r)) ** 0.7     # (a piece sends it sideways)
        amp = (1.0 if b == 0 else 0.45) * (face + 0.05) * rng.gamma(1.3, 1.0, len(q)) * (first / r) ** 1.1
        at = (r - first) / 340.0 + 0.015
        pan = np.clip(q[:, 0] / (r * 0.8), -0.85, 0.85)
        life = 1.5 if near else 2.6
        amp = amp * rng.choice((1.0, -0.6), len(q)) * np.exp(-at / life) * np.clip((len(q) - np.arange(len(q))) / (0.3 * len(q)), 0, 1)
        steps = np.r_[0.0, 0.12, 0.3, 0.55, 0.9, 1.35, 1.9, 2.6, 3.4, 4.4, 5.6, 1e9]
        for lo, hi in zip(steps[:-1], steps[1:]):
            w = (at >= lo) & (at < hi) & (at < seconds - 0.05)
            if not w.any():
                continue
            cut = 5200.0 * (300.0 / max(300.0, r[w].mean())) ** 1.05 * np.exp(-at[w].mean() / 1.6)     # the air keeps the high notes
            cut = max(cut, 160.0)
            H = 1j * f / np.sqrt(f ** 2 + 70.0 ** 2) / (1 + (f / cut) ** 2) ** 1.1 / (1 + (f / 900.0) ** 2) ** 0.25
            i = (at[w] * RATE).astype(int)
            for ch, s in enumerate((-1, 1)):
                x = np.bincount(i, amp[w] * np.sqrt((1 + s * pan[w]) / 2), 2 * n)
                out[:, ch] += np.fft.irfft(np.fft.rfft(x) * H, 2 * n)[:n]
    t = np.arange(n) / RATE
    tail = np.exp(-t / (0.9 if near else 1.7))                                             # the land and the buildings answer
    m = int((0.012 if near else 0.05) * RATE)                                              # (the air stirs each wave a little)
    same = rng.standard_normal(m)
    for ch in range(2):
        e = np.r_[1.6, (0.8 * same + 0.6 * rng.standard_normal(m)) * np.exp(-np.arange(m) / (m / 4.0))]
        out[:, ch] = np.fft.irfft(np.fft.rfft(out[:, ch], 2 * n) * np.fft.rfft(e, 2 * n), 2 * n)[:n]
    one = rng.standard_normal(n)
    back = np.zeros_like(out)
    cut = 420.0 if near else 230.0
    for ch in range(2):
        e = np.fft.rfft((0.8 * one + 0.6 * rng.standard_normal(n)) * tail, 2 * n) / (1 + (f / cut) ** 2) * (f / 60.0) ** 2 / (1 + (f / 60.0) ** 2)
        back[:, ch] = np.fft.irfft(np.fft.rfft(out[:, ch], 2 * n) * e, 2 * n)[:n]
    out = np.tanh(out / np.abs(out).max() * 3.0)                                           # (the first crack is not one click)
    y = out / np.abs(out).max() + (0.6 if near else 1.0) * back / np.abs(back).max()
    y = np.tanh(y / np.abs(y).max() * (2.4 if near else 1.8))
    y *= (np.minimum(1, t / (0.002 if near else 0.25)) * np.minimum(1, (seconds - t) / 1.6) ** 1.5)[:, None]
    return y / np.abs(y).max() * 10 ** ((-8.0 if near else -11.0) / 20.0)
