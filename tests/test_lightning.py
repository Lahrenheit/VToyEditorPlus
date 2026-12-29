"""v1.0.91: lightning that falls on the map (vtoy/lightning.py; its code is tools/bolt/bolt.c, run here by tools/bolt/harness.c)."""
import os
import struct
import sys

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [HERE, os.path.dirname(os.path.abspath(__file__))]
from vtoy import dllpatch as D, freezetag as F, lightning as L  # noqa: E402
from test_freezetag import _dmt  # noqa: E402

HARNESS = os.path.join(HERE, "tools", "bolt", "harness.c")


def _section(tmp, **what):
    L.patch(_dmt(), str(tmp / "s.dll"), what)
    d = open(tmp / "s.dll", "rb").read()
    o = D._section(D._PE(bytearray(d)), L.SEC)["ro"]
    return d[o:o + L.SIZE]


def test_the_bolts(tmp_path):
    from test_snowflakes import native
    assert "all ok" in native(str(tmp_path), HARNESS, {"SEC": _section(tmp_path)}, ["-Wl,-e,begin"])


def test_the_tornado(tmp_path):
    """Its five strengths, without lightning: born now and then, the same on two PCs, it lifts who it catches and throws him inside the map."""
    from test_snowflakes import native
    for f in ([1], [2], [3], [4], [5], [1, 2, 3, 4, 5]):
        w = {"force": f, "looks": list(L.LOOKS) if len(f) > 1 else ["gray"], "every": [5, 10], "first": 2}
        assert "all ok" in native(str(tmp_path), HARNESS, {"SEC": _section(tmp_path, bolts=False, tornado=w)}, ["-Wl,-e,begin"])
    for more in ([100, 0], [0, 100], [30, 30]):                 # several at the same time, never one over another
        w = {"force": [1, 2, 3], "looks": list(L.LOOKS), "every": [5, 10], "first": 2, "more": more}
        assert "all ok" in native(str(tmp_path), HARNESS, {"SEC": _section(tmp_path, bolts=False, tornado=w)}, ["-Wl,-e,begin"])
    for giant in (100, 30):
        w = {"force": [1, 2, 3], "every": [5, 10], "first": 2, "giant": giant}
        assert "all ok" in native(str(tmp_path), HARNESS, {"SEC": _section(tmp_path, bolts=False, tornado=w)}, ["-Wl,-e,begin"])


def test_the_siren(tmp_path):
    """Seconds before the first one of each time is born; with it its sound is asked for and goes with the map."""
    from test_snowflakes import native
    w = {"force": [1, 2, 3], "looks": list(L.LOOKS), "every": [5, 10], "first": 2, "more": [30, 30], "siren": 8}
    assert "all ok" in native(str(tmp_path), HARNESS, {"SEC": _section(tmp_path, bolts=False, tornado=w)}, ["-Wl,-e,begin"])
    full = lambda **t: L.full({"tornado": t})["tornado"]                                                                      # noqa: E731
    assert full()["siren"] == 0 and full(siren=1)["siren"] == 3 and full(siren=99)["siren"] == 30
    has = lambda **t: [f for f in L.files({"bolts": False, "tornado": t}) if "sirena" in f]                                   # noqa: E731
    assert has() == [] and has(siren=8) == ["hqwavs/vtoy_sirena.ogg", "lqwavs/vtoy_sirena.ogg"]


def test_two_that_meet(tmp_path):
    """The two of a pair go to each other, and one stays, a strength more; who goes round in the other one, a player or a bot, goes on in it."""
    from test_snowflakes import native
    for force, more, giant in (([1], [100, 0], 0), ([1, 2, 3, 4, 5], [30, 60], 20), ([5], [100, 0], 0)):
        w = {"force": force, "looks": list(L.LOOKS), "every": [5, 10], "first": 2, "more": more, "giant": giant, "merge": 100}
        assert "all ok" in native(str(tmp_path), HARNESS, {"SEC": _section(tmp_path, bolts=False, tornado=w)}, ["-Wl,-e,begin"])
    s = lambda **t: L.strengths(L.full({"tornado": t})["tornado"])                                                            # noqa: E731
    assert s(force=[1, 3], more=[50, 0], merge=10) == [1, 2, 3, 4] and s(force=[5], more=[0, 9], merge=10) == [5, 6]
    assert s(force=[2], merge=10) == [2] and s(force=[2], more=[50, 0]) == [2] and s(force=[1], giant=5, more=[50, 0], merge=1) == [1, 2, 6]
    from vtoy import lightning, tornadoview as V
    a, b = (V.Tornado(x, 0, lambda x, z: 0.0, 2, "sand", 40.0, True) for x in (0, 1500))
    a.take_in(b, 5000)
    assert a.force == 3 and a.level(5000) == lightning.LEVELS[1] and np_close(a.level(8000), lightning.LEVELS[2]) and not b.over(7900) and b.over(8000) and not a.over(8000)
    assert np_close(b.place(5000), b.a) and np_close(b.place(7999), a.place(7999), 5) and a.frame(6500, (0, 170, -3000), (1, 0, 0), (0, 1, 0)) and b.frame(6500, (0, 170, -3000), (1, 0, 0), (0, 1, 0))


