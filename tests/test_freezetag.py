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
    n = struct.unpack_from("<17I", d, o + F.PARAMS + F._RULES_AT)
    assert n[9:] == (150000, 1, 0, 0xFF123456, 16, 1, 1, 0)
    at = struct.unpack_from("<22i", d, o + F.PARAMS + F._RULES_AT + 4 * F._RULES_N)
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


def test_the_camera_and_the_players_points(tmp_path):
    """Usual: who is frozen turns the camera, who freezes a rival has a point; a map may change both, and it is not the usual then."""
    src, dst = _dmt(), str(tmp_path / "f.dll")
    at = lambda: struct.unpack_from("<6I", d, D._section(D._PE(bytearray(d)), F.SEC)["ro"] + F.PARAMS + F._RULES_AT + 56)   # noqa: E731
    F.patch(src, dst)
    d = open(dst, "rb").read()
    assert at() == (1, 1, 0, 2, 5000, 0) and F.is_usual(F.settings(d))
    F.patch(src, dst, {"orbit": False, "points": 0, "round_points": 500, "rescue_points": 0, "hold": 0, "sudden": 30})
    d = open(dst, "rb").read()
    assert at() == (0, 0, 20, 0, 0, 30000) and not F.is_usual(F.settings(d)) and F.settings(d)["points"] == 0
    old = {k: v for k, v in F.DEFAULTS.items() if k not in ("orbit", "points", "round_points", "rescue_points", "hold", "sudden", "shielded", "shared_points")}      # (a map of 2.5)
    assert F.full(old) == F.full(None)
    # the weapons are the game's: only the new section, the header, the import table's place and the scene's two functions change
    a, b = open(src, "rb").read(), d
    pe = D._PE(bytearray(a))
    t = pe.secs[0]
    assert a[t["ro"]:t["ro"] + t["rs"]] == b[t["ro"]:t["ro"] + t["rs"]]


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
    assert got[:5] == [len(F._ORDER), F._RUN_AT, F._RULES_AT, F._RULES_AT + 4 * F._RULES_N, F.PARAMS] and F.PARAMS + got[5] <= F.IMPORTS


def test_the_modes_own_dll(tmp_path):
    """mp_FreezeTag.dll: the same for every map with the usual rules; a map with its own gets mp_FreezeTag_<map>.dll."""
    import zlib
    from vtoy import gamemode
    # a change of the rules' code asks for a new F.VERSION (the installer keeps the newer mp_FreezeTag.dll): change both here
    assert (F.VERSION, zlib.crc32(F.code())) == (20, 0x8a28a8ac)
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
        other = d[:at] + bytes([ver, 0, 0, 0] if ver < 12 else [7, ver, 0, 0]) + d[at + 4:]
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


