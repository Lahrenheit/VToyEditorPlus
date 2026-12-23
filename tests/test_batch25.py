"""Batch 30: holes in the floor a player falls into (found and opened, or cut), more hole shapes, moving a hole along
X / Z, the textures of holes kept for every map, boxes turned against a hole."""
import os
import tempfile

import numpy as np
import pytest
import _path

from vtoy import floorholes, holecut

F = np.array([1.0, 1.0, -1.0])


def _st(tmp, scene="mp_do_garaje.scn"):
    from test_batch7 import _st as st7
    return st7(tmp, scene)


def _spawn(st):
    rec = next(r for r in st.scene.modules if r.clean_name.lower() == "mp_cstartpoint")
    return np.array(rec.parsed.position, np.float64)


@pytest.fixture
def own_settings(monkeypatch, tmp_path):
    from vtoy import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "vtoy_editor.json"))
    return tmp_path


def test_every_shape_is_a_counter_clockwise_outline_of_its_size():
    for shape in holecut.SHAPES:
        for rg in (0.0, 0.25):
            p = holecut.outline(shape, 100, 160, 24, rg, 4)
            assert holecut._area(p) > 0, shape
            pieces = holecut.convex_pieces(p)
            assert sum(abs(holecut._area(c)) for c in pieces) == pytest.approx(holecut._area(p), rel=1e-6)
            if rg == 0.0:
                assert np.allclose(p.min(0), [-50, -80], atol=0.5) and np.allclose(p.max(0), [50, 80], atol=0.5), shape
    arch = holecut.outline("arch", 100, 200)
    assert arch[:, 1].max() == pytest.approx(100.0) and holecut._convex(arch)
    assert np.isclose(arch[:, 1], -100.0).sum() == 2                  # a flat bottom (the floor of the door)
    tri = holecut.outline("triangle", 100, 100)
    assert holecut._area(tri) == pytest.approx(5000.0)


def test_a_box_turned_against_the_hole_is_cut_only_where_the_hole_is():
    hole = holecut.Hole(np.zeros(3), np.array([0.0, 1.0, 0.0]), holecut.outline("rect", 1000, 100), 0.0)
    a = np.radians(45)
    ax = np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]])
    # a turned box whose square round it reaches the hole's box but not the hole itself
    near = (np.array([400.0, 0.0, 160.0]), np.array([60.0, 50.0, 60.0]), ax)
    new, drop = holecut.split_boxes([near], hole, 100.0)
    assert not drop and not new
    across = (np.array([0.0, 0.0, 0.0]), np.array([30.0, 50.0, 30.0]), ax)     # in the middle of it: cut
    new, drop = holecut.split_boxes([across], hole, 100.0)
    assert drop == [0]


def test_raster_and_outline_of_a_square_hole():
    g = floorholes.Grid((0, 0), (100, 100), 10.0)
    T = np.array([[[0, 5, 0], [100, 5, 0], [100, 5, 100]], [[0, 5, 0], [100, 5, 100], [0, 5, 100]]], np.float64)
    H = floorholes.raster_max(T, g)
    assert np.isfinite(H).all() and np.allclose(H, 5.0)
    m = np.zeros((10, 10), bool)
    m[2:6, 3:7] = True
    pieces = floorholes.mask_outline(m, g)
    assert len(pieces) == 1                                        # a full square: its hull
    lo, hi = pieces[0].min(0), pieces[0].max(0)
    assert np.allclose(lo, [22.5, 32.5]) and np.allclose(hi, [57.5, 67.5])
    u = np.zeros((10, 10), bool)                                  # a U: not filled: rectangles
    u[1:9, 1:3] = u[1:9, 7:9] = u[7:9, 1:9] = True
    rects = floorholes.mask_outline(u, g)
    assert len(rects) > 1
    assert sum(abs(floorholes._area(r)) for r in rects) < u.sum() * 100.0


