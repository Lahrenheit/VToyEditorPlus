"""Run by test_batch27.test_new_windows_of_batch32 in a process of its own (imgui / GL mocked)."""
import os
import time
import tempfile

import numpy as np
import pytest
import _path

pytestmark = pytest.mark.skipif(os.environ.get("VTOY_UI_SUB") != "1", reason="run from test_batch27")


def _editor(tmp, scene="mp_dm_plaza.scn"):
    from test_editor_smoke import install_mocks
    from test_state import make_game_copy
    install_mocks()
    from vtoy.app.editor import Editor
    root = make_game_copy(tmp)
    ed = Editor(root, scene, os.path.join(tmp, "out.vpk"))
    ed.quit_ok = True
    ed.run()
    return ed


def test_shortcuts_quality_alias_textures(capsys, monkeypatch, tmp_path):
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    with tempfile.TemporaryDirectory() as tmp:
        ed = _editor(tmp)
        st = ed.state
        from vtoy.app.state import Selection
        rec = st.start_points()[0]
        st.selection = Selection("module", rec, "sp")
        ed.show_keys = ed.show_alias_find = ed.show_conv = ed.show_wallpic = True
        ed.tex_selected = st.scene_textures()[0]
        capsys.readouterr()
        for _ in range(2):
            ed.gui()
            ed.main_menu()
        ed.quality_menu(); ed.view_menu_plus7(); ed.textures_menu(); ed.shortcuts_menu()
        ed.kb_capture = "undo"                      # waiting for a key: nothing pressed in the mock
        ed._shortcuts_body()
        ed.more_hotkeys()
        assert ed.hotkey("undo") is False           # (no key fires while waiting)
        ed.kb_capture = None
        out = capsys.readouterr().out
        for bad in ("Traceback", "panels error", "input error", "shortcuts:"):
            assert bad not in out, out[-3000:]
        import vtoy.app.gl_renderer as G
        G.gl.glCheckFramebufferStatus.return_value = G.gl.GL_FRAMEBUFFER_COMPLETE
        G.gl.glGetIntegerv.side_effect = lambda what: [0, 0, 1400, 850] if what is G.gl.GL_VIEWPORT else 8192
        path = ed.take_screenshot_hq()
        assert os.path.isfile(path) and path.endswith("_hq.png")
        st.set_alias(rec, "module", "A spawn")
        ed.win_alias_find()
        ed.sec_selection()
        ed.scene_mode_filter = "DM"
        names = ed.scene_filter_names()
        assert names and all(st.scene_mode_codes()[n] == "DM" for n in names)
        ed.sec_map_files(); ed.settings_paths_menu()
        ed.pending_popup = "serverdir"; ed.server_dir_popup()
        ed.unused_files = st.unused_map_files(); ed.unused_tick = {}
        ed.sec_map_files()
        ed.show_season = ed.show_mdl = True
        ed.place_ask = st.nfo_names()[0]
        st.selection = Selection("mesh", st.opt.meshes[0], "m0")
        ed.mesh_element_fields(st.opt.meshes[0], "m0")          # Map parts > a mesh: position, degrees, repeat
        assert any(v for (k, t), v in ed._rep_cache.items() if k == id(st.opt.meshes[0]))
        for _ in range(2):
            ed.gui()
        ed.objects_menu(); ed.model_windows(); ed.sec_selection()
        ed.show_bspdeco = True
        ed.win_bspdeco()
        ed.season["group"] = 2
        ed.win_seasonal()
        assert ed.preview is not None and "Objetos_vtoy" in ed.model_sel     # the decoration seen before placing
        ed.season["kind"] = 1; ed.win_seasonal()
        ed.season["prev"] = False; ed.win_seasonal()
        assert ed.preview is None
        ed.season["prev"] = True
        ed.show_weapons = True
        ed.model_windows()
        wrec = st.place_weapon("mp_cetme", 40)
        st.selection = Selection("module", wrec, wrec.object_name)
        ed.sec_selection(); ed.weapon_ammo_ui(wrec)
        dec0 = st.place_decoration("christmas_tree", "rendernfo", at=(0.0, 0.0, 0.0), solid=False)
        dec1 = st.place_decoration("christmas_tree", "rendernfo", at=(90.0, 0.0, 0.0), solid=False)
        from vtoy.binutil import VStr
        dec1.object_name = VStr(str(dec0.object_name).encode() + b"\0")
        ed.save_problems_ui()                                     # the repeated names listed, with their buttons
        st.fix_duplicate_names(); ed.save_problems_ui()
        ed.module_kind_ui(dec0); ed._mk_idx = 1; ed.module_kind_ui(dec0)    # the module combo and its Change button
        st.selection = Selection("module", wrec, wrec.object_name)
        ed.weap["resp"] = True
        ed.win_weapons()                       # a weapon selected: the "comes back" options
        # collision editor: box corners and the points of a floor face
        bi = st.add_collision_box([0.0, 50.0, 0.0], [40.0, 50.0, 40.0])
        ed.tool, ed.col_sel = "collision", int(bi)
        ed._open_section = "Collision editing"; ed.sec_collision()
        st.add_floor_quad([0.0, 5.0, 0.0], 200.0, 200.0)
        ed.col_face = st.floor_faces_near([0.0, 5.0, 0.0], 30.0)[0][0]
        ed._open_section = "Collision editing"; ed.sec_collision(); ed.face_points_ui()
        from imgui_bundle import imgui as _im
        _im.is_any_item_active.return_value = False              # the number was let go
        ed._fp_pend = (0, [5.0, 5.0, 5.0]); ed.face_points_ui()
        assert ed.col_face is not None and abs(st.face_points(ed.col_face)[0][0] - 5.0) < 0.01
        ed.drag = dict(tool="colpt", idx=7, y=100.0, my0=0.0, p0=np.array([40.0, 100.0, 40.0]))
        ed.colpt_drag(np.array([60.0, 500.0, -60.0]), np.array([0.0, -1.0, 0.0]), 0.0)
        assert abs(st.collision_box_corners(bi)[7][0] - 60.0) < 0.1
        ed.tools_release(); ed.col_face = None
        ed._open_section = "Weather: rain, storm, snow, sandstorm (this map)"; ed.sec_climate()
        for kind in ("rain", "storm", "snow", "sand", ""):
            ed._wx_kind, ed._wx_view = kind, True
            ed._open_section = "Weather: rain, storm, snow, sandstorm (this map)"; ed.sec_climate()
            assert ed._wx_kind == kind and ed.weather_in_view() == {"storm": "rain"}.get(kind, kind)
        ed._wx_kind, ed._wx_rpic, ed._wx_rsnd, ed._wx_tsnd, ed._wx_thunder, ed._wx_amount = "storm", "heavy", "flood", "dry", 40, 30
        ed._wx_view = True; ed._open_section = "Weather: rain, storm, snow, sandstorm (this map)"; ed.sec_climate()
        assert ed.weather_in_view() == "drops"
        ed._wx_game_rain()                                       # the game's storm again, whole
        assert ed.weather_in_view() == "rain" and (ed._wx_rsnd, ed._wx_tsnd, ed._wx_thunder, ed._wx_rainvol, ed._wx_amount) == ("game", "game", 100, 100, 100)
        for on in (False, True):                                 # the tornado: with any weather, or with none
            ed._wx_tw = on; ed._wx_kind = "" if on else "snow"
            ed._wx_twist["force"], ed._wx_twist["looks"] = [1, 5] if on else [3], ["water", "snow"]
            ed._wx_twist["more"] = [30, 70] if on else [0, 0]
            ed._open_section = "Weather: rain, storm, snow, sandstorm (this map)"; ed.sec_climate()
        for kind in ("rain", "storm", "snow", "sand"):            # soft, normal, extreme: the whole weather that is ticked
            amounts = []
            for how in range(3):
                ed._wx_kind, ed._wx_tw, ed._wx_bolt = kind, False, False
                ed._wx_preset(how)
                assert ed._wx_tw is (how == 2) and ed._wx_bolt is (kind == "storm" and how > 0)
                amounts.append(ed._wx_amount)
            assert amounts == sorted(amounts) and ed._wx_twist["force"] == [1, 2, 3, 4, 5] and ed._wx_twist["merge"] == 75
            assert ed._wx_twist["looks"] == ([kind] if kind in ("snow", "sand") else ["earth", "gray", "water"]) and ed._wx_twist["siren"] == 0
        ed._wx_kind, ed._wx_tw, ed._wx_twist["siren"] = "", True, 8      # the tornado alone: how strong it is, and its siren as it was
        ed._wx_preset(0)
        assert ed._wx_tw and ed._wx_twist["force"] == [1, 2] and ed._wx_twist["siren"] == 8
        ed._open_section = "Weather: rain, storm, snow, sandstorm (this map)"; ed.sec_climate()
        ed.state.camera.pos = np.array([0.0, 800.0, 0.0])
        try:
            ed.tornado_try()
            ed.tornado_try(True)
        except ValueError as e:                                   # (no floor under that view)
            print("tornado:", e)
        ed._wx_twist["force"], ed._wx_twist["giant"] = [1], 0
        try:
            ed.tornado_try(False, True)
            some = ed._twist[0]
            for back in (4.0, 9.0, 12.0):                            # they meet, and one of them is left, stronger
                ed._twist[1] = __import__("time").time() - back
                ed._twist_draw(np.array([0.0, 800.0, 0.0]), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]))
            assert sorted(o.force for o in some) == [1, 2] and ed._twist[3] == 0
        except ValueError as e:
            print("two that meet:", e)
        ed._twist = None; ed._wx_tw = False
        ed._wx_view = False
        ed.show_walls = True                                      # Objects > Import ParedT.nfo (walls) from another map
        ed.win_walls()
        ed._iw.update(src=next(iter(st.maps_with_walls())), now=None)
        ed.win_walls()
        ed._iw.update(src=str(tmp_path / "nothing.scn"), now=None)
        ed.win_walls()
        assert ed._iw["now"] is None or ed._iw["now"][2]
        ed.show_walls = False
        ed.show_selftest = True
        ed.win_selftest()
        ed.show_expmany = True                                   # File > Export maps as .zip (without opening them)
        ed.win_expmany()
        ed._em_pick = {n: True for n in st.scene_names()[:2]}
        ed._em_dir = str(tmp_path / "zips")
        ed._em_job = {"f": 1.0, "what": "", "stop": False, "t": type("T", (), {"is_alive": lambda self: False})(),
                      "res": st.export_scene_zips(st.scene_names()[:2], str(tmp_path / "zips"))}
        ed.win_expmany()
        assert all(not r["error"] for r in ed._em_job["res"]), ed._em_job["res"]
        # map preview: objects moving with a .KEY - asked before the capture, hidden / posed / as placed
        st.set_module_key(wrec, "varios\\gramofono.KEY")
        ed.show_prev = True
        ed.cap_ask = True
        ed.request_capture("view")
        assert ed.cap_pending == "view" and ed.want_capture == ""
        ed.win_preview()
        model = str(wrec.parsed.model_name)
        ed.cap_choice = {model: 1}
        ed.cap_moment = 50.0
        ed.movers_choice_ui()
        old_skip = set(getattr(st, "skip_recs", set()) or set())
        ed.start_capture("view")
        assert ed.want_capture == "view" and id(wrec) in st.skip_recs and id(wrec) in ed._cap_posed
        after = ed.capture_movers_after(st.camera)
        assert after is not None
        after()
        ed.capture_movers_done()
        assert set(st.skip_recs) == old_skip and not ed._cap_posed
        ed.want_capture = ""
        ed.cap_choice = {model: 2}
        ed.start_capture("auto")
        assert id(wrec) in st.skip_recs and not ed._cap_posed and ed.capture_movers_after(st.camera) is None
        ed.capture_movers_done()
        ed.want_capture = ""
        ed.cap_ask = False
        ed.request_capture("view")
        assert ed.want_capture == "view"
        ed.want_capture = ""
        # ramps / stairs / planks: textured preview with their collision before they are made
        nb, nm = len(st.opt.collision_boxes), len(st.opt.meshes)
        ed.shp["kind"] = 0
        ed.shape_at = np.array([0.0, 0.0, 0.0])
        ed.sec_shapes()
        assert ed._piece_prev is not None and not ed._piece_prev["err"], ed._piece_prev
        ed.draw_piece_preview()
        ed.sol_tex = "tablones.tex"
        ed.sol_prev = True
        ed.sec_solid()
        pp = ed._piece_prev
        assert pp["geom"] is not None and (pp["boxes"] or pp["floors"]), pp
        ed.preview = None; ed.anim_rec = None
        ed.draw_piece_preview()
        assert ed._glp_piece is pp["geom"]
        assert len(st.opt.collision_boxes) == nb and len(st.opt.meshes) == nm      # nothing made by the preview
        ed._piece_prev["t"] = 0.0
        ed.draw_piece_preview()                   # panel closed: not drawn
        dec = st.place_decoration("christmas_tree", "rendernfo", at=(0.0, 0.0, 0.0), solid=False)
        st.selection = Selection("module", dec, dec.object_name)
        ed.ah["f_layers"] = True
        ed.fine_collision_ui()
        ed.fine_preview = st.fine_collision(10.0, 40, preview=True)
        ed.state_overlays_ok = True
        for _ in range(2):
            ed.gui()
        ed.fine_collision_ui()
        ed.start_selftest()
        for _ in range(600):
            if ed.selftest_job["res"] is not None:
                break
            time.sleep(0.05)
        assert ed.selftest_job["res"], ed.selftest_job["txt"]
        ed.last_hotkey = ("save", time.monotonic())
        ed.win_selftest()
        ed.sel_scene = st.scene_names()[0]
        ed.scenes_txt_buttons(st.scene_names())
        ed.map_mode_filter = "DM"
        assert ed.map_filter_names()
        ed.sec_map_preview()
        ed.show_autolight = True
        ed.alight["texel"] = 3
        ed.win_autolight()
        ed.start_autolight()
        for _ in range(1200):
            if ed.alight["job"]["done"]:
                break
            time.sleep(0.05)
        assert ed.alight["job"]["bake"] is not None, ed.alight["job"]["err"]
        ed.alight["art_spots"] = False
        ed.player_shadow_ui()
        ed.win_autolight()                       # applies it
        assert ed.alight["job"] is None
        ed.win_autolight()
        out = capsys.readouterr().out
        assert "Traceback" not in out, out[-3000:]


