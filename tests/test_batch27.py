"""Batch 32: undo leaves the fog alone, render quality options, textures, shortcuts, scenes, install... (1.0.40+)."""
import os
import struct
import tempfile
import time

import numpy as np
import pytest
import _path


def _st(tmp, scene="mp_b_loveboat.scn"):
    from test_batch7 import _st as st7
    return st7(tmp, scene)


# ---------------------------------------------------------------------------------- undo leaves the fog alone
def test_undo_of_a_delete_keeps_the_fog_changed_after_it():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        rec = next(r for r in st.scene.modules if r.clean_name.lower() == "mp_cstartpoint")
        n = len(st.scene.modules)
        st.push_undo(False, "delete module")
        st.delete_module(rec)
        st.scene.fog_color, st.scene.fog_near, st.scene.fog_far = (10, 20, 30), 111.0, 2222.0
        st.scene.cam_far = 33333.0
        assert st.undo() == "delete module"
        assert len(st.scene.modules) == n
        assert tuple(st.scene.fog_color) == (10, 20, 30)
        assert (st.scene.fog_near, st.scene.fog_far, st.scene.cam_far) == (111.0, 2222.0, 33333.0)
        st.redo()
        assert len(st.scene.modules) == n - 1 and tuple(st.scene.fog_color) == (10, 20, 30)


def test_fog_changes_are_their_own_undo_step():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        before = (tuple(st.scene.fog_color), st.scene.fog_near, st.scene.fog_far)
        rec = next(r for r in st.scene.modules if r.clean_name.lower() == "mp_cstartpoint")
        n = len(st.scene.modules)
        st.push_undo(False, "delete module")
        st.delete_module(rec)
        time.sleep(0.05)
        for k in range(5):
            st.push_undo(False, "fog", env=True)
            st.scene.fog_far = 5000.0 + k
        st.push_undo(False, "fog", env=True)
        st.scene.fog_color = (1, 2, 3)
        assert st.undo() == "fog"
        assert (tuple(st.scene.fog_color), st.scene.fog_near, st.scene.fog_far) == before
        assert len(st.scene.modules) == n - 1
        assert st.undo() == "delete module"
        assert len(st.scene.modules) == n and (tuple(st.scene.fog_color), st.scene.fog_far) == (before[0], before[2])
        st.redo()
        assert len(st.scene.modules) == n - 1 and tuple(st.scene.fog_color) == before[0]
        st.redo()
        assert tuple(st.scene.fog_color) == (1, 2, 3) and st.scene.fog_far == 5004.0


def test_storm_is_an_undoable_look_step():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        sky0, fog0 = str(st.scene.sky_texture), tuple(st.scene.fog_color)
        st.storm_preset()
        assert st.undo_label() == "storm sky" and st._undo_lists()[0][-1]["env_step"]
        st.undo()
        assert str(st.scene.sky_texture) == sky0 and tuple(st.scene.fog_color) == fog0


def test_loading_another_map_empties_the_undo_history_and_keeps_its_look():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        st.scene.fog_color, st.scene.fog_far = (9, 8, 7), 4321.0
        st.push_undo(False, "edit")
        st.scene.fog_near = 5.0
        assert st.can_undo()
        st.load("mp_dm_plaza.scn")
        assert not st.can_undo() and st.undo() == ""                 # no way back into the other map
        assert st.previous_look()[0] == "mp_b_loveboat.scn"
        fog_plaza = tuple(st.scene.fog_color)
        assert "copied" in st.copy_previous_look()
        assert tuple(st.scene.fog_color) == (9, 8, 7) and st.scene.fog_far == 4321.0 and st.scene.fog_near == 5.0
        assert st.undo() == "look of the previous map" and tuple(st.scene.fog_color) == fog_plaza


# ---------------------------------------------------------------------------------- keymap
def test_keymap_normalize_and_conflicts(monkeypatch, tmp_path):
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    from vtoy.app import keymap
    assert keymap.normalize("ctrl + shift + z") == "Ctrl+Shift+Z"
    assert keymap.normalize("shift+ctrl+Z") == "Ctrl+Shift+Z"
    assert keymap.normalize("Del") == "DELETE" and keymap.normalize("[") == "LEFT_BRACKET"
    assert keymap.normalize("Ctrl+NotAKey") is None and keymap.normalize("Q+Ctrl") is None
    assert keymap.pretty("Ctrl+PAGE_UP") == "Ctrl+PgUp"
    assert keymap.binding("undo") == "Ctrl+Z" and not keymap.conflicts()
    assert "already used" in keymap.set_binding("undo", "Ctrl+Y")             # redo has it
    assert "already used" in keymap.set_binding("undo", "W")                  # walking
    assert "Alt" in keymap.set_binding("undo", "Alt+U")
    assert keymap.set_binding("undo", "Ctrl+U") == ""
    assert keymap.binding("undo") == "Ctrl+U" and settings.get("keymap") == {"undo": "Ctrl+U"}
    assert keymap.who_uses("Ctrl+Z") is None                                    # free again
    settings.set("shortcuts", {"Ctrl+J": "Undo history"})
    assert "Undo history" in keymap.set_binding("redo", "Ctrl+J")
    keymap.reset()
    assert keymap.binding("undo") == "Ctrl+Z" and settings.get("keymap") == {}
    assert len({a for a, *_ in keymap.ACTIONS}) == len(keymap.ACTIONS)
    assert all(keymap.normalize(k) == k for _a, k, _d, _g in keymap.ACTIONS)


# ---------------------------------------------------------------------------------- aliases, hide all, turning start points
def test_aliases_follow_the_object_and_are_saved(monkeypatch, tmp_path):
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        me = st.opt.meshes[0]
        rec = st.start_points()[0]
        st.set_alias(me, "mesh", "big wall")
        st.set_alias(rec, "module", "CT spawn 1")
        assert st.alias(me) == "big wall" and st.label_with_alias(me, "#0").startswith("[big wall]")
        assert [t[2] for t in st.find_alias("wall")] == ["big wall"]
        assert len(st.find_alias("")) == 2
        from vtoy.app.state import Selection
        st.push_undo(True, "move")
        st.move_mesh(me, np.array([500.0, 0, 0])) if hasattr(st, "move_mesh") else None
        assert st.alias(me) == "big wall"                                       # follows the object
        st.save_scene()
        st.load(st.scene_name)                                                  # back from the saved keys
        names = sorted(t[2] for t in st.find_alias(""))
        assert "CT spawn 1" in names


def test_hide_all_and_show_all_of_a_kind(monkeypatch, tmp_path):
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        st.hide_all("mesh")
        assert all(st.is_hidden(m, "mesh") for m in st.opt.meshes)
        assert not any(st.is_hidden(r) for r in st.scene.modules)
        st.hide_all()
        assert all(st.is_hidden(r) for r in st.scene.modules if hasattr(r, "object_name"))
        st.show_all_of("module")
        assert not any(st.is_hidden(r) for r in st.scene.modules)
        assert all(st.is_hidden(m, "mesh") for m in st.opt.meshes)
        st.show_all()
        assert st.hidden_count() == 0


def test_turn_and_straighten_start_points():
    import math
    from vtoy.app.state import Selection
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        rec = st.start_points()[0]
        rec.parsed.angle = math.radians(100.0)                                  # crooked
        st.selection = Selection("module", rec, "sp")
        st.turn_selection(45.0, right=True)
        assert math.degrees(rec.parsed.angle) == pytest.approx(135.0)
        st.turn_selection(45.0, right=True)
        assert math.degrees(rec.parsed.angle) == pytest.approx(180.0)
        st.turn_selection(90.0, right=False)
        assert math.degrees(rec.parsed.angle) == pytest.approx(90.0)
        rec.parsed.angle = math.radians(100.0)
        st.turn_selection(45.0, right=False)
        assert math.degrees(rec.parsed.angle) == pytest.approx(90.0)
        for k, r in enumerate(st.start_points()):
            r.parsed.angle = math.radians(13.0 + 37.0 * k)
        st.straighten_start_points(90.0)
        assert all(abs(math.degrees(r.parsed.angle) % 90.0) < 1e-3 or abs(math.degrees(r.parsed.angle) % 90.0 - 90.0) < 1e-3
                   for r in st.start_points())
        assert st.undo() == "straighten start points"


# ---------------------------------------------------------------------------------- textures
def test_convert_between_tex_dds_png(tmp_path):
    from PIL import Image
    from vtoy.app.state_plus7 import convert_image, read_image_rgba, pow2_size
    from vtoy.tex import Texture, DXT1, DXT5
    a = np.zeros((60, 100, 4), np.uint8); a[..., 0] = 200; a[..., 3] = 255; a[:10, :10, 3] = 0
    src = tmp_path / "pic.png"; Image.fromarray(a, "RGBA").save(src)
    t = convert_image(str(src), str(tmp_path / "o"), "tex")
    tx = Texture.load(t)
    assert tx.fmt == DXT5 and (tx.width, tx.height) == (100, 60) and tx.mip_count > 1        # transparent: DXT5
    d = convert_image(t, str(tmp_path / "o2"), "dds", dxt="dxt1", pow2=True)
    td = Texture.from_dds(d)
    assert td.fmt == DXT1 and (td.width, td.height) == (128, 64)
    p = convert_image(d, str(tmp_path / "o3"), "png")
    assert read_image_rgba(p).shape == (64, 128, 4)
    j = convert_image(t, str(tmp_path / "o4"), "jpg")
    assert Image.open(j).mode == "RGB"
    assert pow2_size(100, 60) == (128, 64) and pow2_size(3000, 5) == (2048, 4)


def test_export_all_and_import_a_folder_of_textures(monkeypatch, tmp_path):
    from PIL import Image
    from vtoy.tex import Texture
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        out = tmp_path / "pngs"
        msg = st.export_all_textures(str(out))
        files = sorted(os.listdir(out))
        assert files and all(f.endswith(".png") for f in files) and "written" in msg
        # an "HD" version of one map texture, named like it, + a picture that matches nothing
        users = [m.textures[0] for me in st.opt.meshes for m in me.materials if m.textures]
        tex = os.path.splitext(os.path.basename(users[0].replace("\\", "/")))[0]
        hd = tmp_path / "hd"; hd.mkdir()
        Image.fromarray(np.full((300, 500, 4), (10, 200, 30, 255), np.uint8), "RGBA").save(hd / (tex + ".png"))
        Image.fromarray(np.full((8, 8, 4), 255, np.uint8), "RGBA").save(hd / "nothing_like_it.png")
        assert [os.path.basename(p) for p, _t in st.textures_in_folder(str(hd))] == [tex + ".png"]
        msg = st.import_textures_folder(str(hd), all_maps=False)
        assert "1 textures replaced" in msg
        new = st.local_texture_name(tex)
        assert any(m.textures and new.lower() in m.textures[0].lower() for me in st.opt.meshes for m in me.materials)
        t = st.fs.texture(new + ".tex")
        assert (t.width, t.height) == (512, 256)                         # HD size kept, power of two
        assert st.undo() == "import textures"
        assert not any(m.textures and new.lower() in m.textures[0].lower() for me in st.opt.meshes for m in me.materials)


