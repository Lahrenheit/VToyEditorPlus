"""v1.0.58: the snow's flakes moved by the copy's own code (tools/snow/flakes.c): with the game's shower a flake was made
7 m over the camera and taken back 37 frames later, 2 m down - it was only seen up in the sky, and always as a rain drop
(the material keeps the picture it was registered with)."""
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [HERE, os.path.dirname(os.path.abspath(__file__))]
from vtoy import dllpatch as D  # noqa: E402


def native(tmp, harness, code, extra=()):
    """A tools/ harness built as a 32-bit program round ``code`` and run: its output."""
    gcc = shutil.which("gcc")
    if not gcc:
        pytest.skip("no gcc")
    with open(os.path.join(tmp, "code.h"), "w") as f:
        for n, c in code.items():
            f.write(f"static const unsigned char {n}[]={{" + ",".join(map(str, c)) + "};\n")
    exe = os.path.join(tmp, "h")
    r = subprocess.run([gcc, "-w", "-m32", "-nostdlib", "-static", "-ffreestanding", "-fno-pie", "-no-pie", "-O1",
                        "-fno-stack-protector", "-fno-builtin", "-mno-sse", "-I" + tmp, "-I" + os.path.dirname(harness), *extra, "-o", exe, harness],
                       capture_output=True, text=True)
    if r.returncode:
        assert "error:" not in r.stderr, r.stderr[-800:]
        pytest.skip("no 32-bit gcc: " + r.stderr[-200:])
    r = subprocess.run([exe], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout
    return r.stdout


def test_flakes_fill_the_air_down_to_the_floor(tmp_path):
    b = bytearray(D._SEC_SIZE)
    D._put_flakes(b, True)
    code = open(os.path.join(HERE, "vtoy", "assets", "flakes.bin"), "rb").read()
    out = native(str(tmp_path), os.path.join(HERE, "tools", "snow", "harness.c"), {"CODE": code, "ST": b[D._FST_AT:D._FST_AT + 156]})
    assert "all ok" in out


def test_only_snow_has_the_flakes_code(tmp_path):
    from test_batch30 import _ctf
    src, dst = _ctf(), str(tmp_path / "x.dll")
    code = open(os.path.join(HERE, "vtoy", "assets", "flakes.bin"), "rb").read()
    D.patch_weather(src, dst, calm=True, snow=True)
    assert code in open(dst, "rb").read() and b"GetTickCount" in open(dst, "rb").read()
    D.patch_weather(dst, dst, calm=True)
    assert code not in open(dst, "rb").read()
    D.patch_weather(dst, dst)
    assert open(dst, "rb").read() == open(src, "rb").read()


def quads(tmp, kind, speed, size, length, dust=0.5):
    """What flakes.c draws in one frame of a weather of ``kind`` ahead (+z) of the harness' camera: (n, 4, 9) corners x y z, normal, colour, u v."""
    import numpy as np
    from vtoy import weatherlooks as L
    D.weather_shape_now, D.snow_look_now = (length, dust), (L.PICTURES[kind][next(iter(L.PICTURES[kind]))][0], size)
    try:
        b = bytearray(D._SEC_SIZE)
        D._put_flakes(b, L.KINDS[kind])
    finally:
        D.weather_shape_now = D.snow_look_now = None
    code = open(os.path.join(HERE, "vtoy", "assets", "flakes.bin"), "rb").read()
    with open(os.path.join(tmp, "code.h"), "w") as f:
        for n, d in (("CODE", code), ("ST", b[D._FST_AT:D._FST_AT + 156])):
            f.write(f"static const unsigned char {n}[] = {{{','.join(map(str, d))}}};\n")
    exe = os.path.join(tmp, "q_" + kind)
    r = subprocess.run([shutil.which("gcc") or "gcc", "-w", "-m32", "-nostdlib", "-static", "-ffreestanding", "-fno-pie", "-no-pie", "-O1", "-fno-stack-protector",
                        "-fno-builtin", "-mno-sse", "-I" + tmp, "-DSPEED=" + ",".join(f"{v}" for v in speed), "-o", exe,
                        os.path.join(HERE, "tools", "snow", "harness.c")], capture_output=True, text=True)
    if r.returncode:
        assert "error:" not in r.stderr, r.stderr[-800:]
        pytest.skip("no 32-bit gcc")
    out = subprocess.run([exe, "x"], capture_output=True, timeout=60).stdout
    n = next(k for k in range(1300, 0, -1) if len(out) >= 4 + 144 * k and int.from_bytes(out[-4 - 144 * k:-144 * k], "little") == k)
    q = np.frombuffer(out[-144 * n:], np.dtype([("p", "<f4", 6), ("c", "<u4"), ("uv", "<f4", 2)])).reshape(n, 4)
    return q["p"][..., :3].astype(float), q["c"] >> 24, q["uv"].astype(float)


def test_a_drop_lies_along_its_fall(tmp_path):
    """Rain with a picture of its own: straight down looking level, 1 + length times longer than wide, the top of the picture ahead."""
    import numpy as np
    p, a, uv = quads(str(tmp_path), "rain", (0, -750, 0), 2.0, 16.0)
    wide, long_ = np.linalg.norm(p[:, 0] - p[:, 2], axis=1), np.linalg.norm(p[:, 0] - p[:, 1], axis=1)
    assert len(p) > 500 and np.allclose(long_ / wide, 17, atol=0.3) and 1.3 < wide.min() and wide.max() < 2.7
    d = p[:, 1] - p[:, 0]                                      # corners 0 -> 1: from the bottom of the picture to its top
    assert (d[:, 1] < -0.98 * long_).mean() > 0.97             # its top is lower: ahead
    assert (uv[:, 1, 1] < uv[:, 0, 1]).all() and {(u > .4, v > .4) for u, v in uv[:, 1]} == {(False, False), (True, False), (False, True), (True, True)}
    p, a, uv = quads(str(tmp_path), "rain", (500, -500, 0), 2.0, 16.0)      # a wind from the left: they lean as they go
    d = p[:, 1] - p[:, 0]
    assert np.median(d[:, 0] / -d[:, 1]) == pytest.approx(1, abs=0.05)
    p, a, uv = quads(str(tmp_path), "rain", (0, 0, 750), 2.0, 16.0)         # going away from the eyes: they close in on one point ahead
    d, c = p[:, 1] - p[:, 0], p.mean(1) - [5000, 300, -7000]
    assert ((d[:, :2] * c[:, :2]).sum(1) < 0).mean() > 0.95 and np.linalg.norm(d, axis=1).mean() < 25


def test_the_sand_crosses_from_the_side(tmp_path):
    """A sandstorm: grains laid along the wind, the lower two pictures; some big clouds of the upper two, thinner, turned any way."""
    import numpy as np
    p, a, uv = quads(str(tmp_path), "sand", (600, -15, 0), 34.0, 1.0, 0.4)
    wide, d = np.linalg.norm(p[:, 0] - p[:, 2], axis=1), p[:, 1] - p[:, 0]
    big = uv[:, 1, 1] < 0.4
    assert 0.04 < big.mean() < 0.3 and wide[big].min() > 140 and wide[~big].max() < 52
    g = d[~big]
    assert (g[:, 0] > 0.97 * np.linalg.norm(g, axis=1)).mean() > 0.95        # ahead = to the right, where the wind goes
    assert abs(np.arctan2(d[big][:, 1], d[big][:, 0])).std() > 0.3
    assert a[big].max() <= 0.4 * 236 and a[~big].max() > 200
    p, a, uv = quads(str(tmp_path), "sand", (600, -15, 0), 34.0, 1.0, 0.0)
    assert (uv[:, 1, 1] > 0.4).all()                                         # no dust: only grains