def test_freeze_tag_panel(capsys, monkeypatch, tmp_path):
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    with tempfile.TemporaryDirectory() as tmp:
        ed = _editor(tmp)
        import vtoy.app.editor_more as E
        done = []
        monkeypatch.setattr(ed.state, "make_freeze_dll", lambda on=True, **k: done.append((on, k)) or "ok", raising=False)
        monkeypatch.setattr(ed.state, "freeze_settings", lambda *a: {"thaw": 4.0, "auto": 0.0, "radius": 250, "no_death": True, "rounds": 4}, raising=False)
        monkeypatch.setattr(ed, "_header", lambda *a, **k: True)
        E.ui.imgui.combo.side_effect = lambda l, i, items, *a: (False, i)
        E.ui.imgui.input_int.side_effect = lambda l, v, *a: (False, v)
        E.ui.imgui.drag_float.side_effect = lambda l, v, *a: (False, v)
        E.ui.imgui.checkbox.side_effect = lambda l, v, *a: (False, v)
        E.imgui.button.side_effect = lambda t, *a: t.endswith("##ftgo")
        ed._ft_key = None                                        # (the panel may have been drawn already)
        ed.sec_freeze()
        assert done and done[0][0] is True and done[0][1]["thaw"] == 4.0 and done[0][1]["rounds"] == 4 and done[0][1]["ice0"] == "rojo" \
            and done[0][1]["ice1"] == "amarillo" and done[0][1]["no_death"] is True
        E.imgui.button.side_effect = lambda t, *a: t.endswith("##ftoff")
        ed.sec_freeze()
        assert done[-1] == (False, {})