def test_a_hole_the_floor_collision_covers_is_found_and_opened(own_settings):
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        sp = _spawn(st)
        s = st.surface_at((sp + [0, 100, 0]) * F, np.array([0.0, -1.0, 0.0]))
        p = s["point"]
        y0 = st.floor_below(p[0], p[2], p[1] + 50)
        before = {round(h["floor"]) for h in st.find_floor_holes()}
        n0 = len(st.floor_holes)
        # a pit one sees, but the floor collision left as it was: the player would walk over it
        st.cut_hole(p, s["normal"], "rect", 200, 160, "pit", 150, texture="tablones.tex", collision=False)
        assert st.floor_below(p[0], p[2], p[1] + 50) == pytest.approx(y0, abs=2.0)
        holes = st.find_floor_holes()
        assert len(holes) == n0 + 1
        h = min(holes, key=lambda h: np.hypot(*(h["centre"][[0, 2]] - p[[0, 2]])))
        assert np.hypot(*(h["centre"][[0, 2]] - p[[0, 2]])) < 20
        assert 2.0 < h["area"] < 3.3 and h["street"]
        assert h["bottom"] == pytest.approx(y0 - 150, abs=5)
        assert h["textures"][0][0].lower() == "tablones.tex"
        nm = len(st.opt.meshes)
        msg = st.open_floor_holes([h])
        assert "1 holes opened" in msg and "black" in msg
        assert len(st.opt.meshes) == nm + 1                                  # its black bottom
        seen = st.surface_at(np.array([p[0], p[1] + 100, p[2]]) * F, np.array([0.0, -1.0, 0.0]))
        assert seen["texture"].lower() == "hueco_negro.tex"
        assert seen["point"][1] == pytest.approx(y0 - 148, abs=3)            # just over the pit's own bottom
        assert st.fs.texture("hueco_negro.tex").decode().reshape(-1, 4)[:, :3].max() == 0
        y = st.floor_below(p[0], p[2], p[1] + 50)
        assert y is not None and y == pytest.approx(y0 - 1100, abs=40)  # the deadly floor, 11 m down
        assert st.floor_below(p[0] + 200, p[2], p[1] + 50) == pytest.approx(y0, abs=2.0)
        again = st.find_floor_holes()
        assert len(again) == n0 and {round(x["floor"]) for x in again} == before
        st.undo()
        assert st.floor_below(p[0], p[2], p[1] + 50) == pytest.approx(y0, abs=2.0)
        # the textures of the holes are kept for every map
        sug = st.hole_texture_suggestions()
        assert any(d["tex"].lower() == "tablones.tex" for d in sug)


def test_cut_a_hole_to_fall_into(own_settings):
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        sp = _spawn(st)
        s = st.surface_at((sp + [0, 100, 0]) * F, np.array([0.0, -1.0, 0.0]))
        p = s["point"]
        y0 = st.floor_below(p[0], p[2], p[1] + 50)
        n_meshes = len(st.opt.meshes)
        msg = st.cut_hole(p, s["normal"], "octagon", 100, 100, "fall", 250, texture="tablones.tex")
        assert "fall" in msg and len(st.opt.meshes) == n_meshes + 2            # its shaft, lined, and a black bottom
        seen = st.surface_at(np.array([p[0], p[1] + 100, p[2]]) * F, np.array([0.0, -1.0, 0.0]))
        assert seen["texture"].lower() == "hueco_negro.tex" and seen["point"][1] == pytest.approx(p[1] - 251, abs=2)
        assert st.floor_below(p[0], p[2], p[1] + 50) == pytest.approx(y0 - 1100, abs=40)
        assert st.floor_below(p[0] + 150, p[2], p[1] + 50) == pytest.approx(y0, abs=2.0)
        with pytest.raises(ValueError):                                      # a wall: not a hole to fall into
            st.cut_hole(p + [0, 100, 0], [1.0, 0.0, 0.0], "rect", 50, 50, "fall", 100)
        st.save_map()


def test_hole_textures_go_with_the_editor_to_other_maps(own_settings):
    from vtoy import settings
    from vtoy.app import state_plus6
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        st.remember_hole_textures(["tablones", "TABLONES.tex", "nada_de_nada.tex"], "mp_x")
        kept = settings.get("hole_textures")
        assert [d["tex"].lower() for d in kept] == ["tablones.tex", "nada_de_nada.tex"]
        assert os.path.exists(os.path.join(state_plus6.hole_tex_dir(), "tablones.tex"))   # a copy of the .tex
        # a map whose game has no such texture: the kept copy goes into texs/ when it is used
        src = os.path.join(state_plus6.hole_tex_dir(), "tablones.tex")
        fake = os.path.join(state_plus6.hole_tex_dir(), "zz_hueco.tex")
        with open(src, "rb") as a, open(fake, "wb") as b:
            b.write(a.read())
        st.remember_hole_textures(["zz_hueco.tex"], "mp_otro")
        assert st.fs.texture("zz_hueco.tex") is None
        sug = {d["tex"]: d for d in st.hole_texture_suggestions()}
        assert sug["zz_hueco.tex"]["ok"] and not sug["nada_de_nada.tex"]["ok"]
        assert sug["zz_hueco.tex"]["from"] == "mp_otro"
        assert st.ensure_hole_texture("zz_hueco") == "zz_hueco.tex"
        assert st.fs.texture("zz_hueco.tex") is not None
        assert os.path.exists(os.path.join(st.fs.root, "texs", "zz_hueco.tex"))


