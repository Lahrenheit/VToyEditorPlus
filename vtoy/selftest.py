"""Self-test of the editor (Help > Self-test): checks the game folder, reads every file kind the editor reads, writes
copies of them in a scratch folder and reads them back, patches a copy of a mode DLL, builds a model, exports the open
map to a zip, checks the shortcuts...  Nothing of the game folder is changed: every write goes to a temporary folder.

``run(state, progress=None)`` -> list of ``Check`` (name, status 'ok' / 'warn' / 'fail' / 'skip', detail)."""
from __future__ import annotations

import os
import random
import shutil
import sys
import tempfile
import time
import traceback
import zipfile
from dataclasses import dataclass
from typing import Callable, List, Optional

OK, WARN, FAIL, SKIP = "ok", "warn", "fail", "skip"


@dataclass
class Check:
    name: str
    status: str
    detail: str = ""
    seconds: float = 0.0


class _Warn(Exception):
    """A check that found something to look at, not an error."""


class _Skip(Exception):
    pass


def _game_root(st) -> str:
    fs = getattr(st, "fs", None)
    if fs is None or not getattr(fs, "root", ""):
        raise _Skip("no game folder chosen")
    return fs.root


# ------------------------------------------------------------------------------------------------------------- checks
def c_python(st, tmp):
    import numpy
    parts = [f"Python {sys.version.split()[0]}", f"numpy {numpy.__version__}"]
    missing = []
    for mod in ("PIL", "cv2", "scipy", "OpenGL", "imgui_bundle"):
        try:
            m = __import__(mod)
            parts.append(f"{mod} {getattr(m, '__version__', '')}".strip())
        except Exception:
            missing.append(mod)
    if missing:
        raise _Warn(", ".join(parts) + " | missing: " + ", ".join(missing))
    return ", ".join(parts)


def c_folder(st, tmp):
    root = _game_root(st)
    need = ["scns", "nfos", "texs", os.path.join("comun", "bin", "release")]
    miss = [d for d in need if not os.path.isdir(os.path.join(root, d))]
    if miss:
        raise RuntimeError(f"{root}: missing " + ", ".join(miss))
    probe = os.path.join(root, "scns", f".vtoy_write_test_{os.getpid()}")
    try:
        with open(probe, "wb") as f:
            f.write(b"x")
        os.remove(probe)
    except OSError as e:
        raise _Warn(f"{root}: the editor cannot write in scns ({e}); run it with rights over the game folder")
    return root


def c_dlls(st, tmp):
    from . import gamemode
    rel = st.client_dll_dir() if hasattr(st, "client_dll_dir") else os.path.join(_game_root(st), "comun", "bin", "release")
    if not rel or not os.path.isdir(rel):
        raise RuntimeError(f"no DLL folder ({rel})")
    have = {f.lower() for f in os.listdir(rel)}
    core = ["main.dll", "script.dll", "mp_cliente.dll", "mp_player.dll"]
    modes = sorted({m[1].lower() for m in gamemode.MODES.values()})
    miss_core = [d for d in core if d not in have]
    miss_modes = [d for d in modes if d not in have]
    if miss_core:
        raise RuntimeError("missing: " + ", ".join(miss_core))
    if miss_modes:
        raise _Warn(f"{len(modes) - len(miss_modes)}/{len(modes)} mode DLLs; missing: " + ", ".join(miss_modes))
    return f"{rel}: the game's DLLs and the {len(modes)} mode DLLs"


def c_scenes(st, tmp):
    from .scn import Scene
    root = _game_root(st)
    names = st.scene_names()
    bad = []
    for n in names:
        p = st.fs.find("scns/" + n) or os.path.join(root, "scns", n)
        try:
            sc = Scene.load(p)
            if sc.to_bytes() != open(p, "rb").read():
                bad.append(n + " (writes back different)")
        except Exception as e:
            bad.append(f"{n} ({e})")
    if bad:
        raise _Warn(f"{len(names) - len(bad)}/{len(names)} read and write back the same; " + "; ".join(bad[:6]))
    return f"{len(names)} scenes read and write back byte for byte"


def c_scenes_txt(st, tmp):
    root = _game_root(st)
    p = next((os.path.join(root, f) for f in os.listdir(root) if f.lower() == "scenes.txt"), None)
    if p is None:
        raise _Warn("no scenes.txt in the game folder")
    have = {n.lower() for n in st.scene_names()}
    lines, missing = 0, []
    for raw in open(p, "rb").read().decode("cp1252", "replace").splitlines():
        parts = raw.split()
        if len(parts) < 3 or raw.lstrip().startswith(("//", "#", ";")):
            continue
        lines += 1
        if parts[2].lower() + ".scn" not in have:
            missing.append(parts[2])
    if missing:
        raise _Warn(f"{lines} lines; their scene is missing: " + ", ".join(missing[:8]))
    return f"{lines} lines, every scene is there"


def _open_scene(st):
    if getattr(st, "scene", None) is None or getattr(st, "opt", None) is None:
        raise _Skip("no scene open")


