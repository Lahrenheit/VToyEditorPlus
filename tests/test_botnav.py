"""Ways for the bots of TOL Revival (vtoy/botnav.py, state_bots.py)."""
import os
import sys
import zipfile

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from vtoy import botnav as B
from vtoy.hm import HeightMap, HMFace, HMSector


def _floor(x0, x1, z0, z1, y):
    return HMFace((0.0, 1.0, 0.0), -y, [np.array([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], np.float32)])


def _hm(*faces):
    return HeightMap(HMSector(-9e3, 9e3, -9e3, 9e3, list(faces)))


def test_graph_walls_steps_and_falls():
    # two rooms side by side, the second 30 lower (a step), a third one 400 down
    hm = _hm(_floor(0, 1000, 0, 1000, 30), _floor(1000, 2000, 0, 1000, 0), _floor(2000, 3000, 0, 1000, -400))
    g = B.Ground(hm).graph()
    r, off = B.reached(g, [(500, 30, 500)])
    assert not off and r.nodes[:, 0].min() < 200 and 1800 < r.nodes[:, 0].max() <= 2000 and set(np.rint(r.nodes[:, 1])) == {30.0, 0.0}
    # a wall across, with a door of 200
    m = np.eye(4)
    walls = []
    for z0, z1 in ((0, 400), (600, 1000)):
        t = m.copy(); t[3, :3] = (1000, 100, (z0 + z1) / 2)
        walls.append((t, (10.0, 100.0, (z1 - z0) / 2)))
    ground = B.Ground(hm)
    ground.close_boxes(walls)
    d, _ = B.reached(ground.graph(), [(500, 30, 500)])
    assert d.nodes[:, 0].max() > 1800
    shut = m.copy(); shut[3, :3] = (1000, 100, 500)
    ground.close_boxes([(shut, (10.0, 100.0, 100.0))])
    e, _ = B.reached(ground.graph(), [(500, 30, 500)])
    assert e.nodes[:, 0].max() < 1000
    # a recorded drop to the third room: one way only
    j, used = B.add_routes(g, [[(1900, 0, 500), (1980, 0, 500), (2100, -400, 500), (2300, -400, 500)]])
    k, _ = B.reached(j, [(500, 30, 500)])
    assert used == 4 and k.nodes[:, 0].max() > 2800 and sum(o for _a, _b, o in k.edges) == 1
    up, _ = B.reached(j, [(2500, -400, 500)])
    assert up.nodes[:, 0].min() >= 2000                       # nobody climbs it
    # what was recorded, out of a file made before: in a new one without the recording
    old = B.recorded_in(k)
    again, _ = B.reached(B.add_routes(g, old)[0], [(500, 30, 500)])
    assert 0 < len(old) < 12 and not B.recorded_in(g) and {tuple(np.rint(p)) for p in again.nodes} == {tuple(np.rint(p)) for p in k.nodes}
    assert sorted(o for *_e, o in again.edges) == sorted(o for *_e, o in k.edges)
    # born on a ledge 300 up: he drops out of it, one way; not through a wall as high as the ceiling
    hm2 = _hm(_floor(0, 1000, 0, 1000, 300), _floor(1000, 3000, 0, 1000, 0))
    born = [(500, 300, 500), (2000, 0, 500)]
    ground = B.Ground(hm2)
    w, n = B.join_starts(ground, ground.graph(), born)
    assert 1 <= n <= 6 and sum(o for *_e, o in w.edges) == n and B.reached(w, born[:1])[0].nodes[:, 0].max() > 2800
    assert B.reached(w, born[1:])[0].nodes[:, 0].min() >= 1000
    t = np.eye(4); t[3, :3] = (1000, 400, 500)
    ground.close_boxes([(t, (10.0, 400.0, 600.0))])
    assert B.join_starts(ground, ground.graph(), born)[1] == 0
    # too many points: the ones near where one plays, joined
    big = B.Ground(_hm(_floor(0, 20000, 0, 20000, 0))).graph()
    few = B.trimmed(big, [(500, 0, 500), (6000, 0, 500)], 3000)
    assert len(big.nodes) > 30000 and 2990 < len(few.nodes) < 3010 and B.reached(few, [(500, 0, 500)])[0].nodes[:, 0].max() > 6000
    # the file and back
    a = B.Aims("MP_B_X", [("spawn", 1, (500.0, 30.0, 500.0)), ("bandeira", 0, (100.0, 30.0, 100.0)), ("zona", None, (1.0, 2.0, 3.0))])
    text = B.text_of("B_X", [a], k)
    aims, back = B.parse(text)
    assert aims[0].scene == "MP_B_X" and aims[0].items == a.items and len(back.nodes) == len(k.nodes) and sorted(back.edges) == sorted(k.edges)
    assert "\r\nspawn 1 500 30 500\r\nbandeira 0 100 30 100\r\nzona 1 2 3\r\nnos " in text
    with pytest.raises(ValueError):
        B.parse("hello")


