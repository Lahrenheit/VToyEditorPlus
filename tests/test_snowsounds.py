"""v1.0.58: the snow's sounds - which, how loud, listening to them in the editor."""
import os
import sys
import wave
import zipfile

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]
from vtoy import audio, dllpatch as D  # noqa: E402


@pytest.mark.parametrize("kind", audio.WINDS)
def test_winds_loop_without_a_click(kind):
    y = audio.wind_wave(kind)
    step = np.abs(np.diff(y)).mean()
    assert abs(y[0] - y[-1]) < 8 * step and 0.03 < y.std() < 0.3 and abs(y).max() < 1
    s, f = np.abs(np.fft.rfft(y)) ** 2, np.fft.rfftfreq(len(y), 1 / 22050)
    assert s[f < 300].sum() < 0.2 * s.sum()                      # heard on small speakers too
    assert np.array_equal(y, audio.wind_wave(kind))               # what is listened to here is what the game gets


def test_volume_and_preview(tmp_path):
    import shutil
    from test_batch7 import _st
    from test_batch30 import _ctf
    from vtoy.binutil import VStr
    st = _st(str(tmp_path), "mp_dm_almacen.scn")
    game = str(tmp_path / "mp_deathMatch.dll")
    shutil.copyfile(_ctf().replace("mp_CaptureTheFlag", "mp_deathMatch"), game)
    st.scene.main_module_name = VStr(b"mp_deathMatch.dll\0")
    st.custom_dlls = {"mp_deathmatch.dll": game}
    sounds = os.path.join(HERE, "..", "vtoy", "assets", "sounds")
    for kind, name in st.SNOW_SOUNDS.items():
        assert open(os.path.join(sounds, os.path.basename(name)[:-4] + ".ogg"), "rb").read(4) == b"OggS"
        assert st.snow_sound_of(name) == (kind, 100) and st.snow_sound_of(name[:-4] + "_35.wav") == (kind, 35)
        a, b = ([np.frombuffer(w.readframes(w.getnframes()), "<i2").std() for w in [wave.open(st.snow_preview(kind, v))]][0] for v in (100, 40))
        assert abs(b / a - 0.4) < 0.01
    assert st.snow_sound_of("wavs/LLUVIA_2.wav") == ("", 100) and st.snow_preview("none") == ""
    msg = st.make_weather_dll(True, False, False, snow=True, snow_sound="whistle", snow_vol=40)
    assert "vtoy_nieve_silbido_40.ogg at 40 %" in msg
    w = st.weather_settings()
    assert (w["snow_sound"], w["snow_vol"]) == ("whistle", 40)
    st.make_weapons_dll([True, False, True, True, True])            # kept by the weapons
    assert st.weather_settings()["snow_vol"] == 40
    st.save_map(); st.save_scene()
    for r in ("hqwavs", "lqwavs"):                                  # (made again if the export folder lost it)
        os.remove(os.path.join(st.export_dir(), r, "vtoy_nieve_silbido_40.ogg"))
    z = str(tmp_path / "m.zip")
    st.export_map_zip(z)
    zf = zipfile.ZipFile(z)
    quiet, full = zf.read("hqwavs/vtoy_nieve_silbido_40.ogg"), open(os.path.join(sounds, "vtoy_nieve_silbido.ogg"), "rb").read()
    assert quiet[:4] == b"OggS" and quiet != full and "lqwavs/vtoy_nieve_silbido_40.ogg" in zf.namelist()
    assert D.shower_sounds(open(st.mode_dll_source(), "rb").read())[0] == "wavs/vtoy_nieve_silbido_40.wav"