def test_texture_repeat():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        st.add_shape("box", [400.0, 200.0, 400.0], np.array([0.0, 0.0, 0.0]), 0.0, "tablones.tex", 128.0, False)
        assert st.texture_repeat("tablones.tex") == pytest.approx(128.0, rel=0.02) or st.texture_repeat("tablones")
        me = st.opt.meshes[-1]
        st.set_texture_repeat("tablones.tex", 256.0, mesh=me)
        assert st.texture_repeat("tablones.tex", mesh=me) == pytest.approx(256.0, rel=0.02)
        with pytest.raises(ValueError):
            st.set_texture_repeat("no_such_texture.tex", 128.0)


def test_picture_on_a_wall(tmp_path):
    from PIL import Image
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        a = np.zeros((100, 200, 4), np.uint8); a[20:80, 20:180] = (255, 0, 0, 255)       # red on transparent
        pic = tmp_path / "graffiti.png"; Image.fromarray(a, "RGBA").save(pic)
        n0 = len(st.opt.meshes)
        msg = st.add_image_on_wall(np.array([100.0, 150.0, 200.0]), np.array([1.0, 0.0, 0.0]), str(pic), width=300.0)
        assert "graffiti" in msg and len(st.opt.meshes) == n0 + 1
        me = st.opt.meshes[-1]
        P = me.lods[0].parts[0].submeshes[0].vertices["pos"]
        assert np.allclose(P[:, 0], 101.0)                                 # 1 cm off the wall
        assert P[:, 2].max() - P[:, 2].min() == pytest.approx(300.0) and P[:, 1].max() - P[:, 1].min() == pytest.approx(150.0)
        t = st.fs.texture(me.materials[0].textures[0])
        assert t is not None and t.fmt == 1 and (t.width, t.height) == (256, 128)       # DXT5 (transparent)
        assert st.undo() == "picture on the wall" and len(st.opt.meshes) == n0


def test_new_windows_of_batch32():
    """The new windows drawn with imgui mocked - in its own process (the mocks must stay there)."""
    import re
    import subprocess
    import sys
    env = dict(os.environ, VTOY_UI_SUB="1")
    here = os.path.dirname(os.path.abspath(__file__))
    names = re.findall(r"^def (test_\w+)", open(os.path.join(here, "ui_plus7_sub.py")).read(), re.M)
    for name in names:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"ui_plus7_sub.py::{name}"],
                           cwd=here, env=env, capture_output=True, text=True, timeout=900)
        assert r.returncode == 0, name + "\n" + r.stdout[-4000:] + r.stderr[-2000:]


# ---------------------------------------------------------------------------------- modes, scenes.txt, install, map files
def test_carrera_armada_mode():
    from vtoy import gamemode
    from vtoy.app.state_plus5 import entry_for, MODE_OF_CODE
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_plaza.scn")
        st.set_game_mode("CA")
        assert str(st.scene.main_module_name).rstrip("\0") == "mp_CarreraArmada.dll" and st.game_mode() == "CA"
        assert not any("team" in p for p in gamemode.check(st.scene, "CA"))            # no teams, like DM
        assert MODE_OF_CODE["CA"] == "DM"
        assert entry_for("mp_ca_parque", "DM")["name"] == "CA_PARQUE"
        st.save_scene_as("mp_ca_zz")
        assert st.scenes_txt_line() == "DM CA_ZZ MP_CA_ZZ"
        assert st.scene_mode_codes()["mp_ca_zz.scn"] == "CA"
        assert "mp_ca_zz.scn" in st.scenes_of_mode("CA") and "mp_ca_zz.scn" not in st.scenes_of_mode("DM")
        assert gamemode.COMPANION_DLLS["mp_carreraarmada.dll"] == ["mp_CArmas.dll"]


def test_scene_filter_codes():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        m = st.scene_mode_codes()
        assert m["mp_b_loveboat.scn"] == "B" and m["mp_dm_plaza.scn"] == "DM" and m["mp_do_garaje.scn"] == "DO"
        assert all(n.lower().startswith("mp_dmt_") or m[n] == "DMT" for n in st.scenes_of_mode("DMT"))
        assert len(st.scenes_of_mode("")) == len(st.scene_names())


def test_export_carries_the_scenes_txt_line_and_install_adds_it(monkeypatch, tmp_path):
    import json
    import zipfile
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_plaza.scn")
        st.save_scene_as("mp_dmt_zzpark")
        st.set_game_mode("DMT"); st.save_scene()
        z = os.path.join(tmp, "zz.zip")
        steps = []
        st.export_map_zip(z, progress=lambda f, w: steps.append(f))
        assert steps[0] == 0.0 and steps[-1] == 1.0 and steps == sorted(steps)
        with zipfile.ZipFile(z) as f:
            man = json.loads(f.read("vtoy_manifest.json"))
            assert man["scenes_txt"] == ["DMTEAM DMT_ZZPARK MP_DMT_ZZPARK"]
            assert f.read("scenes_txt_line.txt").decode().strip() == "DMTEAM DMT_ZZPARK MP_DMT_ZZPARK"
        assert st.install_scene_lines(z) == {"mp_dmt_zzpark.scn": "DMTEAM DMT_ZZPARK MP_DMT_ZZPARK"}
        lst = st.scenes_txt_path()
        with open(lst, "w") as f:
            f.write("DMTEAM DMT_ALMACEN MP_DMT_ALMACEN\r\nDM DM_PLAZA MP_DM_PLAZA\r\n")
        st.install_map_zip(z)
        assert st.last_installed_lines and st.last_installed_zip == z
        out = st.add_installed_to_scenes_list(["mp_dmt_zzpark.scn"], st.last_installed_lines)
        assert "added" in out[0]
        text = open(lst).read().splitlines()
        assert text[:2] == ["DMTEAM DMT_ALMACEN MP_DMT_ALMACEN", "DMTEAM DMT_ZZPARK MP_DMT_ZZPARK"]   # after its mode's lines
        assert st.add_installed_to_scenes_list(["mp_dmt_zzpark.scn"], st.last_installed_lines) == []    # listed already


def test_server_dlls_go_to_the_server_release_folder(monkeypatch, tmp_path):
    import zipfile
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        z = os.path.join(tmp, "srv.zip")
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("serverdll/mp_deathMatch_zz.dll", b"MZ server dll")
            f.writestr("dll/mp_deathMatch_zz.dll", b"MZ client dll")
        assert st.zip_server_dlls(z) == ["serverdll/mp_deathMatch_zz.dll"]
        assert "not chosen" in st.install_server_dlls(z)
        srv = tmp_path / "Servidor Torrente"
        rel = srv / "comun" / "bin" / "release"; rel.mkdir(parents=True)
        with pytest.raises(ValueError):
            st.set_server_dir(str(tmp_path))
        st.set_server_dir(str(srv))
        assert st.server_dll_dir() == str(rel) and st.release_dir_of(str(rel)) == str(rel)
        assert "1 server DLLs" in st.install_server_dlls(z)
        assert (rel / "mp_deathMatch_zz.dll").read_bytes() == b"MZ server dll"


def test_scene_heightmap_and_unused_map_files():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        hms = st.heightmap_names()
        other = next(h for h in hms if h.lower() != os.path.basename(str(st.scene.heightmap_name).rstrip("\0").replace("\\", "/")).lower())
        st.set_scene_heightmap(other)
        assert str(st.scene.heightmap_name).rstrip("\0").lower().endswith(other.lower())
        st.undo()
        # a copy of a map that no scene uses
        import shutil
        src = st.fs.find("nfos/" + st.map_names()[0])
        shutil.copy2(src, os.path.join(os.path.dirname(src), "zz_lonely.opt"))
        st.fs.rescan()
        un = st.unused_map_files()
        rels = [r for r, _s, _k in un]
        assert any(r.endswith("zz_lonely.opt") for r in rels)
        assert not any(r.split("/")[-1].lower() == "mp_b_loveboat.opt" for r in rels)       # the game's own: never
        msg = st.delete_unused_map_files([r for r in rels if r.endswith("zz_lonely.opt")])
        assert "1 unused" in msg and st.fs.find("nfos/zz_lonely.opt") is None


# ---------------------------------------------------------------------------------- new models: decorations, mesh / .mdl -> .nfo
def _tris_of_model(st, rel):
    m = st.fs.model("nfos/" + rel)
    return sum(len(me.tri_pos) for _o, me in m.lod0_meshes())


def test_every_decoration_builds_and_reads_back():
    from vtoy import nfobuild, seasonal
    from vtoy.nfo import Nfo
    assert {"pumpkin", "jack_o_lantern", "christmas_tree", "bell", "garland", "gift_red", "gift_yellow"} <= set(seasonal.KINDS)
    for k in seasonal.KINDS:
        m, pics = seasonal.make(k)
        n = Nfo.parse(nfobuild.build(m))
        o = n.main
        assert len(o.materials) == len(m.materials) and len(o.boxes) == 1 and o.lods[0].distance == nfobuild.LOD_FAR
        assert {mt.texture[:-4] for mt in o.materials} == set(pics)          # every texture it names is drawn here
        P, T, N = m.parts[0].pos, m.parts[0].tris, m.parts[0].nrm
        cr = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        v = (cr * N[T].sum(1)).sum(1)
        tol = 1e-4 * np.linalg.norm(cr, axis=1) * np.linalg.norm(N[T].sum(1), axis=1)
        assert (v < tol).all() and (v < 0).mean() > 0.99, k                   # the engine's winding (visible side out)
        if not k.startswith("sh_"):                                           # (Shaiya's keep its ground: a tree's
            assert m.bounds()[0][1] > -20                                     # trunk, a tombstone go into it)
    red = seasonal.make("gift_red")[1]["vtoy_regalo_rojo"][..., :3].reshape(-1, 3)
    assert ((red[:, 0] > 150) & (red[:, 2] < 80)).mean() > 0.5 and ((red[:, 2] > 200) & (red[:, 0] < 160)).mean() > 0.05
    yel = seasonal.make("gift_yellow")[1]["vtoy_regalo_amarillo"][..., :3].reshape(-1, 3)
    assert ((yel[:, 0] > 200) & (yel[:, 1] > 160) & (yel[:, 2] < 90)).mean() > 0.5 and (yel.min(1) > 240).mean() > 0.05
    assert seasonal.make("gift_red")[1]["vtoy_cinta_verde"][..., 1].mean() > 120
    assert seasonal.make("gift_yellow")[1]["vtoy_cinta_celeste"][..., 2].mean() > 200


def test_place_a_decoration():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        nb = len(st.opt.collision_boxes)
        n = len(st.scene.modules)
        rec = st.place_decoration("christmas_tree", "rendernfo", at=(100.0, 50.0, 200.0), solid=True)
        assert len(st.scene.modules) == n + 1 and str(rec.parsed.model_name).lower().endswith("christmas_tree.nfo")
        assert len(st.opt.collision_boxes) > nb + 1                  # (v1.0.54: fine collision, its own shape)
        assert st.fs.texture("vtoy_pino.tex") is not None and st.fs.texture("vtoy_estrella.tex").fmt == 1   # DXT5
        assert any(n.lower().endswith("objetos_vtoy/christmas_tree.nfo") for n in st.nfo_names())        # in the viewer
        st.bake()
        assert _tris_of_model(st, "Objetos_vtoy/christmas_tree.NFO") > 1000
        assert st.undo() == "decoration" and len(st.scene.modules) == n and len(st.opt.collision_boxes) == nb


