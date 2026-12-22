"""Makes the sounds of Congelados (vtoy/assets/sounds/vtoy_hielo_*.ogg): somebody freezes, the ice breaks, the ice creaks (needs
ffmpeg with libvorbis; the editor only copies them)."""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from vtoy import audio  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    for kind, name in (("freeze", "vtoy_hielo_congelar"), ("break", "vtoy_hielo_romper"), ("creak", "vtoy_hielo_cruje")):
        wav = audio.write_wav(audio.ice_wave(kind, 44100), os.path.join(tmp, kind + ".wav"), 44100)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ar", "22050", "-ac", "1", "-c:a", "libvorbis", "-q:a", "6",
                        "-map_metadata", "-1", os.path.join(ROOT, "vtoy", "assets", "sounds", name + ".ogg")], check=True)
