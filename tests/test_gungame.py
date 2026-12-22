"""v1.0.64: Carrera Armada (gun game): the levels (weapon, kills, rounds) and the title of the table of points (vtoy/gungame.py)."""
import os
import shutil
import struct
import subprocess
import sys
import zipfile

import pytest

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [HERE, os.path.dirname(os.path.abspath(__file__))]
from vtoy import dllpatch as D, gungame as G  # noqa: E402


def _pair():
    d = os.path.join(os.environ.get("VTOY_DATA", ""), "comun", "comun", "bin", "release")
    if not os.path.isfile(os.path.join(d, G.ARMAS)):
        pytest.skip("no Carrera Armada")
    return os.path.join(d, G.MODE), os.path.join(d, G.ARMAS)


def _names(d, pe=None):
    pe = pe or D._PE(bytearray(d))
    o, out = D._rva_to_off(pe, struct.unpack_from("<I", d, pe.pe + 24 + 104)[0]), []
    while struct.unpack_from("<I", d, o + 12)[0]:
        n = D._rva_to_off(pe, struct.unpack_from("<I", d, o + 12)[0])
        out.append(d[n:d.index(0, n)].decode())
        o += 20
    return out


def test_the_levels(tmp_path):
    mode, armas = _pair()
    src = open(armas, "rb").read()
    assert G.levels(src) == G.STOCK and sum(k for _w, k, _r in G.STOCK) == 50 and G.levels(open(mode, "rb").read()) is None
    assert set(G.WEAPONS) <= set(D.WEAPON_IDS)
    dst = str(tmp_path / "a.dll")
    G.patch_armas(armas, dst, G.STOCK)
    assert open(dst, "rb").read() == src                                  # nothing changed: the same bytes
    lv = [(6, 2, 99)] + [(8, 1, 20)] * 10 + [(G.KNIFE, 3, 0)]
    G.patch_armas(armas, dst, lv, "mp_CarreraArmada_mp_ca_x.dll")
    d = open(dst, "rb").read()
    s = G._sites(d)
    assert G.levels(d) == lv and {d[a] for a in s["limit"]} == {15} and D.fix_relocs(d) == d
    pe = D._PE(bytearray(d))
    sec = D._section(pe, G.SEC)
    assert d[sec["ro"]:].startswith(b"mp_CarreraArmada_mp_ca_x.dll\0") and struct.pack("<I", pe.base + sec["va"]) in d[:sec["ro"]]
    for bad in (lv[:5], [(G.KNIFE, 2, 0)] + lv[1:], [(6, 2, 0)] + lv[1:], lv[:-1] + [(8, 0, 5)], [(6, 50, 9)] * 12, [(17, 1, 1)] + lv[1:]):
        with pytest.raises(ValueError):
            G.check(bad)
    assert G.check([(G.KNIFE, 0, 0)] + lv[1:])                            # (0 kills: that level is skipped)
    with pytest.raises(ValueError):
        G.patch_armas(mode, dst, lv)


def test_the_title(tmp_path):
    mode, _a = _pair()
    dst = str(tmp_path / "m.dll")
    r = G.patch_mode(mode, dst, "ÉPICA ñandú", "mp_CArmas_mp_ca_x.dll")
    g, d = open(mode, "rb").read(), open(dst, "rb").read()
    assert G.settings(g) is None and (r["title"], r["armas"]) == ("EPICA ñandú", "mp_CArmas_mp_ca_x.dll")
    assert (G.settings(d)["title"], G.settings(d)["armas"]) == (r["title"], r["armas"])
    two = str(tmp_path / "m2.dll")                                         # changed again: the same as made at once
    G.patch_mode(dst, two, "OTRO")
    G.patch_mode(mode, str(tmp_path / "m3.dll"), "OTRO")
    assert open(two, "rb").read() == open(tmp_path / "m3.dll", "rb").read()
    G.patch_mode(two, two, "")
    e = open(two, "rb").read()
    k = [i for i in range(0x1000, len(g)) if e[i] != g[i]]
    assert G.settings(e)["title"] == "" and set(k) <= set(range(r["was"][0][0], r["was"][0][0] + 4))                          # and the game's title again: its code as it was
    assert G.armas_of(g) == G.ARMAS and G.armas_of(d) == "mp_CArmas_mp_ca_x.dll"
    assert _names(d) == [n if n != G.ARMAS else "mp_CArmas_mp_ca_x.dll" for n in _names(g)] and D.fix_relocs(d) == D.fix_relocs(d)
    if not shutil.which("gcc"):
        return
    # its code, run: the text's CString, and nothing else touched
    pe = D._PE(bytearray(d))
    sec = D._section(pe, G.SEC)
    code = ",".join(map(str, d[sec["ro"]:sec["ro"] + 0x100]))
    c = tmp_path / "t.c"
    c.write_text("static unsigned char B[256] __attribute__((aligned(4096)))={%s};\n" % code + r'''
static int sys(int n,int a,int b,int c){ int r; __asm__ volatile("int $0x80":"=a"(r):"a"(n),"b"(a),"c"(b),"d"(c):"memory"); return r; }
void _start(void){ int d=0,a=0x1234,k; char** s; sys(125,(int)B,4096,7);
  __asm__ volatile("call *%2":"=d"(d),"+a"(a):"r"(B)); s=(char**)d; k=((int*)d)[1];
  sys(4,1,(int)s[0],k-1); sys(1,a==0x1234&&s[0][k-1]==0?0:1,0,0); for(;;); }''')
    e = str(tmp_path / "t")
    b = subprocess.run(["gcc", "-m32", "-nostdlib", "-static", "-fno-pie", "-no-pie", "-fno-stack-protector", "-o", e, str(c)], capture_output=True)
    if b.returncode:
        pytest.skip("no 32-bit gcc")
    p = subprocess.run([e], capture_output=True)
    assert p.returncode == 0 and p.stdout.decode("cp1252") == "EPICA ñandú"


