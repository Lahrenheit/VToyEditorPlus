"""The two downloads (tools/make_packages.py) and which one each kind of program updates itself with."""
import io
import os
import sys
import tempfile
import zipfile

import _path  # noqa: F401

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import make_packages as mp  # noqa: E402

BAD = ("vtoy_editor.json", "imgui.ini", ".log", ".pyc", ".vtlod", ".vpk")


def test_github_package_has_the_code_and_nothing_of_yours():
    with tempfile.TemporaryDirectory() as t:
        z = zipfile.ZipFile(mp.github(t))
        names = [n.split("/", 1)[1] for n in z.namelist()]
        for want in ("run_editor.py", "run_editor.bat", "requirements.txt", "README.md", "README_es.md", ".gitignore",
                     "vtoy/__init__.py", "tools/make_packages.py", "tools/package/LEEME.txt", "docs/img/es/mapa.jpg"):
            assert want in names, want
        assert not [n for n in names if n.endswith(BAD) or n.startswith("runtime/")]
        assert b"\r\n" in z.read("VToyEditorPlus/run_editor.bat")
        # every picture and file the READMEs link to is there
        import re
        for r in ("README.md", "README_es.md", "README_en.md", "README_pt.md"):
            text = z.read("VToyEditorPlus/" + r).decode("utf-8")
            for link in re.findall(r"\]\(([^)#]+)\)", text):
                assert link.startswith("http") or link in names, (r, link)


def test_decorations_go_in_one_7z(tmp_path, monkeypatch):
    import numpy as np
    from vtoy import seasonal
    z = zipfile.ZipFile(mp.github(str(tmp_path)))
    names = [n.split("/", 1)[1] for n in z.namelist()]
    assert "vtoy/assets/xmas.7z" in names and not [n for n in names if n.startswith("vtoy/assets/xmas/")]
    src = seasonal.PACK_DIR
    d = tmp_path / "xmas"
    (tmp_path / "xmas.7z").write_bytes(z.read("VToyEditorPlus/vtoy/assets/xmas.7z"))
    monkeypatch.setattr(seasonal, "PACK_DIR", str(d))
    monkeypatch.setattr(seasonal, "PACK_7Z", str(d) + ".7z")
    seasonal._open_pack()
    a = sorted(os.path.relpath(os.path.join(r, n), src) for r, _s, f in os.walk(src) for n in f if n != "opened.txt")
    assert len(a) > 400 and seasonal.PACK_DIR == str(d)
    for n in a:
        p, q = os.path.join(src, n), os.path.join(str(d), n)
        if n.endswith(".npz"):
            x, y = np.load(p), np.load(q)
            assert x.files == y.files and all((x[k] == y[k]).all() for k in x.files)
        else:
            assert open(p, "rb").read() == open(q, "rb").read()
    os.remove(str(d / "index.json"))                           # opened once only
    seasonal._open_pack()
    assert not (d / "index.json").exists()


def test_what_is_not_packed_yet(tmp_path):
    from vtoy import vpk
    d, v = tmp_path / "data", str(tmp_path / "demo.vpk")
    (d / "scns").mkdir(parents=True)
    (d / "texs" / "x").mkdir(parents=True)
    for n, b in (("scns/a.scn", b"aaa"), ("scns/b.scn", b"bbb"), ("scns/a.scn.bak", b"old"), ("texs/x/c.tex", b"c" * 99)):
        (d / n).write_bytes(b)
    os.utime(d / "scns/b.scn", (1.1e9, 1.1e9))
    vpk.repack(str(d), v)
    assert vpk.pending(str(d), v) == []
    vpk.unpack(v, str(tmp_path / "out"))
    assert vpk.pending(str(tmp_path / "out"), v) == [] and not (tmp_path / "out/scns/a.scn.bak").exists() and (d / "scns/a.scn.bak").exists()
    (d / "scns/b.scn").write_bytes(b"bbX")                      # the same size
    (d / "scns/n.scn").write_bytes(b"n")
    os.remove(d / "texs/x/c.tex")
    os.utime(d / "scns/a.scn", (1, 1))                          # only its date
    same = {}
    assert vpk.pending(str(d), v, same) == ["scns/b.scn", "scns/n.scn", "- texs/x/c.tex"] and "scns/a.scn" in same
    vpk.repack(str(d), v)
    assert vpk.pending(str(d), v, same) == []


def test_batch_files_are_plain_ascii():
    for p in ("run_editor.bat", "tools/package/VToyEditor Plus.bat", "tools/package/Abrir mostrando errores.bat"):
        mp.data_of(os.path.join(ROOT, p)).decode("ascii")


def test_each_kind_of_program_updates_with_its_own_file():
    from vtoy import updater
    names = ["VToyEditorPlus-v1.0.67.zip", "VToyEditorPlus_GitHub-v1.0.67.zip", "VToyEditorPlus_portable-v1.0.67.zip"]
    rel = {"tag": "v1.0.67", "assets": [{"name": n, "url": "https://dl/" + n, "size": 1} for n in names], "zipball": "https://z"}
    pick = lambda r, k: (updater.pick_asset(r, k) or {}).get("name")
    assert [pick(rel, k) for k in ("exe", "source", "portable")] == names
    only = dict(rel, assets=rel["assets"][2:])
    assert pick(only, "exe") is None                              # (never the portable one over the .exe)
    assert updater.pick_asset(only, "source")["url"] == "https://z"
    assert pick(dict(rel, assets=rel["assets"][:2]), "portable") == names[1]      # (its Python stays)
    # what the programs published until now do: the first .zip by name must stay the .exe's
    assert sorted(names)[0] == names[0]


def test_what_can_replace_each_kind():
    from vtoy import updater
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(os.path.join(t, "vtoy"))
        open(os.path.join(t, "run_editor.py"), "w").close()
        assert updater.program_files(t, "portable") and updater.program_files(t, "source") and not updater.program_files(t, "exe")
        open(os.path.join(t, "VToyEditor.exe"), "w").close()
        assert updater.program_files(t, "exe")


def test_launcher_shows_an_error(monkeypatch):
    import run_editor
    err = io.StringIO()
    monkeypatch.setattr(sys, "stderr", err)
    run_editor.tell("Traceback\nValueError: x")
    assert "ValueError: x" in err.getvalue() and not run_editor.PORTABLE