def test_map_mesh_to_model_keeps_the_collision():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        st.add_shape("box", [300.0, 200.0, 300.0], np.array([500.0, 0.0, 500.0]), 0.0, "tablones.tex", 128.0, True)
        me = st.opt.meshes[-1]
        tris = sum(len(sm.indices) // 3 for p in me.lods[0].parts for sm in p.submeshes)
        nm, nb = len(st.opt.meshes), len(st.opt.collision_boxes)
        rec, rel = st.mesh_to_model(me, "caja_prueba", "rendernfo")
        assert len(st.opt.meshes) == nm - 1 and len(st.opt.collision_boxes) == nb          # its collision stays
        assert _tris_of_model(st, rel) == tris
        m = st.fs.model("nfos/" + rel)
        P = np.concatenate([x.positions for _o, x in m.lod0_meshes()])
        assert P[:, 1].min() == pytest.approx(0.0, abs=1e-3)                               # its 0 is its bottom
        lo, hi = m.main.boxes[0].min(0), m.main.boxes[0].max(0)
        assert np.allclose(hi - lo, [300.0, 200.0, 300.0], atol=2.0)                       # the mesh's size
        st.undo()
        assert len(st.opt.meshes) == nm


def test_mdl_to_model(tmp_path):
    from test_batch14 import _write_mdl
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        f = str(tmp_path / "Lamp.mdl")
        cmd = [3, 0, 0, 0, 0, 1, 0, 4, 0, 2, 0, 4, 4, -4, 0, 0, 0, 0, 2, 0, 4, 4, 3, 0, 0, 4, 1, 0, 4, 0]
        _write_mdl(f, [(0, 0, 0), (40, 0, 0), (40, 40, 50), (0, 40, 50)], cmd)
        rec, rel = st.mdl_to_model(f, "mp_cosa", solid=True)
        assert rel == "Objetos_vtoy/mdl_lamp.NFO" and rec.clean_name.lower() == "mp_cosa"
        assert _tris_of_model(st, rel) == 3
        m = st.fs.model("nfos/" + rel)
        P = np.concatenate([x.positions for _o, x in m.lod0_meshes()])
        assert P[:, 1].max() - P[:, 1].min() == pytest.approx(50 * 2.54, rel=1e-3)          # GoldSrc z up -> engine y, cm
        assert st.fs.texture(m.main.materials[0].texture[:-4] + ".tex") is not None
        assert st.undo() == "model from .mdl"


def test_a_placed_shape_moves_turns_and_scales_with_its_collision_after_reloading():
    from vtoy import crop
    from vtoy.app.state import Selection
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        st.save_scene_as("zz_shape")
        at = np.array([2000.0, 0.0, 2000.0])
        st.add_shape("box", [300.0, 150.0, 300.0], at, 0.0, "tablones.tex", 128.0, True)
        st.save_map(); st.save_scene()
        st.load("zz_shape.scn")                                  # placed earlier: edited after loading the map again
        me = [m for m in st.opt.meshes
              if np.allclose(crop.mesh_bounds(m)[1] - crop.mesh_bounds(m)[0], [300.0, 150.0, 300.0], atol=1.0)][-1]
        sel = Selection("mesh", me, "box")
        lo, hi = crop.mesh_bounds(me)
        top = float(hi[1])
        mid = (lo + hi) / 2

        def floor(x, z, above=None):
            w = st.walk_world()
            return w.floor_at(float(x), float(z), (top if above is None else above) + 50.0)
        assert floor(mid[0], mid[2]) == pytest.approx(top, abs=2.0)              # its top is a floor (the .hm)
        st.set_position(sel, np.asarray(st.position_of(sel)) + [1000.0, 0.0, 0.0])
        st._walk_key = None
        assert floor(mid[0] + 1000.0, mid[2]) == pytest.approx(top, abs=2.0)    # the floor went with it
        f_old = floor(mid[0], mid[2])
        assert f_old is None or f_old < top - 50                                  # ... and is not left behind
        st.set_scale(sel, [1.0, 2.0, 1.0])
        lo2, hi2 = crop.mesh_bounds(me)
        st._walk_key = None
        assert floor((lo2[0] + hi2[0]) / 2, (lo2[2] + hi2[2]) / 2, hi2[1]) == pytest.approx(float(hi2[1]), abs=3.0)
        st.save_map(); st.save_scene()
        st.load("zz_shape.scn")
        st._walk_key = None
        assert floor((lo2[0] + hi2[0]) / 2, (lo2[2] + hi2[2]) / 2, hi2[1]) == pytest.approx(float(hi2[1]), abs=3.0)  # saved


# ---------------------------------------------------------------------------------- weather: how much it rains, snow
def _game_dll(short):
    p = os.path.join(os.path.dirname(os.environ.get("VTOY_FLAG_DLL", "")), short)
    if not os.path.isfile(p):
        pytest.skip(f"{short} of the game not available")
    return p


def test_rain_amount_and_snow_in_deathmatch():
    import shutil
    import zipfile
    from vtoy import dllpatch
    from vtoy.binutil import VStr
    dm = _game_dll("dm.dll")
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        game = os.path.join(tmp, "mp_deathMatch.dll")
        shutil.copyfile(dm, game)
        st.scene.main_module_name = VStr(b"mp_deathMatch.dll\0")
        st.custom_dlls = {"mp_deathmatch.dll": game}
        msg = st.make_weather_dll(True, True, False, 100, 100, amount=40)
        d = open(st.mode_dll_source(), "rb").read()
        assert dllpatch.weather_drops_snow(d) == (1200, False) and "40 %" in msg
        assert not dllpatch.weather_calm(d)                                   # the storm stays
        msg = st.make_weather_dll(True, True, False, 60, 60, amount=70, snow=True)
        d = open(st.mode_dll_source(), "rb").read()
        assert dllpatch.weather_drops_snow(d) == (2100, True) and "snow" in msg
        assert dllpatch.weather_calm(d) and dllpatch.shower_sound_names(d) == []        # no thunder, no quieter copies
        assert dllpatch._GT_IMPORT in d                                       # GetTexture: the flake
        flake = dllpatch.weather_snow(d)["texture"]
        assert st.fs.texture(flake) is not None and flake == dllpatch.SNOW_TEXTURE
        st.make_weapons_dll([True, False, True, True, True])                  # the weapons keep the snow
        d = open(st.mode_dll_source(), "rb").read()
        assert dllpatch.weather_drops_snow(d) == (2100, True) and dllpatch.weather_snow(d)["texture"] == flake
        st.save_map(); st.save_scene()
        z = os.path.join(tmp, "s.zip")
        st.export_map_zip(z)
        assert "texs/" + flake in zipfile.ZipFile(z).namelist()               # the flake goes with the map
        st.make_weather_dll(True, True)                                       # plain rain again: all its drops
        assert dllpatch.weather_drops_snow(open(st.mode_dll_source(), "rb").read()) == (0, False)


def test_snow_in_destroy_the_target():
    import shutil
    from vtoy import dllpatch
    dtt = _game_dll("dtt.dll")
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_do_laberinto.scn")
        if str(st.scene.main_module_name).rstrip("\0").lower() != "mp_destroythetarget.dll":
            pytest.skip("not the DO DLL")
        game = os.path.join(tmp, "mp_DestroyTheTarget.dll")
        shutil.copyfile(dtt, game)
        st.custom_dlls = {"mp_destroythetarget.dll": game}
        st.make_bomb_dll(40.0, True)
        st.make_weather_dll(True, True, True, 100, 100, amount=50, snow=True)
        d = open(st.mode_dll_source(), "rb").read()
        assert dllpatch.weather_drops_snow(d) == (1500, True)
        assert dllpatch.bomb_rain(d) == (True, False) and not dllpatch.bomb_splash(d)    # calm, no splashes
        assert dllpatch.bomb_rules(d) == (40.0, True)
        st.make_bomb_dll(30.0, False)                                         # the bomb again: the snow stays
        assert dllpatch.weather_drops_snow(open(st.mode_dll_source(), "rb").read()) == (1500, True)


# ---------------------------------------------------------------------------------- decals moved: their sectors follow
def test_a_moved_decal_is_listed_where_it_is_now():
    from vtoy import crop
    from vtoy.opt import Decal, OptMap
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        o = st.opt
        before = [list(s.objs) for s in crop.read_block(o).sectors]
        assert crop.resector_decals(o) == 0                                 # the game's own decals: left alone
        assert [list(s.objs) for s in crop.read_block(o).sectors] == before
        blk = crop.read_block(o)
        leaves = [s for s in blk.sectors if s.tail == 0]

        def centre(s):
            return np.frombuffer(s.head, "<f4", 16).reshape(4, 4)[3, :3].astype(np.float64)
        a, b = max(((x, y) for x in leaves for y in leaves), key=lambda p: np.linalg.norm(centre(p[0]) - centre(p[1])))
        st.add_decal(Decal("glow", centre(a).astype(np.float32), 100.0, 100.0, 0.0)) if hasattr(st, "add_decal") and False else \
            crop.add_decal(o, Decal("glow", centre(a).astype(np.float32), 100.0, 100.0, 0.0))
        k = len(o.decals) - 1
        idx = len(o.meshes) + len(o.props) + k

        def holders():
            return [i for i, s in enumerate(crop.read_block(o).sectors) if idx in s.objs]
        first = holders()
        o.decals[k].position = centre(b).astype(np.float32)                 # taken far away (the lighthouse)
        assert crop.resector_decals(o) == 1
        now = holders()
        assert now and set(now).isdisjoint(first)
        st.save_map()                                                         # saving does it too (nothing left to do)
        assert holders() == now


# --- weapons on the floor (mp_cetme...) ---------------------------------------------------------------------------
def test_a_weapon_module_has_the_layout_of_the_weapons_of_the_old_game():
    import struct
    from vtoy import modules as M
    with tempfile.TemporaryDirectory() as tmp:
        sc = _st(tmp).scene
    rec = M.new_module(sc, "mp_cetme", "cetme_test")
    raw = rec.parsed.to_bytes()
    assert raw[4:4 + len("nfos/cetme.NFO")] == b"nfos/cetme.NFO"
    tail = raw[-18:]
    assert tail[:10] == bytes.fromhex("01000000000100000000") and struct.unpack("<II", tail[10:]) == (0, 90)
    assert str(rec.module_name).rstrip("\0") == "mp_Cetme.dll"
    back = M.MODULE_TYPES["mp_cetme"].from_bytes(raw)
    assert M.weapon_ammo(back.tail) == 90
    assert M.weapon_ammo(M.set_weapon_ammo(back.tail, 33)) == 33
    # the old game's pistol: same layout, the last u32 is its ammo (30)
    tj = bytes.fromhex("01000000000100000000000000001e000000")
    assert M.weapon_ammo(tj) == 30


def test_place_a_weapon_and_change_its_ammo_with_undo():
    with tempfile.TemporaryDirectory() as tmp:
        _weapon_undo(_st(tmp))


def _weapon_undo(st):
    n0 = len(st.scene.modules)
    rec = st.place_weapon("mp_cetme", 50)
    assert len(st.scene.modules) == n0 + 1 and st.weapon_ammo_of(rec) == 50
    assert rec.parsed.model_name == "nfos/cetme.NFO"
    st.set_weapon_ammo_of(rec, 7)
    assert st.weapon_ammo_of(rec) == 7
    st.undo()
    rec2 = [m for m in st.scene.modules if m.clean_name.lower() == "mp_cetme"][-1]
    assert st.weapon_ammo_of(rec2) == 50
    st.undo()
    assert len(st.scene.modules) == n0
    with pytest.raises(ValueError):
        st.place_weapon("rendernfo")


# --- self-test (Help > Self-test) -------------------------------------------------------------------------------
def test_self_test_runs_every_check_and_changes_nothing(monkeypatch):
    from vtoy import selftest
    rel = os.path.join(os.environ.get("VTOY_DATA", ""), "comun", "comun", "bin", "release")
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        if os.path.isdir(rel):
            monkeypatch.setattr(type(st), "client_dll_dir", lambda self: rel)
        before = {f: os.path.getmtime(os.path.join(dp, f)) for dp, _, fs in os.walk(st.fs.root) for f in fs}
        seen = []
        res = selftest.run(st, lambda f, what: seen.append(f))
        after = {f: os.path.getmtime(os.path.join(dp, f)) for dp, _, fs in os.walk(st.fs.root) for f in fs}
        assert before == after                                  # nothing of the game folder written
        by = {c.name: c for c in res}
        assert len(res) == len(selftest.CHECKS) and seen[-1] == 1.0
        for name in ("Open map (.opt): write and read back", "Texture converter (png <-> tex)", "Model builder (.nfo)",
                     "Map export (.zip)", "Shortcuts", "Every scene (.scn) reads and writes back"):
            assert by[name].status == selftest.OK, (name, by[name].detail)
        if os.path.isdir(rel):
            assert by["Weather DLL patch (rain, snow)"].status == selftest.OK, by["Weather DLL patch (rain, snow)"].detail
            assert by["Game DLLs (comun/bin/release)"].status in (selftest.OK, selftest.WARN)
        txt = selftest.report(res, "v")
        assert "ok," in txt and "Map export" in txt
        bad = selftest.run(st, only={"c_shortcuts"})
        assert [c.name for c in bad] == ["Shortcuts"]


# --- automatic light (lightmaps) --------------------------------------------------------------------------------
def test_light_rays_and_the_sun_map_see_what_stands_in_the_way():
    from vtoy import autolight as A
    roof = np.array([[[-100, 200, -100], [100, 200, -100], [100, 200, 100]],
                     [[-100, 200, -100], [100, 200, 100], [-100, 200, 100]]], np.float64)
    O = np.array([[0, 0, 0], [500, 0, 0]], np.float64)
    D = np.array([[0, 1000, 0], [0, 1000, 0]], np.float64)
    hit = A._occluded(O, D, roof, roof.min(1), roof.max(1))
    assert hit.tolist() == [True, False]
    sm = A._SunMap(roof, np.array([0.0, 1.0, 0.0]), 10.0)
    vis = sm.lit(np.array([[0.0, 0.0, 0.0], [500.0, 0.0, 0.0]]), bias=5.0)
    assert vis[0] == 0.0 and vis[1] == 1.0
    sky = A._Sky(64)
    spots = [sky.put(w, h) for w, h in ((32, 16), (16, 16), (16, 8), (32, 32), (64, 16))]
    rects = [(x, y, w, h) for (x, y), (w, h) in zip(spots, ((32, 16), (16, 16), (16, 8), (32, 32), (64, 16)))]
    for i, (x, y, w, h) in enumerate(rects):
        assert x + w <= 64 and y + h <= 64
        for (x2, y2, w2, h2) in rects[i + 1:]:
            assert x + w <= x2 or x2 + w2 <= x or y + h <= y2 or y2 + h2 <= y
    assert sky.put(64, 64) is None


def test_automatic_light_of_a_map_with_undo_and_save():
    from vtoy import autolight as A, lightmap
    from vtoy.opt import OptMap
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_comercial.scn")
        assert st.lit_mesh_count() == 0
        b = st.auto_light_bake(A.LightSettings(texel=96.0))
        assert b.info["meshes"] > 100 and b.info["pages"] >= 1 and b.info["sun"] is not None
        msg = st.auto_light_apply(b)
        n = st.lit_mesh_count()
        assert n == b.info["meshes"], msg
        for m in st.opt.meshes:
            for sm in m.render_submeshes():
                if sm.vertices is not None and "uv2" in sm.vertices.dtype.names:
                    uv2 = sm.vertices["uv2"]
                    assert (uv2 >= 0).all() and (uv2 <= 1).all()
        tex = {str(mat.textures[1]) for m in st.opt.meshes for mat in m.materials if len(mat.textures) > 1}
        for t in tex:
            assert st.fs.texture(t) is not None
            assert "_lm" in t
        back = OptMap.parse(st.opt.to_bytes()) if hasattr(OptMap, "parse") else None
        if back is not None:
            assert lightmap.lit_meshes(back) == n
        st.undo()
        assert st.lit_mesh_count() == 0
        st.redo()
        assert st.lit_mesh_count() == n
        assert "taken off" in st.remove_light_pages() and st.lit_mesh_count() == 0


# --- packs: RAR, Source models, sky boxes, the Christmas / Halloween models (1.0.41) --------------------------
PACKS = os.path.join(os.environ.get("VTOY_DATA", ""), "testpacks")


@pytest.mark.skipif(not os.path.isfile(os.path.join(PACKS, "christmas_snowman.rar")), reason="no test packs")
def test_rar4_and_rar5_read_with_their_crc():
    import zlib
    from vtoy import unrar
    got = {e.name.split("/")[-1]: d for e, d in unrar.read_all(os.path.join(PACKS, "christmas_snowman.rar"))}
    assert got["snowmanC.vtf"][:4] == b"VTF\0" and len(got) >= 7         # LZ + the delta filter (CRC checked inside)
    es = unrar.entries(os.path.join(PACKS, "cs_office_christmas25_b4.rar"))
    small = [e.name for e in es if not e.is_dir and e.size < 120000][:6]
    got = list(unrar.read_all(os.path.join(PACKS, "cs_office_christmas25_b4.rar"), only=small))
    assert len(got) == len(small) and all(zlib.crc32(d) & 0xFFFFFFFF == e.crc for e, d in got)


@pytest.mark.skipif(not os.path.isdir(os.path.join(PACKS, "source_xmas")), reason="no test packs")
def test_source_model_and_vtf_become_a_model_of_the_game():
    from vtoy import nfobuild, srcmdl, vtf
    from vtoy.nfo import Nfo
    mdl = os.path.join(PACKS, "source_xmas", "models", "models_kit", "xmas", "xmastree_mini.mdl")
    sm = srcmdl.load(mdl)
    assert sm.version == 44 and len(sm.triangles()) > 5000
    vmt, vtf_path = sm.material_files("xmastree_miscA")
    assert vtf_path and vtf.load_rgba(vtf_path).shape == (512, 512, 4)
    m, pics = nfobuild.from_mdl(mdl)                                      # the same entry as GoldSrc models
    n = Nfo.parse(nfobuild.build(m))
    assert len(n.main.materials) == 2 and len(pics) == 2
    P, T, N = m.parts[0].pos, m.parts[0].tris, m.parts[0].nrm
    cr = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    assert ((cr * N[T].sum(1)).sum(1) < 0).all() and m.bounds()[0][1] > -1


@pytest.mark.skipif(not os.path.isfile(os.path.join(PACKS, "de_halloween2026.zip")), reason="no test packs")
def test_pack_unpacked_and_sky_box_to_panorama():
    from vtoy import packs, skybox
    with tempfile.TemporaryDirectory() as tmp:
        out = packs.extract_archive(os.path.join(PACKS, "de_halloween2026.zip"), tmp)
        assert any(p.endswith("dm_cazan.mdl") for p in out)
        found = packs.find_models(tmp)
        assert len(found) == 8
        bsp = next(p for p in out if p.endswith(".bsp"))
        assert packs.bsp_kind(bsp) == "goldsrc" and "models/dm_cazan.mdl" in packs.bsp_model_refs(bsp)
        faces = skybox.find_faces(next(p for p in out if p.endswith("dm_halloweenft.tga")))
        pan = skybox.panorama(faces, 256, 256)
        assert pan.shape == (256, 256, 4)
        assert pan[:20].mean() < pan[100:128].mean() + 200                # sky on top, horizon in the middle
        seam = np.abs(pan[60:120, 0, :3].astype(int) - pan[60:120, -1, :3].astype(int)).mean()
        assert seam < 25                                                  # the panorama closes all round


def test_christmas_and_halloween_models_come_with_the_editor():
    from vtoy import seasonal
    groups = {}
    for k in seasonal._PACK:
        groups.setdefault(seasonal.KINDS[k][1], []).append(k)
    assert len(groups.get("Christmas (models)", [])) >= 40 and len(groups.get("Halloween (models)", [])) >= 30
    assert len(seasonal.variants("xm_gift_bow")) == 5
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        rec = st.place_decoration("xm_gift_bow", "rendernfo", None, True, 3)
        assert rec.parsed.model_name.endswith("xm_gift_bow_v4.NFO")
        assert os.path.isfile(os.path.join(st.fs.root, "texs", "xm_gb_s4.tex"))
        rec2 = st.place_decoration("hw_cauldron")
        assert rec2.parsed.model_name.endswith("hw_cauldron.NFO")
        sk = st.preset_skies()
        assert len(sk) == 4
        st.use_preset_sky(sk[0][0])
        assert str(st.scene.sky_texture).rstrip("\0") == sk[0][0] + ".tex"


def test_weapons_on_the_floor_are_drawn_and_listed_for_place_here():
    from vtoy import modules as M
    from vtoy.render.geometry import bake_scene
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        g0 = bake_scene(st.fs, st.scene, st.opt).stats["models"]
        st.place_weapon("mp_cetme", 30)
        st.place_weapon("mp_minas", 3)
        g1 = bake_scene(st.fs, st.scene, st.opt).stats["models"]
        assert g1 == g0 + 2                                   # the editor shows them (it did not before)
        ks = st.kinds_with_models()
        assert {"mp_cetme", "mp_minas", "mp_minasremotas", "rendernfo", "mp_cosa"} <= set(ks)
        assert "mp_pistola" in M.WEAPON_RISKY
        # the knife and the defuse kit: also weapons to pick up (with a warning)
        st.place_weapon("mp_navaja", 1)
        st.place_weapon("mp_kit", 1)
        g2 = bake_scene(st.fs, st.scene, st.opt).stats["models"]
        assert g2 == g1 + 2
        assert {"mp_navaja", "mp_kit"} <= set(st.kinds_with_models()) and {"mp_navaja", "mp_kit"} <= set(M.WEAPON_RISKY)
        assert st.fs.find(M.WEAPONS["mp_navaja"][0]) and st.fs.find(M.WEAPONS["mp_kit"][0])


def test_scenes_txt_from_the_list_and_maps_by_mode():
    from vtoy.app.state_plus5 import parse_list
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        names = list(st.scene_names())
        codes = st.scene_mode_codes()
        dm = [n for n in names if codes.get(n) == "DM"]
        out = os.path.join(tmp, "scenes_dm.txt")
        msg = st.write_scenes_txt(dm, out)
        rows = [e for e in parse_list(open(out, encoding="latin-1").read()) if e["kind"] == "map"]
        assert len(rows) == len(dm) and all(e["mode"] == "DM" for e in rows), msg
        ents = st.scenes_txt_entries(names)
        modes = [e["mode"] for e in ents if e["kind"] == "map"]
        assert modes == sorted(modes, key=["DM", "DMTEAM", "CAPTURE", "DESTROY"].index)
        line = st.scenes_txt_line(dm[0])
        assert line.split()[2] == os.path.splitext(dm[0])[0].upper()
        mm = st.map_mode_codes()
        assert set(mm) == set(st.map_names())
        sc = st.fs.scene(dm[0])
        used = str(sc.map_name).rstrip("\0").replace("\\", "/").split("/")[-1]
        assert "DM" in next(v for k, v in mm.items() if k.lower() == used.lower())


def test_artificial_lights_and_players_shadow():
    from vtoy.opt import LightType
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_loveboat.scn")
        n_lamps = sum(1 for l in st.opt.lights if int(l.type) == 0)
        msg = st.auto_artificial_light()
        kinds = [int(l.type) for l in st.opt.lights]
        assert kinds.count(int(LightType.DIRECTIONAL)) == 3 and kinds.count(int(LightType.AMBIENT)) == 1
        assert kinds.count(int(LightType.POINT)) >= n_lamps, msg
        assert st.player_shadow_state() == "on"
        st.undo()
        assert sum(1 for l in st.opt.lights if int(l.type) == 0) == n_lamps
        st.set_player_shadow("off")
        assert st.player_shadow_state() == "off"
        st.set_player_shadow("map")
        v = np.array(st.scene.shadow_light_direction)
        assert v[1] < -0.5                                       # mp_dm_loveboat: its key light, as the shipped scene
        st.set_player_shadow("mp_dm_ruinas.scn")
        assert st.player_shadow_state() == "on"


@pytest.mark.skipif(not os.path.isfile(os.path.join(PACKS, "zm_fg_perfect_halloween.bsp")), reason="no test packs")
def test_decorations_out_of_a_cs_map():
    from vtoy.bsp import BspMap
    from vtoy import bspdeco, seasonal
    p = os.path.join(PACKS, "zm_fg_perfect_halloween.bsp")
    b = BspMap.load(p)
    names = [t for t, *_ in bspdeco.candidates(b)]
    assert "{hallo_decal01" in names and "halloweenlights" in names and not any("invisible" in n.lower() for n in names)
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        rec, rel = st.bsp_decoration(p, "{hallo_decal01", "strip", repeats=2)
        assert rel.startswith("Objetos_vtoy/") and rec.parsed.model_name.endswith(".NFO")
        rec2, _ = st.bsp_decoration(p, "halloweenlights", "card", glow=True)
        assert rec2 is not None
    assert any(v[1].startswith("Decorations from maps") for v in seasonal.KINDS.values())


# ---------------------------------------------------------------------------------- fine collision
def _cube(lo, hi):
    lo, hi = np.array(lo, float), np.array(hi, float)
    c = np.array([[lo[0], lo[1], lo[2]], [hi[0], lo[1], lo[2]], [hi[0], hi[1], lo[2]], [lo[0], hi[1], lo[2]],
                  [lo[0], lo[1], hi[2]], [hi[0], lo[1], hi[2]], [hi[0], hi[1], hi[2]], [lo[0], hi[1], hi[2]]])
    f = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (0, 4, 5), (0, 5, 1), (3, 2, 6), (3, 6, 7), (0, 3, 7), (0, 7, 4),
         (1, 5, 6), (1, 6, 2)]
    return c[np.array(f)]


