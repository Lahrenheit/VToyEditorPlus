"""v1.0.52: Source displacements are simplified inside only - their borders stay put (no slits to the sky)."""
import numpy as np
import _path  # noqa: F401
from vtoy import vbsp


def _grid(n=9, bump_edge=False):
    t = np.linspace(0, 256, n)
    X, Y = np.meshgrid(t, t)
    Z = np.zeros_like(X)
    if bump_edge:
        Z[0, :] = 3.0 * np.sin(np.linspace(0, np.pi, n))     # a gently bent border (within the 6-unit tolerance)
    return np.stack([X, Y, Z], 2).reshape(-1, 3), n


def test_flat_displacement_still_reduced():
    P, n = _grid()
    assert vbsp._disp_reduce(P, n) == n - 1


def test_bent_border_kept():
    P, n = _grid(bump_edge=True)
    s = vbsp._disp_reduce(P, n)
    G = P.reshape(n, n, 3)
    idx = np.arange(0, n, s)
    edge = G[0]
    for k in range(len(idx) - 1):
        a, c = edge[idx[k]], edge[idx[k + 1]]
        for j in range(idx[k], idx[k + 1] + 1):
            q = a + (c - a) * (j - idx[k]) / s
            assert np.linalg.norm(edge[j] - q) <= vbsp.DISP_EDGE_TOL + 1e-9
    assert s < n - 1


def test_bent_inside_only_still_reduced():
    P, n = _grid()
    G = P.reshape(n, n, 3)
    G[4, 4, 2] = 2.0                                           # a small bump in the middle, borders flat
    assert vbsp._disp_reduce(G.reshape(-1, 3), n) == n - 1


def test_source_material_with_sky_in_its_name_is_drawn():
    """v1.0.53: de_cache's ground NC_SKYBOXDIRT was left out for its "sky" (white holes in the floor)."""
    from vtoy import bspimport
    assert not bspimport.skipped("DE_CACHE_CSGO/NC_SKYBOXDIRT")
    assert not bspimport.skipped("DE_CACHE_CSGO/NC_PANELWALL_SKY")
    assert bspimport.skipped("TOOLS/TOOLSSKYBOX")
    assert bspimport.skipped("maps/de_x/tools/toolsclip_1_2_3")
    for goldsrc in ("sky", "+0~sky", "AAATRIGGER", "clip", "null"):
        assert bspimport.skipped(goldsrc)


def test_custom_mode_dll_is_not_the_games():
    """v1.0.53: mp_CaptureTheFlag_Cyr (mp_b_cyr's own mode) was taken for a game DLL and left out of the zip."""
    from vtoy.app.state_ext import game_files
    g = game_files()
    assert "dll/mp_capturetheflag_cyr.dll" not in g
    for d in ("dll/mp_door.dll", "dll/rendernfo.dll", "dll/mp_capturetheflag.dll", "dll/mp_cetme.dll"):
        assert d in g


def test_blend_levels_and_names():
    """v1.0.54: the ground of a CS: Source map blends two textures by each point's alpha: three levels."""
    from vtoy import vbsp
    assert vbsp.MaterialPool.split_blend("A/B|2") == ("A/B", 2)
    assert vbsp.MaterialPool.split_blend("A/B|m") == ("A/B", 1)
    assert vbsp.MaterialPool.split_blend("A/B") == ("A/B", 0)
    assert vbsp.material_stem("DE_X/NC_BLENDTOPGRASS|2").endswith("_b2")
    assert vbsp.material_stem("DE_X/NC_BLENDTOPGRASS|m").endswith("_bm")


def test_reduce_keeps_blend_changes():
    P, n = _grid()
    A = np.zeros(n * n); A.reshape(n, n)[:, 4:] = 1.0                   # half grass, half concrete
    assert vbsp._disp_reduce(P, n) == n - 1
    assert vbsp._disp_reduce(P, n, alpha=A) < n - 1