def np_close(a, b, by=1e-6):
    return all(abs(x - y) <= by for x, y in zip(a, b))


def test_how_many_at_the_same_time():
    more = lambda *m: L.full({"tornado": {"more": list(m)}})["tornado"]["more"]             # noqa: E731
    assert L.full({"tornado": {}})["tornado"]["more"] == [0, 0]
    assert more(30, 20) == [30, 20] and more(90, 40) == [60, 40] and more(-5, 200) == [0, 100]
    has = lambda **t: [f for f in L.files({"bolts": False, "tornado": t}) if f.startswith("hq")]                              # noqa: E731
    assert has(force=[2]) == ["hqwavs/vtoy_tornado_f2.ogg"] and has(force=[2], giant=100) == ["hqwavs/vtoy_tornado_gigante.ogg"]
    assert has(force=[2], giant=10) == ["hqwavs/vtoy_tornado_f2.ogg", "hqwavs/vtoy_tornado_gigante.ogg"]
    f5, big = L.LEVELS[4], L.LEVELS[5]
    assert big[0] == 3 * f5[0] and big[1] == 2 * f5[1] and big[10] == 3 * f5[10]       # three times as wide, twice as far


def test_the_tornado_in_a_copy(tmp_path):
    src, dst = _dmt(), str(tmp_path / "f.dll")
    g = open(src, "rb").read()
    L.patch(src, dst, {"near": 50, "tornado": {"force": [9, 3, 3], "every": [90, 60]}})
    d = open(dst, "rb").read()
    t = L.settings(d)["tornado"]
    assert t["force"] == [3, 5] and t["every"] == [60, 90] and t["fall"] is True and L.settings(d)["bolts"] is True
    assert L.strip(d) == g and D.fix_relocs(d) == d
    assert L.settings(D.server_dll(d)) == L.settings(d)
    both, wind, bolts = L.files(L.settings(d)), L.files({"bolts": False, "tornado": {}}), L.files()
    assert "texs/vtoy_tornado_agua.tex" in L.files({"tornado": {"looks": ["water"]}}) and "hqwavs/vtoy_tornado_f5.ogg" in both and len(wind) == 3
    assert (set(both) | set(wind)) - set(both) == set() and set(both) - set(wind) == set(bolts) | {"hqwavs/vtoy_tornado_f5.ogg", "lqwavs/vtoy_tornado_f5.ogg"}
    assert set(both) >= set(wind) | set(bolts) and not set(wind) & set(bolts) and "texs/vtoy_tornado.tex" in wind
    assert sorted(os.path.relpath(f, tmp_path / "d").replace(os.sep, "/") for f in L.put_files(str(tmp_path / "d"), {"tornado": {}})) == sorted(wind + bolts)


def test_the_copy(tmp_path):
    src, dst = _dmt(), str(tmp_path / "f.dll")
    g = open(src, "rb").read()
    want = {"every": [10, 20], "near": 50}
    L.patch(src, dst, want)
    d = open(dst, "rb").read()
    assert L.settings(g) is None and L.settings(d) == L.full(want) and L.strip(g) == g
    assert L.strip(d) == g and D.fix_relocs(d) == d
    L.patch(dst, dst, {"damage": False})                       # again, over itself
    e = open(dst, "rb").read()
    assert L.settings(e) == L.full({"damage": False}) and L.strip(e) == g and len(e) == len(d)
    pe = D._PE(bytearray(d))
    sec = D._section(pe, L.SEC)
    iat = D._iat_names(d, pe)
    imp = struct.unpack_from("<%di" % len(L._ORDER), d, sec["ro"] + L.PARAMS)
    assert [iat[pe.base + sec["va"] + o].encode() for o in imp] == list(L._ORDER)
    t = sec["ro"] + L.PARAMS + 4 * len(L._ORDER) + 56 + 4 * 11                                 # the notes: only in a copy made to look for a fault
    assert struct.unpack_from("<i", d, t)[0] == 0
    L.patch(src, dst, want, notes=True)
    n = open(dst, "rb").read()
    q = struct.unpack_from("<i", n, t)[0]
    assert n[sec["ro"] + q:].startswith(L.NOTES.encode() + b"\0") and L.settings(n) == L.full(want) and L.strip(n) == g
    assert set(D._iat_names(g, D._PE(bytearray(g))).values()) <= set(iat.values())
    s = D.server_dll(d)                                        # the server draws nothing and plays nothing
    left = D._iat_names(s, D._PE(bytearray(s))).values()
    mine = D._iat_names(g, D._PE(bytearray(g))).values()
    for nm in (D._PACK_IMPORT,) + D._BOLT_ONLY + (b"?LoadSound@@YAHABVCString@@_NMM@Z", b"?ReleaseSound@@YAXH@Z"):
        if nm.decode() not in mine:
            assert nm.decode() not in left
            assert struct.unpack_from("<i", s, sec["ro"] + L.PARAMS + 4 * L._ORDER.index(nm))[0] == 0
    assert L.settings(s) == L.settings(d)


