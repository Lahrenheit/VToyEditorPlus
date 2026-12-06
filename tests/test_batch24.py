"""Batch 24: the game's list of maps (scenes.txt) and checking every map at once."""
import os
import shutil
import tempfile
import zipfile

import pytest
import _path

from vtoy.app import state_plus5 as SL

HERE = os.path.dirname(os.path.abspath(__file__))
USER_LIST = "/mnt/user-data/uploads/ad68618c-scenes.txt"
SAMPLE = ("DM DM_MISSMARBELLA MP_DM_MISSMARBELLA\r\nCAPTURE C_LOVEBOATS MP_B_LOVEBOATS\r\n\r\n"
          "DESTROY D_GARAJE MP_DO_GARAJE\r\nDM DM_ALMACEN MP_DM_ALMACEN\r\nDMTEAM DMT_ALMACEN MP_DMT_ALMACEN\r\n"
          "DESTROY D_MARBELLA MP_DO_MULTIMARB\r\n")


def _st(tmp, scene="mp_dm_almacen.scn"):
    from test_batch7 import _st as st7
    st = st7(tmp, scene)
    st.game_dir = os.path.join(tmp, "game_dir")
    os.makedirs(st.game_dir, exist_ok=True)
    return st


def test_parse_and_write_keep_everything():
    text = open(USER_LIST, encoding="latin-1").read() if os.path.isfile(USER_LIST) else SAMPLE
    ents = SL.parse_list(text)
    assert all(e["kind"] in ("map", "blank") for e in ents)
    assert SL.list_text(ents, "\r\n").replace("\r\n", "\n").rstrip("\n") == text.replace("\r\n", "\n").rstrip("\n")
    e = SL.entry_for("mp_do_mirage_cs2.scn", "DESTROY")
    assert (e["mode"], e["name"], e["scene"]) == ("DESTROY", "D_MIRAGE_CS2", "MP_DO_MIRAGE_CS2")
    assert SL.entry_for("MP_DMT_RIFLE_INDIA", "DMTEAM")["name"] == "DMT_RIFLE_INDIA"
    assert SL.entry_for("mp_b_cyr", "CAPTURE")["name"] == "C_CYR"
    out = SL.insert_entry(ents, e)
    last_destroy = max(i for i, x in enumerate(ents) if x["kind"] == "map" and x["mode"] == "DESTROY")
    assert out[last_destroy + 1] is e and len(out) == len(ents) + 1


def test_scenes_txt_in_the_game_folder():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        p = os.path.join(st.game_dir, "SCENES.TXT")
        with open(p, "wb") as f:
            f.write(SAMPLE.encode("latin-1"))
        assert st.scenes_txt_path() == p                                       # found whatever its capitals
        lst = st.scenes_list()
        assert lst["exists"] and lst["newline"] == "\r\n" and len(lst["entries"]) == 7
        probs = st.scenes_list_problems(lst["entries"])
        msgs = " | ".join(x["msg"] for x in probs)
        assert "MP_DM_MISSMARBELLA" in msgs and "there is no scene" in msgs      # listed, but not in this game
        assert any(x["level"] == "info" and x["scene"].lower() == "mp_do_almacen.scn" for x in probs)
        assert st.in_scenes_list("mp_dm_almacen.scn") is True
        assert st.in_scenes_list("mp_do_almacen.scn") is False
        msg = st.add_to_scenes_list("mp_do_almacen.scn")
        assert "DESTROY D_ALMACEN MP_DO_ALMACEN" in msg
        raw = open(p, "rb").read()
        assert b"D_MARBELLA MP_DO_MULTIMARB\r\nDESTROY D_ALMACEN MP_DO_ALMACEN\r\n" in raw
        assert os.path.isfile(p + ".bak") and os.path.isfile(p + ".orig")
        assert open(p + ".orig", "rb").read() == SAMPLE.encode("latin-1")
        assert "already" in st.add_to_scenes_list("MP_DO_ALMACEN.scn")
        with pytest.raises(ValueError):
            bad = st.scenes_list()["entries"]
            bad[0]["name"] = "con espacio"
            st.save_scenes_list(bad)


def test_map_check_says_when_a_map_is_not_in_the_menu():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp, "mp_do_garaje.scn")
        assert not any("scenes.txt" in r["msg"] for r in st.validate_map())  # no scenes.txt: nothing said
        with open(os.path.join(st.game_dir, "scenes.txt"), "w") as f:
            f.write("DM DM_ALMACEN MP_DM_ALMACEN\n")
        res = st.validate_map()
        assert any(r["level"] == "warning" and "not in scenes.txt" in r["msg"] for r in res)
        st.add_to_scenes_list(st.scene_name)
        assert not any("not in scenes.txt" in r["msg"] for r in st.validate_map())
        assert "\nDESTROY D_GARAJE MP_DO_GARAJE\n" in open(os.path.join(st.game_dir, "scenes.txt")).read()


def test_install_remembers_its_scenes():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        z = os.path.join(tmp, "m.zip")
        src = st.fs.find("scns/mp_dm_almacen.scn")
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("scns/mp_dm_nuevo.scn", open(src, "rb").read())
            zf.writestr("vtoy_manifest.json", '{"map": "mp_dm_nuevo"}')
        st.install_dir = lambda: os.makedirs(os.path.join(tmp, "inst"), exist_ok=True) or os.path.join(tmp, "inst")
        st.install_map_zip(z)
        assert st.last_installed_scenes == ["mp_dm_nuevo.scn"]
        assert st.scene_list_mode("mp_dm_nuevo.scn") == "DM"


def test_check_every_map():
    with tempfile.TemporaryDirectory() as tmp:
        st = _st(tmp)
        names = sorted(st.scene_names(), key=str.lower)
        seen = []
        res = st.check_all_maps(lambda i, n, name: seen.append(name), lambda: len(seen) >= 3)
        assert [r["scene"] for r in res] == names[:3] and len(seen) == 3
        for r in res:
            assert r["errors"] == sum(1 for m in r["msgs"]) - r["warnings"] and r["listed"] is None
        assert st.scene_name == "mp_dm_almacen.scn"                             # the open map is not touched
