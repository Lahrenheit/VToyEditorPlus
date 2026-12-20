"""Writes vtoy/assets/game_files.txt: the files of Torrente Online's own data (scns, nfos, texs, keys), lower case, from
an unpacked copy of the game (VTOY_DATA or the folder given). The editor uses it to tell the game's files from a map's."""
import os
import sys

src = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("VTOY_DATA", "")
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vtoy", "assets", "game_files.txt")
names = set()
for top in ("scns", "nfos", "texs", "keys"):
    base = os.path.join(src, top)
    if os.path.isdir(os.path.join(base, top)):            # a copy kept as <top>/<top>/...
        base = os.path.join(base, top)
    for d, _sub, files in os.walk(base, followlinks=True):
        for f in files:
            if f.lower().endswith((".bak", ".tmp")):
                continue
            rel = os.path.relpath(os.path.join(d, f), base).replace(os.sep, "/").lower()
            names.add(top + "/" + rel)
for top in ("comun", "clientedlls"):                 # the game's own DLLs (not the copies made for a map: <x>_mp_<map>, @)
    for d, _sub, files in os.walk(os.path.join(src, top), followlinks=True):
        for f in files:
            low = f.lower()
            if low.endswith(".dll") and "@" not in low and "_mp_" not in low:
                names.add("dll/" + low)
with open(out, "w", encoding="utf-8") as fh:
    fh.write("# Torrente Online's own files (made by tools/make_game_files.py)\n")
    fh.write("\n".join(sorted(names)) + "\n")
print(len(names), "->", out)