def test_the_server_copy_with_weather_too(tmp_path):
    """Weather and lightning (or Congelados) ask for the same things of the game's window: neither is left in the server's copy."""
    g = open(_dmt(), "rb").read()
    mine = {n for n in D._iat_names(g, D._PE(bytearray(g))).values()}
    for over in (L, F):
        p = str(tmp_path / "w.dll")
        D.patch_weather(_dmt(), p, False, ["wavs/a.wav"] + [""] * 6, (100, 100), 0, 2)
        over.patch(p, p)
        s = D.server_dll(open(p, "rb").read())
        left = set(D._iat_names(s, D._PE(bytearray(s))).values())
        gone = {f.decode() for f in D._CLIENT_ONLY + (D._BOLT_ONLY if over is L else D._BOLT_ONLY[:2])} - mine      # (Congelados asks for the walls on the server too)
        assert len(gone) >= 3 and not gone & left, gone & left


def test_what_an_older_dll_does_is_told_as_it_is(tmp_path):
    """Its settings leave out what was the rule then: it kills up to 1.5 m, not to today's 2.5."""
    dst = str(tmp_path / "f.dll")
    L.patch(_dmt(), dst, {"near": 50})
    d = bytearray(open(dst, "rb").read())
    assert L.settings(bytes(d))["radius"] == 2.5 and L.settings(bytes(d))["hurt"] == 5.0
    struct.pack_into("<I", d, D._section(D._PE(d), L.SEC)["ro"] + L.TAG_AT + 12, 4)
    s = L.settings(bytes(d))
    assert (s["radius"], s["hurt"], s["near"]) == (1.5, 4.0, 50)


def test_its_files(tmp_path):
    out = L.put_files(str(tmp_path))
    assert len(out) == 5 and all(os.path.getsize(p) > 5000 for p in out)
    for p in out[1:]:
        assert open(p, "rb").read(64)[39] == 1                 # 3D sounds have one channel


def test_in_the_editor(tmp_path):
    """The map's copy: with the storm, kept when its weapons change, gone with the storm; in its zip with its files."""
    import zipfile
    import test_state as T
    from vtoy.app.state import EditorState
    st = EditorState(T.make_game_copy(str(tmp_path)))
    st.game_dir = os.path.join(os.environ.get("VTOY_DATA", ""), "comun")
    st.load("mp_dm_vertigo.scn")
    st.set_game_mode("DMT")
    assert "falls every 10 to 20 s" in st.make_weather_dll(True, True, bolts={"every": [10, 20]})
    w = st.weather_settings()
    assert w["storm"] and w["bolts"]["every"] == [10, 20] and w["can_bolts"]
    st.make_weapons_dll([True, True, False, True, True])
    w = st.weather_settings()
    assert w["rain"] and w["storm"] and w["bolts"]["every"] == [10, 20] and st.weapon_groups()[2] is False
    want = {f.lower() for f in L.files()}
    assert want <= {f.lower() for f in st.weather_files(st.mode_dll_source())}
    st.save_scene()
    out = str(tmp_path / "m.zip")
    st.export_map_zip(out)
    names = {n.lower() for n in zipfile.ZipFile(out).namelist()}
    dll = os.path.basename(st.mode_dll_source()).lower()
    assert want | {"dll/" + dll, "serverdll/" + dll} <= names
    st.make_weather_dll(True, False, bolts={})
    assert st.bolt_settings() is None and st.weather_settings()["rain"]
    st.make_weather_dll(True, True, bolts={"damage": False})
    assert st.bolt_settings()["damage"] is False
    mine = {"sparks": False, "first": 25.0, "warn": 2.5, "mark": 90.0, "most": 35}        # what the panel lets one choose reaches the DLL
    st.make_weather_dll(True, True, bolts=mine)
    assert {k: st.bolt_settings()[k] for k in mine} == mine
    d = open(st.mode_dll_source(), "rb").read()
    v = struct.unpack_from("<ii5I3fIIfI", d, D._section(D._PE(bytearray(d)), L.SEC)["ro"] + L.PARAMS + 4 * len(L._ORDER))
    assert (v[4], v[5], v[9], v[11], v[13]) == (2500, 90000, 35.0, 25000, 1)
    st.make_weather_dll(False)
    assert st.bolt_settings() is None and not st.weather_settings()["rain"]