def test_bottom_of_a_hole_without_one():
    sq = np.array([[0.0, 0.0], [100.0, 0.0], [100.0, 100.0], [0.0, 100.0]])
    h = {"pieces": [sq], "floor": 0.0, "bottom": None, "deep": -160.0}
    assert floorholes.bottom_level(h) == pytest.approx(-163.0)              # under its sides
    h["deep"] = None
    assert floorholes.bottom_level(h) == pytest.approx(-300.0)
    (pts, n), = floorholes.bottom_faces(h, 30.0)
    assert np.allclose(pts[:, 1], -300.0) and n[1] == 1.0
    assert pts[:, 0].min() < -20 and pts[:, 0].max() > 120                   # wider than the hole


def test_moving_and_snapping_the_hole():
    mv = holecut.move_on_surface
    floor = mv(np.array([100.0, 5.0, 200.0]), np.array([0.0, 1.0, 0.0]), 30.0, -20.0)
    assert np.allclose(floor, [130.0, 5.0, 180.0])
    assert np.allclose(mv(np.array([100.0, 5.0, 200.0]), np.array([0.0, 1.0, 0.0]), 30.0, -20.0, 50.0),
                       [150.0, 5.0, 200.0])
    n = np.array([0.0, 0.0, 1.0])
    u, v, _ = holecut.frame(n)
    w = mv(np.array([0.0, 100.0, 0.0]), n, 10.0, 25.0)
    assert np.allclose(w, np.array([0.0, 100.0, 0.0]) + 10 * u + 25 * v)
    assert w[1] == pytest.approx(125.0)                                      # up the wall


def test_culling_is_off_by_default():
    import re
    src = open(os.path.join(os.path.dirname(_path.__file__), "..", "vtoy", "app", "editor.py"), encoding="utf-8").read()
    assert re.search(r"self\.opts = dict\(cull=False", src)
    assert "cull_default_off" in src


def test_the_deadly_floor_kills_and_old_ones_move_up(own_settings):
    from vtoy import bspimport, hmcopy
    # mp_player.dll: (fall - 550) x 0.2 off a health of at most 100; under 1 the player dies
    assert (bspimport.KILL_DROP - 550.0) * 0.2 >= 100.0
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        sp = _spawn(st)
        s = st.surface_at((sp + [0, 100, 0]) * F, np.array([0.0, -1.0, 0.0]))
        p = s["point"]
        y0 = st.floor_below(p[0], p[2], p[1] + 50)
        st.cut_hole(p, s["normal"], "rect", 200, 160, "pit", 150, texture="tablones.tex", collision=False)
        h = min(st.find_floor_holes(), key=lambda h: np.hypot(*(h["centre"][[0, 2]] - p[[0, 2]])))
        st.open_floor_holes([h], drop=6000.0)                     # as the maps made before
        assert st.floor_below(p[0], p[2], p[1] + 50) == pytest.approx(y0 - 6000, abs=40)
        found = st.deadly_floors()
        assert len(found) == 1 and found[0][1] == pytest.approx(y0, abs=20)
        msg = st.set_deadly_depth()
        assert "1 deadly floors now 11.0 m" in msg
        assert st.floor_below(p[0], p[2], p[1] + 50) == pytest.approx(found[0][1] - 1100, abs=2)
        assert "already" in st.set_deadly_depth()
        with pytest.raises(ValueError):
            st.set_deadly_depth(900.0)
        assert not [x for x in st.find_floor_holes() if np.hypot(*(x["centre"][[0, 2]] - p[[0, 2]])) < 50]


def test_where_cs_kills_one_falls_and_dies():
    from vtoy import bspimport
    from vtoy.bsp import BspMap
    import glob
    b = None
    for f in glob.glob("/home/claude/work/rio_in/maps/cs_rio.bsp"):
        b = BspMap.load(f)
    if b is None:
        pytest.skip("cs_rio.bsp not here")
    vols = bspimport.deadly_volumes(b)
    assert len(vols) == 2 and all(hi[2] == -96 for lo, hi in vols)


