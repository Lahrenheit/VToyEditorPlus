"""Batch 23: holes in walls and floors, moving / fitting the texture of faces, orthographic views, snapping a corner to a
corner, notes on the map, recent maps."""
import os
import tempfile

import numpy as np
import pytest
import _path

from vtoy import crop, holecut
from vtoy.opt import VERTEX_DTYPE

F = np.array([1.0, 1.0, -1.0])


def _st(tmp, scene="mp_do_garaje.scn"):
    from test_batch7 import _st as st7
    return st7(tmp, scene)


def _spawn(st):
    rec = next(r for r in st.scene.modules if r.clean_name.lower() == "mp_cstartpoint")
    return np.array(rec.parsed.position, np.float64)


def test_outline_and_subtract():
    for shape in ("rect", "round"):
        for rg in (0.0, 0.3):
            p = holecut.outline(shape, 100, 60, 24, rg, 5)
            assert holecut._area(p) > 0                                     # counter-clockwise
            pieces = holecut.convex_pieces(p)
            assert sum(abs(holecut._area(c)) for c in pieces) == pytest.approx(holecut._area(p), rel=1e-6)
            sq = np.array([[-200, -200], [200, -200], [200, 200], [-200, 200.0]])
            rest = holecut.subtract(sq, pieces)
            assert sum(abs(holecut._area(r)) for r in rest) == pytest.approx(160000 - holecut._area(p), rel=1e-6)
    far = holecut.subtract(np.array([[500, 500], [600, 500], [600, 600.0]]), [holecut.outline("rect", 10, 10)])
    assert len(far) == 1 and abs(holecut._area(far[0])) == pytest.approx(5000)


class _SM:
    pass


def _quad_submesh(size=400.0, n=4):
    """A flat floor (y = 0) of n x n quads, its uv = x / 100, z / 100."""
    xs = np.linspace(-size / 2, size / 2, n + 1)
    v = np.zeros((n + 1) ** 2, VERTEX_DTYPE)
    k = 0
    for x in xs:
        for z in xs:
            v[k]["pos"] = (x, 0, z)
            v[k]["nrm"] = (0, 1, 0)
            v[k]["uv"] = (x / 100, z / 100)
            k += 1
    idx = []
    for i in range(n):
        for j in range(n):
            a, b, c, d = i * (n + 1) + j, (i + 1) * (n + 1) + j, (i + 1) * (n + 1) + j + 1, i * (n + 1) + j + 1
            idx += [a, c, b, a, d, c]
    sm = _SM()
    sm.vertices, sm.indices = v, np.array(idx, np.uint16)
    return sm


def _area_xz(sm):
    t = sm.indices.reshape(-1, 3).astype(int)
    p = sm.vertices["pos"][t][:, :, [0, 2]].astype(np.float64)
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    return float(np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum() / 2)


def test_cut_a_submesh():
    sm = _quad_submesh()
    a0 = _area_xz(sm)
    pts = holecut.outline("round", 120, 80, 24, 0.2, 2)
    hole = holecut.Hole([10.0, 0.0, -20.0], [0, 1, 0], pts, 0.0)
    touched, after, backs = holecut.cut_submesh(sm, hole)
    assert touched > 0 and after == len(sm.indices) // 3
    assert _area_xz(sm) == pytest.approx(a0 - holecut._area(pts), rel=1e-4)
    p = sm.vertices["pos"].astype(np.float64)
    assert np.allclose(sm.vertices["uv"][:, 0], p[:, 0] / 100, atol=1e-4)   # the texture does not move
    assert np.allclose(sm.vertices["uv"][:, 1], p[:, 2] / 100, atol=1e-4)
    c = sm.vertices["pos"][sm.indices.reshape(-1, 3).astype(int)].mean(1)
    q = hole.to2(c)
    from vtoy.crop import points_in_polygon
    assert not points_in_polygon(q, pts).any()                             # nothing left inside the hole
    sm2 = _quad_submesh()
    away = holecut.Hole([0.0, 50.0, 0.0], [0, 1, 0], pts, 0.0)              # 50 cm over the floor: not on it
    assert holecut.cut_submesh(sm2, away)[0] == 0


