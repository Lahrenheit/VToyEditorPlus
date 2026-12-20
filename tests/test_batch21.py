"""Batch 21: autosave + recovery, isolate, height cut, lines of sight between start points, terrain, camera path."""
import os
import tempfile
import time

import numpy as np
import pytest
import _path

from vtoy import shapes
from vtoy.app.state_plus2 import PlusOps2, _seg_tris

F = np.array([1.0, 1.0, -1.0])


def _st(tmp, scene="mp_b_loveboat.scn"):
    from test_batch7 import _st as st7
    os.environ["VTOY_AUTOSAVE_DIR"] = os.path.join(tmp, "autosave")
    return st7(tmp, scene)


def _spawn(st):
    rec = next(r for r in st.scene.modules if r.clean_name.lower() == "mp_cstartpoint")
    return rec, np.array(rec.parsed.position, np.float64)


def test_autosave_and_recovery():
    """A working copy is written only with unsaved changes, outside the game; a fresh load offers it back; recovering
    is one undo step; saving everything throws it away; one older than the saved files is not offered."""
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        assert st.autosave() is None                                         # nothing to keep
        _, sp = _spawn(st)
        n0 = len(st.opt.meshes)
        st.add_shape("box", None, sp + [800.0, 0, 0], 0.0, "tablones.tex", 128.0, True)
        p = st.autosave()
        assert p and os.path.isfile(p) and p.startswith(os.path.join(tmp, "autosave"))
        assert st.autosave_path() == p
        st.load(st.scene_name)                                               # as after a crash: the map from disk
        assert len(st.opt.meshes) == n0
        info = st.autosave_info()
        assert info and info["dirty_map"]
        msg = st.recover_autosave()
        assert "recovered" in msg and len(st.opt.meshes) == n0 + 1 and st.dirty_map
        st.undo()
        assert len(st.opt.meshes) == n0
        st.redo()
        st.save_map()
        st.save_scene()
        assert not os.path.isfile(p) and st.autosave_info() is None
        st.dirty_scene = True
        p = st.autosave()
        os.utime(p, None)
        old = time.time() - 3600
        import pickle
        rec = pickle.load(open(p, "rb"))
        rec["time"] = old
        pickle.dump(rec, open(p, "wb"))
        assert st.autosave_info() is None and not os.path.isfile(p)         # older than what is saved: dropped


def test_isolate_and_back():
    from vtoy.app.state import Selection
    from vtoy import settings
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        st.selection = Selection("mesh", st.opt.meshes[0], "")
        st.hide_selection()                                                  # one hidden for good before
        before = set(st._hidden())
        st.selection = Selection("mesh", st.opt.meshes[1], "")
        msg = st.isolate_selection()
        assert st.isolating() and "only the selection" in msg
        assert st.obj_key("mesh", st.opt.meshes[1]) not in st._hidden()
        assert st.hidden_count() > 10
        saved = settings.get("hidden")[st.map_stem().lower()]
        assert set(saved) == before                                          # isolation is not kept in the settings
        st.isolate_selection()                                               # again: back as it was
        assert not st.isolating() and set(st._hidden()) == before
        st.selection = None
        assert st.isolate_selection() == "nothing selected to isolate"
        st.show_all()


def test_height_cut_picking_and_shader():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        _, sp = _spawn(st)
        top = sp + [0.0, 2000.0, 1500.0]
        st.add_shape("box", (300, 50, 300), top, 0.0, "tablones.tex", 128.0, False)
        st.bake()
        o = (top + [-1000.0, 25.0, 0]) * F                                   # level with the slab, from its side
        d = np.array([1.0, 0.0, 0.0])
        sel, t = st.pick_hit(o, d)
        assert sel is not None and sel.kind == "mesh" and t == pytest.approx(850.0, abs=5)
        st.pick_cut_y = float(top[1]) - 10.0                                 # cut under the slab: it is not there
        sel2, t2 = st.pick_hit(o, d)
        assert sel2 is None or t2 > 1000.0
        st.pick_cut_y = None
    here = os.path.dirname(os.path.abspath(_path.__file__))
    frag = open(os.path.join(here, "..", "vtoy", "app", "shaders", "scene_shader.frag")).read()
    vert = open(os.path.join(here, "..", "vtoy", "app", "shaders", "scene_shader.vert")).read()
    assert "uniform float uClipY" in frag and "WorldY > uClipY" in frag and "WorldY = worldPos.y" in vert