def _local_bounds(boxes, R, off):
    s = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
    out = []
    for c, h, ax in boxes:
        L = ((s * h) @ ax + c - off) @ R.T
        out.append((L.min(0), L.max(0)))
    return out


def test_fine_cover_is_exact():
    from vtoy import finebox
    rng = np.random.default_rng(3)
    for _ in range(20):
        G = rng.random((6, 8, 7)) < 0.55
        H = np.zeros(G.shape, int)
        for b in finebox._cover(G):
            H[b[0]:b[1], b[2]:b[3], b[4]:b[5]] += 1
        assert (H == G).all()


def test_fine_collision_of_a_turned_table_keeps_the_space_under_it():
    from vtoy import finebox
    tris = np.concatenate([_cube((0, 70, 0), (200, 80, 100))] +
                          [_cube((x, 0, z), (x + 8, 70, z + 8)) for x in (0, 192) for z in (0, 92)])
    a = np.radians(30)
    R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    off = np.array([1000.0, 0.0, -500.0])
    for detail in (4.0, 7.0):
        r = finebox.fine_boxes(tris @ R + off, None, detail)
        assert 5 <= len(r["boxes"]) <= 9
        for lo, hi in _local_bounds(r["boxes"], R, off):
            assert np.all(lo >= [-0.6, -0.6, -0.6]) and np.all(hi <= [200.6, 80.6, 100.6])      # never past the table
            under = hi[1] <= 70.6
            if under:                                       # a leg: thin, in a corner
                assert hi[0] - lo[0] <= 9 and hi[2] - lo[2] <= 9
        # the middle under the table top is free
        for lo, hi in _local_bounds(r["boxes"], R, off):
            assert not (np.all(lo[[0, 2]] <= [100, 50]) and np.all(hi[[0, 2]] >= [100, 50]) and lo[1] < 60)


