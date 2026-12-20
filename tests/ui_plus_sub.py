"""Run by test_batch20.test_new_windows_draw in a process of its own (imgui / GL mocked)."""
import os
import tempfile
import time

import numpy as np
import pytest
import _path

F = np.array([1.0, 1.0, -1.0])
pytestmark = pytest.mark.skipif(os.environ.get("VTOY_UI_SUB") != "1", reason="run from test_batch20")


def _spawn(st):
    rec = next(r for r in st.scene.modules if r.clean_name.lower() == "mp_cstartpoint")
    return rec, np.array(rec.parsed.position, np.float64)


def test_windows(capsys):
    """The test shot, the radar (view and corner), the undo history and the texture picker drawn with imgui mocked."""
    from test_editor_smoke import install_mocks
    from test_state import make_game_copy
    install_mocks()
    from vtoy.app.editor import Editor
    with tempfile.TemporaryDirectory() as tmp:
        root = make_game_copy(tmp)
        ed = Editor(root, "mp_do_garaje.scn", os.path.join(tmp, "out.vpk"))
        ed.quit_ok = True
        ed.run()
        st = ed.state
        _, sp = _spawn(st)
        ed.shot = st.test_shot((sp + [0, 150, 0]) * F, np.array([1.0, 0.0, 0.0]))
        ed.show_undo_hist, ed.tp_open, ed.tool = True, True, "shoot"
        ed.opts["radar"] = True
        ed.tp_set = lambda v: setattr(ed, "_picked", v)
        capsys.readouterr()
        for _ in range(2):
            ed.gui()
            ed.tools_draw3d()
            ed.tools_overlay()
        out = capsys.readouterr().out
        for bad in ("radar:", "map tools view:", "Traceback"):
            assert bad not in out, out[-3000:]
        assert getattr(ed, "_picked", "").lower().endswith(".tex")       # the mock clicks: a texture was chosen
        ed.group_extra(); ed.pieces_extra(); ed.sec_radar(); ed.sec_shot(); ed.win_undo_history()
        st.add_shape("box", None, sp + [900.0, 0, 0], 0.0, "tablones.tex", 128.0, False)
        st.bake()
        ed.snap_edges = True
        assert ed.live_snap(np.array([10.0, 0.0, 0.0])).shape == (3,)


def test_update_notice_whats_new(capsys):
    """The notice of a newer version with its 'What's new' drawn (imgui mocked)."""
    import types
    from test_editor_smoke import install_mocks
    from test_state import make_game_copy
    install_mocks()
    from vtoy.app.editor import Editor
    with tempfile.TemporaryDirectory() as tmp:
        root = make_game_copy(tmp)
        ed = Editor(root, "mp_dm_plaza.scn", os.path.join(tmp, "out.vpk"))
        ed.quit_ok = True
        ed.run()
        rel = {"tag": "v9.0.0", "name": "v9.0.0", "date": "2026-11-28", "page": "https://github.com/x/y", "notes": "- a",
               "changes": [("v9.0.0", "2026-11-28", "- Arreglada colisiones\n- Objetos nuevos"), ("v8.9", "", "- otra")]}
        ed._upd = types.SimpleNamespace(state="newer", release=rel)
        ed._upd_shown, ed._upd_manual, ed._upd_dl = False, False, None
        ed.update_popup()
        ed._upd.release = {k: v for k, v in rel.items() if k != "changes"}  # an older checker's release
        ed.update_popup()
        import vtoy.app.editor as E
        texts = " ".join(str(c) for c in E.imgui.text_wrapped.call_args_list)
        assert "Arreglada colisiones" in texts and "- a" in texts