def test_tutorial(capsys, monkeypatch, tmp_path):
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    with tempfile.TemporaryDirectory() as tmp:
        ed = _editor(tmp)
        from vtoy.app import tutorial as T
        im = T.imgui
        assert ed.show_tutorial is True and ed.tut_step == 0                    # the first time: it is there
        shown = []
        im.text_disabled.side_effect = lambda t, *a: shown.append(t)
        im.radio_button.return_value = False
        for i in range(len(T.STEPS)):                                           # every step, with the Next button
            assert ed.tut_step == i and ed.show_tutorial
            im.button.side_effect = lambda t, *a: t.startswith(("Next", "Finish"))
            ed.win_tutorial()
        assert ed.show_tutorial is False and not [t for t in shown if t.startswith("tutorial: ")], shown
        im.button.side_effect = lambda t, *a: False
        # ticking "Do not show it again": kept, and the next editor starts without it; Help opens it again
        im.checkbox.side_effect = lambda label, v, *a: (True, True) if label.startswith("Do not show") else (False, v)
        ed.open_tutorial()
        ed.win_tutorial()
        assert settings.load()["show_tutorial"] is False
        im.checkbox.side_effect = lambda label, v, *a: (False, v)
        ed.tutorial_init()
        assert ed.show_tutorial is False
        ed.open_tutorial(9)
        assert ed.show_tutorial and settings.load()["show_tutorial"] is False
        # every function opens
        for n, (act, _d) in T.BY_NAME.items():
            ed.tutorial_go(n)
            kind, _, arg = act.partition(":")
            if kind in ("sec", "dbg"):
                assert ed._open_section == arg
                ed._header(arg)
                assert ed._open_section is None and ed._lit_section[0] == arg
            elif kind == "win":
                assert getattr(ed, arg) is True, arg
                setattr(ed, arg, False)
            elif kind == "zip":
                assert ed.pending_popup == "export" and ed.export_path.endswith(".zip")
        # one this map does not have: told, and not left waiting
        ed.tutorial_go("Lights")
        for _ in range(8):
            ed.win_tutorial()
        assert ed._open_section is None and ed.tut_msg
        assert "Traceback" not in capsys.readouterr().out