def c_map(st, tmp):
    from .opt import OptMap
    _open_scene(st)
    p = os.path.join(tmp, "map.opt")
    with open(p, "wb") as f:
        f.write(st.opt.to_bytes())
    back = OptMap.load(p)
    a = (len(st.opt.meshes), len(st.opt.props), len(st.opt.decals), len(st.opt.lights))
    b = (len(back.meshes), len(back.props), len(back.decals), len(back.lights))
    if a != b:
        raise RuntimeError(f"wrote {a} (meshes, props, decals, lights), read back {b}")
    if back.to_bytes() != st.opt.to_bytes():
        raise RuntimeError("the map written and read back is not the same")
    return f"{a[0]} meshes, {a[1]} props, {a[2]} decals, {a[3]} lights: written and read back the same"


def c_heightmap(st, tmp):
    from .hm import HeightMap
    _open_scene(st)
    name = str(st.scene.heightmap_name).rstrip("\0").replace("\\", "/")
    hm = getattr(st, "hm_edit", None)
    if hm is None and name:
        hm = st.fs.heightmap(name)
    if hm is None:
        raise _Warn("the open scene has no height map (.hm)")
    p = os.path.join(tmp, "map.hm")
    with open(p, "wb") as f:
        f.write(hm.to_bytes())
    if HeightMap.load(p).to_bytes() != hm.to_bytes():
        raise RuntimeError("the height map written and read back is not the same")
    return "written and read back the same"


def c_textures(st, tmp):
    _open_scene(st)
    names = list(st.scene_textures())
    bad = []
    for n in names:
        try:
            if st.fs.texture(n) is None:
                bad.append(n + " (missing)")
        except Exception as e:
            bad.append(f"{n} ({e})")
    if bad:
        raise _Warn(f"{len(names) - len(bad)}/{len(names)} textures read; " + ", ".join(bad[:8]))
    return f"{len(names)} textures of the map read"


def c_texture_write(st, tmp):
    import numpy as np
    from .app.state_plus7 import convert_image
    src = os.path.join(tmp, "probe.png")
    from PIL import Image
    rgba = np.zeros((64, 64, 4), np.uint8)
    rgba[..., 0] = np.arange(64)[None, :] * 4
    rgba[..., 3] = 255
    rgba[:16, :16, 3] = 0
    Image.fromarray(rgba, "RGBA").save(src)
    out = convert_image(src, os.path.join(tmp, "a"), "tex")
    from .tex import Texture
    t = Texture.load(out)
    back = convert_image(out, os.path.join(tmp, "b"), "png")
    img = np.asarray(Image.open(back).convert("RGBA"))
    if img.shape[:2] != (64, 64) or img[0, 0, 3] > 40 or abs(int(img[40, 40, 0]) - 160) > 24:
        raise RuntimeError("png -> tex -> png changed the picture")
    return f"png -> tex ({type(t).__name__}) -> png"


def c_models(st, tmp):
    _open_scene(st)
    used = sorted({str(getattr(m.parsed, "model_name", "") or "") for m in st.scene.modules if m.parsed is not None} - {""})
    bad = []
    for n in used:
        try:
            if st.fs.model(n.split("/", 1)[-1]) is None and st.fs.model(n) is None:
                bad.append(n + " (missing)")
        except Exception as e:
            bad.append(f"{n} ({e})")
    if bad:
        raise _Warn(f"{len(used) - len(bad)}/{len(used)} models read; " + ", ".join(bad[:8]))
    return f"{len(used)} models of the scene read"


def c_model_build(st, tmp):
    from . import nfobuild, seasonal
    from .nfo import Nfo
    model, pics = seasonal.make("gift_red")
    p = os.path.join(tmp, "gift.nfo")
    nfobuild.save(model, p)
    n = Nfo.load(p)
    return f"a model built (gift: {len(pics)} textures) and read back ({len(n.to_bytes())} bytes)"


def c_weather_dll(st, tmp):
    from . import dllpatch
    root = _game_root(st)
    rel = st.client_dll_dir() if hasattr(st, "client_dll_dir") else os.path.join(root, "comun", "bin", "release")
    if not rel or not os.path.isdir(rel):
        raise _Skip("no DLL folder")
    cand = []
    for f in sorted(os.listdir(rel)):
        if f.lower().endswith(".dll") and f.lower().startswith("mp_"):
            try:
                if dllpatch.can_have_weather(open(os.path.join(rel, f), "rb").read()):
                    cand.append(f)
            except Exception:
                pass
    if not cand:
        raise _Skip("no mode DLL that makes rain")
    src = os.path.join(rel, cand[0])
    dst = os.path.join(tmp, "weather_" + cand[0])
    dllpatch.patch_weather(src, dst, calm=True, drops=1500, snow=True)
    data = open(dst, "rb").read()
    got = dllpatch.weather_drops_snow(data)
    if tuple(got)[:2] != (1500, True) or not dllpatch.weather_calm(data):
        raise RuntimeError(f"patched {cand[0]}: read back {got}")
    return f"a copy of {cand[0]} with snow, 1500 drops and no storm: read back the same"