def test_video_isolate_cut_sight_terrain(capsys):
    """The new panels of batch 26 drawn (imgui mocked), a GIF made from a camera path, keys I / K."""
    from test_editor_smoke import install_mocks
    from test_state import make_game_copy
    install_mocks()
    from vtoy.app.editor import Editor
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["VTOY_AUTOSAVE_DIR"] = os.path.join(tmp, "as")
        root = make_game_copy(tmp)
        ed = Editor(root, "mp_do_garaje.scn", os.path.join(tmp, "out.vpk"))
        ed.quit_ok = True
        ed.run()
        st = ed.state
        st.game_dir = tmp
        ed.cam_keys = [(np.array([0.0, 500, 0]), 0.0, 0.0), (np.array([800.0, 600, 300]), 90.0, -10.0)]
        ed.vid_secs, ed.vid_fps, ed.vid_size = 1.0, 0, 0
        cnt = [0]

        def frame(cam, sc, opt, w, h, **kw):                                  # a different picture each time
            cnt[0] += 1
            img = np.full((h, w, 4), 40, np.uint8)
            img[:, : (cnt[0] * 37) % w, 0] = 220
            return img
        ed.gl.capture_wh = frame
        ed.win_w, ed.win_h = 1280, 720
        ed.start_video("GIF")
        n = ed.vid_job["n"]
        for _ in range(n):
            ed.video_tick()
        for _ in range(100):
            if ed.vid_job["state"] in ("done", "error"):
                break
            time.sleep(0.1)
        assert ed.vid_job["state"] == "done", ed.vid_job
        from PIL import Image
        im = Image.open(ed._vid_last)
        assert im.size == (640, 360) and im.n_frames == n
        ed.vid_job = None
        ed.sight = st.spawn_sightlines()
        ed.opts["cut"], ed.opts["cut_y"] = True, 300.0
        ed.shp["kind"] = [k for k, _ in ed.SHAPE_LIST].index("terrain")
        capsys.readouterr()
        for _ in range(2):
            ed.gui()
            ed.tools_draw3d()
            ed.tools_overlay()
        ed.sec_sight(); ed.sec_video(); ed.view_extra(); ed.terrain_controls(ed.shp)
        out = capsys.readouterr().out
        for bad in ("map tools view:", "Traceback", "video:"):
            assert bad not in out, out[-3000:]
        from vtoy.app.state import Selection
        st.selection = Selection("mesh", st.opt.meshes[0], "")
        ed.do_isolate()
        assert st.isolating()
        ed.do_isolate()
        assert not st.isolating()
        ed.toggle_cut()
        assert not ed.opts["cut"]


def test_rotation_steps_grid_views_preview(capsys):
    """Rotation in steps, the grid drawn, Ctrl+number views, the replace panel, the export sheet fields and the map
    preview made after the first save of a map that has none."""
    from test_editor_smoke import install_mocks
    from test_state import make_game_copy
    install_mocks()
    from vtoy.app.editor import Editor
    from vtoy.app.state import Selection
    with tempfile.TemporaryDirectory() as tmp:
        root = make_game_copy(tmp)
        ed = Editor(root, "mp_dm_plaza.scn", os.path.join(tmp, "out.vpk"))
        ed.quit_ok = True
        ed.run()
        st = ed.state
        ed.rot_snap = 15.0
        ed.tools_drag = lambda mx, my: False                                # (the map tools' own drags: none here)
        ed.drag = {"tool": "rotate", "axis": "Y"}
        ed.pend_rot[:] = 0
        for _ in range(5):
            ed.tool_drag(None, None, 0, 0, 7.0, 0.0)                       # 5 x 3.5 degrees = 17.5 -> 15
        assert ed.pend_rot[1] == pytest.approx(15.0)
        ed.tool_drag(None, None, 0, 0, 30.0, 0.0)                          # 32.5 -> 30
        assert ed.pend_rot[1] == pytest.approx(30.0)
        ed.drag = None
        ed.pend_rot[:] = 0
        ed.opts["grid"] = True
        ed._grid_c = np.array([0.0, 100.0, 0.0]); ed._grid_n = 99
        ed.view_key(0, True)
        ed.view_key(0, False)
        ed.state.selection = Selection("prop", st.opt.props[0], "") if st.opt.props else None
        capsys.readouterr()
        for _ in range(2):
            ed.gui(); ed.tools_draw3d()
        ed.sec_views(); ed.sec_replace(); ed.snap_extra(); ed.export_info_fields()
        out = capsys.readouterr().out
        for bad in ("map tools view:", "Traceback"):
            assert bad not in out, out[-3000:]
        assert ed.export_info()["version"] == "1.0"
        had = st.fs.find(f"texs/{st.preview_name()}.tex")
        if had:                                                            # (a copy of the game: as a new map, without one)
            os.remove(had)
            st.fs.rescan()
        assert st.fs.find(f"texs/{st.preview_name()}.tex") is None
        st.dirty_scene = True
        ed.save_scene_checked()
        assert ed.want_capture == "auto" and ed._auto_prev
        ed.auto_preview_done(np.full((256, 256, 4), 90, np.uint8))
        assert st.fs.find(f"texs/{st.preview_name()}.tex") is not None and not ed._auto_prev
        ed.want_capture = ""
        ed.save_scene_checked()                                            # it has one now: not again
        assert ed.want_capture == ""