def test_a_tornado_in_the_editor(tmp_path):
    """With any weather or none, with lightning or without it; it stays when the weapons change; its files go in the zip."""
    import zipfile
    import test_state as T
    from vtoy.app.state import EditorState
    st = EditorState(T.make_game_copy(str(tmp_path)))
    st.game_dir = os.path.join(os.environ.get("VTOY_DATA", ""), "comun")
    st.load("mp_dm_vertigo.scn")
    st.set_game_mode("DMT")
    mine = {"force": [1, 2, 3, 4, 5], "looks": ["earth", "water"], "every": [60, 90], "lasts": 50, "more": [30, 20], "giant": 10, "merge": 40, "siren": 8}
    was = lambda: (lambda w: (w["rain"], bool(w["bolts"]), (w["tornado"] or {}).get("force")))(st.weather_settings())            # noqa: E731
    msg = st.make_weather_dll(False, tornado=mine)             # no weather at all
    assert "a tornado (F1, F2, F3, F4, F5) of 50 s, with 60 to 90 s between them; two at the same time 30 % of the times and three 20 %; the giant one 10 % of the times; two that are together meet 40 % of the times and become a stronger one; a siren 8 s before" in msg and was() == (False, False, [1, 2, 3, 4, 5])
    stock = st.find_game_dll("mp_deathMatchTeam.dll")
    assert L.settings(open(stock, "rb").read()) is None and os.path.basename(st.mode_dll_source()).lower() != "mp_deathmatchteam.dll"
    st.make_weapons_dll([True, True, False, True, True])
    assert was() == (False, False, [1, 2, 3, 4, 5]) and st.weapon_groups()[2] is False
    want = {f.lower() for f in L.files({"bolts": False, "tornado": mine})}
    assert len(want) == 16 and want <= {f.lower() for f in st.weather_files(st.mode_dll_source())}
    st.save_scene()
    st.export_map_zip(str(tmp_path / "m.zip"))
    names = {n.lower() for n in zipfile.ZipFile(tmp_path / "m.zip").namelist()}
    assert want <= names and not any("vtoy_rayo" in n for n in names)
    st.make_weather_dll(True, True, bolts={"near": 50}, tornado=mine)
    assert was() == (True, True, [1, 2, 3, 4, 5]) and st.bolt_settings()["near"] == 50
    st.make_weather_dll(True, False, bolts={}, tornado={"force": [2], "every": [0, 0], "fall": False})      # calm rain: no lightning
    assert was() == (True, False, [2]) and st.bolt_settings()["tornado"]["every"] == [0, 0] and st.bolt_settings()["tornado"]["fall"] is False
    st.make_weather_dll(True, True, bolts={})
    assert was() == (True, True, None)
    st.make_weather_dll(False)
    assert was() == (False, False, None) and st.bolt_settings() is None
    st.make_freeze_dll()                                       # Congelados as it comes is every map's DLL: this map gets a copy of its own
    std = os.path.join(st.export_dir(), F.STANDARD)
    st.make_weather_dll(False, tornado={})
    assert was() == (False, False, [3]) and os.path.basename(st.mode_dll_source()).lower() != F.STANDARD.lower()
    assert not os.path.isfile(std) or L.settings(open(std, "rb").read()) is None
    st.make_weather_dll(False)
    assert was() == (False, False, None) and st.freeze_settings(st.mode_dll_source()) is not None
    for mode in ("DO", "DM", "B", "CONT", "CA"):
        st.set_game_mode(mode)
        st.make_weather_dll(False, tornado={"force": [5]})
        assert was() == (False, False, [5]), mode


def test_a_renamed_map_keeps_its_weather(tmp_path):
    """Save the map under another name: its rain, lightning and tornado go with it (until 1.0.98 the DLL stayed with the old name: no rain)."""
    import test_state as T
    from vtoy.app.state import EditorState
    for k, mode in enumerate(("DMT", "CONT", "CA", "DO")):
        st = EditorState(T.make_game_copy(str(tmp_path / mode)))
        st.game_dir = os.path.join(os.environ.get("VTOY_DATA", ""), "comun")
        st.load("mp_dm_vertigo.scn")
        st.set_game_mode(mode)
        st.make_weather_dll(True, True, bolts={"near": 50}, tornado={"force": [1, 5]})
        was, old = st.weather_settings(), st.mode_dll_source()
        old_bytes = open(old, "rb").read()
        assert was["rain"] and was["bolts"] and was["tornado"], mode
        for name in ("mp_dm_v", "mp_dm_un_nombre_mas_largo"):
            assert "WARNING" not in st.rename_map(name), mode
            now = st.weather_settings()
            assert os.path.basename(st.mode_dll_source()).lower().endswith(f"_{name}.dll"), mode
            assert {k: v for k, v in now.items() if k != "dll"} == {k: v for k, v in was.items() if k != "dll"}, mode
        assert open(old, "rb").read() == old_bytes


