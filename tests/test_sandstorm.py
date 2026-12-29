"""v1.0.89: the sandstorm (it crosses from the side), the rain with a picture of its own, both seen in the editor's view, and the
stairs of the ladders that fit the room in front of them."""
import os
import sys
import zipfile

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]
from test_snowsounds import _map  # noqa: E402
from vtoy import dllpatch as D, particles, weatherlooks as L  # noqa: E402


def test_a_sandstorm(tmp_path):
    st = _map(tmp_path)
    before = set(os.listdir(os.path.join(st.fs.root, "texs")))
    msg = st.make_weather_dll(True, True, False, amount=70, snow_pause=(40, 15), look={
        "kind": "sand", "picture": "red", "size": 28.0, "length": 1.5, "fall": 40, "wind": 1200, "turn": 90, "dust": 0.6, "sound": "howl", "vol": 55})
    assert "sandstorm" in msg and "1200 cm/s from the side" in msg
    assert set(os.listdir(os.path.join(st.fs.root, "texs"))) - before == {"vtoy_arena_rojiza.tex"}
    d = open(st.mode_dll_source(), "rb").read()
    n = D.weather_snow(d)
    assert n["kind"] == "sand" and (n["length"], n["dust"], n["size"]) == (1.5, 0.6, 28.0) and D.weather_calm(d)
    assert np.hypot(n["speed"][0], n["speed"][2]) * D.SNOW_REAL == pytest.approx(1200, abs=1) and n["speed"][1] * D.SNOW_REAL == pytest.approx(-40, abs=.3)
    w = st.weather_settings()
    k = w["look"]
    assert (w["sand"], w["snow"], w["rain"], w["storm"], w["amount"], w["sand_sound"], w["sand_vol"]) == (True, False, True, False, 70, "howl", 55)
    assert (k["picture"], k["fall"], k["wind"], k["turn"], k["pause"]) == ("red", 40, 1200, 90, (40.0, 15.0))
    st.make_weapons_dll([True, False, True, True, True])                      # another change of the same DLL keeps it all
    assert D.weather_snow(open(st.mode_dll_source(), "rb").read()) == n and st.weather_settings()["look"] == k
    st.save_map(); st.save_scene()
    z = str(tmp_path / "m.zip")
    st.export_map_zip(z)
    names = zipfile.ZipFile(z).namelist()
    assert {"texs/vtoy_arena_rojiza.tex", "hqwavs/vtoy_arena_aullido_55.ogg", "lqwavs/vtoy_arena_aullido_55.ogg"} <= set(names)
    st.make_weather_dll(False)
    assert not st.weather_settings()["rain"] and not st.weather_settings()["sand"]


def test_rain_with_another_picture_keeps_its_storm(tmp_path):
    st = _map(tmp_path)
    st.make_weather_dll(True, True, True, 60, 45, rain_sound="flood", thunder_sound="roll", look={"kind": "rain", "picture": "heavy", "wind": 500, "fall": 1700})
    d = open(st.mode_dll_source(), "rb").read()
    w = st.weather_settings()
    assert (w["storm"], w["rain_sound"], w["thunder_sound"], w["rain_vol"], w["thunder"], w["snow"], w["sand"]) == (True, "flood", "roll", 45, 60, False, False)
    assert (w["look"]["kind"], w["look"]["picture"], w["look"]["size"], w["look"]["length"], w["look"]["wind"]) == ("rain", "heavy", 7.0, 7.0, 500)
    assert D.weather_drops_snow(d) == (0, L.RAIN) and not D.weather_calm(d) and D.weather_splash(d)
    st.make_weather_dll(True, True, True, look={"kind": "rain", "picture": "game"})      # the game's drop again: none of it
    assert "look" not in st.weather_settings() and D.weather_snow(open(st.mode_dll_source(), "rb").read()) == {}


@pytest.mark.parametrize("kind", ["rain", "sand"])
def test_a_picture_of_ones_own(tmp_path, kind):
    from PIL import Image
    from vtoy.tex import Texture
    st = _map(tmp_path)
    a = np.zeros((80, 40, 4), np.uint8)
    a[10:70, 12:28] = (200, 60, 40, 255)
    a[50:70, 12:28, 1] = 250                                                  # its lower end, another colour
    Image.fromarray(a, "RGBA").save(tmp_path / "Mi Gota Grande.png")
    name = st.own_snow_picture(str(tmp_path / "Mi Gota Grande.png"), False, kind)
    assert name.startswith(L.OWN[kind]) and len(name) <= 31 and st.own_snow_pictures(kind) == [name] and st.own_snow_pictures("snow") == []
    q = np.asarray(Texture.load(st.weather_picture_file(name)).decode())
    if kind == "rain":
        assert q[40, 128, 1] > 200 > q[200, 128, 1]                           # the lower end ahead: on top
    else:
        assert q[128, 128, 3] > 200 and q[2, 128, 3] < 30 and q[256:, :, 3].max() > 60
    st.make_weather_dll(True, False, False, look={"kind": kind, "picture": name, "size": 12, "wind": 300, "fall": 100})
    assert st.weather_settings()["look"]["picture"] == name