def test_search(capsys, monkeypatch, tmp_path):
    from vtoy import language, settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    with tempfile.TemporaryDirectory() as tmp:
        ed = _editor(tmp)
        from vtoy.app import search as S
        st = ed.state
        try:
            language.set_language("es")
            assert ed.search("") == {} == ed.search("x") == ed.search("zzqqxx")
            # no accents nor capitals; what a thing is, not only its name; the English text too
            for q in ("botiquín", "BOTIQUIN", "health pack"):
                hits = ed.search(q)["In this map"]
                assert len(hits) == sum(r.clean_name.lower() == "mp_salud" for r in st.scene.modules)
            r = ed.search("puerta")
            assert {"Functions", "Options", "In this map", "Models", "Textures", "Animations"} <= set(r)
            assert ed.search("gamma")["Options"][0].note.startswith("Opciones de vista")
            assert any(h.note == "@undo" for h in ed.search("deshacer").get("Menus and keys", []))
            assert all("puerta" in S.plain(h.text) and "rejas" in h.text for h in ed.search("rejas puerta")["Textures"])   # every word
            assert len(ed.search("plaza")["Maps"]) == 3 or "mp_dm_plaza.scn" in [h.text for h in ed.search("plaza")["Maps"]]
            # "Reemplazar" has "plaza" inside: after what is called plaza
            assert list(ed.search("plaza"))[-1] == "Functions" and list(r)[0] == "Functions"
            # what a click does
            ed.search("puerta")["In this map"][0].run()
            assert st.selection.kind == "module" and st.selection.ref.clean_name.lower() == "mp_door"
            for g, kind in (("malla 0", "mesh"), ("prop 0", "prop"), ("luz 0", "light"), ("decal 0", "decal")):
                next(h for h in ed.search(g)["In this map"] if h.text == g).run()
                assert st.selection.kind == kind, g
            ed.search("taxi")["Models"][0].run()
            assert ed.model_sel.lower() == "nfos/taxi.nfo"
            ed.search("taxi")["Textures"][0].run()
            assert "taxi" in ed.tex_selected and st.fs.texture(ed.tex_selected) is not None
            ed.search("abrir_puerta")["Animations"][0].run()
            assert ed.key_sel.endswith("abrir_puerta.key") and ed._open_section.startswith("Animations")
            ed.search("gamma")["Options"][0].run()
            assert ed._open_section == "View options"
            played, loaded = [], []
            monkeypatch.setattr(ed, "play_sound", played.append)
            monkeypatch.setattr(ed, "load", loaded.append)
            ed.search("gota_agua")["Sounds"][0].run()
            assert played and "gota_agua" in played[0].lower()
            st.dirty_scene = st.dirty_map = False
            ed.search("mp_b_plaza")["Maps"][0].run()
            st.dirty_scene = True                                               # unsaved: asked first
            ed.search("mp_dmt_plaza")["Maps"][0].run()
            assert loaded == ["mp_b_plaza.scn"] and ed.pending_popup == "recentload"
            # every place of the index opens something that exists
            acts = {a for _n, (a, _d) in S.BY_NAME.items()}
            assert all(a in acts or a[:4] in ("menu", "wnd:") for a in S.options())
            # the window: drawn with each group, nothing broken
            shown = []
            S.imgui.text_disabled.side_effect = lambda t, *a: shown.append(t)
            S.imgui.get_content_region_avail.return_value.x = 400.0
            S.imgui.calc_text_size.return_value.x = 50.0
            S.imgui.input_text.side_effect = lambda label, v, *a: (False, v)
            ed.open_search()
            for ed.srch_group in range(len(S.GROUPS) + 1):
                ed.srch_q = "plaza"
                ed.win_search()
            assert ed.show_search and not [t for t in shown if str(t).startswith("search: ")], shown
        finally:
            language.set_language("en")
        assert "Traceback" not in capsys.readouterr().out


