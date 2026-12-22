"""Batch 18: server copies of the mode DLLs (vtServer), DM rain by the scene's exact map name, the move tool's capped
drag, Hammer .map files and the gangplank handrails' collision as high as the railing one sees."""
import os
import tempfile
import types

import numpy as np
import pytest
import _path

DLL_DIR = os.path.dirname(os.environ.get("VTOY_FLAG_DLL", ""))


def _dll(name):
    p = os.path.join(DLL_DIR, name) if DLL_DIR else ""
    if not p or not os.path.isfile(p):
        pytest.skip(f"{name} of the game not available")
    return p


def test_server_dll_only_changes_the_engine_import():
    """A server copy is the same DLL importing vtServer instead of vtKernel (same 8 letters: nothing else moves)."""
    from vtoy import dllpatch
    for name in ("dm.dll", "dtt.dll", "flag.dll"):
        try:
            data = open(_dll(name), "rb").read()
        except pytest.skip.Exception:
            continue
        assert "vtKernel" in dllpatch.import_names(data) and not dllpatch.is_server_dll(data)
        srv = dllpatch.server_dll(data)
        assert srv is not None and len(srv) == len(data)
        names = dllpatch.import_names(srv)
        assert "vtServer" in names and "vtKernel" not in names and dllpatch.is_server_dll(srv)
        diff = [i for i in range(len(data)) if data[i] != srv[i]]
        assert 0 < len(diff) <= 8 and diff[-1] - diff[0] < 8                  # only the 8 letters of the name
        assert dllpatch.server_dll(srv) == srv or dllpatch.server_dll(srv) is None
    assert dllpatch.server_dll(b"MZ not a dll") is None


def test_write_server_dll_into_serverdll():
    """The copy goes to <export>/serverdll under the same name, written only when it changes; never over the source."""
    from vtoy.app.state import EditorState
    src = _dll("dm.dll")
    with tempfile.TemporaryDirectory() as tmp:
        folder = os.path.join(tmp, "export", "serverdll")
        fake = types.SimpleNamespace(server_copy_dir=lambda: folder)
        out = EditorState.write_server_dll(fake, src, "mp_deathMatch_mio.dll")
        assert out == os.path.join(folder, "mp_deathMatch_mio.dll")
        from vtoy import dllpatch
        assert dllpatch.is_server_dll(open(out, "rb").read())
        t = os.path.getmtime(out)
        os.utime(out, (t - 100, t - 100))
        EditorState.write_server_dll(fake, src, "mp_deathMatch_mio.dll")       # same bytes: not written again
        assert os.path.getmtime(out) == pytest.approx(t - 100)
        same = types.SimpleNamespace(server_copy_dir=lambda: os.path.dirname(src))
        with pytest.raises(ValueError):
            EditorState.write_server_dll(same, src)
    assert open(src, "rb").read() == open(src, "rb").read()


def test_stock_mode_dlls_known():
    from vtoy import gamemode
    for n in ("mp_deathmatch.dll", "mp_destroythetarget.dll", "mp_capturetheflag.dll", "mp_captureloveboat.dll"):
        assert n in gamemode.STOCK_MODE_DLLS


def test_rain_map_name_is_the_scenes_exact_map():
    """The DM / DMT / CTF DLL rains where the scene's map_name equals its string byte for byte: the editor wrote
    nfos\\<scene>.opt before, so a map whose .opt had another name or other capitals got no rain."""
    from vtoy.app.state import EditorState
    fake = types.SimpleNamespace(scene=types.SimpleNamespace(map_name="nfos\\MP_dm_Barco.opt\0\0"),
                                 map_stem=lambda: "mp_dm_otro")
    assert EditorState.rain_map_name(fake) == "nfos\\MP_dm_Barco.opt"
    fake.scene = None
    assert EditorState.rain_map_name(fake) == "nfos\\mp_dm_otro.opt"


def test_move_drag_never_jumps_away():
    """A ray grazing the drag plane (the camera almost level) used to hit it kilometres away: capped at tmax."""
    from vtoy.app import tools
    o = np.array([0.0, 100.0, 0.0])
    p = tools.ray_plane_y_capped(o, np.array([0.0, -1.0, 1.0]) / np.sqrt(2), 0.0, 1000.0)
    assert p == pytest.approx([0.0, 0.0, 100.0])                           # a normal hit
    d = np.array([0.0, -0.0001, 1.0])
    p = tools.ray_plane_y_capped(o, d / np.linalg.norm(d), 0.0, 500.0)
    assert p[1] == 0.0 and np.linalg.norm(p - o) < 510.0                    # grazing: kept at the object's distance
    p = tools.ray_plane_y_capped(o, np.array([0.0, 1.0, 0.0]), 0.0, 300.0)  # looking away from the plane
    assert p[1] == 0.0 and abs(np.linalg.norm(p[[0, 2]])) < 1e-9