def test_seeing_it_writes_nothing(tmp_path):
    st = _map(tmp_path)
    before = sorted(os.listdir(os.path.join(st.fs.root, "texs")))
    for k in L.PICTURES:
        for v in L.PICTURES[k].values():
            assert os.path.isfile(st.weather_picture_file(v[0])) and len(v[0]) <= 31 and L.kind_of(v[0]) == k
    assert sorted(os.listdir(os.path.join(st.fs.root, "texs"))) == before
    st.sand_haze("desert", 50)
    assert tuple(st.scene.fog_color) == L.HAZE["desert"] and st.scene.fog_far == 5000


def test_the_view_shows_sand_that_crosses():
    cam, r, u = np.array([500.0, 200.0, -900.0]), np.array([0, 0, 1.0]), np.array([0, 1.0, 0])
    v = L.wind_vector(40, 1000, 0)
    q = [particles.weather(cam, r, u, t, 4000, v, 30.0, L.shape("sand", 1.0, 0.5), -1.0) for t in (5.0, 5.01)]
    assert len(q[0]) == 2 and q[0][0][0] == pytest.approx(235 / 255 * 0.5) and all(x[1][:, 6:].min() >= 0 and x[1][:, 6:].max() <= 1 for x in q[0])
    a, b = (x[1][1].reshape(-1, 4, 8)[:, :, :3].mean(1) for x in q)
    near = np.array([(b - p)[np.abs(b - p).sum(1).argmin()] for p in a[:80]])
    m = np.median(near, 0)
    assert abs(m[0]) + abs(m[2]) > 6 * abs(m[1]) and m[0] > 5 and m[2] < 0      # sideways (the view is mirrored in z), hardly down
    for turn in (0, 37, 200):
        assert L.wind_of(L.wind_vector(40, 900, turn)) == pytest.approx((40, 900, turn), abs=1e-6)


def test_a_ladder_in_a_narrow_place():
    """A stair of 4 m in front of a ladder went through the wall of the room and closed the way past it: its steps now fit the
    room, end at the floor round the hatch, and are floors only (one walks past)."""
    from vtoy import bspimport as B, hmcopy, walk
    wall = lambda x0, x1, z0, z1, y0, y1: ((np.array([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])), np.eye(3), np.array([(x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2]))  # noqa: E731
    up = [(-400, 400, 90, 240), (-400, -80, 0, 90), (80, 400, 0, 90)]           # the upper floor, a hatch at the ladder
    W = walk.World([hmcopy.floor_quad(-400, 400, 0, 240, 0.0)] + [hmcopy.floor_quad(*q, 300.0) for q in up],
                   [wall(-400, 400, -20, 0, 0, 700), wall(-400, 400, 240, 260, 0, 700)] + [wall(*q, 280, 299) for q in up])
    lo, hi = np.array([-40.0, 0.0, 0.0]), np.array([40.0, 420.0, 6.0])
    tops = B.ladder_tops(W, lo, hi, 1, 2, 0.0)
    assert [round(t) for t in tops] == [300]
    assert not B.ladder_climb(W, lo, hi, 1, 2, 0.0, 300.0, 25.0)
    d = B.ladder_depth(W, lo, hi, 1, 2, 0.0, 300.0)
    assert d and d < 25


def test_in_destroy_the_target_too(tmp_path):
    from test_batch14 import _dll
    src, dst = _dll("dtt.dll"), str(tmp_path / "x.dll")
    for kind, storm in ((L.SAND, False), (L.RAIN, True)):
        D.snow_speed_now, D.snow_look_now, D.weather_shape_now = (400.0, -10.0, 300.0), (next(iter(L.PICTURES["sand" if kind == 3 else "rain"].values()))[0], 20.0), (2.0, 0.4)
        try:
            D.patch_bomb_zones(src, dst, [], rain=True, storm=True, snow=kind)
        finally:
            D.snow_speed_now = D.snow_look_now = D.weather_shape_now = None
        d = open(dst, "rb").read()
        sec = D._section(D._PE(bytearray(d)), D._BZ_SEC)
        assert D.weather_snow(d)["kind"] == ("sand" if kind == 3 else "rain") and D.weather_snow(d)["length"] == 2.0
        assert int.from_bytes(d[sec["ro"] + 0x938:sec["ro"] + 0x93c], "little") == (0 if storm else 1)      # calm: no flashes, no thunder


def test_the_games_drop_is_seen_whole():
    v = particles.weather(np.zeros(3), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), 3.0, 3000, (0.0, -1500.0, 0.0), 10.0, dict(L.shape("rain", 5.0), whole=True))[0][1]
    q = v.reshape(-1, 4, 8)
    assert np.allclose(q[:, :, 6:].min((0, 1)), 0.01, atol=1e-3) and np.allclose(q[:, 1, 6:] - q[:, 3, 6:], [0.98, 0.98], atol=1e-3)
    assert (q[:, 0, 1] - q[:, 3, 1] > 0).all() and (q[:, 0, 7] > q[:, 3, 7]).all()      # what goes ahead (down) is the top of its picture
