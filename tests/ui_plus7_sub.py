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
        ed._open_section = "Weather: rain / storm (this map)"; ed.sec_climate()
        ed._wx_snow = True
        ed._open_section = "Weather: rain / storm (this map)"; ed.sec_climate()
        ed.show_selftest = True
        ed.win_selftest()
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