def test_the_weather_on_several_maps(tmp_path):
    """On copies beside them, with the same .opt / .hm and nothing of the first ones written, or on themselves; the open map stays as it is."""
    import zipfile
    import test_state as T
    from vtoy.app.state import EditorState
    st = EditorState(T.make_game_copy(str(tmp_path)))
    st.game_dir = os.path.join(os.environ.get("VTOY_DATA", ""), "comun")
    st.load("mp_dm_vertigo.scn")
    game = str(tmp_path / "release")
    os.makedirs(game)
    st.client_dll_dir, st.server_dll_dir = lambda: game, lambda: ""
    listed = []
    st.scenes_list = lambda: {"entries": list(listed), "newline": "\r\n", "exists": True}
    st.save_scenes_list = lambda e, nl="": listed.__setitem__(slice(None), e) or "saved"
    codes = st.scene_mode_codes()
    first = {c: next(n for n in sorted(codes) if codes[n] == c and n != "mp_dm_vertigo.scn" and "_" in n) for c in ("DM", "DMT", "B", "DO")}
    names = list(first.values())
    raw = lambda n: open(st.fs.find("scns/" + n), "rb").read()                                                                # noqa: E731
    before, nfos, open_scene = {n: raw(n) for n in names}, set(st.fs.list("nfos")), st.scene
    storm = dict(bolts={"near": 50}, tornado={"force": [1, 5], "siren": 5})
    r = st.weather_many(names, (True, True), storm, sky="storm")
    assert not [x for x in r if x["error"]], r
    assert {n: raw(n) for n in names} == before and set(st.fs.list("nfos")) == nfos and st.scene is open_scene
    assert [e["scene"] for e in listed if e["kind"] == "map"] and len(listed) == 4
    for x in r:
        a, b = st.fs.scene(x["scene"]), st.fs.scene(x["new"])
        assert x["new"] == x["scene"][:-4] + "_clima.scn" and (str(a.map_name), str(a.heightmap_name), len(a.modules)) == (str(b.map_name), str(b.heightmap_name), len(b.modules))
        assert str(b.main_module_name).rstrip("\0") == x["dll"] and x["dll"].endswith("_" + x["new"][:-4] + ".dll") and "cielo_war" in str(b.sky_name if hasattr(b, "sky_name") else b.__dict__)
        assert st.fs.find(f"texs/{x['new'][:-4]}-tbn.tex")
        d = open(os.path.join(game, x["dll"]), "rb").read()
        assert L.settings(d)["tornado"]["force"] == [1, 5] and L.settings(d)["bolts"], x
    # again, with another weather: the copies made here get it, and one that is somebody's own map stays
    r = st.weather_many(names[:2], (True, False, False), dict(tornado=None), zips=True)
    assert not [x for x in r if x["error"]] and len(listed) == 4
    for x in r:
        assert L.settings(open(os.path.join(game, x["dll"]), "rb").read()) is None
        assert {"scns/" + x["new"], "dll/" + x["dll"], "serverdll/" + x["dll"]} <= set(zipfile.ZipFile(x["zip"]).namelist())
    st.load(r[0]["new"])
    w = st.weather_settings()
    assert w["rain"] and not w["storm"] and not w["tornado"]
    assert "Apply" in st.weather_many([names[0]], (True, False))[0]["error"]                 # (its copy is the open map)
    st.load("mp_dm_vertigo.scn")
    mine = names[2][:-4] + "_mio.scn"
    open(os.path.join(os.path.dirname(st.fs.find("scns/" + names[2])), mine), "wb").write(before[names[3]])
    st.fs.rescan()
    x = st.weather_many([names[2]], (True, False), suffix="_mio")[0]
    assert x["error"] and raw(mine) == before[names[3]]
    x = st.weather_many([names[2]], (True, False), suffix="_con_un_final_muy_largo")[0]
    assert "23" in x["error"] and not st.fs.find("scns/" + x["new"])
    # on the maps themselves
    r = st.weather_many([names[1], "mp_dm_vertigo.scn"], (True, False), dict(tornado={}), copies=False)
    assert not r[0]["error"] and r[1]["error"] and r[0]["new"] == names[1] and len(listed) == 4
    p = st.fs.find("scns/" + names[1])
    assert open(p + ".bak", "rb").read() == before[names[1]] and str(st.fs.scene(names[1]).main_module_name).rstrip("\0") == r[0]["dll"]
    try:
        st.weather_many(names, suffix=" x/")
        raise AssertionError("a name the game does not take")
    except ValueError:
        pass