def test_the_modes_panels(capsys, monkeypatch, tmp_path):
    """Congelados and Carrera Armada: everything of theirs is drawn, changed and applied from the panel."""
    from vtoy import freezetag, gungame, settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    with tempfile.TemporaryDirectory() as tmp:
        ed = _editor(tmp)
        from vtoy.app import modes_ui as M, ui
        st = ed.state
        assert [w[0] for w in M.WORDS] and {w[0] for w in M.WORDS} == set(freezetag.MESSAGES) and {t[0] for t in M.TABLE} == set(freezetag.BOARD)
        assert all(bool(b) == (n in freezetag.BLANKS) for n, _w, b in M.WORDS)
        monkeypatch.setattr(ed, "_header", lambda *a: True)
        monkeypatch.setattr(ed, "ui_scale", lambda: 1.0, raising=False)
        for f in ("input_text", "drag_float", "input_int", "combo", "color_edit3", "checkbox"):
            monkeypatch.setattr(ui, f, lambda label, v, *a: (False, v))
        M.imgui.tree_node.side_effect = lambda *a: True
        M.imgui.begin_table.side_effect = lambda *a: True
        M.imgui.is_item_hovered.side_effect = lambda *a: False
        M.imgui.small_button.side_effect = lambda t, *a: False
        seen, press = [], [""]
        M.imgui.text_wrapped.side_effect = lambda t, *a: seen.append(t)
        M.imgui.button.side_effect = lambda t, *a: bool(press[0]) and t.endswith(press[0])

        def draw(fn, what=""):
            press[0] = what
            fn()
            press[0] = ""
        ed._ft_key = None
        draw(ed.sec_freeze)
        assert ed._ft["texts"]["title"] == "CONGELADOS" and ed._ft_rules_now()["texts"] == {}
        ed._ft["texts"].update(title="HIELO Ü", rescue="{2} libre", last="x" * 80)
        ed._ft["clock"] = 3.0
        del seen[:]
        draw(ed.sec_freeze)
        assert any("HIELO U" in t for t in seen) and any("80" in t for t in seen)          # what will not be as it is written
        ed._ft["texts"]["last"] = ""
        draw(ed.sec_freeze, "##ftkeep")
        asked = []
        monkeypatch.setattr(st, "make_freeze_dll", lambda on=True, **r: asked.append((on, r)) or "ok")
        draw(ed.sec_freeze, "##ftgo")
        assert asked[0][0] is True and asked[0][1]["clock"] == 3.0 and asked[0][1]["texts"] == {"title": "HIELO U", "rescue": "{2} libre", "last": ""}
        draw(ed.sec_freeze, "##ftusual")
        assert ed._ft_rules_now()["texts"] == {} and ed._ft["clock"] == 5.0
        draw(ed.sec_freeze, "##ftmine")
        assert ed._ft_rules_now() == asked[0][1]
        played = []
        monkeypatch.setattr(ed, "play_sound", played.append)
        ed._ft_listen("vtoy_hielo_cruje"); ed._ft_listen("no_such_sound")
        assert played == ["hqwavs/vtoy_hielo_cruje.ogg"]
        # several team deathmatch maps at once
        monkeypatch.setattr(st, "dmt_scenes", lambda: ["mp_dmt_a.scn", "mp_dmt_b.scn"])
        monkeypatch.setattr(st, "scene_names", lambda: ["mp_dmt_a.scn", "mp_dmt_b.scn", "mp_cont_b.scn"])
        monkeypatch.setattr(ui, "checkbox", lambda label, v, *a: (False, v))
        M.imgui.begin.side_effect = lambda *a: (True, True)
        conv = []
        monkeypatch.setattr(st, "convert_to_cont", lambda *a: conv.append(a) or [
            {"scene": "mp_dmt_a.scn", "new": "mp_cont_a.scn", "dll": "mp_FreezeTag.dll", "zip": "", "notes": ["x"], "error": ""}])
        packed = []
        monkeypatch.setattr(st, "repack", lambda p: packed.append(p))
        ed.show_tocont = True
        draw(ed.win_tocont, "##tcgo")
        assert not conv                                                                      # nothing ticked
        draw(ed.win_tocont, "##tcall")
        ed._tc["mine"] = True
        draw(ed.win_tocont, "##tcgo")
        ed._tc["job"]["t"].join(10)
        assert not packed
        ed._tc["pack"] = True
        ed._tc["pick"]["mp_dmt_a.scn"] = True
        draw(ed.win_tocont, "##tcgo")
        ed._tc["job"]["t"].join(10)
        assert packed == [ed.vpk_out] and ed._tc["job"]["packed"] == ""
        assert conv[0][0] == ["mp_dmt_a.scn"] and conv[0][1]["clock"] == 3.0 and conv[0][2:5] == (True, True, False)      # (b has one already)
        del seen[:]
        draw(ed.win_tocont)
        assert any("mp_cont_a.scn" in t for t in seen)
        # the weather of the panel on several maps at once
        monkeypatch.setattr(st, "scene_mode_codes", lambda: {"mp_dmt_a.scn": "DMT", "mp_dm_b.scn": "DM", "x.scn": ""})
        wx = []
        monkeypatch.setattr(st, "weather_many", lambda *a, **k: wx.append((a, k)) or [
            {"scene": "mp_dmt_a.scn", "new": "mp_dmt_a_clima.scn", "dll": "d.dll", "zip": "", "notes": ["n"], "error": ""}, {"scene": "q", "new": "", "dll": "", "zip": "", "notes": [], "error": "bad"}])
        ed.show_wxmany = True
        ed._wx_kind, ed._wx_tw, ed._wx_twist = "", False, None
        draw(ed.win_wxmany, "##wmall")
        draw(ed.win_wxmany, "##wmgo")
        assert not wx                                                                        # no weather ticked: nothing to put on a copy
        ed._wx_kind, ed._wx_bolts, ed._wx_splash = "storm", None, False
        ed._wx_preset(2)
        ed._wm["pack"] = False
        ed._wm["pick"] = {"mp_dmt_a.scn": True}
        draw(ed.win_wxmany, "##wmgo")
        ed._wm["job"]["t"].join(10)
        (names, args, kw), o = wx[0]
        assert names == ["mp_dmt_a.scn"] and args[:2] == (True, True) and kw["tornado"]["giant"] == 10 and kw["bolts"]["near"] == 50 and o["sky"] == "storm" and o["copies"]
        assert kw["tornado"] is not ed._wx_twist and o["suffix"] == "_clima"
        del seen[:]
        draw(ed.win_wxmany)
        assert any("mp_dmt_a_clima.scn" in t for t in seen) and any("bad" in t for t in seen)
        # the ways for the bots: the ones without a file, one map, the ones that are a copy
        monkeypatch.setattr(st, "bot_groups", lambda: {"DM_A": ["mp_dm_a.scn"], "B_C": ["mp_b_c.scn"], "CONT_A": ["mp_cont_a.scn"]})
        monkeypatch.setattr(st, "bot_status", lambda g=None: {"DM_A": "", "B_C": "none", "CONT_A": "other"})
        made = []
        monkeypatch.setattr(st, "make_bot_ways", lambda *a: made.append(a) or [
            {"key": "B_C", "error": "", "nodes": 7, "edges": 9, "recorded": 2, "notes": ["careful"]}, {"key": "X", "error": "bad"}])
        ed.show_bots = True
        draw(ed.win_bots, "##bwgo")
        assert not made
        for b, want, keep in (("##bwmiss", ["B_C"], False), ("##bwother", ["CONT_A"], True), ("##bwall", ["B_C", "CONT_A", "DM_A"], True)):
            draw(ed.win_bots, b)
            draw(ed.win_bots, "##bwgo")
            ed._bw["job"]["t"].join(10)
            assert made[-1][0] == want and made[-1][2] is keep and made[-1][4] is False
        del seen[:]
        draw(ed.win_bots)
        assert any("B_C.txt" in t and "7" in t for t in seen) and any("careful" in t for t in seen) and any("bad" in t for t in seen)
        # the check before playing
        res = {"looked": 3, "general": [{"kind": "vpk", "level": "warning", "msg": "7 changes"}, {"kind": "freeze", "level": "warning", "msg": "old one"}],
               "copies": [{"where": "game", "name": "mp_FreezeTag.dll", "version": 3, "state": "old"}],
               "maps": [{"scene": "mp_dm_a.scn", "rows": [{"kind": "dll", "level": "error", "msg": "no DLL"}, {"kind": "bots", "level": "warning", "msg": "no bots"}]},
                        {"scene": "mp_b_c.scn", "rows": [{"kind": "menu", "level": "info", "msg": "not listed"}]}]}
        looked, did, skips = [], [], []
        monkeypatch.setattr(st, "play_check", lambda *a: looked.append(a) or res)
        monkeypatch.setattr(st, "update_freeze_copies", lambda: did.append("freeze") or "ok")
        monkeypatch.setattr(st, "check_skip", lambda n, on: skips.append((n, on)))
        ed.show_check = True

        def wait():
            ed._ck["job"]["t"].join(10)
        draw(ed.win_check)
        wait()
        del seen[:]
        draw(ed.win_check)
        assert len(looked) == 1 and all(any(w in t for t in seen) for w in ("7 changes", "old one", "no DLL", "no bots", "not listed"))
        ed.show_bots = False
        draw(ed.win_check, "##ckbots")
        assert ed.show_bots and len(looked) == 1
        for b, n in (("##ckfreeze", 2), ("##ckpack", 3), ("##ckgo", 4)):
            draw(ed.win_check, b)
            wait()
            assert len(looked) == n
        assert did == ["freeze"] and len(packed) == 2
        # "save, pack and play" with something missing: it does not start until told to
        started = []
        monkeypatch.setattr(ed, "save_scene_checked", lambda: True)
        monkeypatch.setattr(st, "launch_game", lambda *a: started.append(a) or "started")
        monkeypatch.setattr(st, "check_to_play", lambda n: ["x.dll is missing"])
        n0 = len(packed)
        ed.play_in_game()
        del seen[:]
        draw(ed.win_play_stop)
        assert not started and len(packed) == n0 and any("x.dll" in t for t in seen)
        draw(ed.win_play_stop, "##psgo")
        assert len(started) == 1 and len(packed) == n0 + 1 and not ed.play_stop
        ed.play_in_game()
        draw(ed.win_play_stop, "##psno")
        assert not ed.play_stop and len(started) == 1
        monkeypatch.setattr(st, "check_to_play", lambda n: [])
        ed.play_in_game()
        assert len(started) == 2
        # the gun game
        draw(ed.sec_gun)
        monkeypatch.setattr(st, "game_mode", lambda: "CA")
        monkeypatch.setattr(st, "gun_levels", lambda: (list(gungame.STOCK), ""))
        monkeypatch.setattr(st, "gun_settings", lambda: None)
        ed._gg_key = None
        draw(ed.sec_gun)
        assert ed._gg == {"levels": [list(x) for x in gungame.STOCK], "title": gungame.TITLE}
        M.imgui.small_button.side_effect = lambda t, *a: t.endswith("##ggu1")               # the second level up
        draw(ed.sec_gun)
        M.imgui.small_button.side_effect = lambda t, *a: False
        assert [r[0] for r in ed._gg["levels"][:2]] == [7, 5]
        monkeypatch.setattr(ui, "combo", lambda label, v, items, *a: (True, gungame.WEAPONS.index(6)) if label == "##ggw0" else (False, v))
        draw(ed.sec_gun)
        monkeypatch.setattr(ui, "combo", lambda label, v, *a: (False, v))
        assert ed._gg["levels"][0] == [6, 4, 210]                                            # with the rounds an uzi usually has
        got = []
        monkeypatch.setattr(st, "make_gun_dll", lambda lv, title: got.append((lv, title)) or "ok")
        ed._gg["levels"][3] = [gungame.KNIFE, 5, 0]
        draw(ed.sec_gun, "##gggo")
        assert not got                                                                       # a knife there: it cannot be applied
        ed._gg["levels"][3] = [8, 1, 20]
        draw(ed.sec_gun, "##gggo")
        assert got[0][1] == gungame.TITLE and got[0][0][0] == (6, 4, 210) and got[0][0][3] == (8, 1, 20)
        assert "Traceback" not in capsys.readouterr().out


