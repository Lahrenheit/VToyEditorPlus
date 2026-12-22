"""v1.0.60: the standard mode DLLs kept by the editor and put back (vtoy/app/state_stockdlls.py)."""
import os
import shutil
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tests")]
from vtoy import dllpatch as D, freezetag as F  # noqa: E402
from vtoy.app import state_stockdlls as S  # noqa: E402

SRC = os.path.join(os.environ.get("VTOY_DATA", ""), "clientedlls", "comun", "bin", "release")
pytestmark = pytest.mark.skipif(not os.path.isfile(os.path.join(SRC, "mp_deathMatchTeam.dll")), reason="no game DLLs")
NAMES = ("mp_deathMatch.dll", "mp_deathMatchTeam.dll", "mp_DestroyTheTarget.dll", "mp_CaptureTheFlag.dll")


def _setup(tmp_path, monkeypatch):
    from test_batch7 import _st
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    st = _st(str(tmp_path), "mp_dmt_garaje.scn")
    dirs = {}
    for k in ("cli", "srv"):
        d = tmp_path / k / "comun" / "bin" / "release"
        d.mkdir(parents=True)
        dirs[k] = str(d)
        for n in NAMES:
            data = open(os.path.join(SRC, n), "rb").read()
            (d / n).write_bytes(data if k == "cli" else D.server_dll(data))
    settings.set("client_dll_dir", dirs["cli"])
    settings.set("server_dir", str(tmp_path / "srv"))
    st.custom_dlls = {}
    monkeypatch.setattr(st, "dll_search_dirs", lambda: [dirs["cli"]])
    return st, dirs["cli"], dirs["srv"]


def _states(st):
    return {(r["where"], r["name"]): r["state"] for r in st.std_dlls_status()}


def test_every_standard_dll_is_known():
    for r in ("clientedlls", "comun"):
        d = os.path.join(os.environ["VTOY_DATA"], r, "comun", "bin", "release")
        for n in S.standard_names():
            if os.path.isfile(os.path.join(d, n)):
                data = open(os.path.join(d, n), "rb").read()
                assert S.not_standard(n, data) == "", n
                srv = D.server_dll(data)
                if srv is not None:                       # (mp_CArmas.dll does not use the engine: one for both)
                    assert S.not_standard(n, srv, "server") == "" and S.not_standard(n, srv) == "it is the server's copy", n


def test_save_and_restore(tmp_path, monkeypatch):
    st, cli, srv = _setup(tmp_path, monkeypatch)
    team = os.path.join(cli, "mp_deathMatchTeam.dll")
    good = open(team, "rb").read()
    assert set(v for k, v in _states(st).items() if k[1] != F.STANDARD) == {"unsaved"}
    assert "4" not in st.restore_standard_dlls() and open(team, "rb").read() == good            # nothing saved: nothing done
    assert "8 saved" in st.save_standard_dlls() and "0 saved, 8 already" in st.save_standard_dlls()
    # a map's copy over the standard one, one gone, one replaced on the server
    F.patch(team, team)
    frozen = open(team, "rb").read()
    os.remove(os.path.join(cli, "mp_CaptureTheFlag.dll"))
    shutil.copyfile(os.path.join(cli, "mp_deathMatch.dll"), os.path.join(srv, "mp_deathMatch.dll"))
    s = _states(st)
    assert s["game", "mp_deathMatchTeam.dll"] == "changed" == s["server", "mp_deathMatch.dll"]
    assert s["game", "mp_CaptureTheFlag.dll"] == "missing" and s["game", "mp_deathMatch.dll"] == "ok"
    msg = st.save_standard_dlls(True)                                    # saving again never keeps the wrong one
    assert "it plays Congelados" in msg and open(os.path.join(st.std_dlls_dir("game"), "mp_deathMatchTeam.dll"), "rb").read() == good
    shutil.copyfile(os.path.join(st.std_dlls_dir("server"), "mp_CaptureTheFlag.dll"), os.path.join(srv, "mp_deathMatch.dll"))
    assert "3 put back" in st.restore_standard_dlls()
    assert open(team, "rb").read() == good and os.path.isfile(os.path.join(cli, "mp_CaptureTheFlag.dll"))
    assert open(os.path.join(st.std_dlls_dir("replaced"), "game", "mp_deathMatchTeam.dll"), "rb").read() == frozen
    assert {v for k, v in _states(st).items() if k[1] != F.STANDARD} == {"ok"}
    assert "nothing" in st.restore_standard_dlls()


def test_freeze_tag_needs_no_copy(tmp_path, monkeypatch):
    st, cli, srv = _setup(tmp_path, monkeypatch)
    row = [r for r in st.std_dlls_status() if r["name"] == F.STANDARD]
    assert [(r["where"], r["state"], r["saved"]) for r in row] == [("game", "missing", True), ("server", "missing", True)]
    st.restore_standard_dlls(row)
    a, b = (open(os.path.join(d, F.STANDARD), "rb").read() for d in (cli, srv))
    assert F.version(a) == F.version(b) == F.VERSION and D.imports_of(b, D.SERVER_IMPORT) and not D.imports_of(a, D.SERVER_IMPORT)
    shutil.copyfile(os.path.join(cli, "mp_deathMatch.dll"), os.path.join(cli, F.STANDARD))
    assert _states(st)["game", F.STANDARD] == "changed" and "1 put back" in st.restore_standard_dlls()
    at = a.index(F.TAG) + len(F.TAG)
    open(os.path.join(cli, F.STANDARD), "wb").write(a[:at] + bytes([F.VERSION + 1]) + a[at + 1:])
    assert _states(st)["game", F.STANDARD] == "newer" and "nothing" in st.restore_standard_dlls()


def test_the_game_open(tmp_path, monkeypatch):
    st, cli, _srv = _setup(tmp_path, monkeypatch)
    st.save_standard_dlls()
    dst = os.path.join(cli, "mp_deathMatch.dll")
    open(dst, "wb").write(b"MZ other")
    real = os.replace
    monkeypatch.setattr(os, "replace", lambda a, b: (_ for _ in ()).throw(PermissionError(13, "in use")) if b == dst else real(a, b))
    msg = st.restore_standard_dlls()
    assert "NOT put back" in msg and "close the game" in msg and open(dst, "rb").read() == b"MZ other"
    assert not os.path.exists(dst + ".vtoytmp")