def test_segment_triangles():
    tri = np.array([[[0, -100, -100], [0, 100, -100], [0, 0, 100]]], np.float64)
    lo, hi = tri.min(1), tri.max(1)
    assert _seg_tris(np.array([-50.0, 0, 0]), np.array([50.0, 0, 0]), tri, lo, hi)
    assert not _seg_tris(np.array([-50.0, 0, 300]), np.array([50.0, 0, 300]), tri, lo, hi)
    assert not _seg_tris(np.array([-50.0, 0, 0]), np.array([-10.0, 0, 0]), tri, lo, hi)     # stops before it


def test_lines_of_sight():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_do_garaje.scn")
        _, sp = _spawn(st)
        a, b = sp + [0, 5000.0, 0], sp + [3000.0, 5000.0, 0]                 # high over the map: open sky
        assert st.can_see(a, b)
        st.add_shape("wall", (40, 600, 600), sp + [1500.0, 4700.0, 0], 90.0, "tablones.tex", 128.0, False)
        assert not st.can_see(a, b)
        r = st.spawn_sightlines()
        assert r["teams"] and r["checked"] > 0
        assert all(p[1] != p[4] for p in r["pairs"])                         # only enemies
        assert all(r["pairs"][i][6] <= r["pairs"][i + 1][6] for i in range(len(r["pairs"]) - 1))
        assert sum(r["exposed"].values()) == 2 * len(r["pairs"])


def test_camera_path():
    keys = [(np.array([0.0, 0, 0]), 170.0, 0.0), (np.array([1000.0, 0, 0]), -170.0, 10.0),
            (np.array([1000.0, 0, 1000.0]), -100.0, -10.0)]
    s = PlusOps2.camera_path_sample
    p, y, pi = s(keys, 0.0)
    assert np.allclose(p, keys[0][0]) and y == pytest.approx(170.0)
    p, y, pi = s(keys, 0.5)                                                  # the end of the first stretch (even speed)
    assert np.allclose(p, keys[1][0], atol=1e-6) and y == pytest.approx(190.0) and pi == pytest.approx(10.0)
    p, y, pi = s(keys, 1.0)
    assert np.allclose(p, keys[2][0]) and (y - (-100.0)) % 360 == pytest.approx(0.0)
    ys = [s(keys, t)[1] for t in np.linspace(0, 0.5, 20)]
    assert all(170.0 - 1e-6 <= v <= 190.0 + 1e-6 for v in ys)                # the short way round, not -340 degrees


def test_terrain():
    size = (3000.0, 400.0, 3000.0)
    xs, zs, Y = shapes.terrain_heights(size, 32, 7, 6)
    assert Y.max() == pytest.approx(400.0, rel=0.05) and Y.min() >= -1e-9
    assert np.allclose(Y[0, :], 0) and np.allclose(Y[-1, :], 0) and np.allclose(Y[:, 0], 0)
    flat = shapes.terrain_heights(size, 16, 1, 0)[2]
    assert np.allclose(flat, 0)
    _, _, Yb = shapes.terrain_heights(size, 32, 1, 0, [(0.0, 0.0, -300.0, 400.0)])
    assert Yb.min() == pytest.approx(-300.0, rel=0.05)
    fs = shapes.local_faces("terrain", size, 16, terrain={"seed": 3, "hills": 5, "bumps": [(300, -200, 250, 300)]})
    v = 0.0
    for p, n in fs:
        a = np.zeros(3)
        for i in range(1, len(p) - 1):
            a += np.cross(p[i] - p[0], p[i + 1] - p[0]) / 2
        v += (p.mean(0) @ n) * np.linalg.norm(a) / 3
    assert v > 3000 * 3000 * 20 * 0.9                                        # closed, out: at least the 20 cm base
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        _, sp = _spawn(st)
        at = sp + [0.0, 3000.0, 0.0]
        tp = {"seed": 3, "hills": 5, "bumps": [(300.0, -200.0, 250.0, 300.0)]}
        msg = st.add_shape("terrain", size, at, 0.0, "tablones.tex", 128.0, True, sides=16, terrain=tp)
        assert "terrain" in msg
        x, z = 300.0, -200.0
        want = at[1] + shapes.terrain_height_at(size, x, z, 16, 3, 5, tp["bumps"])
        got = st.floor_below(at[0] + x, at[2] + z, at[1] + 2000.0)
        assert got == pytest.approx(want, abs=15.0)
