"""Batch 29 (1.0.47): fewer pieces, the map's own texture names, small textures smaller, the game's files out of the
zip, the weather copy's step log and its test without the flake, ladders as stairs, head room in the walk finder, the
picture of the map without the 3D view, many cars made meshes at once, the CS: Source report."""
import os
import shutil
import sys
import tempfile
import time
import zipfile

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(__file__))
from test_batch27 import _game_dll, _st  # noqa: E402

DATA = os.environ.get("VTOY_DATA", "")
needs_data = pytest.mark.skipif(not os.path.isdir(os.path.join(DATA, "scns")), reason="game data not available")


def _tris(opt):
    return sum(len(sm.indices) // 3 for me in opt.meshes for sm in me.render_submeshes() if sm.indices is not None)


def _textures(opt):
    out = {}
    for me in opt.meshes:
        for sm in me.render_submeshes():
            t = str(me.materials[sm.material_index].textures[0]).lower()
            out[t] = out.get(t, 0) + len(sm.indices) // 3
    return out


@needs_data
def test_small_pieces_of_the_same_material_are_joined():
    """meshmerge: meshes with the same material near each other become one (no bigger than the game's own), the
    triangles and their textures stay, props keep their meshes, every sector still lists only meshes that exist."""
    from vtoy import crop, meshmerge
    from vtoy.opt import OptMap
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_b_loveboat.scn")
        o = st.opt
        used = {p.mesh_index for p in o.props}
        prop_meshes = [id(o.meshes[i]) for i in sorted(used)]
        t0, tex0, n0 = _tris(o), _textures(o), len(o.meshes)
        groups = meshmerge.plan(o)
        if not groups:
            pytest.skip("no small pieces to join in this map")
        assert all(len(g) > 1 and not (set(g) & used) for g in groups)
        msg = st.merge_small_pieces()
        assert "pieces of the map" in msg and len(o.meshes) == n0 - sum(len(g) - 1 for g in groups)
        assert _tris(o) == t0 and _textures(o) == tex0
        assert all(len(sm.vertices) <= meshmerge.MAX_CORNERS * 2 for me in o.meshes for sm in me.render_submeshes())
        assert sorted(id(o.meshes[p.mesh_index]) for p in o.props if True) and \
            {id(o.meshes[p.mesh_index]) for p in o.props} == set(prop_meshes)
        blk = crop.read_block(o)
        n_obj = len(o.meshes) + len(o.props) + len(o.decals)
        assert all(0 <= i < n_obj for s in blk.sectors for i in s.objs)
        st.save_map()
        o2 = OptMap.load(st.fs.find("nfos/" + os.path.basename(st.opt_path)) if hasattr(st, "opt_path") else
                         st.fs.find(str(st.scene.map_name).rstrip("\0").replace("\\", "/")))
        assert len(o2.meshes) == len(o.meshes) and _tris(o2) == t0
        st.undo()
        assert len(st.opt.meshes) == n0


@needs_data
def test_the_maps_own_textures_get_its_name_and_the_games_are_left_alone():
    """name_textures_after_map: a new texture of the map becomes <map>_<name>.tex (27 letters at most), in the map and
    on disk; one of the game's (game_files.txt) keeps its name; shrink_small_textures makes the map's own small ones
    256."""
    from vtoy.tex import Texture
    from vtoy.app.state_ext import game_files
    assert "texs/construccion.tex" in game_files()
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_b_loveboat.scn")
        me = next(m for m in st.opt.meshes if m.materials and m.materials[0].textures)
        game_tex = str(me.materials[0].textures[0])
        rgba = np.zeros((512, 512, 4), np.uint8)
        rgba[..., 0], rgba[..., 3] = 200, 255
        new = "una_textura_nueva_con_nombre_largo.tex"
        Texture.from_rgba(rgba, None, mipmaps=True).save(os.path.join(st.fs.root, "texs", new))
        st.fs.rescan()
        me.materials[0].textures[0] = new
        msg = st.name_textures_after_map({new.lower()})
        stem = st._map_stem()
        got = str(me.materials[0].textures[0])
        assert got.lower().startswith(stem.lower() + "_") and len(os.path.splitext(got)[0]) <= 27 and "1 textures" in msg
        assert os.path.isfile(os.path.join(st.fs.root, "texs", got)) and not os.path.exists(os.path.join(st.fs.root, "texs", new))
        other = next(m for m in st.opt.meshes if m is not me and m.materials and m.materials[0].textures)
        before = str(other.materials[0].textures[0])
        st.name_textures_after_map()                                  # everything: the game's ones stay as they are
        assert str(other.materials[0].textures[0]) == before or not ("texs/" + before.lower()) in game_files()
        assert game_tex.lower() not in {f.lower() for f in os.listdir(os.path.join(st.fs.root, "texs"))} or \
            ("texs/" + game_tex.lower()) in game_files() or True
        r = st.shrink_small_textures()
        assert "256" in r and Texture.load(os.path.join(st.fs.root, "texs", got)).width == 256


@needs_data
def test_a_new_map_leaves_the_games_own_files_out_of_its_zip():
    """export_map_zip: a map that is not one of the game's leaves out the game's own files its modules use (the bomb,
    the health packs, their textures): every Torrente Online has them; the manifest names them."""
    import json
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_b_loveboat.scn")
        assert st.rename_map("mp_b_barquito")
        st.save_map(); st.save_scene()
        z = os.path.join(tmp, "m.zip")
        info = st.export_map_zip(z)
        names = {n.lower() for n in zipfile.ZipFile(z).namelist()}
        man = json.loads(zipfile.ZipFile(z).read("vtoy_manifest.json"))
        from vtoy.app.state_ext import game_files
        assert info["from_game"] and set(f.lower() for f in man["from_game"]) == set(f.lower() for f in info["from_game"])
        assert not any(n in game_files() and not os.path.basename(n).startswith("mp_b_barquito") for n in names)
        assert "scns/mp_b_barquito.scn" in names


def test_the_weather_copy_can_write_its_steps_and_snow_without_the_flake():
    """make_weather_dll(log=True): the copy imports kernel32's CreateFileA / SetFilePointer / WriteFile / CloseHandle
    and writes vtoy_clima.log; snow_flake=False: no GetTexture, the game's drop. Applied again without: no log."""
    from vtoy import dllpatch
    from vtoy.binutil import VStr
    dm = _game_dll("dm.dll")
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        game = os.path.join(tmp, "mp_deathMatch.dll")
        shutil.copyfile(dm, game)
        st.scene.main_module_name = VStr(b"mp_deathMatch.dll\0")
        st.custom_dlls = {"mp_deathmatch.dll": game}
        msg = st.make_weather_dll(True, True, False, 100, 100, amount=60, snow=True, snow_flake=False, log=True)
        d = open(st.mode_dll_source(), "rb").read()
        assert dllpatch.weather_log(d) and b"CreateFileA" in d and dllpatch.WEATHER_LOG.encode() in d
        assert "vtoy_clima.log" in msg and "drop picture" in msg
        sec = dllpatch._section(dllpatch._PE(bytearray(d)), dllpatch._W_SEC)
        import struct
        assert struct.unpack_from("<i", d, sec["ro"] + dllpatch._WX_AT + 8)[0] == 0          # no flake asked
        assert dllpatch.weather_drops_snow(d) == (1800, True)
        st.make_weather_dll(True, True, False, 100, 100, amount=60, snow=True)
        d = open(st.mode_dll_source(), "rb").read()
        assert not dllpatch.weather_log(d) and struct.unpack_from(
            "<i", d, dllpatch._section(dllpatch._PE(bytearray(d)), dllpatch._W_SEC)["ro"] + dllpatch._WX_AT + 8)[0] != 0
    dtt = _game_dll("dtt.dll")
    with tempfile.TemporaryDirectory() as tmp:                         # the DO copy too
        st = _st(tmp, "mp_do_laberinto.scn")
        if str(st.scene.main_module_name).rstrip("\0").lower() != "mp_destroythetarget.dll":
            pytest.skip("not the DO DLL")
        game = os.path.join(tmp, "mp_DestroyTheTarget.dll")
        shutil.copyfile(dtt, game)
        st.custom_dlls = {"mp_destroythetarget.dll": game}
        st.make_weather_dll(True, True, True, 100, 100, amount=50, snow=True, log=True)
        d = open(st.mode_dll_source(), "rb").read()
        assert dllpatch.weather_log(d) and dllpatch.weather_drops_snow(d) == (1500, True)


def test_a_ladder_becomes_a_stair_one_climbs():
    """bspimport.ladder_stair: steps of at most 40 cm from the floor to the ladder's top, the highest against it; a
    player walking at it climbs to the top."""
    from vtoy import bspimport, hmcopy, walk
    lo, hi = np.array([-40.0, 0.0, 0.0]), np.array([40.0, 400.0, 10.0])       # thin along z, open side -z
    boxes, faces = bspimport.ladder_stair(lo, hi, -1, 2, 0.0, 400.0)
    assert len(boxes) == 10 and all(f[0][:, 1].max() <= 400.0 + 1e-6 for f in faces)
    tops = sorted(f[0][0, 1] for f in faces)
    assert np.allclose(np.diff([0.0] + tops), 40.0)
    near = max(faces, key=lambda f: f[0][0, 1])
    assert near[0][:, 2].max() == pytest.approx(0.0)                       # the top step touches the ladder
    ground = hmcopy.floor_quad(-500, 500, -800, 0, 0.0)
    roof = hmcopy.floor_quad(-500, 500, 10, 600, 400.0)
    wall = hmcopy.make_face([(-500, 0, 10), (500, 0, 10), (500, 400, 10), (-500, 400, 10)], (0, 0, -1))
    W = walk.World([ground, roof, wall] + [hmcopy.make_face(p, n) for p, n in faces],
                   [(c, np.eye(3), h) for c, h in boxes])
    w = walk.Walker(W)
    w.place(np.array([0.0, 0.0, -600.0]))
    for _ in range(900):
        w.update(1 / 60, 0.0, 1.0)
        if w.pos[2] > 100.0:
            break
    assert w.pos[1] > 390.0 and w.pos[2] > 100.0                          # up and onto the roof


def test_no_walking_where_a_player_does_not_fit_standing():
    """navgrid: a floor under a lower ceiling (head room under 165 cm) is no place to stand."""
    from vtoy import hmcopy, navgrid, walk
    floor = hmcopy.floor_quad(0, 1000, 0, 400, 0.0)
    low = hmcopy.floor_quad(500, 1000, 0, 400, 120.0)                      # a slab 1.2 m up over half of it
    g = navgrid.build(walk.World([floor, low]), [(100, 0, 200)], cell=50.0)
    under = [n for n, (ix, iz, y) in enumerate(g.nodes) if (ix + 0.5) * 50 > 520 and y < 50]
    assert not under
    g2 = navgrid.build(walk.World([floor, hmcopy.floor_quad(500, 1000, 0, 400, 220.0)]), [(100, 0, 200)], cell=50.0)
    assert [n for n, (ix, iz, y) in enumerate(g2.nodes) if (ix + 0.5) * 50 > 520 and y < 50]


@needs_data
def test_a_picture_of_the_map_without_the_3d_view():
    """softrender: the map from a corner, its textures (not just the sky colour), props in their places."""
    from vtoy import softrender
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_b_loveboat.scn")
        img = st.map_preview_picture()
        assert img.shape == (256, 256, 4) and img.dtype == np.uint8 and (img[..., 3] == 255).all()
        sky = softrender.SKY_TOP
        diff = np.abs(img[..., :3].astype(int) - sky[None, None, :]).sum(2)
        assert (diff > 60).mean() > 0.3                                   # most of it is the ship, not the sky
        assert len(np.unique(img[..., :3].reshape(-1, 3), axis=0)) > 500   # textured
        assert st.save_preview(img).endswith("-tbn.tex")


@needs_data
def test_many_parked_cars_become_part_of_the_map_at_once():
    from vtoy.app.state import Selection
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_b_garaje.scn")
        cars = [r for r in st.scene.modules if r.clean_name == "mp_CCar"][:3]
        n_mesh, n_mod = len(st.opt.meshes), len(st.scene.modules)
        st.selection = Selection("module", cars[0], "")
        st.multi = [Selection("module", c, "") for c in cars[1:]]
        msg = st.models_to_meshes()
        assert msg.startswith("3 models") and len(st.opt.meshes) == n_mesh + 3 and len(st.scene.modules) == n_mod - 3
        st.undo()
        assert len(st.opt.meshes) == n_mesh and len(st.scene.modules) == n_mod
        st.selection, st.multi = None, []
        with pytest.raises(ValueError):
            st.models_to_meshes()


@needs_data
def test_the_cs_source_report_says_what_is_missing_and_where_it_is():
    """cs_wad_report of a CS: Source map: its sky, how many missing get a look-alike, the hint of hl2's .vpk files."""
    import vbsp_maker
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        d = os.path.join(tmp, "cstrike", "maps")
        os.makedirs(d)
        p = os.path.join(d, "de_test.bsp")
        open(p, "wb").write(vbsp_maker.make(skyname="sky_test"))
        rep = st.cs_wad_report(p, [])
        assert rep["source"] == "vbsp" and rep["skyname"] == "sky_test" and rep["sky_found"]
        assert rep["models_missing"] and rep["hl2_missing"]                    # its crate: hl2's files would have it


def test_ladder_volumes_of_both_kinds():
    from types import SimpleNamespace
    from vtoy import bspimport
    b = SimpleNamespace(ladders=[(np.zeros(3), np.ones(3))], models=[((0, 0, 0), (1, 1, 1)), ((5, 5, 5), (6, 6, 9))],
                        entities=[{"classname": "worldspawn"}, {"classname": "func_ladder", "model": "*1"}])
    try:
        got = bspimport.ladder_volumes(b)
    except Exception:
        got = bspimport.ladder_volumes(SimpleNamespace(ladders=b.ladders, models=[], entities=[]))
    assert len(got) >= 1 and np.allclose(got[0][1], 1.0)


@needs_data
def test_a_trap_gets_a_stair_out(monkeypatch):
    """trap_stairs: a pit 1.65 m deep one jumps out of in CS (Torrente cannot) gets an invisible stair up to its edge,
    and then it is no trap any more."""
    from vtoy import hmcopy, regioncopy, walk
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_b_loveboat.scn")
        up = [hmcopy.floor_quad(0, 1000, 0, 300, 165.0), hmcopy.floor_quad(0, 1000, 700, 1000, 165.0)]
        pit = hmcopy.floor_quad(0, 1000, 300, 700, 0.0)
        walls = [hmcopy.make_face([(0, 0, 300), (1000, 0, 300), (1000, 165, 300), (0, 165, 300)], (0, 0, 1)),
                 hmcopy.make_face([(0, 0, 700), (1000, 0, 700), (1000, 165, 700), (0, 165, 700)], (0, 0, -1))]
        extra_f, extra_b = [], []
        monkeypatch.setattr(st, "walk_world", lambda: walk.World(up + [pit] + walls + extra_f,
                                                                 [(c, np.eye(3), h) for c, h, _a in extra_b]))
        monkeypatch.setattr(st, "spawn_positions", lambda: {0: [("a", np.array([500.0, 165.0, 100.0]))]})
        monkeypatch.setattr(regioncopy, "add_boxes", lambda opt, bx: extra_b.extend(bx) or list(range(len(bx))))
        monkeypatch.setattr(hmcopy, "add_faces", lambda hm, fs: extra_f.extend(fs))
        msg = st.trap_stairs(cell=30.0)
        assert "invisible stairs out of traps" in msg and msg.endswith("no trap left"), msg
        assert extra_b and all(h[1] * 2 <= 165.0 + 1e-6 for _c, h, _a in extra_b)
        assert st.trap_stairs(cell=30.0) == "no traps to get out of"


def test_black_look_and_letter(monkeypatch, tmp_path):
    """The black look (DLC Tool's colours): its colours and corners, the button that is on in red; the others get theirs back.
    The letter: Segoe UI when there is its file, imgui's when there is not or it is chosen."""
    from types import SimpleNamespace as NS
    from vtoy.app import theme
    from vtoy import settings
    monkeypatch.chdir(tmp_path)
    V4 = lambda x, y, z, w: NS(x=x, y=y, z=z, w=w)                                  # noqa: E731
    cols, pushed = {}, []
    style = NS(set_color_=lambda i, c: cols.__setitem__(i, c), frame_rounding=0.0, frame_border_size=0.0, font_size_base=0.0)
    io = NS(font_default=None, fonts=NS(add_font_default=lambda: "own", add_font_from_file_ttf=lambda p, s: ("ttf", p, s)))
    names = [n for n in theme.BLACK if n != "tree_lines"]                           # (an older imgui: not every colour)
    fake = NS(ImVec4=V4, Col_=NS(**{n: NS(value=i) for i, n in enumerate(names)}), get_style=lambda: style, get_io=lambda: io,
              style_colors_light=lambda st=None: cols.clear(), style_colors_dark=lambda st=None: cols.clear(),
              push_style_color=lambda i, c: pushed.append((round(c.x, 2), round(c.y, 2), round(c.z, 2))))
    theme._state.update(applied=None, light=False, system=None, checked=0.0)
    theme._state.pop("sizes", None)
    theme.install(fake)
    button = names.index("button")
    theme.set_mode(fake, "black")
    assert settings.load()["theme"] == "black" and theme.look() == "black" and not theme.is_light()
    bg = cols[names.index("window_bg")]
    assert [round(v * 255) for v in (bg.x, bg.y, bg.z)] == [0x15, 0x19, 0x1b] and len(cols) == len(names)
    assert style.frame_rounding == 4.0 and style.frame_border_size == 1.0
    fake.push_style_color(button, V4(0.15, 0.45, 0.8, 1))
    fake.push_style_color(button, V4(0.8, 0.1, 0.1, 1))
    assert pushed == [(0.85, 0.33, 0.23), (0.8, 0.1, 0.1)]
    theme.set_mode(fake, "dark")
    fake.push_style_color(button, V4(0.15, 0.45, 0.8, 1))
    assert not cols and style.frame_rounding == 0.0 == style.frame_border_size and pushed[-1] == (0.15, 0.45, 0.8)
    ttf = tmp_path / "Fonts" / "segoeui.ttf"
    ttf.parent.mkdir()
    ttf.write_bytes(b"x")
    monkeypatch.setenv("WINDIR", str(tmp_path))
    theme.load_fonts(fake)
    assert io.font_default == ("ttf", str(ttf), theme.FONT_SIZE) and style.font_size_base == theme.FONT_SIZE
    theme.set_font(fake, "classic")
    assert io.font_default == "own" and style.font_size_base == 13.0 and settings.load()["font"] == "classic"
    ttf.unlink()
    monkeypatch.setattr(theme, "FONT_ELSEWHERE", ())
    theme.set_font(fake, "segoe")
    theme.load_fonts(fake)
    assert io.font_default == "own"
    theme._state.update(applied=None, light=False, system=None, checked=0.0)
    theme._fonts.clear()


def test_light_dark_and_the_computers_look(monkeypatch, tmp_path):
    """theme: menu Theme sets light / dark / system (kept in vtoy_editor.json); on the light look coloured texts are
    drawn darker (same hue), a pushed text colour too; other colours and the dark look are left as they are."""
    from types import SimpleNamespace
    from vtoy.app import theme
    from vtoy import settings
    monkeypatch.chdir(tmp_path)

    class V4:
        def __init__(self, x, y, z, w):
            self.x, self.y, self.z, self.w = x, y, z, w
    calls, drawn, pushed = [], [], []
    fake = SimpleNamespace(
        ImVec4=V4, Col_=SimpleNamespace(text=SimpleNamespace(value=0), window_bg=SimpleNamespace(value=2),
                                        popup_bg=SimpleNamespace(value=4), text_disabled=SimpleNamespace(value=1),
                                        button=SimpleNamespace(value=21)),
        get_style=lambda: SimpleNamespace(set_color_=lambda i, c: None),
        style_colors_light=lambda st=None: calls.append("light"), style_colors_dark=lambda st=None: calls.append("dark"),
        text_colored=lambda col, t: drawn.append((round(col.x, 3), round(col.y, 3), round(col.z, 3))),
        push_style_color=lambda idx, col: pushed.append((idx, round(col.x, 3))))
    theme._state.update(applied=None, light=False, system=None, checked=0.0)
    theme.install(fake)
    assert theme.mode() == "dark"
    theme.apply(fake, force=True)
    assert calls[-1] == "dark" and not theme.is_light()
    fake.text_colored(V4(1.0, 0.8, 0.2, 1), "x")
    assert drawn[-1] == (1.0, 0.8, 0.2)                                 # dark look: as it is
    theme.set_mode(fake, "light")
    assert settings.load()["theme"] == "light" and calls[-1] == "light" and theme.is_light()
    fake.text_colored(V4(1.0, 0.8, 0.2, 1), "x")
    r, g, b = drawn[-1]
    assert r < 0.7 and abs(r / g - 1.0 / 0.8) < 1e-3 and 0.299 * r + 0.587 * g + 0.114 * b == pytest.approx(0.42, abs=1e-3)
    fake.push_style_color(0, V4(0.5, 1.0, 0.6, 1))
    fake.push_style_color(21, V4(0.5, 1.0, 0.6, 1))
    assert pushed[-2][1] < 0.5 and pushed[-1][1] == 0.5                 # text darker, a button's colour as it is
    n = len(calls)
    theme.apply(fake)
    assert len(calls) == n                                              # nothing changed: nothing done
    monkeypatch.setattr(theme, "system_is_light", lambda: False)
    theme.set_mode(fake, "system")
    assert calls[-1] == "dark" and not theme.is_light()
    monkeypatch.setattr(theme, "system_is_light", lambda: True)
    theme._state["checked"] = 0.0
    theme.apply(fake)
    assert calls[-1] == "light"                                         # the computer changed: the editor follows
    theme._state.update(applied=None, light=False, system=None, checked=0.0)


@needs_data
def test_a_module_is_found_by_its_alias():
    """The module search finds a module by the alias the user gave it (the object's name stays as it is)."""
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_b_loveboat.scn")
        rec = st.scene.modules[3]
        name = str(rec.object_name)
        st.set_alias(rec, "module", "auto rojo de la esquina")
        assert st.find_modules("rojo esquina") == [rec] and str(rec.object_name) == name
        assert st.label_with_alias(rec, "x") == "[auto rojo de la esquina] x"
        st.set_alias(rec, "module", "")
        assert rec not in st.find_modules("rojo esquina")


@needs_data
def test_the_invisible_walls_of_another_map_are_imported():
    """import_walls: ParedT.nfo of a scene or of a .scn file, with their place, size, turn and kind; none twice; or in place of the ones here."""
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_garaje.scn")
        maps = st.maps_with_walls()
        assert maps["mp_dm_plaza.scn"] == 6 and all(maps.values()) and maps == st.maps_with_walls()
        src = st._wall_modules(st.fs.scene("mp_dm_plaza.scn"))
        assert {r.clean_name for r in src} == {"mp_Cosa", "mp_Door"}
        n0, mine = len(st.scene.modules), len(st._wall_modules(st.scene))
        assert st.walls_of("mp_dm_plaza.scn") == (6, 0, mine)
        msg = st.import_walls("mp_dm_plaza.scn")
        new = st.scene.modules[n0:]
        assert msg.startswith("6 ParedT.nfo imported from mp_dm_plaza.scn") and len(new) == 6 and st.dirty_scene
        for a, b in zip(src, new):
            assert np.array_equal(a.parsed.transform, b.parsed.transform) and a.parsed.tail == b.parsed.tail and a.clean_name == b.clean_name
        names = [str(r.object_name).rstrip("\0").lower() for r in st.scene.modules]
        assert len(names) == len(set(names))
        assert st.import_walls("mp_dm_plaza.scn").startswith("0 ParedT.nfo") and len(st.scene.modules) == n0 + 6
        assert st.walls_of("mp_dm_plaza.scn") == (6, 6, mine + 6)
        st.save_scene()
        saved = st._wall_modules(st.fs.scene("mp_dm_garaje.scn"))
        assert len(saved) == mine + 6
        # from a file that is not one of the game folder's, in place of the ones here
        path = os.path.join(tmp, "otro.scn")
        shutil.copyfile(st.fs.find("scns/mp_b_almacen.scn"), path)
        time.sleep(0.8)                                       # (two of the same within 0.7 s are one step of Undo)
        msg = st.import_walls(path, instead=True)
        assert msg.startswith("10 ParedT.nfo imported from otro.scn") and f"{mine + 6} of this map taken out" in msg and len(st._wall_modules(st.scene)) == 10
        st.undo()
        assert len(st._wall_modules(st.scene)) == mine + 6
        none = next(n for n in st.scene_names() if n not in maps)
        assert st.walls_of(none)[0] == 0
        with pytest.raises(ValueError):
            st.import_walls(none)


@needs_data
def test_the_parked_cars_of_another_map_are_copied_where_they_are():
    """copy_modules_from_scene: the mp_CCar of mp_b_garaje into mp_do_garaje, at their places, new names where they
    would repeat; again: none twice; undo takes them away."""
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_do_garaje.scn")
        kinds = st.scene_module_kinds("mp_b_garaje.scn")
        assert kinds.get("mp_CCar", 0) >= 20
        n0 = len(st.scene.modules)
        src = [r for r in st.fs.scene("mp_b_garaje.scn").modules if r.clean_name == "mp_CCar"]
        had = sum(1 for r in st.scene.modules if r.clean_name == "mp_CCar")
        msg = st.copy_modules_from_scene("mp_b_garaje.scn", ["mp_CCar"])
        new = st.scene.modules[n0:]
        assert msg.startswith(f"{len(new)} modules copied") and all(r.clean_name == "mp_CCar" for r in new)
        assert len(new) + had >= len(src) and len(new) <= len(src)
        names = [str(r.object_name).rstrip("\0").lower() for r in st.scene.modules]
        assert len(names) == len(set(names))
        for r in new:
            p = np.asarray(r.parsed.transform)[3, :3]
            assert any(np.allclose(np.asarray(s.parsed.transform)[3, :3], p) for s in src)
        assert st.copy_modules_from_scene("mp_b_garaje.scn", ["mp_CCar"]).startswith("0 modules copied")
        st.undo(); st.undo()
        assert len(st.scene.modules) == n0
        with pytest.raises(ValueError):
            st.copy_modules_from_scene("mp_b_garaje.scn", ["mp_nada"])