def test_fine_collision_hollow_or_solid_and_split_into_pieces():
    from vtoy import finebox
    def car(x, z):                                          # a car with no floor: two sides, two ends and a roof
        return np.concatenate([_cube((x, 50, z), (x + 4, 250, z + 600)), _cube((x + 196, 50, z), (x + 200, 250, z + 600)),
                               _cube((x, 50, z), (x + 200, 250, z + 4)), _cube((x, 50, z + 596), (x + 200, 250, z + 600)),
                               _cube((x, 246, z), (x + 200, 250, z + 600))])
    tris = np.concatenate([car(0, 0), car(500, 0)])
    parts = finebox.pieces(tris)
    assert len(parts) == 2
    hollow = finebox.fine_boxes(tris[parts[0]], None, 8.0)
    solid = finebox.fine_boxes(tris[parts[0]], None, 8.0, layers=True)
    assert len(solid["boxes"]) == 1 and solid["fill"] > 0.95
    assert len(hollow["boxes"]) >= 5 and hollow["fill"] < 0.3
    c, h, _ax = solid["boxes"][0]
    assert abs(c[1] - h[1] - 50) < 0.6 and abs(c[1] + h[1] - 250) < 0.6      # from its bottom: the space under it is open
    w = finebox.wires(solid["boxes"])
    assert w.shape == (1, 12, 2, 3)


def test_fine_collision_in_the_editor_with_preview_margin_and_undo():
    from vtoy.app.state import Selection
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        rec = st.place_decoration("christmas_tree", "rendernfo", at=(100.0, 50.0, 200.0), solid=False)
        from vtoy import seasonal
        st._solid_box(rec, seasonal.make("christmas_tree")[0])                   # the one box round it (before 1.0.54)
        nb = len(st.opt.collision_boxes)
        st.selection = Selection("module", rec, rec.object_name)
        prev = st.fine_collision(detail=10.0, max_boxes=60, preview=True)
        assert prev and len(st.opt.collision_boxes) == nb                       # the preview changes nothing
        wide = st.fine_collision(detail=10.0, max_boxes=60, margin=15.0, preview=True)
        assert np.allclose(wide[0][1][[0, 2]] - prev[0][1][[0, 2]], 15.0)
        tris = st.model_triangles(rec).reshape(-1, 3)
        msg = st.fine_collision(detail=10.0, max_boxes=60)
        assert "fine collision" in msg and "1 old boxes" in msg                  # the one box round it went
        assert len(st.opt.collision_boxes) == nb - 1 + len(prev) and len(prev) <= 60
        from vtoy.regioncopy import _box_bounds
        from vtoy import crop
        for raw in crop.read_block(st.opt).boxes[-len(prev):]:
            lo, hi = _box_bounds(raw)
            assert np.all(lo >= tris.min(0) - 1.0) and np.all(hi <= tris.max(0) + 1.0)
        assert st.undo() == "fine collision" and len(st.opt.collision_boxes) == nb
        st.selection = None
        st.multi = []
        with pytest.raises(ValueError):
            st.fine_collision()


def test_shape_and_solid_preview_do_not_touch_the_map():
    from vtoy import solids
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        nb, nm = len(st.opt.collision_boxes), len(st.opt.meshes)
        r = st.shape_preview("stairs", None, np.array([0.0, 0.0, 0.0]), 20.0, "tablones.tex", 128.0, True)
        assert r["geometry"] is not None and r["geometry"].instances and not r["boxes"] and r["floors"]
        r = st.shape_preview("box", None, np.array([0.0, 0.0, 0.0]), 0.0, "tablones.tex", 128.0, True)
        assert len(r["boxes"]) == 1 and not r["floors"]
        assert st.shape_preview("box", None, np.array([0.0, 0.0, 0.0]), 0.0, "", 128.0, False)["geometry"] is None
        for shp in solids.SHAPES:
            r = st.solid_preview(shp, (0, 0, 0), 400, 200, 100, 30, "tablones.tex", 128)
            assert r["geometry"] is not None and (r["boxes"] or r["floors"]), shp
        assert len(st.opt.collision_boxes) == nb and len(st.opt.meshes) == nm
        msg = st.add_shape("box", None, np.array([0.0, 0.0, 0.0]), 0.0, "tablones.tex", 128.0, True)
        assert "1 collision boxes" in msg and len(st.opt.collision_boxes) == nb + 1


# ---------------------------------------------------------------------------------- weapons that come back
WEAPON_DLLS = ("mp_bazoka", "mp_Cetme", "mp_escopeta", "mp_LanzaGranadas", "mp_lanzaLLamas", "mp_metralleta", "mp_minas",
               "mp_MinasRemotas", "mp_pistola", "mp_pistolaBengalas", "mp_rifle", "mp_uzi", "mp_navaja", "mp_kit")


def _weapon_dll_dir():
    for sub in ("clientedlls/comun/bin/release", "comun/comun/bin/release"):
        p = os.path.join(os.environ.get("VTOY_DATA", ""), sub)
        if os.path.isfile(os.path.join(p, "mp_Cetme.dll")):
            return p
    pytest.skip("the game's weapon DLLs are not in VTOY_DATA")


