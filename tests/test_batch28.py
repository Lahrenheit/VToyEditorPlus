"""Batch 28 (1.0.46): parked cars made map meshes, moving / turning a whole selection, Counter-Strike: Source collision
(brushes, displacements, 3D skybox), the snow flake in one level."""
import os
import struct
import sys
import tempfile

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(__file__))
from test_batch27 import _st  # noqa: E402

DATA = os.environ.get("VTOY_DATA", "")
needs_data = pytest.mark.skipif(not os.path.isdir(os.path.join(DATA, "scns")), reason="game data not available")


@needs_data
def test_a_parked_car_becomes_part_of_the_map():
    """model_to_mesh: a car of the scene as a static mesh where it stands (on the ground, its textures), with its own
    collision boxes; the module can stay or go; undo brings everything back."""
    from vtoy import crop
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_b_garaje.scn")
        cars = [r for r in st.scene.modules if r.clean_name == "mp_CCar"]
        r = cars[1]
        T = np.asarray(r.parsed.transform, np.float64)
        nm, nb, nmod = len(st.opt.meshes), len(crop.read_block(st.opt).boxes), len(st.scene.modules)
        me = st.model_to_mesh(r, remove=True)
        assert len(st.opt.meshes) == nm + 1 and len(st.scene.modules) == nmod - 1
        assert len(crop.read_block(st.opt).boxes) - nb == me.vtoy_boxes > 0
        lo, hi = crop.mesh_bounds(me)
        assert abs(lo[1] - T[3, 1]) < 5 and lo[0] < T[3, 0] < hi[0] and lo[2] < T[3, 2] < hi[2]
        assert all(st.fs.texture(m.textures[0]) is not None for m in me.materials)
        st.save_map()
        st.undo()
        assert len(st.opt.meshes) == nm and len(st.scene.modules) == nmod
        r2 = cars[2]
        me2 = st.model_to_mesh(r2, remove=False, collision="fine")
        assert len(st.scene.modules) == nmod and me2.vtoy_boxes >= 1


@needs_data
def test_move_here_move_by_and_turn_the_whole_selection():
    from vtoy.app.state import Selection
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        idx = [i for i in range(len(st.opt.meshes)) if not any(p.mesh_index == i for p in st.opt.props)][:3]
        meshes = [st.opt.meshes[i] for i in idx]
        st.selection = Selection("mesh", meshes[0], "a")
        st.multi = [Selection("mesh", m, "b") for m in meshes[1:]]
        P0 = [st.position_of(Selection("mesh", m, "")) for m in meshes]
        st.group_move((100.0, 0.0, -50.0))
        P1 = [st.position_of(Selection("mesh", m, "")) for m in meshes]
        assert all(np.allclose(b - a, [100, 0, -50], atol=0.01) for a, b in zip(P0, P1))
        st.undo()
        meshes = [st.opt.meshes[i] for i in idx]                 # (undo gives the map back: new objects)
        assert all(np.allclose(st.position_of(Selection("mesh", m, "")), a, atol=0.01) for m, a in zip(meshes, P0))
        st.selection = Selection("mesh", meshes[0], "a")
        st.multi = [Selection("mesh", m, "b") for m in meshes[1:]]
        st.group_move_to((5000.0, 300.0, 5000.0))
        st.bake()
        x, z, y0 = st._bottom(st.selection)
        assert abs(x - 5000) < 0.5 and abs(z - 5000) < 0.5 and abs(y0 - 300) < 0.5
        A = np.array([st.position_of(Selection("mesh", m, "")) for m in meshes])
        st.group_turn(90.0)
        B = np.array([st.position_of(Selection("mesh", m, "")) for m in meshes])
        dA = np.linalg.norm((A - A.mean(0))[:, [0, 2]], axis=1)
        assert np.allclose(np.sort(np.linalg.norm((B - (B.min(0) + B.max(0)) / 2)[:, [0, 2]], axis=1)),
                           np.sort(np.linalg.norm((A - (A.min(0) + A.max(0)) / 2)[:, [0, 2]], axis=1)), atol=1.0) or dA.max() < 1
        st.group_turn(-90.0)
        assert np.allclose(np.array([st.position_of(Selection("mesh", m, "")) for m in meshes]), A, atol=0.5)