def test_rain_over_a_map_far_from_the_middle(tmp_path):
    """Its shower (whose heights of roofs keep the rain out of the houses) lies over the map's start points, not round 0, 0."""
    import test_state as T
    from vtoy.app.state import EditorState
    st = EditorState(T.make_game_copy(str(tmp_path)))
    st.game_dir = os.path.join(os.environ.get("VTOY_DATA", ""), "comun")
    st.load("mp_dm_vertigo.scn")
    near = st.rain_area()
    st.make_weather_dll(True, True)
    d = open(st.mode_dll_source(), "rb").read()
    sec = D._section(D._PE(bytearray(d)), D._W_SEC)
    if near is None:
        assert sec is None or d[sec["ro"] + D._AREA_AT:sec["ro"] + D._AREA_AT + 20] == bytes(20)
    for r in st.scene.modules:                                 # the whole map 250 m to one side
        if r.parsed is not None and r.clean_name.lower().startswith("mp_"):
            if hasattr(r.parsed, "position"):
                r.parsed.position = [r.parsed.position[0] - 25000.0, *list(r.parsed.position)[1:]]
    a = st.rain_area()
    assert a and a[2] < -9000
    st.make_weather_dll(True, True)
    d = open(st.mode_dll_source(), "rb").read()
    sec = D._section(D._PE(bytearray(d)), D._W_SEC)
    assert struct.unpack_from("<5f", d, sec["ro"] + D._AREA_AT) == tuple(map(float, a))
    assert st.weather_settings()["rain"] and st.weather_settings()["storm"]


def test_the_view_draws_the_same_bolt(tmp_path):
    """vtoy/boltview.py against what the DLL's code draws (the harness' seven moments of a bolt)."""
    import subprocess
    import numpy as np
    from test_snowflakes import native
    from vtoy import boltview as V
    native(str(tmp_path), HARNESS, {"SEC": _section(tmp_path)}, ["-Wl,-e,begin"])
    raw = subprocess.run([str(tmp_path / "h"), "x"], capture_output=True).stdout
    b = V.Bolt(0.0, 600.0, lambda x, z: 0.0, 1.0, 9.0)
    no = V.Bolt(0.0, 600.0, lambda x, z: 0.0, 1.0, 9.0, False)
    see = ([0, 170, -1500], [1, 0, 0], [0, 1, 0], [0, 0, 1])
    assert b.frame(500, *see) and not no.frame(500, *see) and len(no.frame(1030, *see)) == len(b.frame(1030, *see)) > 0
    o = 0
    for t in (300, 950, 1030, 1300, 1700, 4000):
        mine = b.frame(t, (0, 170, -1500), (1, 0, 0), (0, 1, 0), (0, 0, 1))
        n = struct.unpack_from("<i", raw, o)[0]
        o += 4
        assert n == len(mine), t
        for kind, q in mine:
            _layer, flags, count = struct.unpack_from("<iIi", raw, o)
            o += 12
            v = np.frombuffer(raw, np.float32, count * 9, o).reshape(-1, 9)
            o += count * 36
            assert flags == (0x51000004 if kind == "over" else 0x53000004) and len(q) * 4 == count, (t, kind)
            m = q.reshape(-1, 9)
            assert np.abs(m[:, :3] - v[:, :3]).max() < 0.6 and np.abs(m[:, 3:5] - v[:, 7:9]).max() < 1e-4, (t, kind)
            c = v[:, 6].copy().view(np.uint32)
            assert np.abs(m[:, 8] * 255 - (c >> 24)).max() <= 1.6 and np.abs(m[:, 5] * 255 - (c >> 16 & 255)).max() < 1


