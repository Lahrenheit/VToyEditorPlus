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
    out = native(str(tmp_path), os.path.join(HERE, "tools", "snow", "harness.c"), {"CODE": code, "ST": b[D._FST_AT:D._FST_AT + 140]})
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