def test_a_tall_box_through_a_floor_hole_keeps_what_is_over_it():
    hole = holecut.Hole(np.zeros(3), np.array([0.0, 1.0, 0.0]), holecut.outline("rect", 200, 200), 0.0)
    post = (np.array([0.0, 100.0, 0.0]), np.array([20.0, 300.0, 20.0]), np.eye(3))     # from -200 up to 400
    new, drop = holecut.split_boxes([post], hole, 500.0)
    assert drop == [0]
    tops = [c[1] + h[1] for c, h, _a in new]
    assert len(new) == 1 and max(tops) == pytest.approx(400.0)
    assert new[0][0][1] - new[0][1][1] == pytest.approx(holecut.SLAB_TOL)            # from just over the hole up


def test_a_hillside_keeps_its_upper_part():
    from vtoy import hmcopy
    # a slope rising along x: y = 0.5 x, from x = -400 (y -200) to x = 400 (y 200)
    q = np.array([[-400.0, -200.0, -400.0], [400.0, 200.0, -400.0], [400.0, 200.0, 400.0], [-400.0, -200.0, 400.0]])
    n = np.cross(q[1] - q[0], q[3] - q[0])
    n = n / np.linalg.norm(n) * (1 if n[1] > 0 else -1)
    f = hmcopy.make_face(q, n)
    sq = np.array([[-300.0, -300.0], [300.0, -300.0], [300.0, 300.0], [-300.0, 300.0]])
    h = {"pieces": [sq], "floor": 0.0, "centre": np.array([0.0, 0.0, 0.0]), "lo": sq.min(0), "hi": sq.max(0)}
    out, k = floorholes.open_faces([f], h, -1100.0, hmcopy.make_face, above=30.0)
    assert k == 1
    kept = [g for g in out if np.concatenate(g.contours)[:, 1].max() > -1000]
    pts = np.concatenate([np.concatenate(g.contours) for g in kept])
    inside = (np.abs(pts[:, 0]) < 299) & (np.abs(pts[:, 2]) < 299)
    assert (pts[inside, 1] >= 30.0 - 0.5).all()                 # in the hole only what is over its top stays
    assert pts[:, 1].max() == pytest.approx(200.0)


FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/" xml:lang="en-US">
  <id>tag:github.com,2008:https://github.com/Lahrenheit/VToyEditorPlus/releases</id>
  <title>Release notes from VToyEditorPlus</title>
  <updated>2026-12-05T17:00:00Z</updated>
  <entry>
    <id>tag:github.com,2008:Repository/1/v1.0.33</id>
    <updated>2026-12-05T17:00:00Z</updated>
    <link rel="alternate" type="text/html" href="https://github.com/Lahrenheit/VToyEditorPlus/releases/tag/v1.0.33"/>
    <title>VToyEditor Plus+ v1.0.33</title>
    <content type="html">&lt;h2&gt;Novedades&lt;/h2&gt;
&lt;ul&gt;
&lt;li&gt;Suelos mortales a &lt;strong&gt;11 m&lt;/strong&gt; &amp;amp; m\xc3\xa1s&lt;/li&gt;
&lt;li&gt;mp_dmt_rio&lt;/li&gt;
&lt;/ul&gt;</content>
    <author><name>Lahrenheit</name></author>
  </entry>
  <entry>
    <id>tag:github.com,2008:Repository/1/v1.0.32</id>
    <updated>2026-12-05T12:00:00Z</updated>
    <link rel="alternate" type="text/html" href="https://github.com/Lahrenheit/VToyEditorPlus/releases/tag/v1.0.32"/>
    <title>v1.0.32</title>
    <content type="html">&lt;p&gt;Fondo negro&lt;/p&gt;</content>
  </entry>
  <entry>
    <id>tag:github.com,2008:Repository/1/v1.0.20</id>
    <updated>2026-11-20T12:00:00Z</updated>
    <link rel="alternate" type="text/html" href="https://github.com/Lahrenheit/VToyEditorPlus/releases/tag/v1.0.20"/>
    <title>v1.0.20</title>
    <content type="html">&lt;p&gt;old&lt;/p&gt;</content>
  </entry>