def test_counter_strike_source_collision_comes_from_its_brushes():
    """VBSP: the solid brushes' outside (player clips too, not a brush that carries a displacement), the displacements'
    own triangles, flat displacements with few triangles, the 3D skybox (around the sky_camera) left out."""
    import vbsp_maker
    from vtoy import vbsp
    from vtoy.bsp import BspMap
    data = vbsp_maker.make(brushes=True, sky=True)
    b = BspMap.parse(data)
    sf = b.solid_faces[0]
    N = np.array([n for _p, n in sf])
    assert (N[:, 2] > 0.99).sum() >= 1 and (np.abs(N[:, 2]) < 0.01).sum() >= 4
    P = np.concatenate([p for p, _n in sf])
    assert P[:, 2].max() <= 300.0                                 # the sky room's brush (z 5000) is not there
    assert not any(np.all(f.points[:, 2] > 4000) for f in b.faces)
    bump = [f for f in b.faces if len(f.points) == 3]
    assert len(bump) == 32                                        # a sharp bump keeps every point (flat ones do not)
    assert abs(max(f.points[:, 2].max() for f in bump) - 32.5) < 1e-3
    flat = np.zeros((25, 3)); flat[:, 0] = np.repeat(np.arange(5), 5); flat[:, 1] = np.tile(np.arange(5), 5)
    assert vbsp._disp_reduce(flat * 10.0, 5) == 4


@needs_data
def test_the_snow_flake_is_one_level_like_the_rain_drop():
    from vtoy import dllpatch
    from vtoy.tex import Texture
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        p = st.make_snow_texture()
        t = Texture.load(p)
        assert t.mip_count == 1 and t.has_alpha and os.path.basename(p) == dllpatch.SNOW_TEXTURE
        a = t.decode()[..., 3]                                              # v1.0.58: four crystals, clear between them
        assert a.shape == (512, 512) and a[254:258].max() < 40 and a[:, 254:258].max() < 40
        assert all(q.max() > 240 and 0.15 < (q > 128).mean() < 0.6 for q in (a[:256, :256], a[:256, 256:], a[256:, :256], a[256:, 256:]))
        assert abs(a[:256, :256][::-1].astype(int) - a[:256, :256]).mean() < 12        # six even arms


def test_no_fall_through_a_floor():
    """navgrid: a drop lands on the first floor under the player. A street over a hidden basement, where the street
    next to a wall has no place to stand, used to let the search fall from the kerb to the basement (a false trap)."""
    from vtoy import hmcopy, navgrid, walk
    street = hmcopy.floor_quad(0, 600, 0, 400, 300.0)
    basement = hmcopy.floor_quad(200, 600, 0, 400, 0.0)
    # a wall standing on the street at x 235: no room to stand on the street right before it
    wall = hmcopy.make_face([(235, 300, 0), (235, 300, 400), (235, 600, 400), (235, 600, 0)], (-1, 0, 0))
    W = walk.World([street, basement, wall], [])
    g = navgrid.build(W, [(100, 300, 200)], cell=50.0)
    starts = [g.nearest((100, 300, 200))]
    reach, _ = g.distances(starts)
    low = [n for n, (_a, _b, y) in enumerate(g.nodes) if y < 50]
    assert not any(np.isfinite(reach[n]) for n in low)          # nobody gets into the basement
    # with an open hole in the street (no street over the basement there) the drop is fine
    street2 = hmcopy.floor_quad(0, 200, 0, 400, 300.0)
    g2 = navgrid.build(walk.World([street2, basement], []), [(100, 300, 200)], cell=50.0)
    reach2, _ = g2.distances([g2.nearest((100, 300, 200))])
    assert any(np.isfinite(reach2[n]) for n, (_a, _b, y) in enumerate(g2.nodes) if y < 50)



