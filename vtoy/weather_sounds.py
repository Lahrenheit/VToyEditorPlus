"""The sounds of the rain, the storm and the sandstorm, made here (numpy only): loops of rain and of sand whose end meets
their start exactly, and thunder.  Stereo, 22050 Hz, as the game's own (hqwavs/LLUVIA_2.ogg, trueno*.ogg), and about as loud.
The editor listens to them with these functions; the game plays the .ogg of vtoy/assets/sounds (tools/make_wind_sounds.py)."""
from __future__ import annotations

RATE = 22050
RAINS = ("drizzle", "steady", "heavy", "roof", "leaves", "windy", "puddles",
         "flood", "window", "gutter", "inside", "hail")       # (new ones at the end: each one's noise goes by its place)
THUNDERS = ("near_1", "near_2", "near_3", "far_1", "far_2", "far_3", "dry_1", "dry_2", "dry_3", "roll_1", "roll_2", "roll_3")
SANDS = ("wind", "waves", "grains", "storm", "howl", "dunes", "canyon", "street")


def rain_wave(kind: str, seconds: float = 14.0, seed: int = 40):
    """(n, 2) samples: 'drizzle' a fine one, 'steady' even rain, 'heavy' a downpour, 'roof' on a sheet metal roof, 'leaves' on
    trees and plants, 'windy' with gusts, 'puddles' little rain and what drips into the puddles, 'flood' it pours down with a
    roar and gusts, 'window' on a window pane, 'gutter' rain and the water of a gutter, 'inside' heard from indoors, 'hail' grains of ice."""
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
    elif kind == "flood":
        g = slow(0.5, 0.55)[:, None]
        y = wash((5200, 2.0, 0), (1700, 1.2, -2), (620, 1.0, -5), (260, 0.9, -9), same=0.45) * (0.55 + 0.45 * g)
        y = y + 0.42 * drops(4200, hard + [tick(1300, .0035, .9), tick(900, .005, .9)]) * (0.6 + 0.4 * g) + 0.3 * drops(700, wet)
        y = y + 0.6 * wash((330, 0.9, 0), (760, 0.8, -4), same=0.75) * g ** 1.7
        db = -19.5
    elif kind == "window":
        pane = [tick(h, t, 0.55) + 0.35 * np.pad(plink(h * 0.62, t * 2.2, 0.0), (0, 4000))[:len(tick(h, t, 0.55))]
                for h, t in ((1500, .004), (2100, .0032), (2700, .0026), (3400, .002), (1150, .005))]
        g = slow(0.5, 0.45)[:, None]
        y = 0.6 * wash((900, 1.2, 0), (3300, 1.1, -7), (380, 0.9, -5)) * slow(0.3, 0.8)[:, None] + 0.95 * drops(300, pane, 1.0, 0.7) * g
        y = y + 0.18 * drops(60, wet)
        db = -26.0
    elif kind == "gutter":
        run = [plink(h, t, .7) for h, t in ((310, .020), (390, .017), (480, .014), (610, .012), (760, .010), (930, .008))]
        y = 0.6 * wash((7600, 1.5, 0), (3700, 1.1, -4), (1500, 1.0, -11)) * slow(0.3, 0.85)[:, None] + 0.4 * drops(700, hard)
        y = y + 0.62 * drops(420, run, 0.55, 0.35) * slow(1.4, 0.6)[:, None] + 0.3 * wash((820, 0.8, 0), (1700, 0.8, -4), same=0.9) * slow(2.0, 0.6)[:, None]
        db = -25.0
    elif kind == "inside":
        thud = [tick(h, t, 0.7) for h, t in ((330, .012), (460, .010), (620, .008), (850, .006))]
        y = wash((420, 1.3, 0), (1100, 1.0, -7), (2600, 0.9, -18), same=0.75) * slow(0.35, 0.75)[:, None] + 0.45 * drops(520, thud, 0.9, 0.6)
        y = y + 0.10 * drops(18, [plink(h, .014, .8) for h in (900, 1200)], 0.6, 0.5)
        db = -27.0
    elif kind == "hail":
        ice = [tick(h, t, 0.6) for h, t in ((2300, .003), (3100, .0026), (4200, .002), (5400, .0016), (1700, .004))]
        tin = [sheet(h) for h in (620, 790, 940, 1210)]
        g = slow(0.5, 0.5)[:, None]
        y = 0.55 * wash((5200, 1.7, 0), (2100, 1.1, -4), (800, 1.0, -10)) * g + 1.0 * drops(620, ice, 0.8) * g + 0.22 * drops(60, tin, 0.7)
        db = -21.5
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
    the rumble.  'near_1' .. 'near_3': 200 - 600 m away; 'far_1' .. 'far_3': 3 - 6 km; 'dry_1' .. 'dry_3': right here, one crack
    and little else; 'roll_1' .. 'roll_3': very far, rolling on and on."""
    import numpy as np
    k = THUNDERS.index(kind)
    rng = np.random.default_rng(seed + 7 * k)
    near, dry = k < 3 or 6 <= k < 9, 6 <= k < 9
    dist = (210.0, 380.0, 620.0, 2900.0, 4200.0, 5900.0, 120.0, 170.0, 240.0, 5200.0, 7400.0, 9800.0)[k]
    seconds = (6.5, 7.0, 7.5, 8.5, 9.0, 9.5, 3.6, 4.0, 4.4, 12.0, 12.5, 13.0)[k]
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
            step[steps * 2 // 3:, 0] += (1.6, -1.8, 1.4, -1.2, 1.5, -1.6, 1.3, -1.5, 1.7, 2.6, -2.8, 3.0)[k]               # (it bends along the cloud)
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
        life = 0.5 if dry else 1.5 if near else 2.6 if k < 6 else 5.0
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
    tail = np.exp(-t / (0.35 if dry else 0.9 if near else 1.7 if k < 6 else 3.2))                                             # the land and the buildings answer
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
    y = out / np.abs(out).max() + (0.3 if dry else 0.6 if near else 1.0) * back / np.abs(back).max()
    y = np.tanh(y / np.abs(y).max() * (2.4 if near else 1.8))
    y *= (np.minimum(1, t / (0.002 if near else 0.25)) * np.minimum(1, (seconds - t) / 1.6) ** 1.5)[:, None]
    return y / np.abs(y).max() * 10 ** ((-8.0 if near else -11.0) / 20.0)


def sand_wave(kind: str, seconds: float = 14.0, seed: int = 140):
    """(n, 2) samples of a sandstorm, a loop as the rain's: 'wind' steady wind full of sand, 'waves' it comes and goes, 'grains' the
    grains that hiss and tap on what is near, 'storm' a strong one that roars, 'howl' it howls between the houses, 'dunes' soft, over
    open ground, 'canyon' wide and hollow, 'street' something loose that bangs, creaks and drags in the wind."""
    import numpy as np
    n = int(seconds * RATE)
    rng = np.random.default_rng(seed + 11 * SANDS.index(kind))
    f = np.fft.rfftfreq(n, 1.0 / RATE)

    def slow(top, low=0.0, high=1.0):
        a = np.zeros(len(f), complex)
        k = max(2, int(top * seconds))
        a[1:k + 1] = (rng.standard_normal(k) + 1j * rng.standard_normal(k)) / np.sqrt(np.arange(1, k + 1))
        y = np.fft.irfft(a, n)
        return (low + (high - low) * (y - y.min()) / np.ptp(y))[:, None]

    def air(*bands, same=0.6):                            # noise in bands (Hz, octaves, dB), wide, loudness 1
        s = sum(10 ** (g / 20.0) * np.exp(-(np.log2(np.maximum(f, 1.0) / c) / w) ** 2) for c, w, g in bands)
        c = rng.standard_normal(n)
        y = np.stack([np.fft.irfft(np.fft.rfft(np.sqrt(same) * c + np.sqrt(1 - same) * rng.standard_normal(n)) * s, n) for _ in range(2)], 1)
        return y / y.std()

    def hiss(rate, g, lo=2600.0, hi=9000.0):              # the grains: thousands of tiny taps, as many as the wind carries
        out = np.zeros((n, 2))
        for _ in range(6):
            hz, tau = np.exp(rng.uniform(np.log(lo), np.log(hi))), rng.uniform(0.0003, 0.0010)
            m = int(tau * 8 * RATE) + 6
            u = np.arange(m) / RATE
            ker = np.exp(-u / tau) * np.sin(2 * np.pi * hz * u + rng.uniform(0, 6)) * rng.uniform(0.6, 1.4)
            p = g[:, 0] ** 1.6
            at = rng.choice(n, rng.poisson(rate * seconds / 6), p=p / p.sum())
            amp, pan = np.minimum(rng.pareto(1.9, len(at)) + 0.2, 7), rng.uniform(-0.95, 0.95, len(at))
            K = np.fft.rfft(ker, n)
            for ch, s in enumerate((-1, 1)):
                out[:, ch] += np.fft.irfft(np.fft.rfft(np.bincount(at, amp * np.sqrt((1 + s * pan) / 2), n)) * K, n)
        return out / out.std()

    def howl(low, high, top, width, side=0.5):            # a hollow note that slides
        hz = slow(top, low, high)[:, 0]
        turns = hz.sum() / RATE
        ph = 2 * np.pi * np.cumsum(hz * round(turns) / turns) / RATE
        k = np.exp(-(np.fft.fftfreq(n, 1.0 / RATE) / width) ** 2)
        g = np.fft.ifft(np.fft.fft(rng.standard_normal(n) + 1j * rng.standard_normal(n)) * k)
        y = np.real(g * np.exp(1j * ph)) / np.abs(g).std() / 2.2
        p = slow(0.4, -side, side)[:, 0]
        return np.stack([y * np.sqrt((1 - p) / 2), y * np.sqrt((1 + p) / 2)], 1) * 1.414
    if kind == "wind":
        g = slow(0.4, 0.45)
        y = air((420, 0.9, 0), (980, 0.8, -4), (2300, 0.8, -11)) * g + 0.42 * hiss(5200, g) * g + 0.30 * air((5200, 0.9, 0)) * g ** 1.5
        db = -21.5
    elif kind == "waves":
        g = slow(0.5) ** 1.5
        y = air((400, 0.9, 0), (900, 0.8, -3)) * (0.22 + 0.78 * g) + 0.55 * hiss(4800, g + 0.05) * (0.10 + 0.9 * g) + 0.45 * air((3800, 1.0, 0)) * g ** 1.6
        db = -21.5
    elif kind == "grains":
        g = slow(0.6, 0.25)
        y = 0.55 * air((480, 0.9, 0), (1100, 0.8, -6)) * g + 0.95 * hiss(6500, g, 2200, 9500) * (0.25 + 0.75 * g) + 0.30 * hiss(260, g, 900, 2600) * g
        db = -23.0
    elif kind == "storm":
        g = slow(0.6, 0.4)
        y = air((250, 0.9, 0), (620, 0.9, -1), (1500, 0.9, -6), same=0.45) * g + 0.55 * hiss(9000, g) * g ** 1.3 + 0.55 * air((3300, 1.1, 0)) * g ** 1.8
        y = y + 0.55 * howl(300, 560, 0.5, 18.0) * g ** 2 + 0.35 * air((95, 0.8, 0), same=0.9) * slow(1.5, 0.3)
        db = -18.5
    elif kind == "howl":
        g = slow(0.45, 0.25)
        y = 0.75 * air((460, 0.9, 0), (1200, 0.8, -6)) * g + 0.85 * howl(420, 760, 0.45, 9.0) * g ** 1.6 + 0.45 * howl(780, 1240, 0.6, 13.0) * g ** 2.2
        y = y + 0.32 * hiss(3600, g) * g
        db = -22.0
    elif kind == "dunes":
        g = slow(0.3, 0.35)
        y = 0.55 * air((380, 0.9, 0), (820, 0.8, -7)) * g + 0.75 * air((4300, 0.8, 0), (7200, 0.6, -3)) * (0.15 + 0.85 * g ** 1.6) * slow(9.0, 0.6) + 0.22 * hiss(2600, g) * g
        db = -27.0
    elif kind == "canyon":
        g = slow(0.28, 0.2) ** 1.2
        y = air((230, 0.8, 0), (480, 0.7, -2), (1000, 0.8, -10), same=0.35) * g + 0.60 * howl(190, 330, 0.3, 12.0, 0.8) * g ** 1.4 + 0.22 * hiss(3000, g) * g
        late = np.roll(y, int(0.31 * RATE), 0)[:, ::-1] * 0.45 + np.roll(y, int(0.67 * RATE), 0) * 0.25          # (it comes back from the walls)
        y = y + late
        db = -21.5
    else:                                                 # street
        g = slow(0.5, 0.25)
        y = air((440, 0.9, 0), (1050, 0.8, -4)) * g + 0.45 * hiss(4200, g) * g + 0.35 * howl(520, 880, 0.5, 10.0) * g ** 2
        for at in np.sort(rng.uniform(0, seconds, 8)):    # a shutter, a sign, a sheet of metal
            what, pan = rng.integers(3), rng.uniform(-0.8, 0.8)
            u = np.arange(int(0.9 * RATE)) / RATE
            if what == 0:                                 # wood against wood, twice or so
                x = np.zeros(len(u))
                for q, a in ((0, 1.0), (0.13, 0.55), (0.21, 0.3)):
                    v = np.maximum(u - q, 0)
                    x += a * (u >= q) * np.exp(-v / 0.022) * sum(np.sin(2 * np.pi * h * v) / k for k, h in enumerate((185, 310, 505, 890), 1))
            elif what == 1:                               # it creaks as it swings
                hz = 610 + 190 * np.sin(2 * np.pi * u / 0.9) + 40 * np.sin(2 * np.pi * 7 * u)
                saw = (np.cumsum(hz) / RATE) % 1.0 - 0.5
                x = np.convolve(saw, np.hanning(9) / 4, "same") * np.sin(np.pi * u / 0.9) ** 2 * 0.55 * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 31 * u)))
            else:                                         # sheet metal
                x = sum(a * np.exp(-u / tau) * np.sin(2 * np.pi * h * u) for h, a, tau in
                        ((233, .8, .16), (371, 1.0, .12), (588, .7, .09), (941, .5, .06), (1487, .3, .04)))
            i = (int(at * RATE) + np.arange(len(u))) % n
            for ch, s in enumerate((-1, 1)):
                y[i, ch] += rng.uniform(0.6, 1.2) * 1.5 * x / np.abs(x).max() * np.sqrt((1 + s * pan) / 2)
        db = -23.0
    y = y / y.std() * 10 ** (db / 20.0)
    return np.tanh(y * 1.5) / 1.5