def test_names():
    assert [B.key_of(n) for n in ("MP_DM_X", "mp_dmt_x.scn", "MP_CA_X", "mp_cont_x.scn", "MP_B_CYR_NAVIDAD", "mp_do_x")] == [
        "DM_X", "DM_X", "DM_X", "CONT_X", "B_CYR_NAVIDAD", "DO_X"]
    r = B.recording_for
    assert r("DM_X.txt", "CONT_X") and r("FT_X.txt", "CONT_X") and r("CONT_X.txt", "DM_X") and r("MP_DMT_X.txt", "DM_X")
    assert not r("B_X.txt", "DM_X") and not r("DM_X_BOTS.txt", "DM_X") and r("B_MARB.txt", "DM_MARB") and not r("B_CYR.txt", "B_CYR_NAVIDAD")
    assert r("B_CYR.txt", "B_CYR_NAVIDAD", ["MP_B_CYR"])


def test_make_from_the_editor(tmp_path, monkeypatch):
    from test_batch7 import _st
    from vtoy import settings
    monkeypatch.chdir(tmp_path)
    st = _st(str(tmp_path / "g"), "mp_dmt_garaje.scn")
    dev = tmp_path / "data" / "dev" / "maps"
    (dev / "gravacoes").mkdir(parents=True)
    settings.set("bots_dir", str(dev))
    groups = st.bot_groups()
    assert groups["DM_GARAJE"] == ["mp_dm_garaje.scn", "mp_dmt_garaje.scn"] and groups["B_GARAJE"] == ["mp_b_garaje.scn"]
    assert st.bot_status()["DM_GARAJE"] == "none"
    scene, opt = st.scene, st.opt
    r = st.make_bot_ways(["DM_GARAJE", "B_GARAJE", "NO_SUCH"])
    assert [bool(x["error"]) for x in r] == [False, False, True] and st.scene is scene and st.opt is opt
    assert r[0]["file"].endswith(os.path.join("bots", "maps", "DM_GARAJE.txt")) and os.path.isfile(r[0]["png"]) and not r[0]["game"]
    assert not list(dev.glob("*.txt"))                        # (the game's folder: only when it is asked for)
    aims, g = B.parse(open(r[0]["file"]).read())
    assert [a.scene for a in aims] == ["MP_DM_GARAJE", "MP_DMT_GARAJE"] and 9000 < len(g.nodes) < 12310 and len(g.edges) > 30000
    assert st.bot_status()["DM_GARAJE"] == ""
    # a copy of another map's file: its ways stay, its aims are written
    was = open(r[1]["file"]).read()
    (dev / "B_COCHERA.txt").write_text(was)
    assert st.bot_status()["B_COCHERA"] == "other"
    c = st.make_bot_ways(["B_COCHERA"], keep=True, to_game=True)[0]
    aims, g2 = B.parse((dev / "B_COCHERA.txt").read_text())
    assert not c["error"] and aims[0].scene == "MP_B_COCHERA" and len(g2.nodes) == r[1]["nodes"] and (dev / "B_COCHERA.txt.bak").read_text() == was
    assert st.bot_status()["B_COCHERA"] == ""
    # in the view, and in the zip only when it is asked for
    at = next(q.parsed.position for q in st.scene.modules if q.clean_name.lower() == "mp_cstartpoint")
    st.make_bot_ways(["DM_GARAJE"])
    assert len(st.bot_segments(at)) > 100
    z = str(tmp_path / "m.zip")
    st.export_map_zip(z)
    assert "data/dev/maps/DM_GARAJE.txt" not in zipfile.ZipFile(z).namelist()
    settings.set("bots_zip", True)
    st.export_map_zip(z)
    assert "data/dev/maps/DM_GARAJE.txt" in zipfile.ZipFile(z).namelist()
    st.install_map_zip(z)                                     # into a game that has the bots
    assert (dev / "DM_GARAJE.txt").is_file()


def test_gates_that_never_open_are_walls(tmp_path, monkeypatch):
    """A mp_Door without animations closes part of the map (mp_dm_sala is a room of the museum); one that opens does not.
    And that scene's start points, of 23 bytes, are read and saved as they were."""
    import struct
    from test_batch7 import _st
    from vtoy.modules import MPDoor, MPStartPoint
    fixed = b"\x01\0\0\0\0\x01" + bytes(44)
    assert not MPDoor(tail=fixed).opens and MPDoor(tail=fixed + b"varios\\puerta_abre.KEY\0").opens
    d = struct.pack("<4fi", 1.0, 2.0, 3.0, 0.5, 1) + b"\0\0\0"
    p = MPStartPoint.from_bytes(d)
    assert (p.position, p.team, p.order, p.angle) == ((1.0, 2.0, 3.0), 1, 0, 0.5) and p.to_bytes() == d
    p.team = 0
    assert len(p.to_bytes()) == 24 and MPStartPoint.from_bytes(p.to_bytes()).team == 0
    monkeypatch.chdir(tmp_path)
    st = _st(str(tmp_path / "g"), "mp_dm_sala.scn")
    assert len([r for r in st.scene.modules if r.clean_name == "mp_CStartPoint" and r.parsed is not None]) == 14
    assert len(st._bot_solids(gates=True)) == 12 and not [r for r in st.scene.modules if r is None]
    g, _aims, _n = st.bot_ways("mp_dm_sala.scn")
    assert 700 < len(g.nodes) < 1000 and g.nodes[:, 0].max() < -22300