def test_weapon_respawn_code_runs_in_the_harness():
    """respawn.s (dllpatch._WR_CODE) run natively with the game faked: stacking, waiting copies hidden and not taken,
    taken by Get / by the hands / by being destroyed, the delay, a new round, a new map, a full table."""
    import shutil
    import subprocess
    from vtoy import dllpatch
    gcc = shutil.which("gcc")
    if not gcc:
        pytest.skip("no gcc")
    here = os.path.join(os.path.dirname(__file__), "..", "tools", "asm", "rharness.c")
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "wrcode.h"), "w").write(
            "static const unsigned char CODE[]={" + ",".join(str(x) for x in dllpatch._WR_CODE) + "};\n"
            f"#define OFF_DTOR {dllpatch._WR_DTOR}\n#define OFF_RUN {dllpatch._WR_RUN}\n"
            f"#define OFF_INIT {dllpatch._WR_INIT}\n#define OFF_CHECK {dllpatch._WR_CHECK}\n"
            f"#define OFF_GET {dllpatch._WR_GET}\n")
        shutil.copy(here, os.path.join(tmp, "rharness.c"))
        exe = os.path.join(tmp, "h")
        r = subprocess.run([gcc, "-m32", "-nostdlib", "-static", "-ffreestanding", "-fno-pie", "-no-pie", "-O1",
                            "-fno-stack-protector", "-mno-sse", "-o", exe, os.path.join(tmp, "rharness.c")],
                           capture_output=True, text=True)
        if r.returncode != 0:
            pytest.skip("no 32-bit gcc: " + r.stderr[-200:])
        r = subprocess.run([exe], capture_output=True, text=True, timeout=30)
        assert r.returncode == 0 and "ok" in r.stdout, r.stdout


def test_every_weapon_dll_can_be_made_to_come_back():
    from vtoy import dllpatch as D
    src_dir = _weapon_dll_dir()
    with tempfile.TemporaryDirectory() as tmp:
        for name in WEAPON_DLLS:
            src = os.path.join(src_dir, name + ".dll")
            orig = open(src, "rb").read()
            assert D.can_respawn_weapon(orig) and D.weapon_respawn(orig) is None, name
            dst = os.path.join(tmp, name + "@r30.dll")
            cls = D.patch_weapon_respawn(src, dst, 30)
            data = open(dst, "rb").read()
            assert D.weapon_respawn(data) == 30.0 and not D.can_respawn_weapon(data), name
            pe = D._PE(bytearray(data))
            pe0 = D._PE(bytearray(orig))
            c2, vt, exp = D._weapon_class(data, pe)
            assert c2 == cls
            sec = D._section(pe, D._WR_SEC)
            here = pe.base + sec["va"]

            def off(p, rva):
                return next(s["ro"] + rva - s["va"] for s in p.secs if s["va"] <= rva < s["va"] + max(s["vs"], s["rs"]))
            par = struct.unpack_from("<iiii", data, sec["ro"] + D._WR_P)
            pget, pmc = struct.unpack_from("<ii", data, sec["ro"] + D._WR_P + 0x2c)
            for (k, i), want_at, orig_rel in zip(D.WEAPON_RESPAWN_SLOTS.items(),
                                                 (D._WR_DTOR, D._WR_RUN, None, D._WR_INIT, D._WR_CHECK),
                                                 (par[3], par[0], pget, par[1], par[2])):
                if want_at is None:                     # Get: left to the game (the old weapon is dropped as always)
                    assert struct.unpack_from("<I", data, off(pe, vt + 4 * i))[0] == here + orig_rel, name
                    continue
                assert struct.unpack_from("<I", data, off(pe, vt + 4 * i))[0] == here + want_at, (name, k)
                assert struct.unpack_from("<I", orig, off(pe0, vt + 4 * i))[0] == here + orig_rel, (name, k)
            assert data[sec["ro"]:sec["ro"] + len(D._WR_CODE)] == D._WR_CODE
            # the slot the code reads CGame::mainCharacter through is that import (Script.dll, a data import)
            assert D._iat_names(data, pe)[here + pmc] == "?mainCharacter@CGame@@0HA", name
            assert D._iat_names(data, pe)[struct.unpack_from("<I", orig, off(pe0, here + pget - pe0.base) + 2)[0]] \
                == "?Get@CWeapon@@UAEXPAVCCharacter@@@Z", name
            # a weapon that does not come back: the same code, time 0
            D.patch_floor_weapon(src, os.path.join(tmp, name + "@g.dll"))
            assert D.weapon_respawn(open(os.path.join(tmp, name + "@g.dll"), "rb").read()) == 0.0
            # a copy made again: only the time changes
            D.patch_weapon_respawn(dst, dst, 45)
            assert D.weapon_respawn(open(dst, "rb").read()) == 45.0
            srv = D.server_dll(open(dst, "rb").read())
            assert srv is not None and D.weapon_respawn(srv) == 45.0
            assert [n for n in D.import_names(srv) if n.lower().startswith("vt")] == ["vtServer", "vtServer"]


def test_a_weapon_that_comes_back_in_the_editor():
    import shutil
    from vtoy.app.state import Selection
    src_dir = _weapon_dll_dir()
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        rel = os.path.join(st.fs.root, "comun", "bin", "release")
        os.makedirs(rel, exist_ok=True)
        shutil.copy(os.path.join(src_dir, "mp_Cetme.dll"), rel)
        n0 = len(st.scene.modules)
        rec = st.place_weapon("mp_cetme", 30, respawn=25, copies=5)
        assert len(st.scene.modules) == n0 + 5
        assert st.weapon_respawn_of(rec) == (25.0, 5) and str(rec.module_name).rstrip("\0") == "mp_Cetme@r25.dll"
        stack = st.weapon_stack(rec)
        assert len(stack) == 5 and len({r.object_name for r in stack}) == 5          # each copy its own name
        assert all(np.allclose(r.parsed.transform, rec.parsed.transform) for r in stack)
        dll = st.custom_dlls["mp_cetme@r25.dll"]
        assert os.path.isfile(dll) and os.path.isfile(os.path.join(st.server_copy_dir(), "mp_Cetme@r25.dll"))
        msg = st.set_weapon_respawn(rec, 40, 3)
        assert "40 s" in msg and st.weapon_respawn_of(rec) == (40.0, 3) and len(st.scene.modules) == n0 + 3
        st.set_weapon_respawn(rec, 0)
        assert st.weapon_respawn_of(rec) == (0.0, 1) and str(rec.module_name).rstrip("\0") == "mp_Cetme.dll"
        assert all(st.is_weapon_id(r.object_name) for r in st.scene.modules if r.clean_name.lower() == "mp_cetme")
        # saved and loaded again: the copies are still weapons (mp_Cetme@r..: clean name mp_Cetme)
        st.set_weapon_respawn(rec, 20, 4)
        st.save_scene()
        st.load(st.scene_name)
        back = [r for r in st.scene.modules if str(r.module_name).rstrip("\0").lower() == "mp_cetme@r20.dll"]
        assert len(back) == 4 and all(r.parsed is not None for r in back)
        assert st.weapon_respawn_of(back[0]) == (20.0, 4)
        with pytest.raises(ValueError):
            st.set_weapon_respawn(None, 30)


def test_weapons_on_the_floor_get_a_network_number():
    """The game names a weapon over the network by atoi(name): 'cetme_1' is 0 for everybody (players are '0'..'31').
    Weapons on the floor get numbers of their own (30001...) and the game's DLL (1.0.44's @g copies go back to it)."""
    import shutil
    from vtoy.binutil import VStr
    src_dir = _weapon_dll_dir()
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        rel = os.path.join(st.fs.root, "comun", "bin", "release")
        os.makedirs(rel, exist_ok=True)
        for n in ("mp_Cetme", "mp_uzi"):
            shutil.copy(os.path.join(src_dir, n + ".dll"), rel)
        a = st.place_weapon("mp_cetme")
        b = st.place_weapon("mp_uzi")
        assert str(a.object_name).rstrip("\0") == "30001" and str(b.object_name).rstrip("\0") == "30002"
        assert str(a.module_name).rstrip("\0") == "mp_Cetme.dll" and str(b.module_name).rstrip("\0") == "mp_uzi.dll"
        # a map made before: names like cetme_1, a 1.0.44 copy, a number used twice -> fixed when saving
        a.object_name = VStr(b"Cetme_1\0")
        a.module_name = VStr(b"mp_Cetme@g.dll\0")
        c = st.place_weapon("mp_cetme")
        c.object_name = VStr(b"30002\0")
        st.save_scene()
        names = [str(r.object_name).rstrip("\0") for r in (a, b, c)]
        assert all(st.is_weapon_id(n) for n in names) and len(set(names)) == 3, names
        assert str(b.object_name).rstrip("\0") == "30002"                 # the first one keeps its number
        assert str(a.module_name).rstrip("\0") == "mp_Cetme.dll"
        st.load(st.scene_name)
        back = [r for r in st.scene.modules if r.clean_name.lower() in ("mp_cetme", "mp_uzi")]
        assert len(back) == 3 and all(r.parsed is not None for r in back)
        assert st.prepare_floor_weapons() == []                              # nothing left to fix



def test_the_module_of_an_object_can_be_changed():
    """RenderNFO -> mp_Door (solid in the game) and back: same model, place, name; the new kind's fields as in the
    game's maps; undo brings the old module back."""
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        rec = st.place_decoration("christmas_tree", "rendernfo", at=(100.0, 50.0, 200.0), solid=False)
        name, model = str(rec.object_name), str(rec.parsed.model_name)
        tr0 = np.array(rec.parsed.transform, copy=True)
        n = len(st.scene.modules)
        msg = st.change_module_kind(rec, "mp_door")
        assert "rendernfo -> mp_Door" in msg
        assert rec.clean_name == "mp_Door" and str(rec.module_name).rstrip("\0") == "mp_Door.dll"
        assert str(rec.object_name) == name and str(rec.parsed.model_name) == model
        assert np.allclose(rec.parsed.transform, tr0) and len(st.scene.modules) == n
        from vtoy.modules import DEFAULT_TAIL
        assert rec.parsed.tail == bytes.fromhex(DEFAULT_TAIL["mp_door"])
        st.save_scene()
        st.load(st.scene_name)
        back = next(r for r in st.scene.modules if str(r.object_name) == name)
        assert back.clean_name == "mp_Door" and back.parsed is not None and str(back.parsed.model_name) == model
        st.change_module_kind(back, "rendernfo")
        assert back.clean_name == "RenderNFO"
        st.undo()
        again = next(r for r in st.scene.modules if str(r.object_name) == name)
        assert again.clean_name == "mp_Door"
        with pytest.raises(ValueError):
            st.change_module_kind(again, "mp_cstartpoint")       # shows no model
        with pytest.raises(ValueError):
            st.change_module_kind(None, "rendernfo")


def test_shaiya_holiday_models_in_the_seasonal_pack():
    """The decorations of Shaiya's holiday maps (tools/add_shaiya_pack.py): in the Christmas / Halloween sections, each
    with its textures, visible from outside (-cross = the vertex normals), in cm; the sleigh in 4 colours."""
    from vtoy import seasonal
    sh = [k for k in seasonal.KINDS if k.startswith("sh_")]
    assert len(sh) >= 60
    groups = {seasonal.KINDS[k][1] for k in sh}
    assert groups == {"Christmas (models)", "Halloween (models)"}
    for k in sh:
        m, pics = seasonal.make(k)
        assert all(os.path.isfile(p) for p in pics.values()), k
        P = np.concatenate([p.pos for p in m.parts])
        assert 20 < float((P.max(0) - P.min(0)).max()) < 8000, k
    m, _ = seasonal.make("sh_snowman_hat_arms")
    p = m.parts[0]
    a, b, c = (p.pos[p.tris[:, i]] for i in range(3))
    assert ((-np.cross(b - a, c - a) * p.nrm[p.tris].mean(1)).sum(1) > 0).mean() > 0.95
    assert seasonal.variants("sh_sleigh") == ["colour 1", "colour 2", "colour 3", "colour 4"]
    assert seasonal.make("sh_sleigh", 3)[0].materials[0].texture != seasonal.make("sh_sleigh", 0)[0].materials[0].texture