def test_holes_texture_ortho_notes_recent(capsys):
    """Batch 28 panels drawn (imgui mocked)."""
    from test_editor_smoke import install_mocks
    from test_state import make_game_copy
    install_mocks()
    from vtoy.app.editor import Editor
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["VTOY_AUTOSAVE_DIR"] = os.path.join(tmp, "as")
        root = make_game_copy(tmp)
        ed = Editor(root, "mp_do_garaje.scn", os.path.join(tmp, "out.vpk"))
        ed.quit_ok = True
        ed.run()
        st = ed.state
        rec = next(r for r in st.scene.modules if r.clean_name.lower() == "mp_cstartpoint")
        sp = np.array(rec.parsed.position, np.float64)
        cam = st.camera
        cam.pos = (sp + [0, 150, 0]) * F
        cam.yaw, cam.pitch = 0.0, -89.0
        ed.hole_aim = st.surface_at(np.asarray(cam.pos), np.asarray(cam.front))
        assert ed.hole_aim is not None
        st.add_note("revisar", sp)
        ed.set_ortho("top")
        assert cam.ortho == "top"
        capsys.readouterr()
        for _ in range(2):
            ed.gui()
            ed.tools_draw3d()
            ed.tools_overlay()
        ed.sec_holes(); ed.sec_notes(); ed.texture_align_ui(); ed.recent_menu(); ed.ui_scale_settings()
        out = capsys.readouterr().out
        for bad in ("map tools view:", "Traceback", "radar:"):
            assert bad not in out, out[-3000:]
        ed.set_ortho(None)
        assert not cam.ortho
        args = ed._hole_args()
        assert args["mode"] == "through" and args["w"] == 120.0
        ed.hole["mode"] = 1
        assert "pit" in st.cut_hole(**ed._hole_args())


