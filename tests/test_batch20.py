"""Batch 20: test shot, deeper map check, copies round a circle, snapping to edges, pieces keep their boxes' turn and are
shared as files, undo history, texture list, DO radar, handrails on shapes."""
import os
import tempfile

import numpy as np
import pytest
import _path

from vtoy import crop, meshbox, regioncopy, shapes
from vtoy.app import state_plus

F = np.array([1.0, 1.0, -1.0])


def _st(tmp, scene="mp_b_loveboat.scn"):
    from test_batch7 import _st as st7
    return st7(tmp, scene)


def _spawn(st):
    rec = next(r for r in st.scene.modules if r.clean_name.lower() == "mp_cstartpoint")
    return rec, np.array(rec.parsed.position, np.float64)


def test_ray_obbs_turned_box():
    """The shot uses the boxes as the game turns them (about the vertical), not their bounding boxes."""
    a = np.radians(45.0)
    ax = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    b = [(np.array([0.0, 0.0, 0.0]), np.array([100.0, 50.0, 5.0]), ax)]
    t = state_plus._ray_obbs(np.array([-500.0, 0.0, 0.0]), np.array([1.0, 0.0, 0.0]), b)
    assert t[0] == pytest.approx(500.0 - 5.0 * np.sqrt(2), abs=0.5)        # the thin side, crossed at 45 degrees
    t = state_plus._ray_obbs(np.array([-500.0, 0.0, 50.0]), np.array([1.0, 0.0, 0.0]), b)
    assert np.isfinite(t[0])
    d = np.array([1.0, 0.0, 1.0]) / np.sqrt(2)                              # along the box, 49 cm beside it: through
    t = state_plus._ray_obbs(np.array([-500.0, 0.0, -430.0]), d, b)         # its bounding box, but missing it
    assert not np.isfinite(t[0])


def test_shot_finds_an_invisible_wall():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        _, sp = _spawn(st)
        before = st.test_shot((sp + [0, 150, 0]) * F, np.array([1.0, 0.0, 0.0]))
        regioncopy.add_box(st.opt, sp + [400.0, 150.0, 0.0], np.array([10.0, 80.0, 80.0]))
        r = st.test_shot((sp + [0, 150, 0]) * F, np.array([1.0, 0.0, 0.0]))
        assert r["box"] is not None and r["box"][0] == pytest.approx(390.0, abs=1.0)
        if before["visible"] is None or before["visible"][0] > 420:
            assert r["verdict"] == "invisible_box" and "INVISIBLE" in r["msg"]
        down = st.test_shot((sp + [0, 150, 0]) * F, np.array([0.0, -1.0, 0.0]))
        assert down["verdict"] in ("ok", "no_collision", "invisible_hm", "invisible_box")
        assert down["hm"] is not None or down["box"] is not None or down["visible"] is not None


def test_check_finds_a_stuck_start_point_and_uneven_teams():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_do_garaje.scn")
        rec, sp = _spawn(st)
        regioncopy.add_box(st.opt, sp + [0.0, 90.0, 0.0], np.array([60.0, 120.0, 60.0]))
        res = st.validate_map()
        assert any(r["level"] == "error" and "stuck" in r["msg"] for r in res)
        st.scene.modules.remove(rec)
        res = st.validate_map()
        assert any("different number of start points" in r["msg"] for r in res)
        deep = st.export_check()
        assert all(r["level"] in ("error", "warning", "info", "ok") for r in deep)
        assert not any(r["level"] == "warning" and "no collision" in r["msg"] for r in deep)   # only hints


def test_ring_copies():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        _, sp = _spawn(st)
        st.add_shape("box", (100, 100, 100), sp + [1000.0, 0.0, 0.0], 0.0, "tablones.tex", 128.0, True)
        n0, b0 = len(st.opt.meshes), len(crop.read_block(st.opt).boxes)
        msg = st.ring_copy(3, sp, 360.0, True)
        assert "3 copies" in msg and len(st.opt.meshes) == n0 + 3
        assert len(crop.read_block(st.opt).boxes) > b0                       # their collision came along
        cs = [np.asarray(st._mesh_centre(m)) for m in st.opt.meshes[-3:]]
        for c in cs:
            assert np.hypot(*(c - sp)[[0, 2]]) == pytest.approx(1000.0, abs=5.0)
        st.undo()
        assert len(st.opt.meshes) == n0