def c_export(st, tmp):
    _open_scene(st)
    if getattr(st, "dirty_scene", False) or getattr(st, "dirty_map", False):
        raise _Skip("the open map has changes not saved (save it, then test the export)")
    out = os.path.join(tmp, "export_test.zip")
    st.export_map_zip(out, {"author": "selftest", "version": "0", "notes": ""})
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        bad = z.testzip()
    if bad:
        raise RuntimeError(f"the zip is damaged at {bad}")
    scn = [n for n in names if n.lower().endswith(".scn")]
    if not scn:
        raise RuntimeError("the zip has no .scn")
    return f"{len(names)} files, the zip reads back fine"


def c_shortcuts(st, tmp):
    from .app import keymap
    c = keymap.conflicts()
    if c:
        raise _Warn("keys used twice: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in list(c.items())[:6]))
    return f"{len(keymap.bindings())} shortcuts, none used twice"


def c_translations(st, tmp):
    from .language import es, pt, en
    sizes = {m.__name__.rsplit(".", 1)[-1]: len(getattr(m, "STRINGS", getattr(m, "TEXT", {})) or {}) for m in (es, pt, en)}
    return ", ".join(f"{k}: {v} texts" for k, v in sizes.items())


def c_render(st, tmp):
    gl = getattr(st, "_gl_info", None)
    if not gl:
        raise _Skip("no OpenGL window (the self-test ran without the editor's window)")
    return gl


def c_sevenzip(st, tmp):
    from . import sevenzip as sz, unrar
    code = bytes([0x90, 0xE8, 0x10, 0x00, 0x00, 0x00, 0x90, 0x90])
    back = sz.bcj_x86_decode(bytearray(code))
    if len(back) != len(code):
        raise RuntimeError("the x86 filter changed the size")
    tab = unrar.make_table([1, 2, 2])
    if tab[0][0] != 0 or tab[1][0] != 1:
        raise RuntimeError("the RAR Huffman tables are wrong")
    return ".7z reader (LZMA + x86 filter) and RAR reader (RAR 4 / RAR 5) there"


CHECKS = [
    ("Python and its modules", c_python),
    ("Game folder (and can write in it)", c_folder),
    ("Game DLLs (comun/bin/release)", c_dlls),
    ("Every scene (.scn) reads and writes back", c_scenes),
    ("scenes.txt", c_scenes_txt),
    ("Open map (.opt): write and read back", c_map),
    ("Open height map (.hm): write and read back", c_heightmap),
    ("Textures of the open map", c_textures),
    ("Texture converter (png <-> tex)", c_texture_write),
    ("Models (.nfo) of the open scene", c_models),
    ("Model builder (.nfo)", c_model_build),
    ("Weather DLL patch (rain, snow)", c_weather_dll),
    ("Map export (.zip)", c_export),
    ("Shortcuts", c_shortcuts),
    ("Translations", c_translations),
    ("OpenGL (MSAA, anisotropic)", c_render),
    (".7z / .rar readers", c_sevenzip),
]


def run(st, progress: Optional[Callable[[float, str], None]] = None, only=None) -> List[Check]:
    out: List[Check] = []
    tmp = tempfile.mkdtemp(prefix="vtoy_selftest_")
    todo = [(n, f) for n, f in CHECKS if only is None or n in only or f.__name__ in only]
    try:
        for i, (name, fn) in enumerate(todo):
            if progress is not None:
                progress(i / max(1, len(todo)), name)
            t0 = time.perf_counter()
            try:
                detail = fn(st, tmp) or ""
                status = OK
            except _Warn as e:
                status, detail = WARN, str(e)
            except _Skip as e:
                status, detail = SKIP, str(e)
            except Exception as e:
                status = FAIL
                tb = traceback.extract_tb(e.__traceback__)[-1]
                detail = f"{type(e).__name__}: {e} ({os.path.basename(tb.filename)}:{tb.lineno})"
            out.append(Check(name, status, str(detail), time.perf_counter() - t0))
        if progress is not None:
            progress(1.0, "")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def report(checks: List[Check], version: str = "") -> str:
    mark = {OK: "OK  ", WARN: "WARN", FAIL: "FAIL", SKIP: "--  "}
    lines = [f"vtoy self-test {version}  {time.strftime('%Y-%m-%d %H:%M')}", ""]
    for c in checks:
        lines.append(f"[{mark[c.status]}] {c.name} ({c.seconds:.1f}s)")
        if c.detail:
            lines.append(f"       {c.detail}")
    n = {s: sum(c.status == s for c in checks) for s in (OK, WARN, FAIL, SKIP)}
    lines += ["", f"{n[OK]} ok, {n[WARN]} to look at, {n[FAIL]} failed, {n[SKIP]} skipped"]
    return "\n".join(lines)