def test_a_missing_material_gets_a_look_alike_of_the_same_game():
    """MaterialPool.substitute: an hl2 material (no hl2 files given) -> the CS: Source picture of the same kind and
    folder (brick from brick, concrete wall from concrete wall), never a picture of another kind; $color tints."""
    from vtoy import vbsp
    from vbsp_maker import vtf_rgba
    with tempfile.TemporaryDirectory() as tmp:
        mats = os.path.join(tmp, "cstrike", "materials")
        for rel, col in (("brick/brickwall003d", (150, 60, 40, 255)), ("concrete/concretewall002a", (128, 128, 128, 255)),
                         ("concrete/concretefloor011a", (100, 100, 100, 255)), ("brick/brickwall003d_normal", (128, 128, 255, 255)),
                         ("metal/metaldoor017a", (60, 80, 60, 255)), ("tools/toolsnodraw", (255, 0, 255, 255))):
            os.makedirs(os.path.dirname(os.path.join(mats, rel)), exist_ok=True)
            open(os.path.join(mats, rel + ".vtf"), "wb").write(vtf_rgba(color=col))
        os.makedirs(os.path.join(mats, "de_cache_csgo"))
        open(os.path.join(mats, "de_cache_csgo", "metaldoor032a.vmt"), "w").write(
            '"LightmappedGeneric"\n{\n "$basetexture" "Metal/metaldoor032a"\n "$color" "{128 128 255}"\n}\n')
        pool = vbsp.MaterialPool([os.path.join(tmp, "cstrike")])
        assert pool.rgba("BRICK/BRICKWALL014A") is None                       # an hl2 one
        assert pool.substitute("BRICK/BRICKWALL014A") == "brick/brickwall003d"     # not its _normal map
        assert pool.substitute("CONCRETE/CONCRETEWALL010B") == "concrete/concretewall002a"
        assert pool.substitute("CONCRETE/CONCRETEFLOOR030A") == "concrete/concretefloor011a"
        assert pool.substitute("NATURE/LEAVES001") is None                       # nothing alike: none
        img = pool.substitute_rgba("DE_CACHE_CSGO/METALDOOR032A")              # its $basetexture's kind, tinted
        assert img is not None and abs(int(img[0, 0, 0]) - 30) <= 2 and abs(int(img[0, 0, 2]) - 60) <= 2


def test_source_props_use_their_lightest_level_of_detail():
    """srcmdl.load(path, lod): the triangles of another level of detail of the .vtx, on LOD 0's vertices."""
    import glob
    from vtoy import srcmdl
    found = sorted(glob.glob(os.path.join(DATA, "**", "*.mdl"), recursive=True))
    src = [p for p in found if srcmdl.is_source_mdl(p) and srcmdl.lod_count(p) > 1][:1]
    if not src:
        pytest.skip("no Source model with levels of detail here")
    n = srcmdl.lod_count(src[0])
    t0, tl = srcmdl.load(src[0], 0).triangles(), srcmdl.load(src[0], n - 1).triangles()
    assert 0 < len(tl) < len(t0)
    a, b = np.concatenate([t[1] for t in t0]), np.concatenate([t[1] for t in tl])
    assert np.allclose(a.min(0), b.min(0), atol=0.15 * np.ptp(a, 0).max()) and np.allclose(a.max(0), b.max(0), atol=0.15 * np.ptp(a, 0).max())


@needs_data
def test_a_source_map_brings_its_own_sky():
    """new_map_from_cs of a CS: Source map: its worldspawn skyname's 6 pictures become the scene's sky."""
    import vbsp_maker
    data = vbsp_maker.make(skyname="sky_test")
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_dm_almacen.scn")
        d = os.path.join(tmp, "cstrike", "maps")
        os.makedirs(d)
        p = os.path.join(d, "de_test.bsp")
        open(p, "wb").write(data)
        msg = st.new_map_from_cs(p, "mp_dmt_cssky", mode="DMT")
        assert "sky: sky_test" in msg
        sky = str(st.scene.sky_texture).rstrip("\0")
        assert sky.lower() == "cielo_mp_dmt_cssky.tex" and st.fs.texture(sky) is not None     # named after the map
        own = {str(t).lower() for me in st.opt.meshes for m in me.materials for t in m.textures}
        assert any(t.startswith("mp_dmt_cssky_") for t in own)