def test_server_copy_of_snow_imports_nothing_the_server_lacks(tmp_path):
    """v1.0.54: the snow copy imports vtEngine::GetTexture (the flake); the dedicated server (vtServer) has no vtEngine:
    it could not load the DLL and the map closed (no log).  The server copy has no such import and skips the flake."""
    import os, struct, pytest
    from vtoy import dllpatch as D
    src = os.path.join(os.environ.get("VTOY_DATA", ""), "comun", "comun", "bin", "release", "mp_CaptureTheFlag.dll")
    if not os.path.isfile(src):
        pytest.skip("no game DLLs")
    dst = str(tmp_path / "snow.dll")
    D.patch_weather(src, dst, snow=True)
    c = open(dst, "rb").read()
    assert any("GetTexture" in n for n in D._iat_names(c, D._PE(bytearray(c))).values())
    srv = D.server_dll(c)
    pe = D._PE(bytearray(srv))
    assert not any("GetTexture" in n for n in D._iat_names(srv, pe).values())
    stems = [n.split(".")[0].lower() for n in D.import_names(srv)]
    assert "vtserver" in stems and "vtkernel" not in stems
    sec = D._section(pe, D._W_SEC)
    assert struct.unpack_from("<i", srv, sec["ro"] + 0xE08)[0] == 0           # no flake picture asked on the server
    assert D.weather_snow(srv)                                                 # the rest as the game's copy


def test_fine_collision_for_decorations(tmp_path):
    """v1.0.54: Objects > Fine collision for models: every decoration gets boxes that keep to its shape, in one step."""
    import _path  # noqa: F401
    from test_batch7 import _st as make_state
    st = make_state(str(tmp_path), "mp_b_loveboat.scn")
    from vtoy import crop
    rec = st.place_decoration("xm_candy_cane", solid=False)
    n0 = len(crop.read_block(st.opt).boxes)
    assert st.fine_collision_targets("decorations") == [rec]
    msg = st.fine_collision_models("decorations")
    n1 = len(crop.read_block(st.opt).boxes)
    assert n1 > n0 + 1 and "fine collision" in msg
    st.undo()
    assert len(crop.read_block(st.opt).boxes) == n0


def test_deleting_a_model_takes_its_collision(tmp_path):
    """v1.0.55: a placed model deleted with Del takes its fine collision with it (Ctrl+Z brings both back)."""
    import _path  # noqa: F401
    from test_batch7 import _st as make_state
    from vtoy.app.state import Selection
    from vtoy import crop
    st = make_state(str(tmp_path), "mp_b_loveboat.scn")
    n0 = len(crop.read_block(st.opt).boxes)
    rec = st.place_decoration("xm_candy_cane", at=(100.0, 50.0, 200.0), solid=True)
    n1 = len(crop.read_block(st.opt).boxes)
    assert n1 > n0 + 1 and len(st.module_collision(rec)) == n1 - n0
    msg = st.delete_selection(Selection("module", rec), True)
    assert "collision" in msg and len(crop.read_block(st.opt).boxes) == n0
    st.undo()
    back = [r for r in st.scene.modules if str(r.object_name) == str(rec.object_name)]
    assert len(crop.read_block(st.opt).boxes) == n1 and len(back) == 1