def test_standard_dlls_panel(capsys, monkeypatch, tmp_path):
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    with tempfile.TemporaryDirectory() as tmp:
        ed = _editor(tmp)
        import vtoy.app.editor_plus7 as E
        row = lambda n, s, saved=True, why="": {"where": "game", "name": n, "state": s, "why": why, "saved": saved}      # noqa: E731
        rows = [row("mp_deathMatch.dll", "ok"), row("mp_deathMatchTeam.dll", "changed", why="it plays Congelados"),
                row("mp_CaptureTheFlag.dll", "missing"), row("mp_FreezeTag.dll", "missing"), row("mp_x.dll", "bad", False)]
        done, texts = [], []
        monkeypatch.setattr(ed.state, "std_dlls_status", lambda: rows, raising=False)
        monkeypatch.setattr(ed.state, "restore_standard_dlls", lambda r=None: done.append(r) or "ok", raising=False)
        monkeypatch.setattr(ed.state, "save_standard_dlls", lambda replace=False: done.append(replace) or "ok", raising=False)
        E.imgui.tree_node.side_effect = lambda *a: True
        E.imgui.text_colored.side_effect = lambda c, t: texts.append(t)
        E.imgui.small_button.side_effect = lambda t, *a: False
        E.imgui.button.side_effect = lambda t, *a: "(2)" in t                   # Restore all: not the missing mp_FreezeTag.dll
        ed._std_rows = None                                      # (the panel may have been drawn already)
        ed.std_dlls_ui()
        assert done == [None] and len(texts) == 5
        E.imgui.button.side_effect = lambda t, *a: False
        E.imgui.small_button.side_effect = lambda t, *a: t.endswith("##stddll3")
        ed.std_dlls_ui()
        assert done[1:] == [[rows[3]]]
        assert "Traceback" not in capsys.readouterr().out


