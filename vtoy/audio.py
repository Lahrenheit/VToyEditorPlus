"""Plays the map music (.ogg / .wav) and the sounds of the map's modules (.wav) inside the editor.  No audio library is required: the first backend that works is used.

    1. pygame.mixer   (pip install pygame - plays .ogg and .wav)
    2. miniaudio      (pip install miniaudio - plays .ogg and .wav)
    3. Windows MCI    (built in; .wav and .mp3 always, .ogg only when Windows has an Ogg Vorbis codec)
    4. winsound       (built in; .wav only)
``Player.play(path)`` returns ``''`` when it started or a short explanation of what is missing."""
from __future__ import annotations

import os
import sys


def wav_seconds(path: str, default: float = 5.0) -> float:
    """Length of a .wav from its header (data bytes / bytes per second); ``default`` when it cannot be read."""
    import struct
    try:
        with open(path, "rb") as f:
            head = f.read(12)
            if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
                return default
            rate = 0
            while True:
                ck = f.read(8)
                if len(ck) < 8:
                    return default
                tag, size = ck[:4], struct.unpack("<I", ck[4:])[0]
                if tag == b"fmt ":
                    fmt = f.read(size + (size & 1))
                    rate = struct.unpack_from("<I", fmt, 8)[0]
                elif tag == b"data":
                    return size / rate if rate else default
                else:
                    f.seek(size + (size & 1), 1)
    except (OSError, struct.error):
        return default


class Player:
    def __init__(self):
        self.backend = ""
        self.playing = ""
        self.loop = True
        self._mini = None
        self._mini_dev = None
        self._mci = False

    # ------------------------------------------------------------------ backends
    def _pygame(self, path: str) -> str:
        import pygame
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load(path)
        pygame.mixer.music.play(-1 if self.loop else 0)
        self.backend = "pygame"
        return ""

    def _miniaudio(self, path: str) -> str:
        import miniaudio
        stream = miniaudio.stream_file(path, loop=self.loop) if hasattr(miniaudio, "stream_file") else None
        if stream is None:
            raise RuntimeError("old miniaudio")
        self._mini_dev = miniaudio.PlaybackDevice()
        self._mini_dev.start(stream)
        self.backend = "miniaudio"
        return ""

    def _mci_cmd(self, cmd: str) -> int:
        import ctypes
        return ctypes.windll.winmm.mciSendStringW(cmd, None, 0, None)

    def _mci_play(self, path: str) -> str:
        self._mci_cmd("close vtoymusic")
        kind = " type mpegvideo" if path.lower().endswith((".mp3", ".ogg")) else ""
        if self._mci_cmd(f'open "{path}"{kind} alias vtoymusic') != 0:
            raise RuntimeError("Windows cannot open this file type (install pygame for .ogg: pip install pygame)")
        if self.loop and self._mci_cmd("play vtoymusic repeat") != 0:
            if not kind:                                   # a wave device cannot repeat: let the next backend loop it
                self._mci_cmd("close vtoymusic")
                raise RuntimeError("Windows MCI cannot repeat this file type")
            if self._mci_cmd("play vtoymusic") != 0:
                raise RuntimeError("Windows could not play it")
        elif not self.loop and self._mci_cmd("play vtoymusic") != 0:
            raise RuntimeError("Windows could not play it")
        self._mci = True
        self.backend = "Windows MCI"
        return ""

    def _winsound(self, path: str) -> str:
        import winsound
        if not path.lower().endswith(".wav"):
            raise RuntimeError(".ogg needs pygame: pip install pygame")
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | (winsound.SND_LOOP if self.loop else 0))
        self.backend = "winsound"
        return ""

    # ------------------------------------------------------------------ api
    def play(self, path: str, loop: bool = True) -> str:
        """Start ``path`` (stopping what was playing). ``loop`` False = once (the sounds of a map); True = music."""
        self.stop()
        self.loop = bool(loop)
        if not path or not os.path.isfile(path):
            return "file not found: " + (path or "(no music file)")
        errs = []
        order = [self._pygame, self._miniaudio]
        if sys.platform.startswith("win"):
            # the game's sounds are plain or ADPCM .wav: Windows plays every kind of them, so it goes first for .wav
            # (looping: winsound first - Windows MCI cannot repeat a wave file)
            win = [self._winsound, self._mci_play] if self.loop else [self._mci_play, self._winsound]
            order = (win + order) if path.lower().endswith(".wav") else order + [self._mci_play, self._winsound]
        for fn in order:
            try:
                fn(path)
                self.playing = path
                return ""
            except Exception as e:                   # ImportError, codec missing, no device ...
                errs.append(str(e))
        return "cannot play: install pygame (pip install pygame). " + (errs[-1] if errs else "")

    def stop(self) -> None:
        self.playing = ""
        try:
            import pygame
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
        except Exception:
            pass
        try:
            if self._mini_dev is not None:
                self._mini_dev.close()
        except Exception:
            pass
        self._mini_dev = None
        if sys.platform.startswith("win"):
            try:
                if self._mci:
                    self._mci_cmd("close vtoymusic")
                    self._mci = False
                import winsound
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass


def scale_wav(src: str, dst: str, factor: float) -> None:
    """A copy of the .wav ``src`` at ``factor`` of its loudness (0..1): the samples scaled, everything else as it was.
    PCM (8 / 16 / 24 / 32 bit) and float; a compressed .wav (ADPCM...) raises ValueError."""
    import struct
    import numpy as np
    data = bytearray(open(src, "rb").read())
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError(f"{os.path.basename(src)} is not a .wav")
    fmt = bits = None
    o = 12
    found = False
    while o + 8 <= len(data):
        tag, size = bytes(data[o:o + 4]), struct.unpack_from("<I", data, o + 4)[0]
        body = o + 8
        if tag == b"fmt ":
            fmt, = struct.unpack_from("<H", data, body)
            bits, = struct.unpack_from("<H", data, body + 14)
            if fmt == 0xFFFE and size >= 26:                  # WAVE_FORMAT_EXTENSIBLE: the real format
                fmt, = struct.unpack_from("<H", data, body + 24)
        elif tag == b"data":
            if fmt is None:
                raise ValueError("no format before the sound data")
            end = min(body + size, len(data))
            raw = bytes(data[body:end])
            f = max(0.0, min(1.0, float(factor)))
            if fmt == 1 and bits == 8:
                a = np.frombuffer(raw, np.uint8).astype(np.float64) - 128.0
                out = (np.clip(np.round(a * f), -128, 127) + 128).astype(np.uint8).tobytes()
            elif fmt == 1 and bits == 16:
                a = np.frombuffer(raw[: len(raw) // 2 * 2], "<i2").astype(np.float64)
                out = np.clip(np.round(a * f), -32768, 32767).astype("<i2").tobytes() + raw[len(raw) // 2 * 2:]
            elif fmt == 1 and bits == 24:
                n = len(raw) // 3
                b = np.frombuffer(raw[: n * 3], np.uint8).reshape(-1, 3).astype(np.int32)
                v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
                v = np.where(v & 0x800000, v - 0x1000000, v)
                v = np.clip(np.round(v * f), -0x800000, 0x7FFFFF).astype(np.int32) & 0xFFFFFF
                out = np.stack([v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF], 1).astype(np.uint8).tobytes() + raw[n * 3:]
            elif fmt == 1 and bits == 32:
                a = np.frombuffer(raw[: len(raw) // 4 * 4], "<i4").astype(np.float64)
                out = np.clip(np.round(a * f), -2 ** 31, 2 ** 31 - 1).astype("<i4").tobytes() + raw[len(raw) // 4 * 4:]
            elif fmt == 3 and bits in (32, 64):
                dt = "<f4" if bits == 32 else "<f8"
                k = bits // 8
                a = np.frombuffer(raw[: len(raw) // k * k], dt)
                out = (a * f).astype(dt).tobytes() + raw[len(raw) // k * k:]
            else:
                raise ValueError(f"{os.path.basename(src)}: compressed sound (format {fmt}, {bits} bit) - "
                                 f"its volume cannot be changed here")
            data[body:end] = out
            found = True
            break
        o = body + size + (size & 1)
    if not found:
        raise ValueError(f"{os.path.basename(src)}: no sound data")
    open(dst, "wb").write(bytes(data))


def game_ogg_names(name: str) -> tuple:
    """The files the game really opens for a sound it calls ``wavs/x.wav``: vtKernel's LoadSound puts "ogg" over the
    last three letters and "hq" / "lq" (the sound quality of the options) before it - hqwavs/x.ogg, lqwavs/x.ogg."""
    n = name.replace("\\", "/").lstrip("/")
    return "hq" + n[:-3] + "ogg", "lq" + n[:-3] + "ogg"


def _ogg_crc(page: bytes) -> int:
    if not _OGG_TAB:
        for i in range(256):
            r = i << 24
            for _ in range(8):
                r = ((r << 1) ^ 0x04C11DB7) if r & 0x80000000 else r << 1
            _OGG_TAB.append(r & 0xFFFFFFFF)
    c = 0
    for b in page:
        c = ((c << 8) & 0xFFFFFFFF) ^ _OGG_TAB[(c >> 24) ^ b]
    return c


_OGG_TAB: list = []


def scale_ogg(src: str, dst: str, factor: float) -> None:
    """A copy of an Ogg Vorbis sound at ``factor`` of its loudness, without decoding it: the values of the residue
    codebooks of its setup header (the spectrum is floor x residue) scaled in place, the pages' checksums made again."""
    import struct
    data = bytearray(open(src, "rb").read())
    where, packet, packets, pages, p = [], bytearray(), [], [], 0      # where: file offset of each byte of the packet
    while p + 27 <= len(data) and data[p:p + 4] == b"OggS" and len(packets) < 3:
        nseg = data[p + 26]
        q = p + 27 + nseg
        pages.append((p, q + sum(data[p + 27:p + 27 + nseg])))
        for lace in data[p + 27:p + 27 + nseg]:
            packet += data[q:q + lace]
            where.extend(range(q, q + lace))
            q += lace
            if lace < 255:
                packets.append((bytes(packet), where))
                packet, where = bytearray(), []
                if len(packets) == 3:
                    break
        p = pages[-1][1]
    if len(packets) < 3 or packets[2][0][:7] != b"\x05vorbis":
        raise ValueError(f"not an Ogg Vorbis sound: {os.path.basename(src)}")
    setup, where = packets[2]
    big = int.from_bytes(setup, "little")
    pos = 56

    def take(n):
        nonlocal pos
        v = (big >> pos) & ((1 << n) - 1)
        pos += n
        return v

    def put(at, v):                                    # 32 bits at bit ``at`` of the setup packet, into the file
        for k in range(32):
            o, b = where[(at + k) >> 3], (at + k) & 7
            data[o] = (data[o] & ~(1 << b)) | (((v >> k) & 1) << b)

    def scaled(v):
        m = v & 0x1FFFFF
        x = (-m if v & 0x80000000 else m) * 2.0 ** (((v >> 21) & 0x3FF) - 788) * factor
        if x == 0.0:
            return 0
        import math
        fr, ex = math.frexp(abs(x))                    # fr in 0.5..1: 21 bits of it
        m, e = int(round(fr * (1 << 21))), ex - 21
        if m == 1 << 21:
            m, e = m >> 1, e + 1
        return (0x80000000 if x < 0 else 0) | ((e + 788) << 21) | m

    found = 0
    for _ in range(take(8) + 1):
        if take(24) != 0x564342:
            raise ValueError("a codebook of the sound could not be read")
        dim, entries = take(16), take(24)
        if take(1):                                    # ordered lengths
            take(5)
            cur = 0
            while cur < entries:
                cur += take((entries - cur).bit_length())
        else:
            sparse = take(1)
            for _e in range(entries):
                if not sparse or take(1):
                    take(5)
        look = take(4)
        if look:
            for _v in range(2):                        # the least value, the step
                at = pos
                put(at, scaled(take(32)))
            bits = take(4) + 1
            take(1)
            n = entries * dim
            if look == 1:
                n = 0
                while (n + 1) ** dim <= entries:
                    n += 1
            pos += n * bits
            found += 1
    if not found:
        raise ValueError("no values to scale in the sound")
    for a, b in pages:
        data[a + 22:a + 26] = b"\0\0\0\0"
        data[a + 22:a + 26] = struct.pack("<I", _ogg_crc(bytes(data[a:b])))
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    with open(dst, "wb") as f:
        f.write(data)


def make_wind_wav(dst: str, kind: str = "snow", seconds: float = 8.0, rate: int = 22050, seed: int = 7) -> str:
    """A wind loop made here (noise, no recording): ``kind`` 'snow' = a soft steady breeze for falling snow,
    'blizzard' = a strong howling wind with gusts.  Mono 16-bit; the end fades into the start, so the game's
    looping of the rain sound does not click."""
    import numpy as np
    import wave
    rng = np.random.default_rng(seed)
    n = int(seconds * rate)
    x = rng.standard_normal(n + rate)
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / rate)
    band = lambda c, w: np.exp(-(np.log2(np.maximum(f, 1.0) / c) / w) ** 2)    # a band round c Hz, w octaves wide
    if kind == "blizzard":                            # (v1.0.57: most of it was under 300 Hz - small speakers were mute)
        shape = band(520.0, 0.9) + 0.6 * band(950.0, 0.35) + 0.35 * band(1800.0, 0.5) + 0.05 * band(4500.0, 1.0)
    else:
        shape = band(480.0, 0.9) + 0.35 * band(1100.0, 0.7) + 0.06 * band(3500.0, 1.0)
    y = np.fft.irfft(spec * shape, len(x))
    t = np.arange(len(y)) / rate
    if kind == "blizzard":
        env = 0.55 + 0.3 * np.sin(2 * np.pi * t / 3.7) + 0.15 * np.sin(2 * np.pi * t / 1.3 + 1.0)
    else:
        env = 0.75 + 0.25 * np.sin(2 * np.pi * t / 5.1)
    y = y * env
    fade = rate                                       # the last second fades into the first one: a seamless loop
    head, body = y[:fade], y[fade:]
    w = np.linspace(0.0, 1.0, fade)
    body[-fade:] = body[-fade:] * (1.0 - w) + head * w
    y = body[:n]
    y = y / (y.std() + 1e-9) * (0.24 if kind == "blizzard" else 0.16)      # the same loudness as the game's rain, not
    y = np.tanh(y)                                                         # its highest peak
    d = os.path.dirname(dst)
    if d:
        os.makedirs(d, exist_ok=True)
    with wave.open(dst, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes((y * 32767).astype("<i2").tobytes())
    return dst


# ------------------------------------------------------------------------------------------ the snow's winds, one by one
WINDS = ("breeze", "hush", "trees", "gusts", "whistle", "gale",        # (besides 'snow' and 'blizzard', the first two)
         "night", "mountain", "gap", "sleet", "creak", "drift")       # (new ones at the end: each one's noise goes by its place)


def wind_wave(kind: str, seconds: float = 14.0, rate: int = 22050, seed: int = 21):
    """A wind made here, as samples (-1 .. 1), whose end meets its start exactly (everything in it repeats every
    ``seconds``): 'breeze' a very soft one, 'hush' the faint hiss of the flakes falling, 'trees' wind in the branches,
    'gusts' wind that comes and goes, 'whistle' a whistling one (wires, corners), 'gale' a storm that roars and howls, 'night' a
    still night with something far away, 'mountain' a wide wind that swells, 'gap' wind through a window ajar, 'sleet' grains of
    ice that tap, 'creak' loaded branches that creak, 'drift' loose snow the wind drags along the ground."""
    import numpy as np
    n = int(seconds * rate)
    rng = np.random.default_rng(seed + 17 * WINDS.index(kind))
    f = np.fft.rfftfreq(n, 1.0 / rate)

    def noise(*bands):                                    # (Hz, octaves, how much) ...: loudness 1
        shape = sum(g * np.exp(-(np.log2(np.maximum(f, 1.0) / c) / w) ** 2) for c, w, g in bands)
        y = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * shape, n)
        return y / y.std()

    def slow(top, low=0.0, high=1.0):                     # something that wanders between two values, up to ``top`` Hz
        a = np.zeros(len(f), complex)
        k = max(2, int(top * seconds))
        a[1:k + 1] = (rng.standard_normal(k) + 1j * rng.standard_normal(k)) / np.sqrt(np.arange(1, k + 1))
        y = np.fft.irfft(a, n)
        y = (y - y.min()) / np.ptp(y)
        return low + (high - low) * y

    def howl(low, high, top, width):                      # a hollow note that slides between low and high Hz
        hz = slow(top, low, high)
        turns = hz.sum() / rate
        phase = 2 * np.pi * np.cumsum(hz * round(turns) / turns) / rate
        k = np.exp(-(np.fft.fftfreq(n, 1.0 / rate) / width) ** 2)
        g = np.fft.ifft(np.fft.fft(rng.standard_normal(n) + 1j * rng.standard_normal(n)) * k)
        return np.real(g * np.exp(1j * phase)) / np.abs(g).std() / 2.2
    if kind == "breeze":
        y, level = noise((430, 0.8, 1), (950, 0.6, 0.3), (3000, 0.9, 0.03)) * slow(0.35, 0.45, 1.0), 0.085
    elif kind == "hush":
        ticks = np.zeros(n)
        for i in rng.integers(0, n, int(seconds * 26)):   # a flake now and then on cloth, on a leaf
            m = int(rng.integers(20, 70))
            ticks[(i + np.arange(m)) % n] += rng.standard_normal(m) * np.hanning(m) * rng.uniform(0.4, 1.6)
        y = noise((3300, 1.0, 0.55), (6200, 0.7, 0.3), (520, 0.9, 0.45)) * slow(0.3, 0.7, 1.0) + 0.9 * ticks
        level = 0.06
    elif kind == "trees":
        g = slow(0.4, 0.25, 1.0)
        y = noise((520, 0.8, 1), (1100, 0.6, 0.4)) * g + 0.85 * noise((2300, 0.8, 1), (4300, 0.6, 0.5)) * g ** 2 * slow(5.0, 0.35, 1.0)
        level = 0.12
    elif kind == "gusts":
        g = slow(0.5, 0.0, 1.0) ** 1.6
        y = noise((380, 0.8, 1)) * (0.25 + 0.75 * g) + noise((900, 0.7, 1), (2100, 0.7, 0.45)) * g ** 2 * 1.1
        level = 0.16
    elif kind == "whistle":
        g = slow(0.35, 0.3, 1.0)
        y = noise((450, 0.8, 1), (1300, 0.7, 0.25)) * g + 1.25 * howl(560, 980, 0.45, 9.0) * g ** 2 + 0.6 * howl(1150, 1750, 0.6, 14.0) * g ** 3
        level = 0.13
    elif kind == "night":
        y = noise((3000, 1.1, 0.5), (900, 0.9, 0.35)) * slow(0.25, 0.7, 1.0) + 0.55 * howl(360, 520, 0.3, 7.0) * slow(0.25, 0.0, 1.0) ** 2.5
        level = 0.05
    elif kind == "mountain":
        g = slow(0.25, 0.2, 1.0) ** 1.3
        y = noise((400, 0.7, 1), (800, 0.8, 0.7)) * g + 0.55 * noise((1700, 0.9, 1)) * g ** 2 + 0.35 * howl(420, 640, 0.3, 20.0) * g ** 2
        level = 0.17
    elif kind == "gap":
        g = slow(0.6, 0.1, 1.0)
        shake = 1 + 0.25 * slow(9.0, -1.0, 1.0) * g
        y = 0.4 * noise((700, 0.9, 1), (2400, 0.8, 0.3)) * g
        for lo, hi, w, a in ((480, 760, 6.0, 1.0), (730, 1130, 8.0, 0.6), (1450, 2100, 12.0, 0.22)):
            y = y + a * howl(lo, hi, 0.7, w) * g ** 1.7 * shake
        level = 0.13
    elif kind == "sleet":
        g = slow(0.5, 0.45, 1.0)
        taps = np.zeros(n)
        for i in rng.integers(0, n, int(seconds * 420)):  # each grain: a dry tap, some ring a little
            m = int(rng.integers(12, 60))
            u = np.arange(m)
            taps[(i + u) % n] += min(rng.pareto(2.2) + 0.2, 5) * np.exp(-u / (m / 5)) * np.sin(2 * np.pi * rng.uniform(2600, 8200) * u / rate + rng.uniform(0, 6))
        y = 0.6 * noise((600, 0.9, 1), (3800, 1.0, 0.5)) * g + 0.8 * taps / taps.std() * (0.4 + 0.6 * g)
        level = 0.10
    elif kind == "creak":
        g = slow(0.4, 0.25, 1.0)
        y = noise((520, 0.8, 1), (1250, 0.7, 0.4)) * g + 0.5 * noise((2600, 0.9, 1)) * g ** 2
        for at in np.sort(rng.uniform(0, seconds, 9)):    # wood that sticks and slips: a slow row of knocks, through the trunk
            m = int(rng.uniform(0.35, 1.0) * rate)
            u = np.arange(m) / rate
            row = np.zeros(m)
            i = 0.0
            pace = rng.uniform(38, 85)
            while i < m:
                row[int(i)] = rng.uniform(0.5, 1.0)
                i += rate / (pace * rng.uniform(0.8, 1.25) * (0.7 + 0.6 * i / m))
            ker = sum(a * np.exp(-u[:900] / tau) * np.sin(2 * np.pi * h * u[:900]) for h, a, tau in (
                (rng.uniform(380, 520), 1.0, .006), (rng.uniform(820, 1100), 0.8, .004), (rng.uniform(1600, 2300), 0.5, .0025)))
            c = np.convolve(row, ker)[:m] * np.sin(np.pi * np.arange(m) / m) ** 1.2
            y[(int(at * rate) + np.arange(m)) % n] += rng.uniform(0.5, 1.3) * c / (np.abs(c).max() + 1e-9) * 2.0
        level = 0.12
    elif kind == "drift":
        g = slow(0.7, 0.0, 1.0) ** 1.5
        y = 0.45 * noise((480, 0.8, 1)) * (0.3 + 0.7 * g) + noise((3300, 0.8, 1), (6200, 0.7, 0.6)) * (0.12 + g ** 1.5) * slow(12.0, 0.5, 1.0)
        level = 0.11
    else:                                                 # gale
        g = slow(0.6, 0.35, 1.0)
        y = noise((260, 0.7, 1), (620, 0.7, 0.8), (1700, 0.8, 0.35)) * g + 0.75 * howl(330, 620, 0.5, 16.0) * g ** 2
        y = y + 0.6 * noise((2600, 0.9, 1)) * g ** 3
        level = 0.24
    return np.tanh(y / y.std() * level)


def ice_wave(kind: str, rate: int = 44100, seed: int = 5):
    """'freeze' (an icy breath: a cold gust that closes in crackles and a high shimmer) or 'break' (a crack, and the
    pieces falling), as samples."""
    import numpy as np
    rng = np.random.default_rng(seed)
    n = int(rate * {"freeze": 1.7, "creak": 1.3}.get(kind, 1.6))
    t = np.arange(n) / rate
    y = np.zeros(n)

    def band(lo, hi, x=None):                                # noise between two frequencies
        X = np.fft.rfft(rng.standard_normal(n) if x is None else x)
        f = np.fft.rfftfreq(n, 1 / rate)
        X *= 1 / (1 + (lo / np.maximum(f, 1)) ** 6) / (1 + (f / hi) ** 6)
        x = np.fft.irfft(X, n)
        return x / x.std()

    def ping(at, f, tau, amp):                               # a chip of ice: a high note that dies at once
        i = int(at * rate)
        m = min(n - i, int(tau * 7 * rate))
        if m > 8:
            u = np.arange(m) / rate
            y[i:i + m] += amp * np.exp(-u / tau) * np.sin(2 * np.pi * f * u) * np.minimum(1, u * 4000)

    if kind == "freeze":
        rise = np.clip(t / 0.42, 0, 1) ** 1.6 * np.exp(-np.maximum(t - 0.42, 0) / 0.30)
        y += 0.20 * rise * (0.7 * band(1800, 5200) + 0.5 * band(5000, 11000))
        for f, a in ((2093, 0.06), (2637, 0.05), (3136, 0.05), (4186, 0.04), (5274, 0.03)):      # the shimmer
            y += a * np.clip((t - 0.15) / 0.35, 0, 1) * np.exp(-np.maximum(t - 0.5, 0) / 0.38) * \
                np.sin(2 * np.pi * f * (t + 0.0011 * np.sin(2 * np.pi * 6.1 * t + f)))
        for _ in range(95):                                  # it closes: more and more crackles, then few
            at = float(np.clip(rng.normal(0.45, 0.17), 0.05, 1.3))
            ping(at, rng.uniform(2400, 9000), rng.uniform(0.002, 0.010), rng.uniform(0.05, 0.28))
        ping(0.46, 1320, 0.05, 0.40)
        ping(0.47, 3950, 0.16, 0.22)
    elif kind == "creak":                                    # the ice under strain: a groan that slides, ticks, one high note
        ph = 2 * np.pi * np.cumsum(260 + 150 * np.clip(t / 0.5, 0, 1) + 22 * np.sin(2 * np.pi * 13 * t)) / rate
        y += 0.20 * np.clip(t / 0.10, 0, 1) * np.exp(-np.maximum(t - 0.28, 0) / 0.13) * np.sign(np.sin(ph)) * np.abs(np.sin(ph)) ** 0.6
        for _ in range(34):
            ping(float(np.clip(rng.normal(0.34, 0.16), 0.02, 1.0)), rng.uniform(1900, 7600), rng.uniform(0.002, 0.012), rng.uniform(0.08, 0.34))
        for at, f, a in ((0.44, 2350, 0.30), (0.46, 4730, 0.13), (0.62, 3140, 0.14)):
            ping(at, f, 0.14, a)
    else:
        hit = np.exp(-t / 0.028)
        y += 0.42 * hit * band(900, 7000) + 0.45 * np.exp(-t / 0.045) * np.sin(2 * np.pi * 190 * t * (1 - 0.6 * t))
        y += 0.13 * np.exp(-t / 0.17) * band(3500, 12000)
        for at, k, a in ((0.0, 26, 0.26), (0.055, 24, 0.22), (0.12, 26, 0.18)):                 # three cracks
            for _ in range(k):
                ping(at + rng.exponential(0.014), rng.uniform(1700, 8500), rng.uniform(0.008, 0.055), rng.uniform(0.3, 1) * a)
        for _ in range(60):                                  # the pieces on the floor
            at = 0.2 + rng.exponential(0.26)
            if at < 1.45:
                ping(at, rng.uniform(2300, 9500), rng.uniform(0.006, 0.040), rng.uniform(0.3, 1) * 0.15 * np.exp(-(at - 0.2) * 1.7))
    y *= np.minimum(1, (n - np.arange(n)) / (0.12 * rate)) * np.minimum(1, t / 0.0008)
    return 0.92 * np.tanh(1.5 * y / np.abs(y).max()) / np.tanh(1.5)


def write_wav(samples, dst: str, rate: int = 22050) -> str:
    import numpy as np
    import wave
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    samples = np.asarray(samples)
    with wave.open(dst, "wb") as w:
        w.setnchannels(1 if samples.ndim < 2 else samples.shape[1])           # ((n, 2): stereo)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return dst