def _reloc_types(d):
    import struct
    from vtoy import dllpatch as D
    pe = D._PE(bytearray(d)); opt = pe.pe + 24
    rrva, rsz = struct.unpack_from("<II", d, opt + 96 + 40)
    o = D._rva_to_off(pe, rrva); end = o + rsz; out = {}
    while o < end:
        page, size = struct.unpack_from("<II", d, o)
        if size < 8:
            break
        for k in range((size - 8) // 2):
            e = struct.unpack_from("<H", d, o + 8 + 2 * k)[0]
            out[page + (e & 0xFFF)] = e >> 12
        o += size
    return pe, out


def test_hooks_have_no_relocation(tmp_path):
    """v1.0.56: a hook over the game's code kept its .reloc entry: when Windows moved the DLL (they all ask for
    0x10000000) it "fixed" the hook's jump too and the map closed on loading - the snow of mp_b_marb_navidad."""
    import os, struct, pytest
    from vtoy import dllpatch as D
    src = os.path.join(os.environ.get("VTOY_DATA", ""), "comun", "comun", "bin", "release", "mp_CaptureTheFlag.dll")
    if not os.path.isfile(src):
        pytest.skip("no game DLLs")
    dst = str(tmp_path / "snow.dll")
    D.patch_weather(src, dst, snow=True)
    d = open(dst, "rb").read()
    pe, rel = _reloc_types(d)
    sec = D._section(pe, D._W_SEC)
    site_rva = struct.unpack_from("<III", d, sec["ro"] + 0xFF0)[2] - pe.base
    assert not any(rel.get(site_rva + k) == 3 for k in range(6))
    assert any(rel.get(site_rva + k) == 0 for k in range(6))           # switched off, not gone
    srv = D.server_dll(d)
    _pe2, rel2 = _reloc_types(srv)
    assert not any(rel2.get(site_rva + k) == 3 for k in range(6))
    g = open(src, "rb").read()
    assert D.fix_relocs(g) == g                                          # the game's own DLL: nothing to do
    back = str(tmp_path / "back.dll")                                   # the game's code put back: on again
    D.patch_weather(dst, back)
    b = open(back, "rb").read()
    if D._section(D._PE(bytearray(b)), D._W_SEC) is None:
        _pe3, rel3 = _reloc_types(b)
        assert any(rel3.get(site_rva + k) == 3 for k in range(6))


def _ctf():
    import os, pytest
    src = os.path.join(os.environ.get("VTOY_DATA", ""), "comun", "comun", "bin", "release", "mp_CaptureTheFlag.dll")
    if not os.path.isfile(src):
        pytest.skip("no game DLLs")
    return src


def test_snow_has_no_lightning_and_can_stop_bouncing(tmp_path):
    """v1.0.57: the flags mode turns the lightning on every frame (ShowerSetIlumRayo(shower, 1)) and throws drops up
    off the floor (gota_salpica): the snow / calm rain takes the lightning off, ``splash=False`` the bouncing; the
    plain copy gets both back."""
    import struct
    from vtoy import dllpatch as D
    src = _ctf()
    g = open(src, "rb").read()
    dst = str(tmp_path / "snow.dll")
    D.patch_weather(src, dst, calm=True, snow=True, splash=False)
    d = open(dst, "rb").read()
    pe = D._PE(bytearray(g))
    slot = D._import_slot(g, pe, b"?ShowerSetIlumRayo@@YAXH_N@Z")
    call = g.find(b"\xff\x15" + struct.pack("<I", slot))
    push = g.rfind(b"\x6a\x01", call - 0x20, call)
    assert push > 0 and d[push + 1] == 0 and g[push + 1] == 1          # push 1 -> push 0
    assert not D.weather_splash(d) and D.weather_splash(g)
    j = D._no_splash(bytearray(g), pe)
    assert d[j:j + 2] == b"\x90\xe9" and g[j:j + 2] == b"\x0f\x8e" and d[j + 2:j + 6] == g[j + 2:j + 6]
    back = str(tmp_path / "back.dll")
    D.patch_weather(dst, back)
    assert open(back, "rb").read() == g                                  # all of it put back
    D.patch_weather(dst, back, calm=False, sounds=["wavs/x.wav"] + [""] * 6)   # storm again: lightning, splashes
    b = open(back, "rb").read()
    assert b[push + 1] == 1 and D.weather_splash(b)


def test_the_snow_copy_asks_for_the_flakes_picture(tmp_path):
    """The flakes' picture and speed in the copy, the flakes white; the wind's loop is started by the copy (the game
    started the rain's before it was swapped)."""
    from vtoy import dllpatch as D
    src = _ctf()
    dst = str(tmp_path / "snow.dll")
    D.snow_speed_now = (0.0, -60.0, 0.0)
    try:
        D.patch_weather(src, dst, calm=True, snow=True, sounds=["wavs/vtoy_nieve_viento.wav"] + [""] * 6)
    finally:
        D.snow_speed_now = None
    d = open(dst, "rb").read()
    sn = D.weather_snow(d)
    assert sn["texture"] == D.SNOW_TEXTURE and sn["size"] == D.SNOW_FLAKE_SIZE and D._PLAY_IMPORT in d
    import struct
    sec = D._section(D._PE(bytearray(d)), D._W_SEC)
    assert struct.unpack_from("<II", d, sec["ro"] + D._SCOL_AT) == D.SNOW_COLOURS
    assert struct.unpack_from("<i", d, sec["ro"] + D._PLAY_AT)[0] != 0
    assert d[sec["ro"] + D._TPATH_AT:].startswith(b"texs\\" + D.SNOW_TEXTURE.encode() + b"\0")



def test_export_maps_without_opening_them(tmp_path):
    """v1.0.57: File > Export maps as .zip: maps exported without opening them, one zip each, the same as Export map;
    the open map stays open."""
    import os, zipfile
    from test_batch7 import _st
    st = _st(str(tmp_path), "mp_b_loveboat.scn")
    open_before = st.scene
    ref = str(tmp_path / "ref.zip")
    info = {"author": "lahrenheit", "version": "2.0"}
    st.export_map_zip(ref, dict(info))
    names = sorted(n for n in st.scene_names() if n.lower() in ("mp_b_loveboat.scn", "mp_do_garaje.scn"))
    assert len(names) == 2
    out = str(tmp_path / "zips")
    seen = []
    res = st.export_scene_zips(names + ["no_such_map.scn"], out, dict(info),
                               lambda f, w: seen.append(f))
    assert st.scene is open_before and st.scene_name == "mp_b_loveboat.scn"
    assert [r["scene"] for r in res] == names + ["no_such_map.scn"]
    assert not res[0]["error"] and not res[1]["error"] and res[2]["error"]
    for r in res[:2]:
        assert os.path.dirname(r["zip"]) == out and os.path.isfile(r["zip"])
    assert sorted(zipfile.ZipFile(res[0]["zip"]).namelist()) == sorted(zipfile.ZipFile(ref).namelist())
    assert any(n.lower().endswith("mp_do_garaje.scn") for n in zipfile.ZipFile(res[1]["zip"]).namelist())
    assert seen and seen[-1] == 1.0 and seen == sorted(seen)


def test_sounds_as_the_game_opens_them(tmp_path):
    """v1.0.57: LoadSound("wavs/x.wav") opens hqwavs/x.ogg or lqwavs/x.ogg - the wind went as wavs/x.wav, never opened;
    and a quieter copy of an Ogg sound is the same sound at that loudness, bit for bit the same length."""
    import os, shutil, subprocess, pytest
    from vtoy import audio
    assert audio.game_ogg_names("wavs\\trueno bajo_1.wav") == ("hqwavs/trueno bajo_1.ogg", "lqwavs/trueno bajo_1.ogg")
    here = os.path.join(os.path.dirname(audio.__file__), "assets", "sounds")
    ff = shutil.which("ffmpeg")
    for n in ("vtoy_nieve_viento.ogg", "vtoy_ventisca.ogg"):
        src, dst = os.path.join(here, n), str(tmp_path / n)
        audio.scale_ogg(src, dst, 0.4)
        assert os.path.getsize(dst) == os.path.getsize(src)
        if not ff:
            continue

        def pcm(p):
            r = subprocess.run([ff, "-v", "warning", "-i", p, "-f", "s16le", "-ac", "1", "-"], capture_output=True)
            assert not r.stderr, r.stderr[:200]
            return np.frombuffer(r.stdout, "<i2").astype(np.float64)
        a, b = pcm(src), pcm(dst)
        assert a.std() > 4000 and np.abs(b - a * 0.4).max() <= 1.5
        spec = np.abs(np.fft.rfft(a)) ** 2
        f = np.fft.rfftfreq(len(a), 1 / 22050.0)
        assert spec[f > 300].sum() > 0.8 * spec.sum()                   # heard on small speakers too


def test_snow_asks_the_games_pack(tmp_path):
    """v1.0.57: the game reads its files from demo.vpk; the snow looked for its flake and wind loose on the disk, never
    found them and kept the rain's drop and no sound.  It asks vtEngine's pack now; the server copy has none of it."""
    import struct
    from vtoy import dllpatch as D
    src = _ctf()
    dst = str(tmp_path / "snow.dll")
    D.patch_weather(src, dst, calm=True, snow=True, sounds=["wavs/vtoy_nieve_viento.wav"] + [""] * 6)
    d = open(dst, "rb").read()
    sec = D._section(D._PE(bytearray(d)), D._W_SEC)
    assert D._PACK_IMPORT in d and struct.unpack_from("<i", d, sec["ro"] + D._PACK_AT)[0] != 0
    srv = D.server_dll(d)
    assert D._PACK_IMPORT not in srv and struct.unpack_from("<i", srv, sec["ro"] + D._PACK_AT)[0] == 0
    k = src.replace("comun/comun/bin/release/mp_CaptureTheFlag.dll", "clientedlls/vtKernel.dll")
    import os
    if os.path.isfile(k):                                                # where the stub expects the pack's search
        kd = open(k, "rb").read()
        kp = D._PE(bytearray(kd))
        assert kd[D._rva_to_off(kp, 0x8A80 - 0x73E0):][:4] == b"\x83\xec\x08\x53"


def test_snow_that_stops_now_and_then(tmp_path):
    """v1.0.58: snow for X seconds, none for Y (the stub runs in test_batch14's harness): kept in the copy, read back,
    kept when the copy is made again."""
    from vtoy import dllpatch as D
    src = _ctf()
    dst = str(tmp_path / "snow.dll")
    D.snow_pause_now = (60, 30)
    try:
        D.patch_weather(src, dst, calm=True, snow=True)
    finally:
        D.snow_pause_now = None
    d = open(dst, "rb").read()
    assert D.weather_snow(d)["pause"] == (60.0, 30.0) and b"GetTickCount" in d
    D.patch_weather(src, dst, calm=True, snow=True)
    assert D.weather_snow(open(dst, "rb").read())["pause"] is None


def test_snow_pause_from_the_editor(tmp_path):
    import shutil
    from test_batch7 import _st
    from vtoy import dllpatch as D
    from vtoy.binutil import VStr
    src = _ctf().replace("mp_CaptureTheFlag", "mp_deathMatch")
    st = _st(str(tmp_path), "mp_dm_almacen.scn")
    game = str(tmp_path / "mp_deathMatch.dll")
    shutil.copyfile(src, game)
    st.scene.main_module_name = VStr(b"mp_deathMatch.dll\0")
    st.custom_dlls = {"mp_deathmatch.dll": game}
    msg = st.make_weather_dll(True, False, False, snow=True, snow_sound="snow", snow_pause=(45, 20))
    assert "45 s of snow and 20 s" in msg and st.weather_settings()["snow_pause"] == (45.0, 20.0)
    st.make_weapons_dll([True, False, True, True, True])
    assert st.weather_settings()["snow_pause"] == (45.0, 20.0) and D.snow_pause_now is None
    st.make_weather_dll(True, False, False, snow=True, snow_sound="snow")
    assert st.weather_settings()["snow_pause"] is None