def test_listening_to_the_snow(monkeypatch, tmp_path):
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    with tempfile.TemporaryDirectory() as tmp:
        ed = _editor(tmp)
        import vtoy.app.editor_more as E
        heard = []

        class Fake:
            playing, loop = "", True

            def play(self, path, loop=True):
                heard.append((os.path.isfile(path), loop)); self.playing = path; return ""

            def stop(self):
                self.playing = ""
        ed.audio = Fake()
        E.imgui.slider_int.side_effect = lambda l, v, *a: (False, v)
        E.imgui.is_item_active.side_effect = lambda: False
        E.ui.imgui.combo.side_effect = lambda l, i, items, *a: (False, i)
        ed._wx_ssnd, ed._wx_svol = "gusts", 30
        E.imgui.button.side_effect = lambda t, *a: t.endswith("##wxsnow")
        ed.snow_sound_ui()
        assert heard == [(True, True)] and ed.snd_name == "wxsnow"
        E.imgui.button.side_effect = lambda t, *a: False
        ed.snow_sound_ui(); assert len(heard) == 1
        ed._wx_svol = 60
        ed.snow_sound_ui(); assert len(heard) == 2                     # another volume: heard at once
        ed._wx_ssnd = "none"
        ed.snow_sound_ui(); assert not ed.audio.playing
