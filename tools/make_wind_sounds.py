"""Makes vtoy/assets/sounds/*.ogg, the winds of the snow, the rain and the thunder (needs ffmpeg with libvorbis; the editor only copies them).
The snow's is tools/sounds/vtoy_nieve_viento.wav with its bass (84 % of it was under 300 Hz: mute on small speakers) cut
and the rest brought up; the blizzard's is made by audio.make_wind_wav, the others by audio.wind_wave.  vtoy_nieve_viento.wav goes
with the editor too, to listen to it there (the others are made on the spot)."""
import os
import shutil
import subprocess
import sys
import tempfile
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from vtoy import audio, weather_sounds  # noqa: E402
from vtoy.app.state_more2 import NewMapOps as Ops  # noqa: E402


WIND_FILES = {"breeze": "vtoy_nieve_brisa", "hush": "vtoy_nieve_copos", "trees": "vtoy_nieve_arboles",
              "gusts": "vtoy_nieve_rafagas", "whistle": "vtoy_nieve_silbido", "gale": "vtoy_nieve_temporal",
              "night": "vtoy_nieve_noche", "mountain": "vtoy_nieve_montana", "gap": "vtoy_nieve_rendija", "sleet": "vtoy_nieve_granizo",
              "creak": "vtoy_nieve_crujidos", "drift": "vtoy_nieve_arrastre"}


def brighten(src: str, dst: str) -> str:
    with wave.open(src) as w:
        rate, a = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768.0
    spec = np.fft.rfft(a)                              # the whole loop at once: its end still meets its start
    f = np.fft.rfftfreq(len(a), 1.0 / rate)
    x = (f / 260.0) ** 2
    gain = (1.0 + x) ** 0.75 * (f / 300.0) ** 3 / (1.0 + (f / 300.0) ** 3) / (1.0 + (f / 2500.0) ** 4)
    y = np.fft.irfft(spec * gain, len(a))
    y = np.tanh(y / y.std() * 0.2)
    with wave.open(dst, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((y * 32767).astype("<i2").tobytes())
    return dst


with tempfile.TemporaryDirectory() as tmp:
    made = {"vtoy_nieve_viento": brighten(os.path.join(ROOT, "tools", "sounds", "vtoy_nieve_viento.wav"),
                                          os.path.join(tmp, "a.wav")),
            "vtoy_ventisca": audio.make_wind_wav(os.path.join(tmp, "b.wav"), "blizzard")}
    shutil.copyfile(made["vtoy_nieve_viento"], os.path.join(ROOT, "vtoy", "assets", "sounds", "vtoy_nieve_viento.wav"))
    for kind, name in WIND_FILES.items():
        made[name] = audio.write_wav(audio.wind_wave(kind), os.path.join(tmp, name.split("/")[-1] + ".wav"))
    for table, wave_of in ((Ops.RAIN_SOUNDS, weather_sounds.rain_wave), (Ops.THUNDER_FILES, weather_sounds.thunder_wave),
                           (Ops.SAND_SOUNDS, weather_sounds.sand_wave)):
        for kind, name in table.items():
            made[os.path.basename(name)[:-4]] = audio.write_wav(wave_of(kind), os.path.join(tmp, name.split("/")[-1] + ".wav"))
    for name, wav in made.items():
        if os.path.isfile(os.path.join(ROOT, "vtoy", "assets", "sounds", name + ".ogg")) and "all" not in sys.argv:
            continue                                       # (made already: the same file)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-c:a", "libvorbis", "-q:a", "5", "-map_metadata",
                        "-1", os.path.join(ROOT, "vtoy", "assets", "sounds", name + ".ogg")], check=True)