def test_rain_and_thunder_made_here():
    from vtoy import weather_sounds as W
    for kind in W.RAINS:
        y = W.rain_wave(kind)
        step = np.abs(np.diff(y, axis=0)).mean()
        assert y.shape == (14 * W.RATE, 2) and np.abs(y[0] - y[-1]).max() < 12 * step and 0.015 < y.std() < 0.12 and np.abs(y).max() < 1
        assert np.array_equal(y, W.rain_wave(kind))
    for kind in W.THUNDERS:
        y = W.thunder_wave(kind)
        m = np.abs(y).max(1)
        assert 0.2 < m.max() < 0.45 and m[-20:].max() < 0.01 and m[:2 * W.RATE].std() > 2 * m[-2 * W.RATE:].std(), kind      # it dies away
        s, f = np.abs(np.fft.rfft(y.mean(1))) ** 2, np.fft.rfftfreq(len(y), 1 / W.RATE)
        assert (s[f > 1000].sum() > 0.01 * s.sum()) == kind.startswith(("near", "dry")), kind                      # only the near ones crack


def _map(tmp_path):
    import shutil
    from test_batch7 import _st
    from test_batch30 import _ctf
    from vtoy.binutil import VStr
    st = _st(str(tmp_path), "mp_dm_almacen.scn")
    game = str(tmp_path / "mp_deathMatch.dll")
    shutil.copyfile(_ctf().replace("mp_CaptureTheFlag", "mp_deathMatch"), game)
    st.scene.main_module_name = VStr(b"mp_deathMatch.dll\0")
    st.custom_dlls = {"mp_deathmatch.dll": game}
    return st


def test_rain_and_storm_with_the_editors_sounds(tmp_path):
    st = _map(tmp_path)
    msg = st.make_weather_dll(True, True, True, 60, 45, rain_sound="roof", thunder_sound="both")
    snds = D.shower_sounds(open(st.mode_dll_source(), "rb").read())
    assert snds[0] == "wavs/vtoy_lluvia_techo_45.wav" and snds[1] == "wavs/vtoy_trueno_cerca_a_60.wav" and snds[6] == "wavs/vtoy_trueno_lejos_c_60.wav" and "vtoy_lluvia_techo_45" in msg
    w = st.weather_settings()
    assert (w["rain_sound"], w["thunder_sound"], w["rain_vol"], w["thunder"], w["storm"]) == ("roof", "both", 45, 60, True)
    st.make_weapons_dll([True, False, True, True, True])            # kept by the weapons
    assert D.shower_sounds(open(st.mode_dll_source(), "rb").read()) == snds
    st.save_map(); st.save_scene()
    os.remove(os.path.join(st.export_dir(), "hqwavs", "vtoy_trueno_cerca_a_60.ogg"))
    z = str(tmp_path / "m.zip")
    st.export_map_zip(z)
    names = zipfile.ZipFile(z).namelist()
    assert all(r in names for n in snds for r in audio.game_ogg_names(n))
    st.make_weather_dll(True, False, False, 100, 100, rain_sound="drizzle", thunder_sound="near")      # calm: no thunder to load
    w = st.weather_settings()
    assert (w["rain_sound"], w["thunder_sound"], w["storm"]) == ("drizzle", "game", False)
    for p in (st.rain_preview("puddles", 50), st.thunder_preview("far", 100)):
        with wave.open(p) as f:
            assert f.getnchannels() == 2 and f.getnframes() > 10 * f.getframerate()
    for kind in list(st.RAIN_SOUNDS.values()) + list(st.THUNDER_FILES.values()):
        assert os.path.isfile(os.path.join(HERE, "..", "vtoy", "assets", "sounds", os.path.basename(kind)[:-4] + ".ogg")) and st.own_sound_of(kind[:-4] + "_7.wav") == (kind, 7)