def test_shaiya_smod_reader():
    import struct as S
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
    import add_shaiya_pack as A
    v = np.zeros(3, A.VDT)
    v["pos"] = [[0, 0, 0], [1, 0, 0], [0, 1, 0]]
    v["nrm"] = [0, 0, -1]
    name = b"x.tga\0"
    data = S.pack("<10f", *([0.0] * 10)) + S.pack("<I", 1) + S.pack("<I", len(name)) + name + S.pack("<I", 3) + v.tobytes() \
        + S.pack("<I", 1) + S.pack("<3H", 0, 1, 2) + S.pack("<6fI", *([0.0] * 6), 0)
    parts = A.parse_smod(data)
    assert len(parts) == 1 and parts[0][0] == "x.tga" and len(parts[0][1]) == 3 and parts[0][2].tolist() == [[0, 1, 2]]
    bad = data.replace(S.pack("<3H", 0, 1, 2), S.pack("<3H", 0, 1, 7))
    with pytest.raises(ValueError):
        A.parse_smod(bad)


def test_a_new_scene_for_an_imported_map_has_the_players_shadow():
    """Import a map > New scene: the shadow comes from the map's sun, not from the first scene of the mode (several have
    none: almacen, anderguater, metro...).  Loading a map into a scene without shadow gives it one too."""
    from vtoy.autolight import shadow_for_map
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        opt = os.path.basename(str(st.scene.map_name).rstrip("\0").replace("\\", "/"))
        name = st.new_scene("vtoy_test_shadow", opt, "DM")
        st.load(name)
        assert st.player_shadow_state() == "on"
        v = np.asarray(st.scene.shadow_light_direction)
        assert abs(np.linalg.norm(v) - 1) < 1e-3 and v[1] < -0.35
        st.scene.shadow_light_direction = (0.0, 0.0, 0.0)
        st.load_map(opt)
        assert st.player_shadow_state() == "on"
        st.scene.shadow_light_direction = (0.1, -0.9, 0.0)              # a shadow chosen by hand stays
        st.load_map(opt)
        assert tuple(st.scene.shadow_light_direction) == (0.1, -0.9, 0.0)
    from vtoy.opt import OptMap
    assert shadow_for_map(OptMap())[1] < -0.9


def test_repeated_names_are_listed_and_fixed():
    """Saving with two objects of one name: the problem lists them and fixes them (all, or one by one)."""
    from vtoy.binutil import VStr
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        a = st.place_decoration("christmas_tree", "rendernfo", at=(0.0, 0.0, 0.0), solid=False)
        b = st.place_decoration("christmas_tree", "rendernfo", at=(300.0, 0.0, 0.0), solid=False)
        c = st.place_decoration("christmas_tree", "rendernfo", at=(600.0, 0.0, 0.0), solid=False)
        for r in (b, c):
            r.object_name = VStr(str(a.object_name).rstrip("\0").upper().encode() + b"\0")
        assert any("Duplicate" in p for p in st.scene_problems())
        assert list(st.duplicate_names().values())[0] == [a, b, c]
        one = st.fix_duplicate_names([c])
        assert len(one) == 1 and str(c.object_name).rstrip("\0").lower() != str(a.object_name).rstrip("\0").lower()
        st.fix_duplicate_names()
        assert not st.duplicate_names() and not any("Duplicate" in p for p in st.scene_problems())
        assert str(a.object_name).rstrip("\0") != ""
        st.undo()
        assert st.duplicate_names()


def test_the_scenes_nfo_objects_cast_shadows_in_the_automatic_light():
    """A Christmas tree (RenderNFO) placed on the map is an occluder of the automatic light; a flag or a moving one is
    not; with models=False only the map's own triangles."""
    import vtoy.autolight as A
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        n0 = len(st.model_occluders())
        rec = st.place_decoration("christmas_tree", "rendernfo", at=(0.0, 0.0, 0.0), solid=False)
        T = st.model_occluders()
        assert len(T) > n0
        assert len(T) - n0 == len(np.asarray(st.model_triangles(rec)).reshape(-1, 3, 3))
        seen = {}
        orig = A.bake
        try:
            A.bake = lambda opt, s=None, progress=None, occ=None: seen.setdefault("occ", occ)
            st.auto_light_bake(A.LightSettings(texel=96.0))
            assert seen["occ"] is not None and len(seen["occ"]) == len(A.occluders(st.opt)) + len(T)
            seen.clear()
            st.auto_light_bake(A.LightSettings(texel=96.0, models=False))
            assert seen["occ"] is None
        finally:
            A.bake = orig


def test_flat_pieces_are_joined_without_moving_the_texture():
    """polyreduce: a wall cut in 32 triangles of one texture becomes a few, same area, same side, the texture at the
    same place (uv of any point unchanged); a mesh with light pages (uv2) is left alone."""
    from vtoy import polyreduce as PR
    from vtoy.opt import VERTEX_DTYPE, VERTEX2_DTYPE
    n = 5
    xs = np.linspace(0, 400, n)
    V = np.zeros(n * n, VERTEX_DTYPE)
    for j in range(n):
        for i in range(n):
            k = j * n + i
            V["pos"][k] = (xs[i], xs[j], 0)
            V["nrm"][k] = (0, 0, -1)
            V["uv"][k] = (xs[i] / 100 + 0.3, xs[j] / 50)
    I = []
    for j in range(n - 1):
        for i in range(n - 1):
            a = j * n + i
            I += [a, a + n, a + 1, a + 1, a + n, a + n + 1]
    I = np.array(I)
    NV, NI = PR.reduce_submesh(V, I)
    assert len(NI) // 3 < 12

    def area(V, I):
        P = V["pos"][I.reshape(-1, 3)].astype(float)
        return np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1).sum() / 2
    assert abs(area(V, I) - area(NV, NI)) < 1e-3
    P = NV["pos"][NI.reshape(-1, 3)].astype(float)
    assert ((-np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]))[:, 2] < 0).all() == \
        ((-np.cross(V["pos"][I[1]] - V["pos"][I[0]], V["pos"][I[2]] - V["pos"][I[0]]))[2] < 0)
    assert np.allclose(NV["uv"][:, 0], NV["pos"][:, 0] / 100 + 0.3) and np.allclose(NV["uv"][:, 1], NV["pos"][:, 1] / 50)
    W = np.zeros(len(V), VERTEX2_DTYPE)
    for k in ("pos", "nrm", "uv"):
        W[k] = V[k]
    assert PR.reduce_submesh(W, I) is None
    assert PR.GAME_TRIANGLES > 40135


def test_snow_speed_wind_and_sound():
    """Snow: how fast it falls and the wind (stored in the copy), the HD flake, and a wind sound made here (soft snow
    or blizzard) that replaces the rain's loop; no sound: nothing loaded."""
    import shutil
    import wave
    import zipfile
    from vtoy import dllpatch
    from vtoy.binutil import VStr
    dm = _game_dll("dm.dll")
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        game = os.path.join(tmp, "mp_deathMatch.dll")
        shutil.copyfile(dm, game)
        st.scene.main_module_name = VStr(b"mp_deathMatch.dll\0")
        st.custom_dlls = {"mp_deathmatch.dll": game}
        st.make_weather_dll(True, False, False, 100, 100, amount=100, snow=True, snow_speed=420, snow_wind=650,
                            snow_sound="blizzard")
        d = open(st.mode_dll_source(), "rb").read()
        sn = dllpatch.weather_snow(d)
        assert sn["texture"] == dllpatch.SNOW_TEXTURE and sn["speed"][1] * dllpatch.SNOW_REAL == -420.0
        assert abs(np.hypot(sn["speed"][0], sn["speed"][2]) * dllpatch.SNOW_REAL - 650) < 1
        assert dllpatch.shower_sound_names(d) == ["wavs/vtoy_ventisca.wav"]
        wav = st.custom_wavs["wavs/vtoy_ventisca.wav"]
        assert wav.replace("\\", "/").endswith("hqwavs/vtoy_ventisca.ogg") and open(wav, "rb").read(4) == b"OggS"
        assert st.weather_settings()["snow_speed"][1] == -420.0
        tex = st.fs.texture(sn["texture"]).decode()
        assert tex.shape[0] >= 64 and tex[..., 3].max() > 200 and tex[0, 0, 3] < 10
        st.save_map(); st.save_scene()
        z = os.path.join(tmp, "s.zip")
        st.export_map_zip(z)
        names = zipfile.ZipFile(z).namelist()
        assert "texs/" + sn["texture"] in names and "hqwavs/vtoy_ventisca.ogg" in names and "lqwavs/vtoy_ventisca.ogg" in names
        st.make_weather_dll(True, False, False, 100, 100, snow=True, snow_sound="none")
        d = open(st.mode_dll_source(), "rb").read()
        assert dllpatch.shower_sound_names(d) == [] and dllpatch.weather_snow(d)["speed"][1] == -60.0
        assert dllpatch.snow_speed_now is None


def test_collision_editor_corners_and_face_points():
    """Collision editor: a box corner dragged leaves the opposite corner where it was (turned box too, exact size);
    duplicate; the points of a floor face: move, add on a side, delete, undo."""
    from vtoy import hmcopy
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        i = st.add_collision_box([100.0, 50.0, 200.0], [40.0, 50.0, 20.0])
        st.set_collision_box(i, [100.0, 50.0, 200.0], [40.0, 50.0, 20.0], 30.0)
        cs = st.collision_box_corners(i)
        far = cs[0].copy()
        st.set_box_corner(i, 7, cs[7] + [10.0, 20.0, 0.0])
        cs2 = st.collision_box_corners(i)
        assert np.allclose(cs2[0], far, atol=0.05)
        c, h = st.collision_box(i)
        assert abs(h[1] - 60.0) < 0.05 and abs(st.collision_box_yaw(i) - 30.0) < 0.1
        j = st.duplicate_collision_box(i, (300.0, 0, 0))
        assert np.allclose(st.collision_box(j)[1], h, atol=0.01)
        assert np.allclose(st.collision_box(j)[0], c + [300, 0, 0], atol=0.05)
        st.add_floor_quad([5000.0, 300.0, 5000.0], 200.0, 100.0)
        f = next(f for f, _k, _c in st.floor_faces_near([5000.0, 300.0, 5000.0], 50.0))
        n0 = len(hmcopy.unique_faces(st.heightmap_edit()))
        f = st.insert_face_point(f, 0)
        assert len(st.face_points(f)) == 5
        p = st.face_points(f)
        f = st.move_face_point(f, 1, p[1] + [0.0, 0.0, -40.0])
        assert np.allclose(st.face_points(f)[1], p[1] + [0, 0, -40.0], atol=0.01)
        assert f.normal[1] > 0.99
        f = st.delete_face_point(f, 1)
        assert len(st.face_points(f)) == 4 and len(hmcopy.unique_faces(st.heightmap_edit())) == n0
        with pytest.raises(ValueError):
            g = st.delete_face_point(f, 0)
            st.delete_face_point(g, 0)
        st.undo()
        assert len(st.face_points(next(f for f, _k, _c in st.floor_faces_near([5000.0, 300.0, 5000.0], 60.0)))) == 4