MAP_220 = """// Game: Counter-Strike
{
"classname" "worldspawn"
"wad" "\\\\half-life\\\\cstrike\\\\cs_dust.wad;c:\\\\x\\\\halflife.wad"
{
( -64 -64 -16 ) ( -64 -63 -16 ) ( -64 -64 -15 ) AAATRIGGER [ 0 1 0 0 ] [ 0 0 -1 0 ] 0 1 1
( 64 64 0 ) ( 64 64 1 ) ( 64 65 0 ) FLOOR1 [ 0 1 0 0 ] [ 0 0 -1 0 ] 0 1 1
( -64 -64 -16 ) ( -64 -64 -15 ) ( -63 -64 -16 ) FLOOR1 [ 1 0 0 0 ] [ 0 0 -1 0 ] 0 1 1
( 64 64 0 ) ( 65 64 0 ) ( 64 64 1 ) FLOOR1 [ 1 0 0 0 ] [ 0 0 -1 0 ] 0 1 1
( -64 -64 -16 ) ( -63 -64 -16 ) ( -64 -63 -16 ) FLOOR1 [ 1 0 0 0 ] [ 0 -1 0 0 ] 0 1 1
( 64 64 0 ) ( 64 65 0 ) ( 65 64 0 ) FLOOR1 [ 1 0 0 0 ] [ 0 -1 0 0 ] 0 1 1
}
}
{
"classname" "info_player_start"
"origin" "0 0 40"
}
"""


def test_hammer_map_file():
    """A Valve 220 .map: one brush (a 128 x 128 x 16 slab) -> 6 faces, each normal pointing out of the brush."""
    from vtoy import mapfile
    m = mapfile.parse(MAP_220)
    faces = [f for s in m.solids for f in s.faces]
    assert len(faces) == 6
    for f in faces:
        c = np.asarray(f.points, float).mean(0)
        assert np.dot(np.asarray(f.normal, float), c - np.array([0.0, 0.0, -8.0])) > 0
    zs = sorted({round(float(v[2]), 3) for f in faces for v in f.points})
    assert zs == [-16.0, 0.0]
    assert [w.lower() for w in mapfile.wad_names(m)] == ["cs_dust.wad", "halflife.wad"]


def test_ramp_rail_boxes_as_high_as_the_railing():
    """A ramp's rail: a row of short boxes following the slope, none taller than the railing over its own planks (one
    tall box round the whole ramp stood 1.3 m over the low end: bullets stopped in the air, mp_b_loveboats)."""
    from vtoy import twinships
    boxes = twinships.rail_boxes(0.0, 300.0, 0.0, 120.0, 50.0)
    assert len(boxes) == int(np.ceil(300 / twinships.RAIL_STEP))
    for c, h, _ in boxes:
        x = c[0]
        planks = 120.0 * x / 300.0
        top = c[1] + h[1]
        assert top == pytest.approx(planks + twinships.RAIL_VIS_H, abs=4.5)
        assert h[2] == twinships.RAIL_T and c[2] == 50.0
    xs = sorted((c[0] - h[0], c[0] + h[0]) for c, h, _ in boxes)
    assert all(xs[i][1] >= xs[i + 1][0] for i in range(len(xs) - 1))        # no gap between them
    flat = twinships.rail_boxes(0.0, 200.0, 120.0, 120.0, -50.0)
    assert len(flat) == 1 and flat[0][0][1] + flat[0][1][1] == pytest.approx(120.0 + twinships.RAIL_VIS_H)
    assert twinships.rail_boxes(5.0, 5.0, 0.0, 10.0, 0.0) == []


def test_fix_rail_collision_on_a_real_map():
    """The user's mp_b_loveboats (VTOY_LOVE_MAP = its nfos folder): the 30 old rails get stepped boxes, the tall ones go."""
    folder = os.environ.get("VTOY_LOVE_MAP", "")
    opt_p, hm_p = os.path.join(folder, "mp_b_loveboats.opt"), os.path.join(folder, "mp_b_loveboats.hm")
    if not folder or not os.path.isfile(opt_p):
        pytest.skip("mp_b_loveboats not available")
    from vtoy import crop, hmcopy, twinships
    from vtoy.hm import HeightMap
    from vtoy.opt import OptMap
    opt, hm = OptMap.load(opt_p), HeightMap.load(hm_p)
    n0, f0 = len(crop.read_block(opt).boxes), len(hmcopy.unique_faces(hm))
    r = twinships.fix_rail_collision(opt, hm)
    assert r["rails"] == 30 and r["boxes_out"] == 30 and r["boxes_in"] > r["boxes_out"]
    assert len(crop.read_block(opt).boxes) == n0 - r["boxes_out"] + r["boxes_in"]
    assert len(hmcopy.unique_faces(hm)) == f0
    again = twinships.fix_rail_collision(opt, hm)                          # nothing of the old kind left
    assert again["rails"] == 0