def test_snap_to_edges():
    from vtoy.app.state import Selection
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        _, sp = _spawn(st)
        a = sp + [3000.0, 500.0, 0.0]
        st.add_shape("box", (200, 200, 200), a, 0.0, "tablones.tex", 128.0, False)
        st.add_shape("box", (200, 200, 200), a + [215.0, 0.0, 7.0], 0.0, "tablones.tex", 128.0, False)
        st.bake()
        sel = st.selection
        p = st.position_of(sel)
        q = st.snap_to_edges(sel, p, 20.0)
        assert q[0] - p[0] == pytest.approx(-15.0, abs=0.5)                  # side to side
        assert q[2] - p[2] == pytest.approx(-7.0, abs=0.5)                   # flush in z
        far = st.snap_to_edges(sel, p + [500.0, 0, 0], 20.0)
        assert far == pytest.approx(p + [500.0, 0, 0])


def test_piece_keeps_turned_boxes_and_travels_as_a_file():
    from vtoy.app.state import Selection
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["VTOY_PREFAB_DIR"] = os.path.join(tmp, "pieces")
        st = _st(tmp)
        try:
            st.prefab_dir = lambda: os.makedirs(os.path.join(tmp, "pieces"), exist_ok=True) or os.path.join(tmp, "pieces")
            _, sp = _spawn(st)
            st.add_shape("tube", None, sp + [2000.0, 0.0, 0.0], 0.0, "tablones.tex", 128.0, True)
            st.bake()
            st.save_prefab("tubo")
            n0 = len(crop.read_block(st.opt).boxes)
            st.place_prefab("tubo", sp + [4000.0, 0.0, 0.0], 30.0)
            new = meshbox.map_boxes(st.opt)[n0:]
            assert len(new) == 16
            ref = shapes.boxes("tube", shapes.DEFAULT_SIZE["tube"], [0, 0, 0], 30.0, 16, 8, 20.0)
            got = sorted(round(float(np.degrees(np.arctan2(b[2][0][2], b[2][0][0]))) % 180) for b in new)
            want = sorted(round(float(np.degrees(np.arctan2(b[2][0][2], b[2][0][0]))) % 180) for b in ref)
            assert got == want
            out = os.path.join(tmp, "share.vtpf")
            st.export_prefab("tubo", out)
            st.delete_prefab("tubo")
            assert "tubo" not in st.prefab_names()
            st.import_prefab(out)
            assert "share" in st.prefab_names() and "16 boxes" in st.prefab_info("share")
            bad = os.path.join(tmp, "bad.vtpf")
            import pickle
            with open(bad, "wb") as f:
                pickle.dump({"x": 1}, f)
            with pytest.raises(Exception):
                st.import_prefab(bad)
        finally:
            os.environ.pop("VTOY_PREFAB_DIR", None)


def test_undo_history():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        _, sp = _spawn(st)
        import time
        for k in range(3):
            st.add_shape("box", None, sp + [1000.0 + 300 * k, 0, 0], 0.0, "tablones.tex", 128.0, False)
            time.sleep(0.75)                        # the same step twice in a row, quickly, is one (a drag)
        undo, redo = st.undo_history()
        assert [u[0] for u in undo][-3:] == ["add shape"] * 3 and all(u[1] for u in undo[-3:]) and not redo
        n = len(st.opt.meshes)
        st.undo_to(len(undo) - 3)
        assert len(st.opt.meshes) == n - 3
        undo, redo = st.undo_history()
        assert len(redo) == 3
        st.redo_n(2)
        assert len(st.opt.meshes) == n - 1


def test_texture_list():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        names = st.all_textures()
        assert "tablones.tex" in [n.lower() for n in names] and len(names) > 100
        assert all(n.lower().endswith(".tex") and "/" not in n for n in names)


def test_do_radar():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_do_garaje.scn")
        plan = st.radar_plan()
        assert plan["zones"] and plan["spawns"]
        name, zp = plan["zones"][0]
        assert st.radar_target(zp + [100.0, 0, 0])[0] == name
        assert all(s[3] == name for s in plan["spawns"])               # one zone: everybody's radar points at it