def test_hole_sides():
    pts = holecut.outline("rect", 100, 200)
    hole = holecut.Hole([0, 0, 0], [0, 0, 1], pts, 20.0)
    fs = holecut.side_faces(hole, 0.0, 20.0, bottom=False)
    assert len(fs) == 4
    for q, n in fs:
        assert q[:, 2].min() == pytest.approx(-20.0) and q[:, 2].max() == pytest.approx(0.0)
        assert n @ (np.zeros(3) - q.mean(0)) > 0                            # facing into the hole
    fs = holecut.side_faces(holecut.Hole([0, 0, 0], [0, 1, 0], pts, 0.0), 0.0, 50.0, bottom=True)
    bottom = [f for f in fs if f[1][1] > 0.9]
    assert bottom and all(np.allclose(q[:, 1], -50.0) for q, _ in bottom)


def test_boxes_split_round_a_door():
    ax = np.eye(3)
    boxes = [(np.array([0.0, 150.0, 0.0]), np.array([300.0, 150.0, 10.0]), ax)]      # a wall 6 m x 3 m, 20 cm thick
    hole = holecut.Hole([0.0, 105.0, 10.0], [0, 0, 1], holecut.outline("rect", 120, 210), 20.0)
    new, drop = holecut.split_boxes(boxes, hole, 20.0)
    assert drop == [0] and 2 <= len(new) <= 4
    vol = sum(float(np.prod(2 * h)) for _c, h, _a in new)
    assert vol == pytest.approx(600 * 300 * 20 - 120 * 210 * 20, rel=0.03)
    for c, h, _a in new:                                                    # none of them in the doorway
        lo, hi = c - h, c + h
        assert not (lo[0] < -1 and hi[0] > 1 and lo[1] < 100 and hi[1] > 110)


def test_pit_door_and_hatch_on_a_map():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        sp = _spawn(st)
        s = st.surface_at((sp + [0, 100, 0]) * F, np.array([0.0, -1.0, 0.0]))
        assert s is not None and s["normal"][1] > 0.9
        p = s["point"]
        y0 = st.floor_below(p[0], p[2], p[1] + 50)
        msg = st.cut_hole(p, s["normal"], "round", 90, 70, "pit", 15, 0.25, 3)
        assert "pit" in msg
        assert st.floor_below(p[0], p[2], p[1] + 50) == pytest.approx(y0 - 15.0, abs=2.0)   # the bottom of the pothole
        assert st.floor_below(p[0] + 200, p[2], p[1] + 50) == pytest.approx(y0, abs=2.0)     # beside it: as before
        q = p + [400.0, 0.0, 0.0]
        st.cut_hole(q, s["normal"], "rect", 90, 90, "through")
        assert st.floor_below(q[0], q[2], q[1] + 50) is None or st.floor_below(q[0], q[2], q[1] + 50) < y0 - 50
        st.undo()
        assert st.floor_below(q[0], q[2], q[1] + 50) == pytest.approx(y0, abs=2.0)
        with pytest.raises(ValueError):                                     # in the air: nothing to cut
            st.cut_hole(p + [0, 3000, 0], [0, 1, 0], "rect", 50, 50, "pit", 10)
        st.save_map()


def test_texture_of_faces():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        sp = _spawn(st)
        hit = st.paint_pick((sp + [0, 100, 0]) * F, np.array([0.0, -1.0, 0.0]))
        assert hit is not None
        msg = st.texture_faces(hit, "flat", "fit")
        assert "fit" in msg
        hit = st.paint_pick((sp + [0, 100, 0]) * F, np.array([0.0, -1.0, 0.0]))
        sm = st.opt.meshes[hit["mesh"]].lods[0].parts[hit["part"]].submeshes[hit["sub"]]
        uv = sm.vertices["uv"]
        assert uv.min() >= -1e-4 and uv.max() <= 1 + 1e-4
        before = sm.vertices["uv"].copy()
        st.texture_faces(hit, "flat", "u", 0.25)
        hit = st.paint_pick((sp + [0, 100, 0]) * F, np.array([0.0, -1.0, 0.0]))
        sm = st.opt.meshes[hit["mesh"]].lods[0].parts[hit["part"]].submeshes[hit["sub"]]
        assert np.allclose(sm.vertices["uv"][:, 0], before[:, 0] + 0.25, atol=1e-5)
        st.texture_faces(hit, "flat", "world", 200.0)
        hit = st.paint_pick((sp + [0, 100, 0]) * F, np.array([0.0, -1.0, 0.0]))
        sm = st.opt.meshes[hit["mesh"]].lods[0].parts[hit["part"]].submeshes[hit["sub"]]
        p = sm.vertices["pos"].astype(np.float64)
        assert np.allclose(np.abs(sm.vertices["uv"][:, 0]), np.abs(p[:, 0] / 200.0), atol=1e-3)
        assert st.undo_history()[0][-1][0] == "texture of faces"