def test_dmt_maps_to_cont(tmp_path):
    """File > Team deathmatch maps to Congelados: a scene beside each, the same .opt / .hm, the first map untouched."""
    from test_batch7 import _st
    from vtoy.binutil import VStr
    from vtoy.scn import Scene
    st = _st(str(tmp_path), "mp_dmt_madrid.scn", own_texs=True)
    comun = os.path.join(os.environ["VTOY_DATA"], "comun")
    st.game_dir = comun
    game = str(tmp_path / "release")
    os.makedirs(game)
    st.client_dll_dir = lambda: game
    st.server_dll_dir = lambda: ""
    listed = []
    st.scenes_list = lambda: {"entries": list(listed), "newline": "\r\n", "exists": True}
    st.save_scenes_list = lambda e, nl="": listed.__setitem__(slice(None), e) or "saved"
    names = st.dmt_scenes()
    assert {"mp_dmt_garaje.scn", "mp_dmt_madrid.scn"} <= set(names) and not any(n.startswith("mp_dm_") for n in names)
    assert st.cont_name_of("mp_dmt_garaje.scn") == "mp_cont_garaje"
    before = {n: open(st.fs.find("scns/" + n), "rb").read() for n in ("mp_dmt_garaje.scn", "mp_dmt_madrid.scn")}
    nfos = set(st.fs.list("nfos"))
    open_scene, undo = st.scene, len(st._undo_lists()[0])
    seen = []
    r = st.convert_to_cont(["mp_dmt_garaje.scn", "mp_dmt_madrid.scn"], progress=lambda f, w: seen.append(f))
    assert [(x["error"], x["new"], x["dll"]) for x in r] == [("", "mp_cont_garaje.scn", "mp_FreezeTag.dll"), ("", "mp_cont_madrid.scn", "mp_FreezeTag.dll")]
    assert seen[-1] == 1.0 and st.scene is open_scene and st.scene_name == "mp_dmt_madrid.scn" and len(st._undo_lists()[0]) == undo
    assert {n: open(st.fs.find("scns/" + n), "rb").read() for n in before} == before
    new = {n for n in st.fs.list("nfos") if n not in nfos}
    assert all("hielo_" in n for n in new)                                      # no new .opt / .hm
    a, b = Scene.parse(before["mp_dmt_garaje.scn"]), st.fs.scene("mp_cont_garaje.scn")
    assert (str(a.map_name), str(a.heightmap_name), len(a.modules)) == (str(b.map_name), str(b.heightmap_name), len(b.modules))
    assert str(b.main_module_name).rstrip("\0") == "mp_FreezeTag.dll" and st.fs.find("texs/mp_cont_garaje-tbn.tex")
    d = open(os.path.join(game, "mp_FreezeTag.dll"), "rb").read()
    assert F.version(d) == F.VERSION and F.is_usual(F.settings(d))
    assert [(e["mode"], e["name"], e["scene"]) for e in listed] == [("DMTEAM", "CONT_GARAJE", "MP_CONT_GARAJE"), ("DMTEAM", "CONT_MADRID", "MP_CONT_MADRID")]
    r = st.convert_to_cont(["mp_dmt_garaje.scn"])                               # there is one: it stays
    assert r[0]["error"] and "mp_cont_garaje" in r[0]["error"] and len(listed) == 2
    # a map with rules, weapons and snow of its own: its own DLL; and its zip
    st.make_weather_dll(True, False, False, snow=True)
    st.make_weapons_dll([True, False, True, True, True])
    st.save_scene()
    os.remove(st.fs.find("scns/mp_cont_madrid.scn")); st.fs.rescan()
    r = st.convert_to_cont(["mp_dmt_madrid.scn"], {"clock": 2.0}, zips=True)[0]
    assert not r["error"] and r["dll"] == "mp_FreezeTag_mp_cont_madrid.dll", r
    d = open(os.path.join(game, r["dll"]), "rb").read()
    assert F.settings(d)["clock"] == 2.0 and D.weapon_groups(d)[1] is False and D.weather_snow(d)
    assert D.weather_rain_map(d) == str(st.fs.scene("mp_cont_madrid.scn").map_name).rstrip("\0")
    z = zipfile.ZipFile(r["zip"]).namelist()
    assert {"scns/mp_cont_madrid.scn", "dll/" + r["dll"], "serverdll/" + r["dll"], "scenes_txt_line.txt"} <= set(z)
    # one with no picture for the menu gets one; and the ways for the bots, from its deathmatch map's file when there is
    os.remove(st.fs.find("texs/mp_dmt_plaza-tbn.tex")); st.fs.rescan()
    r = st.convert_to_cont(["mp_dmt_plaza.scn"], to_list=False, to_game=False, bots=True)[0]
    assert not r["error"] and st.fs.find("texs/mp_cont_plaza-tbn.tex") and len(r["notes"]) == 1 and r["bots"].endswith("CONT_PLAZA.txt")
    from vtoy import botnav
    aims, g = botnav.parse(open(r["bots"]).read())
    assert [x.scene for x in aims] == ["MP_CONT_PLAZA"] and len(g.nodes) > 20000
    # opened and saved: it gets files of its own, the first map's stay
    opt = st.fs.find("nfos/mp_dmt_garaje.opt") or st.fs.find(str(a.map_name).rstrip("\0").replace("\\", "/"))
    was = open(opt, "rb").read()
    st.load("mp_cont_garaje.scn")
    assert st.game_mode() == "CONT" and st.freeze_settings() == F.DEFAULTS
    st.save_map()
    assert open(opt, "rb").read() == was and "mp_cont_garaje" in str(st.scene.map_name)
    left = [n for n in names if not st.fs.find("scns/" + st.cont_name_of(n) + ".scn") and n != "mp_dmt_chalet.scn"]
    assert len(left) > 15 and not [x for x in st.convert_to_cont(left, to_list=False) if x["error"]]      # every one of the game's
    # one whose DLL is nowhere: said
    assert not [x for x in st.scene_names() if x == "mp_cont_obras.scn"] or os.remove(st.fs.find("scns/mp_cont_obras.scn")) is None
    st.fs.rescan()
    st.load("mp_dmt_obras.scn")
    st.scene.main_module_name = VStr(b"mp_deathMatchNowhere.dll\0")
    st.save_scene()
    r = st.convert_to_cont(["mp_dmt_obras.scn"], to_list=False)[0]
    assert not r["error"] and r["dll"] == "mp_FreezeTag.dll" and "mp_deathMatchNowhere.dll" in " ".join(r["notes"]), r