def test_sceneslist_checkall(capsys):
    """Batch 29 panels drawn (imgui mocked): scenes.txt, the zip install question, check every map."""
    from test_editor_smoke import install_mocks
    from test_state import make_game_copy
    install_mocks()
    from vtoy.app.editor import Editor
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["VTOY_AUTOSAVE_DIR"] = os.path.join(tmp, "as")
        root = make_game_copy(tmp)
        ed = Editor(root, "mp_do_garaje.scn", os.path.join(tmp, "out.vpk"))
        ed.quit_ok = True
        ed.run()
        st = ed.state
        st.game_dir = os.path.join(tmp, "gd")
        os.makedirs(st.game_dir)
        with open(os.path.join(st.game_dir, "scenes.txt"), "w") as f:
            f.write("DM DM_ALMACEN MP_DM_ALMACEN\n\nDM DM_NADA MP_DM_NADA\n")
        ed.sl = None
        from vtoy import settings as _s
        _s.set("auto_scenes_txt", False)              # asked (since 1.0.40 it is added by itself unless this is off)
        st.last_installed_scenes = ["mp_do_garaje.scn"]
        ed.after_install()
        assert ed._inst_scenes == ["mp_do_garaje.scn"] and ed.pending_popup == "addscenes"
        _s.set("auto_scenes_txt", True)
        ed.pending_popup = None
        st.last_installed_scenes = ["mp_do_garaje.scn"]
        ed.after_install()                             # added by itself: no question
        assert ed.pending_popup is None and st.in_scenes_list("mp_do_garaje.scn")
        ed.pending_popup = "addscenes"
        st.check_all_maps = lambda progress=None, stop=None: [{"scene": "mp_dm_almacen.scn", "errors": 1, "warnings": 0,
                                                              "msgs": ["x"], "listed": True, "seconds": 0.1}]
        ed.allchk_res = st.check_all_maps()
        capsys.readouterr()
        for _ in range(2):
            ed.gui()
        ed.sec_sceneslist(); ed.sec_checkall(); ed.install_popup()
        out = capsys.readouterr().out
        assert "Traceback" not in out, out[-3000:]
        assert ed.sl is not None and ed.sl["exists"]
        assert any("MP_DM_NADA" in p["msg"] for p in ed.sl_problems)


def test_floorholes_crosshair_hole_moves(capsys, monkeypatch, tmp_path):
    """Batch 30 panels drawn (imgui mocked): holes one falls into, moving a hole, textures of holes, the crosshair."""
    from test_editor_smoke import install_mocks
    from test_state import make_game_copy
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    install_mocks()
    from vtoy.app.editor import Editor
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["VTOY_AUTOSAVE_DIR"] = os.path.join(tmp, "as")
        root = make_game_copy(tmp)
        ed = Editor(root, "mp_do_garaje.scn", os.path.join(tmp, "out.vpk"))
        ed.quit_ok = True
        ed.run()
        st = ed.state
        assert ed.opts["cull"] is False                               # back-face culling: off by default
        rec = next(r for r in st.scene.modules if r.clean_name.lower() == "mp_cstartpoint")
        sp = np.array(rec.parsed.position, np.float64)
        cam = st.camera
        cam.pos = (sp + [0, 150, 0]) * F
        cam.yaw, cam.pitch = 0.0, -89.0
        ed.hole_aim = st.surface_at(np.asarray(cam.pos), np.asarray(cam.front))
        p = ed.hole_aim["point"]
        st.cut_hole(p, ed.hole_aim["normal"], "rect", 200, 160, "pit", 150, texture="tablones.tex", collision=False)
        ed.fh = st.find_floor_holes()
        ed.fh_tick = {h["n"]: True for h in ed.fh}
        assert ed.fh
        ed.opts["crosshair"] = True
        ed.hole["ox"], ed.hole["oz"], ed.hole["shape"], ed.hole["mode"] = 40.0, -30.0, 2, 2
        ed._hole_aim_seen = ed.hole_aim
        capsys.readouterr()
        for _ in range(2):
            ed.gui()
            ed.tools_draw3d()
            ed.tools_overlay()
        ed.sec_holes(); ed.sec_floorholes(); ed.view_menu_more(); ed.crosshair_overlay()
        out = capsys.readouterr().out
        for bad in ("map tools view:", "Traceback", "radar:"):
            assert bad not in out, out[-3000:]
        args = ed._hole_args()
        assert args["mode"] == "fall" and args["shape"] == "arch"
        assert np.allclose(args["point"][[0, 2]], p[[0, 2]] + [40.0, -30.0])
        assert ed.crosshair_target() is not None
        assert any(d["tex"].lower() == "tablones.tex" for d in st.hole_texture_suggestions())