</feed>"""

ASSETS = b"""<ul><li><a href="/Lahrenheit/VToyEditorPlus/releases/download/v1.0.33/VToyEditorPlus-v1.0.33.zip" rel="nofollow">
<span>VToyEditorPlus-v1.0.33.zip</span></a></li>
<li><a href="/Lahrenheit/VToyEditorPlus/archive/refs/tags/v1.0.33.zip">Source code (zip)</a></li></ul>"""


def _limited(url):
    import io
    import urllib.error
    return urllib.error.HTTPError(url, 403, "rate limit exceeded", {"X-RateLimit-Remaining": "0",
                                                                     "X-RateLimit-Reset": "1796500000"},
                                  io.BytesIO(b'{"message":"API rate limit exceeded for 1.2.3.4."}'))


def test_rate_limited_check_reads_the_releases_feed():
    from vtoy import updater
    asked = []

    def fetch(url):
        asked.append(url)
        if "api.github.com" in url:
            raise _limited(url)
        if url.endswith("releases.atom"):
            return FEED
        if "/expanded_assets/v1.0.33" in url:
            return ASSETS
        raise AssertionError(url)
    rel = updater.newest("https://github.com/Lahrenheit/VToyEditorPlus", "v1.0.31", fetch)
    assert rel["tag"] == "v1.0.33" and rel["page"].endswith("/releases/tag/v1.0.33")
    assert rel["assets"] == [{"name": "VToyEditorPlus-v1.0.33.zip", "size": 0,
                              "url": "https://github.com/Lahrenheit/VToyEditorPlus/releases/download/v1.0.33/"
                                     "VToyEditorPlus-v1.0.33.zip"}]
    assert updater.pick_asset(rel, "exe")["name"] == "VToyEditorPlus-v1.0.33.zip"
    assert [c[0] for c in rel["changes"]] == ["v1.0.33", "v1.0.32"]
    notes = rel["changes"][0][2]
    assert "- Suelos mortales a 11 m & más" in notes and "- mp_dmt_rio" in notes and "Novedades" in notes
    assert rel["changes"][1][2] == "Fondo negro"
    assert any("api.github.com" in u for u in asked)


def test_rate_limited_and_no_feed_says_when_to_try_again():
    from vtoy import updater

    def fetch(url):
        if "api.github.com" in url:
            raise _limited(url)
        raise OSError("offline")
    with pytest.raises(updater.RateLimited) as e:
        updater.releases("https://github.com/Lahrenheit/VToyEditorPlus", fetch)
    assert "60 an hour" in str(e.value) and "try again after" in str(e.value)
    c = updater.Checker("https://github.com/Lahrenheit/VToyEditorPlus", "v1.0.31", fetch).start()
    c._t.join(5)
    assert c.state == "error" and "60 an hour" in c.error and c.limit_reset == 1796500000.0


def test_feed_leaves_out_odd_tags_deleted_and_pre_releases():
    import io
    import urllib.error
    from vtoy import updater
    odd = FEED.replace(b"<entry>", b"""<entry>
    <id>tag:github.com,2008:Repository/1/v10.11.26</id><updated>2026-11-17T12:00:00Z</updated>
    <link rel="alternate" type="text/html" href="https://github.com/Lahrenheit/VToyEditorPlus/releases/tag/v10.11.26"/>
    <title>v10.11.26</title><content type="html">Update README.md</content></entry>
  <entry>
    <id>tag:github.com,2008:Repository/1/v1.0.40</id><updated>2026-12-06T12:00:00Z</updated>
    <link rel="alternate" type="text/html" href="https://github.com/Lahrenheit/VToyEditorPlus/releases/tag/v1.0.40"/>
    <title>v1.0.40</title><content type="html">gone</content></entry>
  <entry>
    <id>tag:github.com,2008:Repository/1/v1.0.35</id><updated>2026-12-06T10:00:00Z</updated>
    <link rel="alternate" type="text/html" href="https://github.com/Lahrenheit/VToyEditorPlus/releases/tag/v1.0.35"/>
    <title>v1.0.35 beta</title><content type="html">beta</content></entry>
  <entry>""", 1)

    def fetch(url):
        if "api.github.com" in url:
            raise _limited(url)
        if url.endswith("releases.atom"):
            return odd
        if "v1.0.40" in url or "v10.11.26" in url:
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b""))
        if url.endswith("/releases/tag/v1.0.35"):
            return b'<span class="Label Label--warning Label--large">Pre-release</span>'
        if "/expanded_assets/v1.0.33" in url:
            return ASSETS
        return b"<html>release</html>"
    assert updater.version_tuple("v10.11.26") and not updater.plausible(updater.version_tuple("v10.11.26"), "v1.0.34")
    assert updater.plausible((2, 0, 1), "v1.0.34")
    rel = updater.newest("https://github.com/Lahrenheit/VToyEditorPlus", "v1.0.31", fetch)
    assert rel["tag"] == "v1.0.33" and [c[0] for c in rel["changes"]] == ["v1.0.33", "v1.0.32"]
    assert updater.newest("https://github.com/Lahrenheit/VToyEditorPlus", "v1.0.34", fetch) is None
    assert updater.newest("https://github.com/Lahrenheit/VToyEditorPlus", "v1.0.34", fetch, prerelease=True)["tag"] \
        == "v1.0.35"