def _body(d):
    return d[0x1000:0x11000]


def test_taken_out_again(tmp_path):
    """strip: the DLL a copy was made from, byte for byte (but its header's empty fields)."""
    src, dst = _dmt(), str(tmp_path / "f.dll")
    F.patch(src, dst, {"thaw": 3})
    a, b = open(src, "rb").read(), F.strip(open(dst, "rb").read())
    pe = lambda d: D._PE(bytearray(d)).pe                                                                             # noqa: E731
    assert len(a) == len(b) and _body(a) == _body(b) and a[pe(a) + 24 + 104:pe(a) + 24 + 112] == b[pe(b) + 24 + 104:pe(b) + 24 + 112]
    assert F.strip(a) is None and F.settings(b) is None
    F.patch(src, dst)
    one = open(dst, "rb").read()
    open(str(tmp_path / "g.dll"), "wb").write(b)
    F.patch(str(tmp_path / "g.dll"), dst)
    assert open(dst, "rb").read() == one


def test_a_map_with_a_dll_of_somebody_elses(tmp_path):
    """Its Congelados copy is made from that DLL: what it does stays, also when the editor makes the copy again."""
    from test_batch7 import _st
    from vtoy.binutil import VStr
    st = _st(str(tmp_path), "mp_dmt_plaza.scn", own_texs=True)
    st.game_dir = os.path.join(os.environ["VTOY_DATA"], "comun")
    game = str(tmp_path / "release")
    os.makedirs(game)
    st.client_dll_dir, st.server_dll_dir = lambda: game, lambda: ""
    stock = st.find_game_dll("mp_deathMatchTeam.dll")
    opt = str(st.scene.map_name).rstrip("\0")
    mine = os.path.join(st.export_dir(), "mp_deathMatchTeam_lluvia.dll")
    os.makedirs(st.export_dir(), exist_ok=True)
    D.patch_map_name(stock, mine, opt)                       # it rains on this map; and something the editor knows nothing about
    d = bytearray(open(mine, "rb").read())
    d[0x5000] ^= 1
    open(mine, "wb").write(d)
    other = d[0x5000]
    st.scene.main_module_name = VStr(b"mp_deathMatchTeam_lluvia.dll\0")
    st.save_scene()
    r = st.convert_to_cont(["mp_dmt_plaza.scn"], to_list=False)[0]
    assert not r["error"] and r["dll"] == "mp_FreezeTag_mp_cont_plaza.dll" and "mp_deathMatchTeam_lluvia.dll" in " ".join(r["notes"]), r
    c = open(os.path.join(game, r["dll"]), "rb").read()
    assert _body(F.strip(c)) == _body(bytes(d)) and D.weather_rain_map(c) == opt and F.version(c) == F.VERSION
    assert open(mine, "rb").read() == bytes(d)
    now = lambda: open(st.mode_dll_source(), "rb").read()                                                             # noqa: E731
    st.load("mp_cont_plaza.scn")
    st.save_map()                                            # a .opt of its own: the rain goes with it
    assert str(st.scene.map_name).rstrip("\0") == "nfos\\mp_cont_plaza.opt" == D.weather_rain_map(now()) and now()[0x5000] == other
    st.make_freeze_dll(thaw=3)
    assert F.settings(now())["thaw"] == 3 and now()[0x5000] == other and D.weather_rain_map(now()) == "nfos\\mp_cont_plaza.opt"
    st.make_weapons_dll([True, False, True, True, True])
    assert D.weapon_groups(now())[1] is False and now()[0x5000] == other and F.settings(now())["thaw"] == 3
    st.make_weather_dll(True, False, False, snow=True)
    assert D.weather_snow(now()) and now()[0x5000] == other and D.weapon_groups(now())[1] is False
    st.make_weather_dll(False, False, False)
    assert not D.weather_snow(now()) and D.weather_rain_map(now()) != "nfos\\mp_cont_plaza.opt" and now()[0x5000] == other
    st.make_freeze_dll(False)
    assert F.settings(now()) is None and now()[0x5000] == other