def test_snap_corner_to_corner():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        sp = _spawn(st)
        a = sp + [0, 3000.0, 0]
        st.add_shape("box", (200, 200, 200), a, 0.0, "tablones.tex", 128.0, False)
        st.add_shape("box", (100, 100, 100), a + [162.0, 8.0, 160.0], 0.0, "tablones.tex", 128.0, False)
        st.bake()
        sel = st.selection
        p = np.asarray(st.position_of(sel), np.float64)
        q = st.snap_to_vertex(sel, p, 40.0)
        lo, hi = st.engine_bounds(sel)
        lo, hi = lo + (q - p), hi + (q - p)
        corners = [np.array([x, y, z]) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        big = [a + [x, y, z] for x in (-100, 100) for y in (0, 200) for z in (-100, 100)]
        assert min(np.linalg.norm(c - b) for c in corners for b in big) < 1.0
        assert np.allclose(st.snap_to_vertex(sel, p + [2000, 0, 0], 40.0), p + [2000, 0, 0])


def test_notes_and_recent():
    from vtoy import settings
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        settings.set("map_notes", {})
        with pytest.raises(ValueError):
            st.add_note("  ", [0, 0, 0])
        st.add_note("falta colision", [1.0, 2.0, 3.0])
        st.add_note("cambiar textura", [4.0, 5.0, 6.0])
        n = st.notes()
        assert [x["text"] for x in n] == ["falta colision", "cambiar textura"] and np.allclose(n[1]["pos"], [4, 5, 6])
        st.set_note(0, done=True)
        assert st.notes()[0]["done"]
        st.delete_note(1)
        assert len(st.notes()) == 1
        assert st.map_stem().lower() in settings.get("map_notes")
        settings.set("recent_scenes", [])
        for nm in ("a.scn", "b.scn", "A.scn"):
            st.remember_recent(nm)
        assert st.recent_scenes() == ["A.scn", "b.scn"]
        for k in range(15):
            st.remember_recent(f"m{k}.scn")
        assert len(st.recent_scenes()) == 10 and st.recent_scenes()[0] == "m14.scn"


def test_orthographic_camera():
    from vtoy.render.camera import FlyCamera
    c = FlyCamera()
    c.pos = np.array([100.0, 50.0, -30.0])
    for mode, look in (("top", [0, -1, 0]), ("front", [0, 0, -1]), ("side", [-1, 0, 0])):
        c.ortho, c.ortho_h = mode, 1000.0
        o1, d1 = c.ray(400, 300, 800, 600)
        o2, d2 = c.ray(800, 300, 800, 600)
        assert np.allclose(d1, look, atol=1e-6) and np.allclose(d2, d1, atol=1e-6)     # parallel rays
        assert np.linalg.norm((o2 - o1) - ((o2 - o1) @ d1) * d1) == pytest.approx(1000.0 * 800 / 600, rel=1e-3)
        assert np.allclose(c.front, look)
    c.ortho = "top"
    p0 = c.pos.copy()
    c.move(1.0, 0.0, 0.0, 1.0)                                              # W: up the screen (display -z)
    assert c.pos[2] < p0[2] and c.pos[1] == pytest.approx(p0[1])
    c.ortho = None
    c.yaw, c.pitch = 0.0, 0.0
    assert np.allclose(c.front, [1, 0, 0])
