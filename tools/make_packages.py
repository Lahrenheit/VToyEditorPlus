"""Makes the two downloads of the editor in ``packages/`` (or --out):

    VToyEditorPlus_portable-<version>.zip   with its own Python inside: extract, open "VToyEditor Plus.bat"
    VToyEditorPlus_GitHub-<version>.zip     the code, as it goes in the repository: needs Python 3.10 - 3.13

    python tools/make_packages.py [--only portable|github] [--out folder] [--cache folder]

The portable one is made from python.org's embeddable Python + its tkinter (tcltk.msi) + the wheels of
tools/package/portable_requirements.txt, all of them for Windows 64-bit; it can be made on Windows (msiexec) or on
Linux (msitools).  The downloads stay in the cache folder.  In both only the files of git go in (so no options, logs or
exports of yours); outside a git folder, the files that .gitignore does not name."""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = os.path.join(ROOT, "tools", "package")
PY = "3.13.17"
PY_FILES = {                                                     # file: (address, sha256)
    "embed.zip": (f"https://www.python.org/ftp/python/{PY}/python-{PY}-embed-amd64.zip",
                  "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"),
    "tcltk.msi": (f"https://www.python.org/ftp/python/{PY}/amd64/tcltk.msi",
                  "ae3e5f9dd998b36d14655cd3444d0af906c1849c60aee40994eeb1e460a3cabf"),
}
# the decorations: a folder here, one .7z in the download for GitHub
DECOR = "vtoy/assets/xmas"
# never in a download, whatever git says
NEVER = ["vtoy_editor.json", "imgui.ini", "*.log", "*.pyc", "*.vtlod", "vtoy_editor_error.txt", "*.vpk", "*.spec"]
NEVER_DIRS = {"__pycache__", ".pytest_cache", ".git", "autosave", "export", "vtoy_dlls", "vtoy_history", "_vtoy_update",
              "lods", "prefabs", "out", "build", "dist", "runtime", "packages", ".venv"}
# the portable one is for using the editor, not for changing it
PORTABLE_ONLY = ("vtoy/", "icon/", "docs/Manual_", "run_editor.py")
# what the packages bring and the editor does not use (folders of site-packages)
DROP = ["imgui_bundle/demos_*", "imgui_bundle/*.lib", "pygame/docs", "pygame/examples", "pygame/tests", "Cryptodome/SelfTest",
        "numpy/*/tests", "numpy/tests", "numpy/f2py/tests", "bin", "*/__pycache__"]
CRLF = (".bat", ".txt")


def version() -> str:
    text = open(os.path.join(ROOT, "vtoy", "__init__.py"), encoding="utf-8").read()
    return re.search(r'^APP_REV\s*=\s*["\']([^"\']+)', text, re.M).group(1)


def allowed(rel: str) -> bool:
    parts = rel.split("/")
    return not (NEVER_DIRS & set(parts[:-1]) or any(fnmatch.fnmatch(parts[-1], p) for p in NEVER))


def source_files() -> list:
    """The program's files, as paths from its folder with /."""
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.decode()
        files = [f for f in out.split("\0") if f and os.path.isfile(os.path.join(ROOT, f))]
    except (OSError, subprocess.CalledProcessError):
        files = []
    if not files:
        for d, dirs, names in os.walk(ROOT):
            dirs[:] = [x for x in dirs if x not in NEVER_DIRS]
            files += [os.path.relpath(os.path.join(d, n), ROOT).replace(os.sep, "/") for n in names]
    return sorted(f for f in files if allowed(f))


def data_of(path: str) -> bytes:
    """A file as it goes in the download: the .bat and .txt with Windows' line ends."""
    b = open(path, "rb").read()
    if path.lower().endswith(CRLF):
        b = b.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    return b


