"""v1.0.52: Source displacements are simplified inside only - their borders stay put (no slits to the sky)."""
import numpy as np
import _path  # noqa: F401
from vtoy import vbsp


def _grid(n=9, bump_edge=False):
    t = np.linspace(0, 256, n)
    X, Y = np.meshgrid(t, t)
    Z = np.zeros_like(X)
    if bump_edge:
        Z[0, :] = 3.0 * np.sin(np.linspace(0, np.pi, n))     # a gently bent border (within the 6-unit tolerance)
    return np.stack([X, Y, Z], 2).reshape(-1, 3), n


def test_flat_displacement_still_reduced():
    P, n = _grid()
    assert vbsp._disp_reduce(P, n) == n - 1


def test_bent_border_kept():
    P, n = _grid(bump_edge=True)
    s = vbsp._disp_reduce(P, n)
    G = P.reshape(n, n, 3)
    idx = np.arange(0, n, s)
    edge = G[0]
    for k in range(len(idx) - 1):
        a, c = edge[idx[k]], edge[idx[k + 1]]
        for j in range(idx[k], idx[k + 1] + 1):
            q = a + (c - a) * (j - idx[k]) / s
            assert np.linalg.norm(edge[j] - q) <= vbsp.DISP_EDGE_TOL + 1e-9
    assert s < n - 1


def test_bent_inside_only_still_reduced():
    P, n = _grid()
    G = P.reshape(n, n, 3)
    G[4, 4, 2] = 2.0                                           # a small bump in the middle, borders flat
    assert vbsp._disp_reduce(G.reshape(-1, 3), n) == n - 1


def test_source_material_with_sky_in_its_name_is_drawn():
    """v1.0.53: de_cache's ground NC_SKYBOXDIRT was left out for its "sky" (white holes in the floor)."""
    from vtoy import bspimport
    assert not bspimport.skipped("DE_CACHE_CSGO/NC_SKYBOXDIRT")
    assert not bspimport.skipped("DE_CACHE_CSGO/NC_PANELWALL_SKY")
    assert bspimport.skipped("TOOLS/TOOLSSKYBOX")
    assert bspimport.skipped("maps/de_x/tools/toolsclip_1_2_3")
    for goldsrc in ("sky", "+0~sky", "AAATRIGGER", "clip", "null"):
        assert bspimport.skipped(goldsrc)


def test_custom_mode_dll_is_not_the_games():
    """v1.0.53: mp_CaptureTheFlag_Cyr (mp_b_cyr's own mode) was taken for a game DLL and left out of the zip."""
    from vtoy.app.state_ext import game_files
    g = game_files()
    assert "dll/mp_capturetheflag_cyr.dll" not in g
    for d in ("dll/mp_door.dll", "dll/rendernfo.dll", "dll/mp_capturetheflag.dll", "dll/mp_cetme.dll"):
        assert d in g


def test_blend_levels_and_names():
    """v1.0.54: the ground of a CS: Source map blends two textures by each point's alpha: three levels."""
    from vtoy import vbsp
    assert vbsp.MaterialPool.split_blend("A/B|2") == ("A/B", 2)
    assert vbsp.MaterialPool.split_blend("A/B|m") == ("A/B", 1)
    assert vbsp.MaterialPool.split_blend("A/B") == ("A/B", 0)
    assert vbsp.material_stem("DE_X/NC_BLENDTOPGRASS|2").endswith("_b2")
    assert vbsp.material_stem("DE_X/NC_BLENDTOPGRASS|m").endswith("_bm")


def test_reduce_keeps_blend_changes():
    P, n = _grid()
    A = np.zeros(n * n); A.reshape(n, n)[:, 4:] = 1.0                   # half grass, half concrete
    assert vbsp._disp_reduce(P, n) == n - 1
    assert vbsp._disp_reduce(P, n, alpha=A) < n - 1


def test_server_copy_of_snow_imports_nothing_the_server_lacks(tmp_path):
    """v1.0.54: the snow copy imports vtEngine::GetTexture (the flake); the dedicated server (vtServer) has no vtEngine:
    it could not load the DLL and the map closed (no log).  The server copy has no such import and skips the flake."""
    import os, struct, pytest
    from vtoy import dllpatch as D
    src = os.path.join(os.environ.get("VTOY_DATA", ""), "comun", "comun", "bin", "release", "mp_CaptureTheFlag.dll")
    if not os.path.isfile(src):
        pytest.skip("no game DLLs")
    dst = str(tmp_path / "snow.dll")
    D.patch_weather(src, dst, snow=True)
    c = open(dst, "rb").read()
    assert any("GetTexture" in n for n in D._iat_names(c, D._PE(bytearray(c))).values())
    srv = D.server_dll(c)
    pe = D._PE(bytearray(srv))
    assert not any("GetTexture" in n for n in D._iat_names(srv, pe).values())
    stems = [n.split(".")[0].lower() for n in D.import_names(srv)]
    assert "vtserver" in stems and "vtkernel" not in stems
    sec = D._section(pe, D._W_SEC)
    assert struct.unpack_from("<i", srv, sec["ro"] + 0xE08)[0] == 0           # no flake picture asked on the server
    assert D.weather_snow(srv)                                                 # the rest as the game's copy


def test_fine_collision_for_decorations(tmp_path):
    """v1.0.54: Objects > Fine collision for models: every decoration gets boxes that keep to its shape, in one step."""
    import _path  # noqa: F401
    from test_batch7 import _st as make_state
    st = make_state(str(tmp_path), "mp_b_loveboat.scn")
    from vtoy import crop
    rec = st.place_decoration("xm_candy_cane", solid=False)
    n0 = len(crop.read_block(st.opt).boxes)
    assert st.fine_collision_targets("decorations") == [rec]
    msg = st.fine_collision_models("decorations")
    n1 = len(crop.read_block(st.opt).boxes)
    assert n1 > n0 + 1 and "fine collision" in msg
    st.undo()
    assert len(crop.read_block(st.opt).boxes) == n0


def test_deleting_a_model_takes_its_collision(tmp_path):
    """v1.0.55: a placed model deleted with Del takes its fine collision with it (Ctrl+Z brings both back)."""
    import _path  # noqa: F401
    from test_batch7 import _st as make_state
    from vtoy.app.state import Selection
    from vtoy import crop
    st = make_state(str(tmp_path), "mp_b_loveboat.scn")
    n0 = len(crop.read_block(st.opt).boxes)
    rec = st.place_decoration("xm_candy_cane", at=(100.0, 50.0, 200.0), solid=True)
    n1 = len(crop.read_block(st.opt).boxes)
    assert n1 > n0 + 1 and len(st.module_collision(rec)) == n1 - n0
    msg = st.delete_selection(Selection("module", rec), True)
    assert "collision" in msg and len(crop.read_block(st.opt).boxes) == n0
    st.undo()
    back = [r for r in st.scene.modules if str(r.object_name) == str(rec.object_name)]
    assert len(crop.read_block(st.opt).boxes) == n1 and len(back) == 1