def test_the_games_own_special_dll(tmp_path):
    """mp_dmt_chalet runs mp_deathMatchChalet.dll: a team deathmatch one, by another name."""
    from test_batch7 import _st
    st = _st(str(tmp_path), "mp_dmt_madrid.scn", own_texs=True)
    st.game_dir = os.path.join(os.environ["VTOY_DATA"], "comun")
    st.client_dll_dir = st.server_dll_dir = lambda: ""
    if "mp_dmt_chalet.scn" not in st.scene_names() or not st.find_game_dll("mp_deathMatchChalet.dll"):
        import pytest
        pytest.skip("no mp_dmt_chalet")
    r = st.convert_to_cont(["mp_dmt_chalet.scn"], to_list=False)[0]
    c = open(os.path.join(st.export_dir(), r["dll"]), "rb").read()
    assert not r["error"] and r["dll"] == "mp_FreezeTag_mp_cont_chalet.dll" and b"nfos\\-------------.opt" in c and F.version(c) == F.VERSION


def test_a_shared_map_is_not_uninstalled(tmp_path):
    """The team deathmatch map is uninstalled: its .opt / .hm stay while its Congelados one uses them."""
    import json
    from test_batch7 import _st
    st = _st(str(tmp_path), "mp_dmt_garaje.scn")
    st.game_dir = os.path.join(os.environ["VTOY_DATA"], "comun")
    st.client_dll_dir = st.server_dll_dir = lambda: ""
    st.save_scene_as("mp_dmt_mio")
    r = st.convert_to_cont(["mp_dmt_mio.scn"], to_list=False, to_game=False)[0]
    assert not r["error"], r
    files = [st.fs.find(x) for x in ("scns/mp_dmt_mio.scn", "nfos/mp_dmt_mio.opt", "nfos/mp_dmt_mio.hm")]
    assert all(files) and "mp_dmt_mio.opt" in str(st.fs.scene("mp_cont_mio.scn").map_name)
    ins = str(tmp_path / "ins")
    os.makedirs(ins)
    st.install_dir = lambda: ins
    for left in (True, False):
        json.dump({"written": files}, open(os.path.join(ins, "mp_dmt_mio.json"), "w"))
        st.uninstall_map("mp_dmt_mio")
        assert [os.path.isfile(f) for f in files] == [False, left, left]
        if left:
            os.remove(st.fs.find("scns/mp_cont_mio.scn")); st.fs.rescan()


def test_what_the_bots_read(tmp_path):
    """BOTS.DLL of TOL Revival takes mp_FreezeTag.dll by these places, of version 7 of the mode: whatever ours is, they stay."""
    dst = str(tmp_path / "mp_FreezeTag.dll")
    F.patch(_dmt(), dst)
    d = open(dst, "rb").read()
    for x in (d, D.server_dll(d)):
        sec = D._section(D._PE(bytearray(x)), F.SEC)
        assert sec["va"] == 0x12000 and x[sec["ro"] + 0x6FE0:sec["ro"] + 0x6FED] == b"VTOY-FREEZE4\x07" and F.version(x) == F.VERSION
        assert not any(x[sec["ro"] + F.VIEW:sec["ro"] + 0x4BC0])                    # (filled in while it is played: tools/freeze/harness.c)
        assert struct.unpack_from("<I", x, sec["ro"] + F.PARAMS + F._RULES_AT + 24)[0] == 0x12000