def test_the_view_draws_the_same_tornado(tmp_path):
    """vtoy/tornadoview.py against what the DLL's code draws (the harness' six views of one)."""
    import subprocess
    import numpy as np
    from test_snowflakes import native
    from vtoy import tornadoview as V
    for f in (1, 4, 6):
        native(str(tmp_path), HARNESS, {"SEC": _section(tmp_path, bolts=False, tornado={"force": [min(f, 5)], "giant": 100 * (f == 6), "looks": ["sand"], "every": [5, 10], "first": 2})}, ["-Wl,-e,begin"])
        raw = subprocess.run([str(tmp_path / "h"), "x"], capture_output=True).stdout
        o = 0
        for _k in range(6):
            cam, a, at = (np.frombuffer(raw, np.float32, 3, o + 12 * j).astype(float) for j in range(3))
            ms, lv, look, n = struct.unpack_from("<4i", raw, o + 36)
            o += 52
            assert lv == f - 1 and list(L.LOOKS)[look] == "sand"
            t = V.Tornado(a[0], a[2], lambda x, z: 0.0, f, "sand", 40.0)
            assert t.a == (a[0], a[2])
            if _k < 5:
                assert np.abs(np.array(t.place(ms)) - at[[0, 2]]).max() < 3
            mine = np.concatenate(t.frame(ms, cam, (1, 0, 0), (0, 1, 0), P=at)).reshape(-1, 9)
            v = []
            for _j in range(n):
                _layer, flags, count = struct.unpack_from("<iIi", raw, o)
                assert flags == 0x51000004
                v.append(np.frombuffer(raw, np.float32, count * 9, o + 12).reshape(-1, 9))
                o += 12 + count * 36
            v = np.concatenate(v)
            assert len(v) == len(mine)
            assert np.abs(mine[:, :3] - v[:, :3]).max() < 4 and np.abs(mine[:, 3:5] - v[:, 7:9]).max() < 1e-3, (f, _k)
            c = v[:, 6].copy().view(np.uint32)
            assert np.abs(mine[:, 8] * 255 - (c >> 24)).max() <= 3 and np.abs(mine[:, 5] * 255 - (c >> 16 & 255)).max() < 2.1, (f, _k)
        assert o == len(raw)


def test_over_congelados(tmp_path):
    """Its hit goes through Congelados' own server functions; each of the two is taken out and made again apart."""
    a, b, c = (str(tmp_path / x) for x in ("a.dll", "b.dll", "c.dll"))
    D.patch_weather(_dmt(), a, False, ["wavs/a.wav"] + [""] * 6, (100, 100), 0, 0)
    F.patch(a, b, {"thaw": 3})
    ice = open(b, "rb").read()
    L.patch(b, c, {"every": [5, 9]})
    d = open(c, "rb").read()
    pe = D._PE(bytearray(d))
    f, l = (D._section(pe, s) for s in (F.SEC, L.SEC))
    run, end = struct.unpack_from("<ii", d, l["ro"] + L.PARAMS + 4 * len(L._ORDER))
    assert (run + l["va"], end + l["va"]) == (f["va"], f["va"] + 8)              # after the bolts: Congelados, then the scene's own
    assert L.strip(d) == ice and F.settings(d)["thaw"] == 3 and L.settings(d)["every"] == [5, 9] and D.fix_relocs(d) == d
    n = F.updated(d)
    assert F.settings(n)["thaw"] == 3 and L.settings(n)["every"] == [5, 9] and D.weather_sounds(n) if hasattr(D, "weather_sounds") else L.settings(n)
    s = F.updated(D.server_dll(d))
    assert L.settings(s)["every"] == [5, 9] and D.imports_of(s, D.SERVER_IMPORT)


def test_congelados_in_the_editor(tmp_path):
    """A map with a storm and bolts made Congelados, its rules changed, its weapons too: the bolts stay; with no storm they go."""
    import test_state as T
    from vtoy.app.state import EditorState
    st = EditorState(T.make_game_copy(str(tmp_path)))
    st.game_dir = os.path.join(os.environ.get("VTOY_DATA", ""), "comun")
    st.load("mp_dm_vertigo.scn")
    st.set_game_mode("DMT")
    assert len(st.heightmap_seen().triangles()) and getattr(st, "hm_edit", None) is None and not st.flush_heightmap()      # ("Try a bolt" only looks)
    st.make_weather_dll(True, True, bolts={"every": [10, 20], "starts": 9})
    has = lambda: (st.bolt_settings() or {}).get("starts")                                    # noqa: E731
    st.make_freeze_dll(thaw=3)
    assert has() == 9 and st.freeze_settings()["thaw"] == 3 and st.weather_settings()["can_bolts"]
    st.make_weapons_dll([True, True, False, True, True])
    assert has() == 9 and st.freeze_settings()["thaw"] == 3 and st.weapon_groups()[2] is False
    st.make_freeze_dll(thaw=4)
    assert has() == 9 and st.freeze_settings()["thaw"] == 4 and st.weather_settings()["storm"]
    st.make_weather_dll(True, True, bolts={"starts": 2})
    assert has() == 2 and st.freeze_settings()["thaw"] == 4
    st.make_weather_dll(False)
    assert has() is None and st.freeze_settings()["thaw"] == 4


