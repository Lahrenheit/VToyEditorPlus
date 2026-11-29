"""Batch 22: saved views, replace everywhere, the map's information sheet in the exported zip, rotation steps,
the grid, the map preview on the first save."""
import os
import tempfile
import zipfile

import numpy as np
import pytest
import _path

from vtoy.app.state import Selection


def _st(tmp, scene="mp_b_loveboat.scn"):
    from test_batch7 import _st as st7
    return st7(tmp, scene)


def test_saved_views_per_map():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        st.camera.pos, st.camera.yaw, st.camera.pitch = np.array([100.0, 200.0, 300.0]), 45.0, -10.0
        assert "saved" in st.save_view(2, "puente")
        st.camera.pos, st.camera.yaw = np.array([0.0, 0.0, 0.0]), 0.0
        assert "puente" in st.go_view(2)
        assert np.allclose(st.camera.pos, [100, 200, 300]) and st.camera.yaw == 45.0 and st.camera.pitch == -10.0
        v = st.saved_views()
        assert len(v) == 9 and v[2]["name"] == "puente" and v[0] is None
        assert "no view saved" in st.go_view(0)
        st.rename_view(2, "muelle")
        assert st.saved_views()[2]["name"] == "muelle"
        other = _st(os.path.join(tmp, "o"), "mp_do_garaje.scn")
        assert other.saved_views()[2] is None                            # each map its own
        st.delete_view(2)
        assert st.saved_views()[2] is None
        with pytest.raises(ValueError):
            st.save_view(9)


def test_replace_every_prop():
    import collections
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        c = collections.Counter(int(p.mesh_index) for p in st.opt.props)
        (a, na), (b, nb) = c.most_common(4)[2], c.most_common(4)[3]
        pa = next(p for p in st.opt.props if int(p.mesh_index) == a)
        pb = next(p for p in st.opt.props if int(p.mesh_index) == b)
        what, by = Selection("prop", pa, ""), Selection("prop", pb, "")
        assert len(st.copies_of(what)) == na
        where = sorted(tuple(np.round(np.asarray(st.position_of(s)), 1)) for s in st.copies_of(what))
        n_props = len(st.opt.props)
        msg = st.replace_everywhere(what, by)
        assert f"{na} replaced" in msg
        assert not any(int(p.mesh_index) == a for p in st.opt.props)
        assert sum(1 for p in st.opt.props if int(p.mesh_index) == b) == nb + na
        assert len(st.opt.props) == n_props
        now = sorted(tuple(np.round(np.asarray(st.position_of(Selection("prop", p, ""))), 1)) for p in st.opt.props
                     if int(p.mesh_index) == b)
        for w in where:
            assert w in now                                                 # each one in its place
        st.undo()
        assert sum(1 for p in st.opt.props if int(p.mesh_index) == a) == na


def test_replace_every_module():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        cosa = [r for r in st.scene.modules if r.clean_name == "mp_Cosa"
                and str(r.parsed.model_name).rstrip("\0") == "nfos/paredT.NFO"]
        other = next(r for r in st.scene.modules if r.clean_name == "mp_salud")
        what, by = Selection("module", cosa[0], ""), Selection("module", other, "")
        rot = st.rotation_of(what)
        pos = np.asarray(st.position_of(what))
        st.replace_everywhere(what, by)
        assert not any(r.clean_name == "mp_Cosa" and str(r.parsed.model_name).rstrip("\0") == "nfos/paredT.NFO"
                       for r in st.scene.modules)
        new = [r for r in st.scene.modules if r.clean_name == "mp_salud" and r is not other
               and str(r.parsed.model_name) == str(other.parsed.model_name)
               and np.allclose(np.asarray(st.position_of(Selection("module", r, ""))), pos, atol=0.5)]
        assert new and np.allclose(st.rotation_of(Selection("module", new[0], "")), rot, atol=0.05)
        with pytest.raises(ValueError):
            st.replace_everywhere(Selection("module", other, ""), Selection("prop", st.opt.props[0], ""))
        with pytest.raises(ValueError):
            st.replace_everywhere(Selection("mesh", st.opt.meshes[0], ""), by)


def test_information_sheet_in_the_zip():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_do_garaje.scn")
        st.game_dir = tmp
        os.makedirs(os.path.join(tmp, "screenshots"))
        from PIL import Image
        Image.new("RGB", (64, 32), (200, 10, 10)).save(os.path.join(tmp, "screenshots", st.map_stem() + "_1.png"))
        txt = st.map_info_text("Lahrenheit", "1.2", "- más cajas\n- arreglo de colisiones")
        assert "Autor: Lahrenheit" in txt and "Versión: 1.2" in txt and "Modo de juego: DO" in txt
        assert "equipo 0:" in txt and "equipo 1:" in txt and "más cajas" in txt and "Instalar mapa desde zip" in txt
        out = os.path.join(tmp, "m.zip")
        st.export_map_zip(out, {"author": "Lahrenheit", "version": "1.2", "notes": "x"})
        names = zipfile.ZipFile(out).namelist()
        assert f"LEEME_{st.map_stem()}.txt" in names and f"captura_{st.map_stem()}.png" in names
        body = zipfile.ZipFile(out).read(f"LEEME_{st.map_stem()}.txt").decode("utf-8-sig")
        assert "\r\n" in body and "Lahrenheit" in body
        out2 = os.path.join(tmp, "m2.zip")
        st.export_map_zip(out2)
        assert not any(n.startswith("LEEME_") for n in zipfile.ZipFile(out2).namelist())
