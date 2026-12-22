"""v1.0.58: Congelados (Freeze Tag) - a copy of the game's team deathmatch DLL with its own rules (vtoy/freezetag.py; the rules are
tools/freeze/freeze.c, played here by tools/freeze/harness.c)."""
import os
import shutil
import struct
import sys
import zipfile

import pytest

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [HERE, os.path.dirname(os.path.abspath(__file__))]
from vtoy import dllpatch as D, freezetag as F  # noqa: E402


def _dmt():
    from test_batch30 import _ctf
    p = _ctf().replace("mp_CaptureTheFlag", "mp_deathMatchTeam")
    if not os.path.isfile(p):
        pytest.skip("no mp_deathMatchTeam.dll")
    return p


def test_the_rules(tmp_path):
    from test_snowflakes import native
    assert "all ok" in native(str(tmp_path), os.path.join(HERE, "tools", "freeze", "harness.c"), {"CODE": F.code()})


def test_the_copy(tmp_path):
    src, dst = _dmt(), str(tmp_path / "f.dll")
    g = open(src, "rb").read()
    F.patch(src, dst, {"thaw": 4, "radius": 250})
    d = open(dst, "rb").read()
    assert F.settings(g) is None and F.settings(d) == dict(F.DEFAULTS, thaw=4.0, radius=250)
    F.patch(src, str(tmp_path / "h.dll"), {"no_death": False, "ice1": "azul"})
    h = F.settings(open(tmp_path / "h.dll", "rb").read())
    assert h["no_death"] is False and (h["ice0"], h["ice1"]) == ("rojo", "azul")      # team 0 is the red one
    assert (F.DEFAULTS["ice0"], F.DEFAULTS["ice1"]) == ("rojo", "amarillo")
    assert D.fix_relocs(d) == d
    pe = D._PE(bytearray(d))
    names = set(D._iat_names(d, pe).values())
    assert {n.decode() for n in F._ORDER} <= names and {n for n in D._iat_names(g, D._PE(bytearray(g))).values()} <= names
    sec = D._section(pe, F.SEC)
    imp = struct.unpack_from("<%di" % len(F._ORDER), d, sec["ro"] + F.PARAMS)
    iat = D._iat_names(d, pe)
    assert [iat[pe.base + sec["va"] + o].encode() for o in imp] == list(F._ORDER)
    run = pe.va_of(D._scene_run(d, pe))
    assert struct.unpack_from("<i", d, sec["ro"] + F.PARAMS + F._RUN_AT)[0] + pe.base + sec["va"] == run
    at = g.find(struct.pack("<I", run))                          # the vtable: its Run and, before it, its end
    end = struct.unpack_from("<I", g, at - 4)[0]
    assert struct.unpack_from("<II", d, at - 4) == (pe.base + sec["va"] + 8, pe.base + sec["va"])
    assert struct.unpack_from("<i", d, sec["ro"] + F.PARAMS + F._RUN_AT + 4)[0] + pe.base + sec["va"] == end
    s = D.server_dll(d)                                          # the server has no demo.vpk of the game's window
    spe = D._PE(bytearray(s))
    assert F.settings(s) == F.settings(d) and D._PACK_IMPORT.decode() not in D._iat_names(s, spe).values()
    for nm in (D._PACK_IMPORT,) + D._ICE_ONLY:
        if nm.decode() not in D._iat_names(g, D._PE(bytearray(g))).values():
            assert struct.unpack_from("<i", s, sec["ro"] + F.PARAMS + 4 * F._ORDER.index(nm))[0] == 0
            assert nm.decode() not in D._iat_names(s, spe).values()
    assert b"?LoadNFO" not in d[sec["ro"]:sec["ro"] + F.SIZE]                    # (that one loads a whole map: it closed the game)
    with pytest.raises(ValueError):
        F.patch(dst, str(tmp_path / "g.dll"))