def test_from_the_editor(tmp_path):
    from test_batch7 import _st
    mode, armas = _pair()
    st = _st(str(tmp_path), "mp_dm_almacen.scn")
    st.game_dir = os.path.join(os.environ["VTOY_DATA"], "comun")
    st.set_game_mode("CA")
    st.save_scene_as("mp_ca_almacen")
    name = lambda: str(st.scene.main_module_name).rstrip("\0")                     # noqa: E731
    assert name() == G.MODE and st.gun_levels() == (G.STOCK, "") and st.gun_settings() is None
    msg = st.make_gun_dll()                                                        # only the title: the usual weapons' DLL
    assert name() == "mp_CarreraArmada_mp_ca_almacen.dll" and st.gun_levels() == (G.STOCK, G.TITLE) and "50 kills" in msg and st.game_mode() == "CA"
    st.save_map(); st.save_scene()
    z = str(tmp_path / "m.zip")
    st.export_map_zip(z)
    names = set(zipfile.ZipFile(z).namelist())
    assert {"dll/mp_CarreraArmada_mp_ca_almacen.dll", "serverdll/mp_CarreraArmada_mp_ca_almacen.dll"} <= names
    lv = [(6, 2, 99)] + G.STOCK[1:]
    st.make_gun_dll(lv, "MI CARRERA")
    assert st.gun_levels() == (lv, "MI CARRERA") and st.gun_settings()["armas"] == "mp_CArmas_mp_ca_almacen.dll"
    st.make_weather_dll(True, False, False, snow=True)                              # the snow keeps them
    assert st.gun_levels() == (lv, "MI CARRERA") and D.weather_snow(open(st.mode_dll_source(), "rb").read())
    st.make_gun_dll(lv, "OTRA")                                                    # and they keep the snow
    assert st.gun_levels() == (lv, "OTRA") and D.weather_snow(open(st.mode_dll_source(), "rb").read())
    st.save_scene()
    st.export_map_zip(z, info={"author": "x", "version": "1"})
    zf = zipfile.ZipFile(z)
    assert {f"{f}/{n}_mp_ca_almacen.dll" for f in ("dll", "serverdll") for n in ("mp_CarreraArmada", "mp_CArmas")} <= set(zf.namelist())
    assert G.levels(zf.read("serverdll/mp_CArmas_mp_ca_almacen.dll")) == lv
    assert "uzi 2, escopeta recortada 4" in zf.read("LEEME_mp_ca_almacen.txt").decode("utf-8")
    for new, snow in (("mp_ca_dos", True), ("mp_ca_tres", False)):                 # renamed: the pair follows, with the snow and without
        st.make_weather_dll(snow, False, False, snow=snow)
        st.save_map(); st.save_scene()
        st.rename_map(new)
        assert name() == f"mp_CarreraArmada_{new}.dll" and st.gun_levels() == (lv, "OTRA") and st.gun_settings()["armas"] == f"mp_CArmas_{new}.dll"
        a = open(st.find_game_dll(f"mp_CArmas_{new}.dll"), "rb").read()
        assert f"mp_CarreraArmada_{new}.dll\0".encode() in a and G.armas_of(open(st.mode_dll_source(), "rb").read()) == f"mp_CArmas_{new}.dll"
        assert bool(D.weather_snow(open(st.mode_dll_source(), "rb").read())) is snow
    st.make_weather_dll(False, False, False)
    assert "as it comes" in st.make_gun_dll(None, "") and name() == G.MODE and st.gun_levels() == (G.STOCK, "")
