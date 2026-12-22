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