@pytest.mark.parametrize("k", shapes.RAIL_KINDS)
def test_handrails(k):
    """Handrails: closed bars and posts; their boxes reach RAIL_TOP over the walking surface, no higher."""
    size = shapes.DEFAULT_SIZE[k]
    steps = shapes.DEFAULT_STEPS.get(k, 8)
    fs = shapes.rail_faces(k, size, steps, shapes.DEFAULT_THICK.get(k, 20.0))
    assert fs
    bx = shapes.rail_boxes(k, size, steps, shapes.DEFAULT_THICK.get(k, 20.0))
    paths = shapes._rail_paths(k, size, steps, shapes.DEFAULT_THICK.get(k, 20.0))
    for c, h, ax in bx:
        assert abs(ax[0][1]) < 1e-9 and abs(ax[2][1]) < 1e-9               # turned about the vertical only
        top = c[1] + h[1]
        near = min((p for path in paths for p in path), key=lambda p: np.hypot(*(p - c)[[0, 2]]))
        assert top <= max(p[1] for path in paths for p in path) + shapes.RAIL_TOP + 1.0
        assert top >= min(p[1] for path in paths for p in path) + shapes.RAIL_TOP - 1.0
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        _, sp = _spawn(st)
        b0 = len(crop.read_block(st.opt).boxes)
        msg = st.add_shape(k, None, sp + [1500.0, 0, 0], 20.0, "tablones.tex", 128.0, True, rails=True,
                           steps=steps)
        assert len(crop.read_block(st.opt).boxes) - b0 >= len(bx), msg



def test_new_windows_draw():
    """The new windows drawn with imgui mocked - in its own process (the mocks of the smoke test must stay its own)."""
    import subprocess, sys
    env = dict(os.environ, VTOY_UI_SUB="1")
    here = os.path.dirname(os.path.abspath(__file__))
    import re
    names = re.findall(r"^def (test_\w+)", open(os.path.join(here, "ui_plus_sub.py")).read(), re.M)
    assert len(names) >= 3
    for name in names:                    # one process each: the editor modules keep the mocks they were imported with
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"ui_plus_sub.py::{name}"],
                           cwd=here, env=env, capture_output=True, text=True, timeout=500)
        assert r.returncode == 0, name + "\n" + r.stdout[-4000:] + r.stderr[-2000:]


def test_whats_new_of_the_newer_versions():
    """The update notice shows what changed: the GitHub notes of every version newer than this one, as plain text."""
    import json
    from vtoy import updater

    def rel(tag, body):
        return {"tag_name": tag, "name": "VToyEditorPlus+ " + tag, "html_url": "https://github.com/x/y/releases/" + tag,
                "published_at": "2026-11-28T10:00:00Z", "body": body, "prerelease": False, "draft": False, "assets": []}

    data = [rel("1.0.23", "- Arreglada colisiones\r\n- Agregado nuevos objetos para colocación en mapas nuevos"),
            rel("1.0.22", ""), rel("1.0.21", "## Cambios\r\n* **DLL** para [servidor](http://a)"),
            rel("1.0.20", "- vieja")]
    r = updater.newest("https://github.com/x/y", "v1.0.20", lambda u: json.dumps(data).encode())
    assert r["tag"] == "1.0.23"
    assert [c[0] for c in r["changes"]] == ["1.0.23", "1.0.21"]          # newest first, none without notes
    assert r["changes"][0][2] == "- Arreglada colisiones\n- Agregado nuevos objetos para colocación en mapas nuevos"
    assert r["changes"][1][2] == "Cambios\n- DLL para servidor"
    assert updater.newest("https://github.com/x/y", "v1.0.23", lambda u: json.dumps(data).encode()) is None
    # the editor's font draws Latin-1 only: bullets, dashes, curly quotes and emoji must not show as "?"
    txt = updater.plain_notes("\u2022 Arreglada \u201ccolisi\u00f3n\u201d \u2013 ya\u2026 \U0001f389\n\u25e6 \u00f1and\u00fa")
    assert txt == '- Arreglada "colisi\u00f3n" - ya... \n- \u00f1and\u00fa' and all(ord(c) <= 255 for c in txt)