def test_the_picture_of_the_snow(tmp_path):
    from PIL import Image
    st = _map(tmp_path)
    for kind, (name, _a, size, _l) in st.SNOW_PICTURES.items():
        msg = st.make_weather_dll(True, False, False, snow=True, snow_picture=kind)
        d = open(st.mode_dll_source(), "rb").read()
        assert D.weather_snow(d)["texture"] == name and D.weather_snow(d)["size"] == size and name in msg
        assert b"texs\\" + name.encode() + b"\0" in d
        t = st.fs.texture(name)
        a = np.asarray(t.decode())
        assert a.shape == (512, 512, 4) and t.mip_count == 1
        for k in range(4):                                              # four flakes, none cut by the side of its cell
            c = a[k // 2 * 256:k // 2 * 256 + 256, k % 2 * 256:k % 2 * 256 + 256, 3]
            assert c.max() > 180 and max(c[:2].max(), c[-2:].max(), c[:, :2].max(), c[:, -2:].max()) < 12, (kind, k)
    im = Image.new("RGB", (300, 200), (0, 0, 0))                       # one's own: white on black
    im.paste((250, 250, 255), (100, 40, 180, 160))
    p = str(tmp_path / "Mi Copo Ñandú largísimo.png")
    im.save(p)
    name = st.own_snow_picture(p)
    assert name == "vtoy_copos_mio_mi_copo_nand.tex" and st.own_snow_pictures() == [name]
    a = np.asarray(st.fs.texture(name).decode())
    assert a.shape == (512, 512, 4) and a[128, 128, 3] > 240 and a[5, 5, 3] == 0 and a[384, 384, 3] > 240
    st.make_weather_dll(True, False, False, snow=True, snow_picture=name, snow_size=14.5)
    w = st.weather_settings()
    assert (w["snow_picture"], w["snow_size"]) == (name, 14.5)
    st.make_weapons_dll([True, False, True, True, True])
    w = st.weather_settings()
    assert (w["snow_picture"], w["snow_size"]) == (name, 14.5) and D.snow_look_now is None
    st.save_map(); st.save_scene()
    z = str(tmp_path / "m.zip")
    st.export_map_zip(z)
    assert "texs/" + name in zipfile.ZipFile(z).namelist()
    with pytest.raises(ValueError):
        st.make_weather_dll(True, False, False, snow=True, snow_picture="vtoy_copos_mio_nada.tex")
    im = Image.new("RGBA", (64, 64), (255, 255, 255, 0))
    im.save(p)
    with pytest.raises(ValueError):
        st.own_snow_picture(p)


def test_snow_in_the_editors_view():
    from vtoy import particles
    cam, r, u = np.array([500.0, 200.0, -900.0]), np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
    v, idx = particles.snow(cam, r, u, 12.0, 4000, 120, 60, 8.0, -1.0)
    assert len(v) % 4 == 0 and len(idx) == len(v) // 4 * 6 and len(v) > 4000 and np.abs(v[:, :3] - cam).max() < 1100
    assert v[:, 6:].min() >= 0 and v[:, 6:].max() <= 1
    v2, _ = particles.snow(cam, r, u, 12.05, 4000, 120, 60, 8.0, -1.0)
    assert 2 < np.median(np.abs(v2[:40, 1] - v[:40, 1])) < 12              # (120 cm/s, half a tenth of a second)


def test_the_weathers_files_have_to_be_in_demo_vpk(tmp_path):
    """The flakes' picture only in the unpacked data: the game drew rain drops (seen in the user's video)."""
    from vtoy import vpk
    st = _map(tmp_path)
    data = tmp_path / "in"
    (data / "scns").mkdir(parents=True)
    (data / "scns" / "a.scn").write_bytes(b"x" * 40)
    pak = str(tmp_path / "demo.vpk")
    vpk.repack(str(data), pak)
    st.make_weather_dll(True, False, False, snow=True, snow_picture="big", snow_sound="gap", snow_vol=30)
    want = ["texs/vtoy_copos_grandes.tex", "hqwavs/vtoy_nieve_rendija_30.ogg", "lqwavs/vtoy_nieve_rendija_30.ogg"]
    files = st.weather_files(st.mode_dll_source())
    assert files == want and st.not_packed(files, pak) == want
    for f in want[:2]:
        (data / f).parent.mkdir(exist_ok=True)
        (data / f).write_bytes(b"y" * 30)
    vpk.repack(str(data), pak)
    os.utime(pak, (1, 1))
    assert st.not_packed(files, pak) == want[2:] and st.not_packed(files, str(tmp_path / "no.vpk")) == []
    assert st.weather_files(str(tmp_path / "nothing.dll")) == []