def test_fine_collision_ends_exactly_on_the_walls():
    """Fine collision of an L with a step, turned: the boxes end on the walls (no cube sticking out, no margin)."""
    from vtoy import finebox

    def boxtris(lo, hi):
        x0, y0, z0 = lo; x1, y1, z1 = hi
        v = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
        f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4),
             (1, 5, 7), (1, 7, 3)]
        return v[np.array(f)]
    t = np.concatenate([boxtris((0, 0, 0), (100, 60, 40)), boxtris((0, 0, 40), (30, 60, 140)),
                        boxtris((30, 0, 40), (70, 25, 90))])
    a = np.radians(25)
    R = np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]])
    for tt in (t, t @ R.T + [1000, 5, -300]):
        r = finebox.fine_boxes(tt, None, detail=8)
        assert len(r["boxes"]) == 3
        sizes = sorted(sorted(float(v) for v in 2 * h) for _c, h, _R in r["boxes"])
        want = sorted(sorted(w) for w in ([100.0, 60.0, 40.0], [40.0, 25.0, 50.0], [30.0, 60.0, 100.0]))
        assert np.allclose(sizes, want, atol=0.1), sizes
        vol = sum(float(np.prod(2 * h)) for _c, h, _R in r["boxes"])
        assert abs(vol - (100 * 60 * 40 + 30 * 60 * 100 + 40 * 25 * 50)) < 1000          # 0.2 %


def test_vtoy_objects_are_listed_with_the_models_of_every_kind():
    """The models the editor made (nfos/Objetos_vtoy) show in the model lists (physical, animated...) too, last."""
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        st.place_decoration("christmas_tree", "rendernfo", at=(0.0, 0.0, 0.0), solid=False)
        st.fs.rescan() if hasattr(st.fs, "rescan") else None
        for kind in ("rendernfo", "mp_ccar", "mp_door"):
            rows = st.models_for(kind)
            mine = [r for r in rows if r[2] == "vtoy"]
            assert mine and all(r[0].lower().startswith("nfos/objetos_vtoy/") for r in mine), kind
            assert rows[-1][2] == "vtoy"


def test_weapons_on_the_floor_never_play_a_key():
    """A weapon placed from the models list gets no .KEY (the game turns it itself) and keeps its ammo; one that has a
    .KEY (or a broken tail of 1.0.44) is put right when saving."""
    from vtoy import modules as M
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        model = M.WEAPONS["mp_cetme"][0]
        rec = st.place_model(model[5:], "mp_cetme")
        assert M.weapon_key(bytes(rec.parsed.tail)) == "" and M.weapon_ammo(bytes(rec.parsed.tail)) == M.WEAPONS["mp_cetme"][1]
        st.set_module_key(rec, "armas\\cetme_reposo.key")
        assert M.weapon_key(bytes(rec.parsed.tail)) == "armas\\cetme_reposo.key"
        assert M.weapon_ammo(bytes(rec.parsed.tail)) == M.WEAPONS["mp_cetme"][1]
        out = st.prepare_floor_weapons()
        assert any(".KEY" in o for o in out) and M.weapon_key(bytes(rec.parsed.tail)) == ""
        rec.parsed.tail = bytes.fromhex("01000000000100000000") + b"\x17\0\0\0armas\\cetme_caminar.key"   # no ammo
        st.prepare_floor_weapons()
        assert M.weapon_key(bytes(rec.parsed.tail)) == "" and M.weapon_ammo(bytes(rec.parsed.tail)) == M.WEAPONS["mp_cetme"][1]
        # other animated models: the standing-still key first
        keys = st.key_candidates("Objetos_Animados/gramofono.NFO")
        assert keys == sorted(keys, key=lambda k: 0 if "reposo" in k.lower() else 1) or not keys


def test_rename_map_keeps_a_game_mode_dll_that_compares_another_map():
    """A game mode DLL whose rain is for another map (mp_CaptureTheFlag*.dll: nfos\\mp_b_marb.opt) is not turned into
    a weather copy for the renamed map (that would bring rain to it); only a copy made for this map is re-made."""
    from vtoy import dllpatch
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        st.save_map(); st.save_scene()
        dll = os.path.join(tmp, "mp_Modo.dll")
        open(dll, "wb").write(b"MZ" + b"\0" * 64)
        st.custom_dll_path = lambda: dll
        real = dllpatch.find_weather_string
        called = []
        realp = dllpatch.patch_map_name
        dllpatch.find_weather_string = lambda data: b"nfos\\mp_b_marb.opt"
        dllpatch.patch_map_name = lambda *a, **k: called.append(a)
        try:
            before = str(st.scene.main_module_name)
            st.rename_map("mp_dm_otro_nombre")
        finally:
            dllpatch.find_weather_string, dllpatch.patch_map_name = real, realp
            del st.custom_dll_path
        assert not called and str(st.scene.main_module_name) == before


def test_counter_strike_source_map_becomes_a_torrente_map():
    """A CS: Source map (.bsp VBSP): faces, the displacement (bumpy floor), tool / sky faces left out, its material from
    the map's own zip, the team starts, props_static read (their models not here: reported), and a whole new map."""
    import vbsp_maker
    from vtoy.bsp import BspMap
    from vtoy import vbsp, bspimport
    data = vbsp_maker.make()
    b = BspMap.parse(data)
    assert b.source == "vbsp" and set(b.textures) == {"DE_TEST/FLOOR01"}
    bump = [f for f in b.faces if len(f.points) == 3]
    assert len(bump) == 32 and abs(max(f.points[:, 2].max() for f in bump) - 32.5) < 1e-3
    assert all(f.normal[2] > 0 for f in bump)
    assert len(bspimport.drawn_faces(b)) == 37
    assert [e["classname"] for e in b.entities[1:]] == ["info_player_start", "info_player_deathmatch"]
    assert len(b.static_props) == 2 and b.static_props[1][2][1] == 90.0
    img = vbsp.MaterialPool((), (), b.pakfile).rgba("de_test/floor01")
    assert img.shape == (8, 8, 4) and tuple(img[0, 0]) == (200, 40, 40, 255)
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        d = os.path.join(tmp, "cstrike", "maps")
        os.makedirs(d)
        p = os.path.join(d, "de_test.bsp")
        open(p, "wb").write(data)
        rep = st.cs_wad_report(p, [])
        assert rep["textures"] == 1 and rep["inside"] == 1 and not rep["missing"]
        assert rep["models_missing"] == ["models/props/de_test/crate.mdl"]
        msg = st.new_map_from_cs(p, "mp_dmt_cssprueba", mode="DMT")
        assert "2 start points" in msg and "automatic light" in msg and "crate.mdl" in msg
        st.save_map(); st.save_scene()
        assert st.scene_name == "mp_dmt_cssprueba.scn"
        texs = {str(t).rstrip("\0").lower() for me in st.opt.meshes for m in me.materials for t in m.textures}
        assert any("floor01" in t for t in texs)


def test_valve_vpk_archives_are_read():
    """Valve .vpk (v1 and v2): files kept in the _dir.vpk (0x7fff) and in _000.vpk, with preload bytes."""
    import struct
    from vtoy import vbsp

    def tree(entries):
        out = b""
        by_ext = {}
        for (d, fn, ext), e in entries.items():
            by_ext.setdefault(ext, {}).setdefault(d, []).append((fn, e))
        for ext, dirs in by_ext.items():
            out += ext.encode() + b"\0"
            for d, files in dirs.items():
                out += d.encode() + b"\0"
                for fn, (pre, arc, off, ln) in files:
                    out += fn.encode() + b"\0" + struct.pack("<IHHIIH", 0, len(pre), arc, off, ln, 0xFFFF) + pre
                out += b"\0"
            out += b"\0"
        return out + b"\0"
    with tempfile.TemporaryDirectory() as tmp:
        for ver in (1, 2):
            inside, outside = b"hello from the dir", b"in the 000 archive"
            t = tree({("materials/a", "x", "vmt"): (b"", 0x7FFF, 0, len(inside)),
                      ("materials/b", "y", "vtf"): (b"PRE", 0, 4, len(outside)),
                      (" ", "readme", "txt"): (b"just preload", 0, 0, 0)})
            head = struct.pack("<III", 0x55AA1234, ver, len(t)) + (struct.pack("<4I", len(inside), 0, 0, 0) if ver == 2 else b"")
            base = os.path.join(tmp, f"pak{ver}")
            open(base + "_dir.vpk", "wb").write(head + t + inside)
            open(base + "_000.vpk", "wb").write(b"xxxx" + outside)
            v = vbsp.ValvePak(base + "_dir.vpk")
            assert v.read("materials/a/x.vmt") == inside
            assert v.read("MATERIALS/B/Y.VTF") == b"PRE" + outside
            assert v.read("readme.txt") == b"just preload"
            assert vbsp.MaterialPool((), [base + "_dir.vpk"]).read("materials/a/x.vmt") == inside


def test_counter_strike_source_props_static_are_drawn():
    """The props_static of a CS: Source map: their Source models (.mdl/.vvd/.vtx) and materials found in the cstrike
    folder over the map, placed (turned by their angles) with their own textures."""
    import shutil
    import vbsp_maker
    src = "/home/claude/work/rt/partypak"
    if not os.path.isfile(os.path.join(src, "models/xmas/xmas_decko_blue.mdl")):
        pytest.skip("no Source model to test with")
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        cs = os.path.join(tmp, "cstrike")
        os.makedirs(os.path.join(cs, "maps"))
        os.makedirs(os.path.join(cs, "models/props/de_test"))
        for ext in (".mdl", ".vvd", ".dx90.vtx", ".dx80.vtx", ".sw.vtx"):
            shutil.copy(os.path.join(src, "models/xmas/xmas_decko_blue" + ext), os.path.join(cs, "models/props/de_test/crate" + ext))
        shutil.copytree(os.path.join(src, "materials"), os.path.join(cs, "materials"))
        p = os.path.join(cs, "maps", "de_test.bsp")
        open(p, "wb").write(vbsp_maker.make())
        b = st.cs_map(p)
        tm = {}
        props, missing = st.bsp_props(p, b, [], tm)
        assert not missing and len(props) == 2 and tm
        P0 = np.concatenate([q for _k, q, _uv in props[0].tris])
        P1 = np.concatenate([q for _k, q, _uv in props[1].tris])
        c0, c1 = (P0.min(0) + P0.max(0)) / 2, (P1.min(0) + P1.max(0)) / 2
        assert abs(c0[0] - 100) < 60 and abs(c1[0] + 100) < 60          # where the map puts them
        e0, e1 = P0.max(0) - P0.min(0), P1.max(0) - P1.min(0)
        assert np.allclose(sorted(e0[:2]), sorted(e1[:2]), atol=0.5)    # the same model, the second turned 90 degrees
        msg = st.import_bsp(p, (0.0, 0.0, 0.0), 0.0, 2.54, None, None, True, False, light=False)
        assert "2 models (.mdl) placed" in msg