def test_the_first_view_does_not_move_the_rain():
    """mp_dm_missmarbella has its camera 3.5 km from where one plays."""
    from types import SimpleNamespace as N
    from vtoy.app.state import EditorState
    mod = lambda n, *p: N(clean_name=n, parsed=N(position=p))                                 # noqa: E731
    near = [mod("mp_CStartPoint", x, 0.0, z) for x in (-9000.0, 9000.0) for z in (-5000.0, 5000.0)]
    area = lambda m: EditorState.rain_area(N(scene=N(modules=m)))                             # noqa: E731
    assert area(near) is None
    assert area(near + [mod("mp_CameraStartPosition", -354600.0, 0.0, 0.0), mod("mp_salud", 0.0, 0.0, 300000.0)]) is None
    far = [mod("mp_CStartPoint", x, 0.0, 0.0) for x in (-36900.0, -20000.0)] + [mod("mp_CameraStartPosition", -354600.0, 0.0, 0.0)]
    a = area(far)
    assert a[2] == -28450 and a[0] < 40000


def test_congelados_with_weather_and_the_bots(tmp_path):
    """BOTS.DLL looks at 0x12000 of mp_FreezeTag.dll.  A map with weather has its own copy, with its section farther on: it loads that DLL
    beside it to write there (tools/freeze/harness.c plays it), so the two go in the map's zip."""
    import zipfile
    import test_state as T
    from vtoy.app.state import EditorState
    st = EditorState(T.make_game_copy(str(tmp_path)))
    st.game_dir = os.path.join(os.environ.get("VTOY_DATA", ""), "comun")
    st.load("mp_dm_vertigo.scn")
    st.set_game_mode("DMT")
    st.make_freeze_dll()
    st.make_weather_dll(True, True, bolts={})
    name = os.path.basename(st.mode_dll_source())
    assert name.lower() != F.STANDARD.lower()
    d = open(st.mode_dll_source(), "rb").read()
    sec = D._section(D._PE(bytearray(d)), F.SEC)
    assert struct.unpack_from("<I", d, sec["ro"] + F.PARAMS + F._RULES_AT + 24)[0] == sec["va"]
    st.save_scene()
    out = str(tmp_path / "m.zip")
    st.export_map_zip(out)
    z = zipfile.ZipFile(out)
    for k in ("dll/", "serverdll/"):
        x = z.read(k + F.STANDARD)
        assert D._section(D._PE(bytearray(x)), F.SEC)["va"] == 0x12000 and F.version(x) == F.version(z.read(k + name)) == F.VERSION


def test_the_update_button_mends_them(tmp_path):
    """A copy of the version before (20), with weather and bolts, brought up to date: the new code, everything else as it was."""
    p = str(tmp_path / "a.dll")
    D.patch_weather(_dmt(), p, False, ["wavs/a.wav"] + [""] * 6, (100, 100), 0, 2)
    F.patch(p, p, {"thaw": 3})
    L.patch(p, p, {"every": [5, 9]})
    d = bytearray(open(p, "rb").read())
    new = bytes(d)
    o = D._section(D._PE(d), F.SEC)["ro"]
    struct.pack_into("<I", d, o + F.TAG_AT + len(F.TAG), 20 << 8 | F.BOTS_READ)
    d[o + 0x100:o + 0x110] = bytes(16)
    now = F.updated(bytes(d))
    assert F.version(bytes(d)) == 20 and F.version(now) == F.VERSION and len(now) == len(new)
    names = lambda x: D._iat_names(x, D._PE(bytearray(x)))                                    # noqa: E731
    assert names(now) == names(new)                            # (until 1.0.92 the weather's functions were lost)
    first = D._PE(bytearray(new)).secs[0]["ro"]
    assert sum(now[i] != new[i] for i in range(first, len(new))) <= 4        # (a number kept to put things back: how long a table was)
    ice = L.strip(new)                                         # a copy that old button left without them
    broken = bytearray(ice)
    pe = D._PE(broken)
    off = lambda rva: next(x["ro"] + rva - x["va"] for x in pe.secs if x["va"] <= rva < x["va"] + max(x["vs"], x["rs"]))      # noqa: E731
    t = off(struct.unpack_from("<I", broken, pe.pe + 24 + 104)[0])
    game = off(struct.unpack_from("<I", open(_dmt(), "rb").read(), pe.pe + 24 + 104)[0])
    n = 0
    while any(broken[game + 20 * n + 12:game + 20 * n + 16]):
        n += 1
    end = n
    while any(broken[t + 20 * end + 12:t + 20 * end + 16]):
        end += 1
    k = next(j for j in range(n, end) if D._section(pe, D._W_SEC)["va"] > struct.unpack_from("<I", broken, t + 20 * j + 16)[0]
             or struct.unpack_from("<I", broken, t + 20 * j + 16)[0] >= D._section(pe, F.SEC)["va"])
    broken[t + 20 * n:t + 20 * (end - k + n)] = broken[t + 20 * k:t + 20 * end]
    broken[t + 20 * (end - k + n):t + 20 * end] = bytes(20 * (k - n))
    assert k > n and len(names(bytes(broken))) < len(names(ice)) and names(F.updated(bytes(broken))) == names(ice)