def get(cache: str, name: str) -> str:
    url, want = PY_FILES[name]
    p = os.path.join(cache, f"{PY}-{name}")
    if not os.path.isfile(p):
        print("downloading", url)
        with urllib.request.urlopen(url, timeout=120) as r, open(p + ".part", "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(p + ".part", p)
    got = hashlib.sha256(open(p, "rb").read()).hexdigest()
    if got != want:
        os.remove(p)
        raise SystemExit(f"{name}: not the file expected (sha256 {got})")
    return p


def unpack_msi(msi: str, dest: str) -> None:
    if sys.platform == "win32":
        subprocess.run(["msiexec", "/a", os.path.abspath(msi), "/qn", "TARGETDIR=" + os.path.abspath(dest)], check=True)
    else:
        subprocess.run(["msiextract", "-C", dest, msi], check=True, stdout=subprocess.DEVNULL)


def make_runtime(dest: str, cache: str) -> None:
    """Python for Windows with everything the editor uses, in the folder ``dest``."""
    os.makedirs(cache, exist_ok=True)
    tag = "".join(PY.split(".")[:2])
    zipfile.ZipFile(get(cache, "embed.zip")).extractall(dest)
    # tkinter (the open / save dialogs): python.org's embeddable Python comes without it
    with tempfile.TemporaryDirectory() as t:
        unpack_msi(get(cache, "tcltk.msi"), t)
        for n in ("_tkinter.pyd", "tcl86t.dll", "tk86t.dll", "zlib1.dll"):
            shutil.copy2(os.path.join(t, "DLLs", n), dest)
        shutil.copytree(os.path.join(t, "Lib", "tkinter"), os.path.join(dest, "Lib", "tkinter"))
        for n in ("tcl8.6", "tk8.6", "tcl8"):
            shutil.copytree(os.path.join(t, "tcl", n), os.path.join(dest, "tcl", n),
                            ignore=shutil.ignore_patterns("demos", "tzdata"))
    # the packages
    wheels = os.path.join(cache, "wheels")
    shutil.rmtree(wheels, ignore_errors=True)
    subprocess.run([sys.executable, "-m", "pip", "download", "-q", "-d", wheels, "--platform", "win_amd64",
                    "--python-version", ".".join(PY.split(".")[:2]), "--only-binary=:all:",
                    "-r", os.path.join(PACK, "portable_requirements.txt")], check=True)
    site = os.path.join(dest, "Lib", "site-packages")
    for w in sorted(os.listdir(wheels)):
        z = zipfile.ZipFile(os.path.join(wheels, w))
        if w.startswith("msvc_runtime"):                         # (imgui-bundle needs msvcp140.dll: next to python.exe)
            for n in z.namelist():
                if re.search(r"\.data/data/msvcp140(_1|_2)?\.dll$", n):
                    with open(os.path.join(dest, os.path.basename(n)), "wb") as f:
                        f.write(z.read(n))
            continue
        z.extractall(site)
    for d, dirs, names in os.walk(site, topdown=True):
        rel = os.path.relpath(d, site).replace(os.sep, "/")
        for n in list(dirs) + names:
            r = n if rel == "." else f"{rel}/{n}"
            if any(fnmatch.fnmatch(r, p) for p in DROP):
                p = os.path.join(d, n)
                if n in dirs:
                    dirs.remove(n)
                    shutil.rmtree(p)
                else:
                    os.remove(p)
    # where this Python looks: its own folders, the packages and the program (the folder above), nothing else
    with open(os.path.join(dest, f"python{tag}._pth"), "w", newline="\r\n") as f:
        f.write(f"python{tag}.zip\n.\nLib\nLib\\site-packages\n..\n")


def write_zip(out: str, top: str, items: list) -> None:
    """``items``: [(path in the zip, bytes or a path on disk)], all under the folder ``top``."""
    tmp = out + ".part"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, what in items:
            z.writestr(zipfile.ZipInfo.from_file(what, f"{top}/{name}") if isinstance(what, str) else f"{top}/{name}",
                       open(what, "rb").read() if isinstance(what, str) else what, zipfile.ZIP_DEFLATED, 9)
    os.replace(tmp, out)
    print(f"{out}: {len(items)} files, {os.path.getsize(out) / 1048576:.1f} MB")


def decorations_7z() -> bytes:
    """vtoy/assets/xmas in one .7z (500 files that look alike: much smaller together).  The .npz go in it not compressed on
    their own; vtoy/seasonal.py opens it."""
    import py7zr
    src = os.path.join(ROOT, *DECOR.split("/"))
    files = sorted((os.path.relpath(os.path.join(d, n), src) for d, _s, names in os.walk(src) for n in names if n != "opened.txt"),
                   key=lambda r: (os.path.splitext(r)[1], r))
    how = [{"id": py7zr.FILTER_LZMA2, "preset": 9 | py7zr.PRESET_EXTREME, "dict_size": 1 << 26}]
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, "xmas.7z")
        with py7zr.SevenZipFile(p, "w", filters=how) as z:
            for r in files:
                full = os.path.join(src, r)
                if r.endswith(".npz"):
                    flat = os.path.join(t, "flat.npz")
                    with zipfile.ZipFile(full) as a, zipfile.ZipFile(flat, "w", zipfile.ZIP_STORED) as b:
                        for i in a.infolist():
                            b.writestr(zipfile.ZipInfo(i.filename), a.read(i.filename))
                    full = flat
                z.write(full, r.replace(os.sep, "/"))
        return open(p, "rb").read()


def github(out: str) -> str:
    v = version()
    p = os.path.join(out, f"VToyEditorPlus_GitHub-{v}.zip")
    items = [(f, data_of(os.path.join(ROOT, f))) for f in source_files() if not f.startswith(DECOR)]
    here = os.path.join(ROOT, *DECOR.split("/"))
    one = here + ".7z"
    items.append((DECOR + ".7z", decorations_7z() if os.path.isdir(here) else open(one, "rb").read()))
    write_zip(p, "VToyEditorPlus", items)
    return p


def portable(out: str, cache: str) -> str:
    v = version()
    items = [(f, data_of(os.path.join(ROOT, f))) for f in source_files() if f.startswith(PORTABLE_ONLY)
             and not (f == DECOR + ".7z" and os.path.isdir(os.path.join(ROOT, *DECOR.split("/")))) and not f.endswith("/opened.txt")]
    for n in ("VToyEditor Plus.bat", "Abrir mostrando errores.bat"):
        items.append((n, data_of(os.path.join(PACK, n))))
    leeme = open(os.path.join(PACK, "LEEME.txt"), encoding="utf-8").read().replace("{VERSION}", v)
    items.append(("LEEME.txt", b"\xef\xbb\xbf" + leeme.replace("\n", "\r\n").encode("utf-8")))
    with tempfile.TemporaryDirectory() as t:
        rt = os.path.join(t, "runtime")
        os.makedirs(rt)
        make_runtime(rt, cache)
        for d, _dirs, names in os.walk(rt):
            for n in sorted(names):
                full = os.path.join(d, n)
                items.append((os.path.relpath(full, t).replace(os.sep, "/"), full))
        p = os.path.join(out, f"VToyEditorPlus_portable-{v}.zip")
        write_zip(p, "VToyEditorPlus", items)
    return p


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", choices=["portable", "github"])
    ap.add_argument("--out", default=os.path.join(ROOT, "packages"))
    ap.add_argument("--cache", default=os.path.join(tempfile.gettempdir(), "vtoy_packages"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.only != "portable":
        github(a.out)
    if a.only != "github":
        portable(a.out, a.cache)


if __name__ == "__main__":
    main()