def test_the_texts(tmp_path):
    """Every word of the mode can be changed; the game's letters have few accents and some colours."""
    src, dst = _dmt(), str(tmp_path / "f.dll")
    assert F.clean_text("ÁRBOL ünico ñandú ¡{rojo}{1}{2} {x}") == "ARBOL unico ñandú ¡{rojo}12 x"
    assert F.clean_text("{1} {2}", 2) == "{1} {2}" and F.shown_length("{rojo}{1} de") == 5
    F.patch(src, dst, {"texts": {"title": "HIELO", "rescue": "{verde}{2} libre por {1}", "last": "", "frozen": F.MESSAGES["frozen"], "nope": "x"},
                       "clock": 2.5, "creak": 0, "names": "123456", "size": 16, "sounds": ("a", "vtoy_hielo_romper", "")})
    d = open(dst, "rb").read()
    r = F.settings(d)
    assert r["texts"] == {"title": "HIELO", "rescue": "{verde}{2} libre por {1}", "last": ""} and r["sounds"] == ("a", "vtoy_hielo_romper", "")
    assert (r["clock"], r["creak"], r["names"], r["size"]) == (2.5, 0, "123456", 16) and not F.is_usual(r)
    o = D._section(D._PE(bytearray(d)), F.SEC)["ro"]
    n = struct.unpack_from("<14I", d, o + F.PARAMS + F._RULES_AT)
    assert n[9:] == (150000, 1, 0, 0xFF123456, 16)
    at = struct.unpack_from("<20i", d, o + F.PARAMS + F._RULES_AT + 56)
    said = dict(zip((*F.MESSAGES, *F.BOARD), [d[o + q:].split(b"\0")[0] if q else b"" for q in at]))
    assert said["rescue"] == b"\x03\x12 libre por \x11" and said["last"] == b"" == said["points"] and said["title"] == b"HIELO"
    assert said["frozen"].decode("cp1252") == F.MESSAGES["frozen"]
    usual = {**F.MESSAGES, **F.BOARD}
    assert all(F.clean_text(t, F.BLANKS.get(k, 0)) == t and F.shown_length(t) <= 1024 // 20 for k, t in usual.items())
    F.patch(src, dst, {"texts": usual})
    assert F.is_usual(F.settings(open(dst, "rb").read()))
    with pytest.raises(ValueError):
        F.patch(src, dst, {"texts": {k: "x" * 400 for k in F.MESSAGES}})


def test_the_ice(tmp_path):
    from vtoy.nfo import Nfo
    from vtoy.tex import Texture
    got = F.make_ice(str(tmp_path), {"ice0": "azul", "ice1": "rojo"})
    assert [os.path.basename(p) for p in got] == ["hielo_azul.NFO", "vtoy_hielo_azul.tex", "hielo_azul_roto.NFO", "vtoy_hielo_azul_roto.tex",
                                                  "hielo_rojo.NFO", "vtoy_hielo_rojo.tex", "hielo_rojo_roto.NFO", "vtoy_hielo_rojo_roto.tex"] \
        + ["vtoy_hielo_congelar.ogg"] * 2 + ["vtoy_hielo_romper.ogg"] * 2 + ["vtoy_hielo_cruje.ogg"] * 2
    assert all(open(p, "rb").read(4) == b"OggS" for p in got[8:]) and {os.path.basename(os.path.dirname(p)) for p in got[8:]} == {"hqwavs", "lqwavs"}
    got = got[:8]
    assert all(Nfo.parse(open(p, "rb").read()) for p in got[::2])
    pic = [Texture.load(p).decode().astype(int) for p in got[1::2]]
    mid = [a[128:384, 128:384].reshape(-1, 4).mean(0) for a in pic]
    assert mid[0][2] > mid[0][0] + 40 and mid[2][0] > mid[2][2] + 40 and mid[0][3] < 110      # blue, red, seen through
    assert (pic[1][..., 3] > 200).mean() > (pic[0][..., 3] > 200).mean() + 0.02                # cracked
    y = F.ice_picture("amarillo", False)[128:384, 128:384].reshape(-1, 4).mean(0)
    assert y[0] > y[2] + 40 and y[1] > y[2] + 40


def test_from_the_editor(tmp_path):
    from test_batch7 import _st
    from vtoy.binutil import VStr
    st = _st(str(tmp_path), "mp_dm_almacen.scn")
    game = str(tmp_path / "mp_deathMatchTeam.dll")
    shutil.copyfile(_dmt(), game)
    st.scene.main_module_name = VStr(b"mp_deathMatchTeam.dll\0")
    st.custom_dlls = {"mp_deathmatchteam.dll": game}
    assert st.freeze_settings() is None
    msg = st.make_freeze_dll(thaw=5, rounds=7)
    assert "never by himself" in msg and "in 5 s" in msg and "mp_cont_almacen" in msg and st.freeze_settings()["auto"] == 0.0 and st.game_mode() == "CONT"
    assert os.path.basename(st.mode_dll_source()) == "mp_FreezeTag_mp_dm_almacen.dll"
    st.make_weapons_dll([True, False, True, True, True])          # weapons and snow keep it, and it keeps them
    st.make_weather_dll(True, False, False, snow=True)
    st.make_freeze_dll(thaw=7, ice1="azul")
    d = open(st.mode_dll_source(), "rb").read()
    assert st.freeze_settings()["ice1"] == "azul" and st.freeze_settings()["ice0"] == "rojo"
    assert st.freeze_settings()["thaw"] == 7.0 and st.freeze_settings()["rounds"] == 7 and st.freeze_settings()["auto"] == 0.0
    assert D.weapon_groups(d)[1] is False and D.weather_snow(d)
    st.save_map(); st.save_scene()
    z = str(tmp_path / "m.zip")
    st.export_map_zip(z)
    names = zipfile.ZipFile(z).namelist()
    dll = os.path.basename(st.mode_dll_source())
    assert {"dll/" + dll, "serverdll/" + dll, "texs/vtoy_hielo_azul_roto.tex",
            "nfos/Objetos_vtoy/hielo_azul.NFO", "nfos/Objetos_vtoy/hielo_rojo.NFO", "hqwavs/vtoy_hielo_congelar.ogg",
            "lqwavs/vtoy_hielo_romper.ogg"} <= set(names)
    assert not any("amarillo" in n for n in names)
    assert F.settings(zipfile.ZipFile(z).read("serverdll/" + dll))["thaw"] == 7.0
    want = str(st.scene.map_name).rstrip("\0")                    # Save map gave the map its own file: its snow follows it
    assert D.weather_rain_map(zipfile.ZipFile(z).read("dll/" + dll)) == want == "nfos\\mp_dm_almacen.opt"
    assert D.weather_rain_map(open(st.mode_dll_source(), "rb").read()) == want
    st.make_freeze_dll(False)
    d = open(st.mode_dll_source(), "rb").read()
    assert os.path.basename(st.mode_dll_source()) == "mp_deathMatchTeam_mp_dm_almacen.dll" and st.game_mode() == "DMT"
    assert st.freeze_settings() is None and D.weather_snow(d) and D.weapon_groups(d)[1] is False
    assert open(game, "rb").read() == open(_dmt(), "rb").read()


def test_cont_maps(tmp_path):
    """CONT: the maps' prefix (mp_cont_), CONT_ in the game's list (a team deathmatch line), the filter, the renamed copy."""
    from test_batch7 import _st
    from vtoy import gamemode
    from vtoy.app.state_plus5 import MODE_OF_CODE, entry_for
    from vtoy.app.state_plus7 import FILTER_CODES
    from vtoy.binutil import VStr
    st = _st(str(tmp_path), "mp_dmt_garaje.scn")
    game = str(tmp_path / "mp_deathMatchTeam.dll")
    shutil.copyfile(_dmt(), game)
    st.custom_dlls = {"mp_deathmatchteam.dll": game}
    assert st.game_mode() == "DMT" and st.freeze_name() == "mp_cont_garaje"
    st.set_game_mode("CONT")
    st.save_scene_as("mp_cont_garaje")
    assert os.path.basename(st.mode_dll_source()) == "mp_FreezeTag.dll" and st.freeze_settings() == F.DEFAULTS
    assert st.game_mode() == "CONT" and st.scene_mode_codes()["mp_cont_garaje.scn"] == "CONT" and "CONT" in FILTER_CODES
    assert "mp_cont_garaje.scn" in st.scenes_of_mode("CONT") and "mp_cont_garaje.scn" not in st.scenes_of_mode("DMT")
    assert MODE_OF_CODE["CONT"] == "DMTEAM" == st.scene_list_mode("mp_cont_garaje.scn")
    assert entry_for("mp_cont_garaje", "DMTEAM")["name"] == "CONT_GARAJE"
    assert not any("team" in p for p in gamemode.check(st.scene))
    st.make_weapons_dll([True, False, True, True, True])                 # again from the game's DLL, same name
    assert os.path.basename(st.mode_dll_source()) == "mp_FreezeTag_mp_cont_garaje.dll" and st.freeze_settings()
    z = str(tmp_path / "m.zip")
    st.save_scene(); st.export_map_zip(z)
    zf = zipfile.ZipFile(z)
    assert {"dll/mp_FreezeTag_mp_cont_garaje.dll", "serverdll/mp_FreezeTag_mp_cont_garaje.dll"} <= set(zf.namelist())
    assert zf.read("scenes_txt_line.txt").split() == b"DMTEAM CONT_GARAJE MP_CONT_GARAJE".split()
    # a list that has it as 2.2 to 2.4 were (Destroy the target, for its 3 points in the menu) is put right, the rest as it was
    saved = {"entries": [{"kind": "map", "mode": "DESTROY", "name": "D_X", "scene": "MP_DO_X", "extra": ""}, {"kind": "blank"},
                         {"kind": "map", "mode": "DESTROY", "name": "CONT_GARAJE", "scene": "MP_CONT_GARAJE", "extra": ""},
                         {"kind": "map", "mode": "DMTEAM", "name": "DMT_Y", "scene": "MP_DMT_Y", "extra": ""}], "newline": "\r\n", "exists": True}
    st.scenes_list = lambda: saved
    st.save_scenes_list = lambda e, nl="": saved.update(entries=e) or "saved"
    assert "saved" in st.add_installed_to_scenes_list(["mp_cont_garaje.scn", "mp_dmt_y.scn"])[0]
    assert [(e.get("mode"), e.get("name")) for e in saved["entries"]] == [
        ("DESTROY", "D_X"), (None, None), ("DMTEAM", "DMT_Y"), ("DMTEAM", "CONT_GARAJE")]
    assert st.fix_cont_line("mp_cont_garaje") == "" == st.fix_cont_line("mp_dmt_y")
    st.set_game_mode("DMT")
    assert st.game_mode() == "DMT" and st.freeze_settings() is None


def test_the_packs_names_are_in_capitals():
    """The game looks for its files in demo.vpk in capitals (CPacker: _strupr): asked in small letters, nothing was ever
    found - no ice, no flakes, no wind."""
    import re
    for f in ("freeze/freeze.c", "asm/shower.inc"):
        s = open(os.path.join(HERE, "tools", f), encoding="utf-8").read()
        assert re.search(r"c - 32|sub     al, 0x20", s) and not re.search(r"c \\+ 32|or      al, 0x20", s)


def test_the_first_copies_are_read(tmp_path):
    """A copy of the first versions (VTOY-FREEZE1: mp_FreezeTag_<map>.dll, the colours the wrong way round) is still
    Congelados: made again, it gets the new rules and name."""
    z = os.path.join(HERE, "..", "work", "frozen", "mp_ft_garaje-1.2.zip")
    if not os.path.isfile(z):
        pytest.skip("no old map")
    d = zipfile.ZipFile(z).read("dll/mp_FreezeTag_mp_ft_garaje.dll")
    assert F.settings(d) == F.DEFAULTS
    from test_batch7 import _st
    from vtoy.binutil import VStr
    st = _st(str(tmp_path), "mp_dmt_garaje.scn")
    game, old = str(tmp_path / "mp_deathMatchTeam.dll"), str(tmp_path / "mp_FreezeTag_mp_dmt_garaje.dll")
    shutil.copyfile(_dmt(), game)
    open(old, "wb").write(d)
    st.custom_dlls = {"mp_deathmatchteam.dll": game, "mp_freezetag_mp_dmt_garaje.dll": old}
    st.scene.main_module_name = VStr(b"mp_FreezeTag_mp_dmt_garaje.dll\0")
    assert st.game_mode() == "CONT"
    st.make_freeze_dll()
    assert os.path.basename(st.mode_dll_source()) == "mp_FreezeTag.dll"
    assert F.TAG in open(st.mode_dll_source(), "rb").read()
    z2 = z.replace("mp_ft_garaje-1.2", "mp_cont_garaje-2.0")
    if os.path.isfile(z2):
        assert F.settings(zipfile.ZipFile(z2).read("dll/mp_Congelados_mp_cont_garaje.dll")) == F.DEFAULTS


def test_the_game_has_every_function(tmp_path):
    """Every function the copy asks another DLL for is in that DLL (one that is not: the game does not load the map)."""
    import glob
    root = os.path.join(os.environ.get("VTOY_DATA", ""), "clientedlls")
    has = {}
    for f in glob.glob(os.path.join(root, "**", "*.dll"), recursive=True):
        d = open(f, "rb").read()
        try:
            has[os.path.basename(f).lower()] = {str(k) for k in D._exports(d, D._PE(bytearray(d)))}
        except (ValueError, struct.error, TypeError):
            pass
    if "vtkernel.dll" not in has:
        pytest.skip("no DLLs of the game")
    F.patch(_dmt(), str(tmp_path / "f.dll"))
    d = open(tmp_path / "f.dll", "rb").read()
    pe, seen = D._PE(bytearray(d)), 0
    o = D._rva_to_off(pe, struct.unpack_from("<I", d, pe.pe + 24 + 104)[0])
    while struct.unpack_from("<I", d, o + 12)[0]:
        a, _, _, nm, ft = struct.unpack_from("<IIIII", d, o)
        no = D._rva_to_off(pe, nm)
        lib, at = d[no:d.index(0, no)].decode("latin-1").lower(), D._rva_to_off(pe, a or ft)
        while (e := struct.unpack_from("<I", d, at)[0]):
            if lib in has and not e >> 31:
                x = D._rva_to_off(pe, e + 2)
                f = d[x:d.index(0, x)].decode("latin-1")
                assert f in has[lib], (lib, f)
                seen += 1
            at += 4
        o += 20
    assert seen > 130


def test_the_code_and_the_builder_agree(tmp_path):
    """The places of the rules, in the C code (tools/freeze/freeze.h) and in vtoy/freezetag.py."""
    import re
    import subprocess
    if not shutil.which("gcc"):
        pytest.skip("no gcc")
    src = '#include "freeze.h"\nint x[]={I_N,__builtin_offsetof(P,run),__builtin_offsetof(P,thaw_ms),__builtin_offsetof(P,msg),PARAMS,sizeof(P)};'
    r = subprocess.run(["gcc", "-m32", "-I", os.path.join(HERE, "tools", "freeze"), "-x", "c", "-S", "-o", "-", "-"], input=src,
                       capture_output=True, text=True)
    got = [int(v) for v in re.findall(r"\.long\s+(\d+)", r.stdout)]
    assert got[:5] == [len(F._ORDER), F._RUN_AT, F._RULES_AT, F._RULES_AT + 4 * F._RULES_N, F.PARAMS] and F.PARAMS + got[5] <= F.TEXTS


def test_the_modes_own_dll(tmp_path):
    """mp_FreezeTag.dll: the same for every map with the usual rules; a map with its own gets mp_FreezeTag_<map>.dll."""
    import zlib
    from vtoy import gamemode
    # a change of the rules' code asks for a new F.VERSION (the installer keeps the newer mp_FreezeTag.dll): change both here
    assert (F.VERSION, zlib.crc32(F.code())) == (7, 0x4550faef)
    assert gamemode.MODES["CONT"][:2] == ("Congelados (Freeze Tag)", "mp_FreezeTag.dll")
    from test_batch7 import _st
    st = _st(str(tmp_path), "mp_dmt_garaje.scn")
    game = str(tmp_path / "mp_deathMatchTeam.dll")
    shutil.copyfile(_dmt(), game)
    st.custom_dlls = {"mp_deathmatchteam.dll": game}
    name = lambda: str(st.scene.main_module_name).rstrip("\0")                     # noqa: E731
    st.set_game_mode("CONT")
    assert name() == "mp_FreezeTag.dll" and st.game_mode() == "CONT" and st.freeze_settings() == F.DEFAULTS
    d = open(st.mode_dll_source(), "rb").read()
    assert F.version(d) == F.VERSION and F.version(open(game, "rb").read()) == -1
    st.make_freeze_dll(thaw=7)                                                      # its own rules
    assert name() == "mp_FreezeTag_mp_dmt_garaje.dll" and st.freeze_settings()["thaw"] == 7.0
    st.make_freeze_dll(thaw=5)                                                      # the usual ones again
    assert name() == "mp_FreezeTag.dll"
    st.make_weapons_dll([True, False, True, True, True])
    assert name() == "mp_FreezeTag_mp_dmt_garaje.dll" and st.weapon_groups()[1] is False and st.freeze_settings() == F.DEFAULTS
    assert "mp_FreezeTag.dll" in st.use_standard_mode_dll() and name() == "mp_FreezeTag.dll"
    st.set_game_mode("DMT")
    assert name() == "mp_deathMatchTeam.dll" and st.freeze_settings() is None
    # installing: the newer mp_FreezeTag.dll stays, and it is not taken away with one of its maps
    st.set_game_mode("CONT"); st.save_scene_as("mp_cont_garaje"); st.save_scene()
    z = str(tmp_path / "m.zip")
    st.export_map_zip(z)
    names = set(zipfile.ZipFile(z).namelist())
    assert {"dll/mp_FreezeTag.dll", "serverdll/mp_FreezeTag.dll"} <= names and "dll/mp_deathMatchTeam.dll" not in names
    dst = os.path.join(st.client_dll_dir() or st.game_dir or os.path.dirname(os.path.abspath(st.fs.root)), "mp_FreezeTag.dll")
    at = d.index(F.TAG) + len(F.TAG)
    for ver, stays in ((1, False), (F.VERSION + 1, True)):
        other = d[:at] + bytes([ver, 0, 0, 0]) + d[at + 4:]
        open(dst, "wb").write(other)
        msg = st.install_map_zip(z)
        assert (open(dst, "rb").read() == other) is stays and "NOT replaced" not in msg
    st.uninstall_map("mp_cont_garaje")
    assert os.path.isfile(dst)


def test_a_new_map_from_zero(tmp_path):
    from test_batch7 import _st
    st = _st(str(tmp_path), "mp_dmt_madrid.scn")
    game = str(tmp_path / "mp_deathMatchTeam.dll")
    shutil.copyfile(_dmt(), game)
    st.custom_dlls = {"mp_deathmatchteam.dll": game}
    msg = st.new_blank_map("mp_cont_nuevo", "CONT", players=8)
    assert st.scene_name == "mp_cont_nuevo.scn" and st.game_mode() == "CONT" and "mp_FreezeTag.dll" in msg, msg
    assert str(st.fs.scene("mp_cont_nuevo.scn").main_module_name).rstrip("\0") == "mp_FreezeTag.dll"
    assert {int(r.parsed.team) for r in st.scene.modules if r.clean_name.lower() == "mp_cstartpoint"} == {0, 1}
