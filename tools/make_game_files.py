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
# the game's own DLLs: the engine's (not mp_...), the ones the game's own scenes use (their mode and modules), the
# weapons and what a mode loads itself.  A game folder also holds DLLs of maps people made (mp_CaptureTheFlag_Cyr of
# mp_b_cyr): those are not the game's - a map that uses one takes it in its zip (they are not in every game).
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from vtoy.scn import Scene                                    # noqa: E402
from vtoy import gamemode, modules                            # noqa: E402
used = set()
scn_dir = os.path.join(src, "scns")
if os.path.isdir(os.path.join(scn_dir, "scns")):
    scn_dir = os.path.join(scn_dir, "scns")
for f in os.listdir(scn_dir) if os.path.isdir(scn_dir) else []:
    if f.lower().endswith(".scn"):
        try:
            s = Scene.load(os.path.join(scn_dir, f))
        except Exception:
            continue
        used.add(str(s.main_module_name).rstrip("\0").lower())
        used.update(str(r.module_name).rstrip("\0").lower() for r in s.modules)
used.update((d + ".dll").lower() for d in list(modules.WEAPON_DLL.values()) + list(modules.WEAPONS))
for m in list(used):
    used.update((c if c.lower().endswith(".dll") else c + ".dll").lower() for c in gamemode.COMPANION_DLLS.get(m, []))
for top in ("comun", "clientedlls"):                 # (not the copies made for a map either: <x>_mp_<map>, @)
    for d, _sub, files in os.walk(os.path.join(src, top), followlinks=True):
        for f in files:
            low = f.lower()
            if low.endswith(".dll") and "@" not in low and "_mp_" not in low \
                    and (not low.startswith("mp_") or low in used):
                names.add("dll/" + low)
with open(out, "w", encoding="utf-8") as fh:
    fh.write("# Torrente Online's own files (made by tools/make_game_files.py)\n")
    fh.write("\n".join(sorted(names)) + "\n")
print(len(names), "->", out)
