"""Batch 31: a minimap in the DO radar (vtoy/minimap.py, code in vtoy/minimap_code.py)."""
import math
import os
import struct
import tempfile

import numpy as np
import pytest
import _path

from vtoy import minimap
from vtoy import minimap_code as mc

DLLS = os.environ.get("VTOY_DLLS", "/tmp/claude-0/-home-claude/78aaf6ec-cba0-5f58-816e-4c0468a47d99/scratchpad/dlls/comun/bin/release")


def _dll(name):
    p = os.path.join(DLLS, name)
    if not os.path.isfile(p):
        pytest.skip(f"{name} of the game not here (VTOY_DLLS)")
    return p


def test_the_strips_cover_the_disc_and_stick_out_little():
    st = minimap.strips(overlap=0.0)
    assert len(st) <= mc.MAXSTRIPS and len(st) % 2 == 1
    r = minimap.R800
    rng = np.random.default_rng(1)
    pts = rng.uniform(-r, r, (4000, 2))
    pts = pts[np.hypot(pts[:, 0], pts[:, 1]) <= r * 0.999]
    covered = np.zeros(len(pts), bool)
    far = 0.0
    for ym, hh, hw in st:
        covered |= (np.abs(pts[:, 0]) <= hw + 1e-6) & (np.abs(pts[:, 1] - ym) <= hh + 1e-6)
        far = max(far, math.hypot(hw, abs(ym) + hh))
    assert covered.all()
    assert far <= minimap.RING_FIT * r + 1e-6 < minimap.RING * r


def test_ring_picture():
    img = minimap.ring_rgba(128)
    assert img.shape == (128, 128, 4)
    assert img[64, 64, 3] == 0 and img[0, 0, 3] == 0                    # see-through inside and in the corners
    edge = int(64 + 64 / minimap.RING * 1.05)
    assert img[64, edge, 3] > 200                                         # the ring


