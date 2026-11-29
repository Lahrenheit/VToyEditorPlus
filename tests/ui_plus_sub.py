"""Run by test_batch20.test_new_windows_draw in a process of its own (imgui / GL mocked)."""
import os
import tempfile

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
               "changes": [("v9.0.0", "2026-11-28", "• Arreglada colisiones\n• Objetos nuevos"), ("v8.9", "", "• otra")]}
        ed._upd = types.SimpleNamespace(state="newer", release=rel)
        ed._upd_shown, ed._upd_manual, ed._upd_dl = False, False, None
        ed.update_popup()
        ed._upd.release = {k: v for k, v in rel.items() if k != "changes"}  # an older checker's release
        ed.update_popup()
        import vtoy.app.editor as E
        texts = " ".join(str(c) for c in E.imgui.text_wrapped.call_args_list)
        assert "Arreglada colisiones" in texts and "• a" in texts