def test_radar_dll_and_its_code(tmp_path):
    src = _dll("mp_Radar.dll")
    dst = str(tmp_path / "mp_Radar_x.dll")
    minimap.make_radar_dll(src, dst, "mp_x-radar.tex", -5000.0, 6000.0, 12000.0, zoom=2400.0)
    data = open(dst, "rb").read()
    assert open(src, "rb").read() == open(src, "rb").read() and len(data) > minimap.RADAR_SIZE
    assert minimap.radar_textures(data) == ["mp_x-radar.tex", minimap.RING_TEX]
    s = minimap.radar_settings(data)
    assert s["zoom"] == pytest.approx(2400.0) and not s["turn_other"] and not s["turn_back"]
    with pytest.raises(ValueError):                                       # already a minimap
        minimap.make_radar_dll(dst, str(tmp_path / "again.dll"), "a.tex", 0, 0, 1)
    pytest.importorskip("unicorn")
    pytest.importorskip("pefile")
    from _radar_emu import Emu
    e = Emu(dst, {})
    for yaw in (0.0, 37.0, 90.0, 211.0):
        t = math.radians(yaw)
        e.update((1000.0, 50.0, 2000.0), (math.sin(t), 0.0, math.cos(t)), targets=[(1000.0 + 600.0, 0.0, 2000.0)])
        sp = e.state()
        strips = [x for x in sp if x["tex"] == "mp_x-radar.tex"]
        assert len(strips) == len(minimap.strips()) and all(x["shown"] for x in strips)
        a = -t
        s_ = 1080 / 600.0
        cx, cy = minimap.CX800 * 1920 / 800.0, minimap.CY800 * s_
        ku, kv = (2400.0 / minimap.R800) / 12000.0, (2400.0 / minimap.R800) / 12000.0
        uP, vP = (1000.0 + 5000.0) / 12000.0, (6000.0 - 2000.0) / 12000.0
        for x, (ym, hh, hw) in zip(strips, minimap.strips()):
            assert math.remainder(x["angle"] - a, 2 * math.pi) == pytest.approx(0.0, abs=1e-5)
            px, py = x["x"] + x["w"] // 2, x["y"] + x["h"] // 2                   # the sprite turns round this
            assert px == pytest.approx(cx - ym * math.sin(a) * s_, abs=1.0)
            assert py == pytest.approx(cy + ym * math.cos(a) * s_, abs=1.0)
            u0, v0, u1, v1 = x["uv"]
            assert (u0 + u1) / 2 == pytest.approx(uP, abs=1e-5) and (u1 - u0) / 2 == pytest.approx(hw * ku, rel=1e-4)
            assert (v0 + v1) / 2 == pytest.approx(vP + ym * kv, abs=1e-5)
        # the target 6 m east: its point turned like the map, 6 m = 15 px (800) from the centre
        dot = next(x for x in sp if x["tex"] == "RADAR-PUNTO.tex" and x["shown"])
        dx, dy = (dot["x"] + dot["w"] // 2 - cx) / s_, (dot["y"] + dot["h"] // 2 - cy) / s_
        want = (15.0 * math.cos(a), 15.0 * math.sin(a))
        assert dx == pytest.approx(want[0], abs=1.2) and dy == pytest.approx(want[1], abs=1.2)
    e.mu.mem_write(e.radar + 0x98, b"\x00")                                  # the radar hidden: the minimap too
    e.update((0.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    assert not any(x["shown"] for x in e.state() if x["tex"] == "mp_x-radar.tex")


def test_radar_import_of_something_else():
    assert minimap.radar_import(b"MZ" + bytes(22)) is None and minimap.radar_import(b"") is None


def test_mode_dll_loads_the_minimap_radar(tmp_path):
    src = _dll("mp_DestroyTheTarget.dll")
    assert minimap.radar_import(open(src, "rb").read()) == "mp_Radar.dll"
    dst = str(tmp_path / "mp_DestroyTheTarget_x.dll")
    minimap.retarget_radar(src, dst, "mp_Radar_mp_do_x.dll")
    assert minimap.radar_import(open(dst, "rb").read()) == "mp_Radar_mp_do_x.dll"
    minimap.retarget_radar(dst, dst, "mp_Radar.dll")                          # and back (the same new section)
    data = open(dst, "rb").read()
    assert minimap.radar_import(data) == "mp_Radar.dll" and data.count(b".vtrn") == 1


def test_minimap_of_a_do_map(tmp_path):
    from test_batch7 import _st
    _dll("mp_Radar.dll")
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_do_garaje.scn")
        st.game_dir = os.path.dirname(os.path.dirname(os.path.dirname(DLLS)))
        rgba, x0, z1, span = st.minimap_picture(2500.0)
        assert rgba.shape[0] == rgba.shape[1] and rgba.shape[0] in (256, 512, 1024, 2048) and (rgba[..., 3] == 255).all()
        walk = (rgba[..., :3].astype(int).sum(-1) > 3 * 60)
        assert 0.05 < walk.mean() < 0.9
        msg = st.make_minimap(2500.0)
        assert "minimap" in msg
        s = st.minimap_status()
        assert s["radar"] == "mp_Radar_mp_do_garaje.dll" and s["settings"]["zoom"] == pytest.approx(2500.0)
        assert s["mode_dll"].lower().endswith("_mp_do_garaje.dll")
        assert st.fs.texture("mp_do_garaje-radar.tex") is not None and st.fs.texture(minimap.RING_TEX) is not None
        st.save_scene()
        st._missing_deps = []
        out = os.path.join(tmp, "x.zip")
        st.export_map_zip(out)
        import zipfile
        names = zipfile.ZipFile(out).namelist()
        assert "dll/mp_Radar_mp_do_garaje.dll" in names and "texs/mp_do_garaje-radar.tex" in names
        assert "texs/" + minimap.RING_TEX in names
        assert "made" not in st.remove_minimap() and st.minimap_status()["radar"] == "mp_Radar.dll"


def test_installing_a_new_version_of_the_same_map_replaces_it():
    import zipfile
    from test_batch7 import _st
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        st.game_dir = tmp
        st.save_scene_as("zz_newver")
        scn = st.scene.path
        z1 = os.path.join(tmp, "a.zip")
        st.export_map_zip(z1)
        old = open(scn, "rb").read()
        # an earlier version already in the game (installed by hand: no record)
        with open(scn, "ab") as f:
            f.write(b"old")
        msg = st.install_map_zip(z1)
        assert "replaced" in msg and open(scn, "rb").read() == old
        assert open(scn + ".vtoybak", "rb").read() == old + b"old"
        # a game's map is never replaced
        with zipfile.ZipFile(z1) as zi, zipfile.ZipFile(os.path.join(tmp, "b.zip"), "w") as zo:
            zo.writestr("vtoy_manifest.json", '{"map": "mp_dm_plaza"}')
            zo.writestr("scns/mp_dm_plaza.scn", zi.read("scns/zz_newver.scn"))
        plaza = st.fs.find("scns/mp_dm_plaza.scn")
        before = open(plaza, "rb").read()
        msg = st.install_map_zip(os.path.join(tmp, "b.zip"))
        assert "NOT replaced" in msg and open(plaza, "rb").read() == before


def test_export_always_makes_a_zip_in_the_export_folder():
    from test_batch7 import _st
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        ex = st.export_dir()
        stem = st.map_stem()
        assert st.export_zip_path("") == os.path.join(ex, stem + ".zip")
        assert st.export_zip_path("mio") == os.path.abspath(os.path.join(ex, "mio.zip"))
        assert st.export_zip_path('"' + os.path.join(tmp, "a", "b") + '"') == os.path.join(tmp, "a", "b.zip")
        os.makedirs(os.path.join(tmp, "dir"))
        assert st.export_zip_path(os.path.join(tmp, "dir")) == os.path.join(tmp, "dir", stem + ".zip")
        out = st.export_zip_path("")
        st.export_map_zip(out)
        import zipfile
        assert zipfile.is_zipfile(out) and os.path.dirname(out) == ex


def test_decal_names_are_saved_without_tex():
    from vtoy.opt import decal_name, fix_decal_names, Decal, OptMap
    assert decal_name("glow4.tex") == "glow4" and decal_name("texs\\glow4.TEX") == "glow4" and decal_name(" glow10 ") == "glow10"
    assert decal_name("glow4") == "glow4" and decal_name("luna\0") == "luna"
    o = OptMap()
    o.decals = [Decal(name="glow4.tex"), Decal(name="glow")]
    assert fix_decal_names(o) == 1 and [d.name for d in o.decals] == ["glow4", "glow"]
    from test_batch7 import _st
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        d = st.add_decal("glow4.tex")
        assert d.name == "glow4"
        d.name = "glow4.tex"                                   # as an old editor left it
        msgs = [r["msg"] for r in st.validate_map()]
        assert any("glow4.tex" in m and "glow4" in m for m in msgs)
        st.save_map()
        again = OptMap.load(st.opt.path)
        assert "glow4" in [x.name for x in again.decals] and "glow4.tex" not in [x.name for x in again.decals]
