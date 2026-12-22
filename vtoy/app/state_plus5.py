"""The game's list of maps (scenes.txt, next to demo.vpk) and checking every map at once.  Mixin of EditorState.

scenes.txt: one map per line, ``MODE MENUNAME SCENE`` (e.g. ``DESTROY D_ALMACEN MP_DO_ALMACEN``), MODE one of DM,
DMTEAM, CAPTURE, DESTROY; empty lines separate groups and are kept as they are.  The game's menu lists what is there."""
from __future__ import annotations

import os
import shutil
import time
from typing import List, Optional

LIST_NAME = "scenes.txt"
LIST_MODES = ("DM", "DMTEAM", "CAPTURE", "DESTROY")
MODE_OF_CODE = {"DM": "DM", "DMT": "DMTEAM", "B": "CAPTURE", "DO": "DESTROY", "CA": "DM", "CONT": "DMTEAM"}   # (Carrera Armada: a DM
#                                                             line; Congelados: a team deathmatch one - the menu's 99 points are the mode's own rounds)
NAME_PREFIX = {"DM": "DM_", "DMTEAM": "DMT_", "CAPTURE": "C_", "DESTROY": "D_"}
SCENE_PREFIX = {"DM": "MP_DM_", "DMTEAM": "MP_DMT_", "CAPTURE": "MP_B_", "DESTROY": "MP_DO_"}


def parse_list(text: str) -> List[dict]:
    """Lines of scenes.txt: {'kind': 'map', 'mode', 'name', 'scene'} / {'kind': 'blank'} / {'kind': 'other', 'raw'}."""
    out = []
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            out.append({"kind": "blank"})
        elif len(parts) >= 3 and parts[0].upper() in LIST_MODES:
            out.append({"kind": "map", "mode": parts[0].upper(), "name": parts[1], "scene": parts[2],
                        "extra": " ".join(parts[3:])})
        else:
            out.append({"kind": "other", "raw": line.rstrip()})
    return out


def list_text(entries: List[dict], newline: str = "\r\n") -> str:
    lines = []
    for e in entries:
        if e["kind"] == "map":
            lines.append(" ".join(x for x in (e["mode"], e["name"].strip(), e["scene"].strip(), e.get("extra", "")) if x))
        elif e["kind"] == "blank":
            lines.append("")
        else:
            lines.append(e.get("raw", ""))
    return newline.join(lines) + newline


def entry_for(scene_stem: str, mode: str) -> dict:
    """The line for a scene: MENUNAME = the mode's prefix + the scene's name without its own (MP_DO_ALMACEN ->
    D_ALMACEN)."""
    st = os.path.splitext(os.path.basename(scene_stem))[0].upper()
    if st.startswith("MP_CA_"):                  # Carrera Armada: a DM line named CA_...
        return {"kind": "map", "mode": mode, "name": "CA_" + st[6:], "scene": st, "extra": ""}
    if st.startswith("MP_CONT_"):                # Congelados (Freeze Tag): a team deathmatch line named CONT_...
        return {"kind": "map", "mode": mode, "name": "CONT_" + st[8:], "scene": st, "extra": ""}
    rest = st
    for p in sorted(SCENE_PREFIX.values(), key=len, reverse=True):
        if st.startswith(p):
            rest = st[len(p):]
            break
    else:
        if st.startswith("MP_"):
            rest = st[3:]
    return {"kind": "map", "mode": mode, "name": NAME_PREFIX.get(mode, "") + rest, "scene": st, "extra": ""}


def insert_entry(entries: List[dict], e: dict) -> List[dict]:
    """``e`` after the last line of its mode (else at the end)."""
    out = list(entries)
    last = max((i for i, x in enumerate(out) if x["kind"] == "map" and x["mode"] == e["mode"]), default=None)
    if last is None:
        while out and out[-1]["kind"] == "blank":
            out.pop()
        out.append(e)
    else:
        out.insert(last + 1, e)
    return out


class PlusOps5:
    # ================================================================================== scenes.txt
    def scenes_txt_path(self) -> str:
        """scenes.txt of the installation: next to demo.vpk (the game folder); the first found of the game folder, the
        folder above the data and the data itself; if none, where it should be (the game folder)."""
        cands = [getattr(self, "game_dir", "") or "", os.path.dirname(os.path.abspath(self.fs.root)),
                 os.path.abspath(self.fs.root)]
        for d in cands:
            if not d or not os.path.isdir(d):
                continue
            for f in os.listdir(d):
                if f.lower() == LIST_NAME:
                    return os.path.join(d, f)
        return os.path.join(next((d for d in cands if d), "."), LIST_NAME)

    def scenes_list(self) -> dict:
        """{'path', 'exists', 'entries', 'newline'}: scenes.txt read now."""
        p = self.scenes_txt_path()
        if not os.path.isfile(p):
            return {"path": p, "exists": False, "entries": [], "newline": "\r\n"}
        raw = open(p, "rb").read()
        nl = "\r\n" if b"\r\n" in raw else "\n"
        text = raw.decode("utf-8") if _is_utf8(raw) else raw.decode("latin-1")
        return {"path": p, "exists": True, "entries": parse_list(text), "newline": nl}

    def save_scenes_list(self, entries: List[dict], newline: str = "\r\n") -> str:
        """Write scenes.txt; the one it replaces becomes scenes.txt.bak (and the very first one is kept once as
        scenes.txt.orig)."""
        p = self.scenes_txt_path()
        bad = [e for e in entries if e["kind"] == "map" and (not e["name"].strip() or not e["scene"].strip()
                                                             or " " in e["name"].strip() or " " in e["scene"].strip())]
        if bad:
            raise ValueError("a line has an empty name or a space in its name / scene")
        if os.path.isfile(p):
            if not os.path.exists(p + ".orig"):
                shutil.copy2(p, p + ".orig")
            shutil.copy2(p, p + ".bak")
        tmp = p + ".tmp"
        with open(tmp, "wb") as f:
            f.write(list_text(entries, newline).encode("latin-1", "replace"))
        os.replace(tmp, p)
        n = sum(1 for e in entries if e["kind"] == "map")
        return f"{LIST_NAME} saved: {n} maps in the game's menu ({p})"

    def scene_stems(self) -> dict:
        """{STEM (upper): file name} of the scenes of the game."""
        return {os.path.splitext(n)[0].upper(): n for n in self.scene_names()}

    def scene_list_mode(self, scene_file: str, exact: bool = False) -> Optional[str]:
        """The scenes.txt mode of a scene, from the DLL it runs.  ``exact``: only when that DLL is one of the four
        standard ones (the game's own maps run DLLs of their own, e.g. mp_deathMatchChalet.dll for a team map)."""
        try:
            from .. import gamemode
            sc = self.fs.scene(scene_file)
            if exact:
                main = str(sc.main_module_name).rstrip("\0").lower()
                code = next((c for c, (_, m, _) in gamemode.MODES.items() if m.lower() == main), None)
                return MODE_OF_CODE.get(code)
            return MODE_OF_CODE.get(gamemode.mode_of(sc))
        except Exception:
            return None

    def scenes_list_problems(self, entries: List[dict], modes: bool = True) -> List[dict]:
        """[{'level', 'msg', 'index'}]: lines whose scene does not exist, twice the same scene, a mode that is not the
        scene's own; and the game's mp_ scenes that are not listed (not in the menu)."""
        stems = self.scene_stems()
        out, seen = [], {}
        for i, e in enumerate(entries):
            if e["kind"] == "other":
                out.append({"level": "warning", "msg": f"line {i + 1}: not understood ({e['raw'][:40]})", "index": i})
                continue
            if e["kind"] != "map":
                continue
            sc = e["scene"].upper()
            if sc not in stems:
                out.append({"level": "error", "msg": f"{e['name']}: there is no scene {sc}.scn (the menu shows a map "
                                                     "that does not open)", "index": i})
                continue
            if sc in seen:
                out.append({"level": "warning", "msg": f"{sc} is listed twice (lines {seen[sc] + 1} and {i + 1})",
                            "index": i})
            seen.setdefault(sc, i)
            if modes:
                m = self.scene_list_mode(stems[sc], exact=True)
                if m and m != e["mode"]:
                    out.append({"level": "warning", "msg": f"{sc}: listed as {e['mode']} but the scene plays {m}",
                                "index": i})
        for st_, fn in sorted(stems.items()):
            if st_.startswith("MP_") and st_ not in seen:
                out.append({"level": "info", "msg": f"{fn} is not in the list: it is not in the game's menu", "index": None,
                            "scene": fn})
        return out

    def in_scenes_list(self, scene_file: str) -> Optional[bool]:
        """Is the scene listed in scenes.txt?  None when there is no scenes.txt."""
        lst = self.scenes_list()
        if not lst["exists"]:
            return None
        st_ = os.path.splitext(os.path.basename(scene_file))[0].upper()
        return any(e["kind"] == "map" and e["scene"].upper() == st_ for e in lst["entries"])

    def fix_cont_line(self, scene_file: str) -> str:
        """A Congelados map listed as Destroy the target (as the 2.2 to 2.4 were, for the menu's 3 points): its line, with
        the mode it has now.  '' when there is nothing to change."""
        stem = os.path.splitext(os.path.basename(scene_file))[0].upper()
        lst = self.scenes_list()
        old = [e for e in lst["entries"] if e["kind"] == "map" and e["scene"].upper() == stem]
        want = MODE_OF_CODE["CONT"]
        if not stem.startswith("MP_CONT_") or not old or all(e["mode"] == want for e in old):
            return ""
        rest = [e for e in lst["entries"] if not any(e is x for x in old)]
        msg = self.save_scenes_list(insert_entry(rest, dict(old[0], mode=want)), lst["newline"])
        return f"{want} {old[0]['name']} {stem} (it was {old[0]['mode']}) - " + msg

    def add_to_scenes_list(self, scene_file: str, mode: Optional[str] = None, name: Optional[str] = None) -> str:
        """Add a scene to scenes.txt (after the others of its mode) and save it."""
        lst = self.scenes_list()
        stem = os.path.splitext(os.path.basename(scene_file))[0].upper()
        if any(e["kind"] == "map" and e["scene"].upper() == stem for e in lst["entries"]):
            return self.fix_cont_line(stem) or f"{stem} is already in {LIST_NAME}"
        mode = mode or self.scene_list_mode(scene_file) or "DM"
        e = entry_for(stem, mode)
        if name:
            e["name"] = name.strip().replace(" ", "_")
        msg = self.save_scenes_list(insert_entry(lst["entries"], e), lst["newline"])
        return f"{e['mode']} {e['name']} {e['scene']} added - " + msg

    def validate_map(self) -> list:
        """(ToolOps.validate_map) + is the map in the game's menu (scenes.txt)?"""
        out = super().validate_map()
        try:
            from ..opt import decal_name
            bad = [d for d in (self.opt.decals if self.opt is not None else [])
                   if decal_name(d.name) != d.name or self.fs.texture(decal_name(d.name) + ".tex") is None]
            for d in bad[:8]:
                n = decal_name(d.name)
                if n != d.name:
                    msg = f"decal '{d.name}': written as '{n}' when the map is saved (the game adds .tex itself)"
                else:
                    msg = f"decal '{d.name}': there is no texture {n}.tex - the game draws a white square"
                out.insert(0, {"level": "warning", "msg": msg, "pos": tuple(float(v) for v in d.position)})
            if bad:
                out = [r for r in out if r["level"] != "ok"]
        except Exception:
            pass
        try:
            if self.scene is not None and self.in_scenes_list(self.scene_name) is False:
                out.insert(0, {"level": "warning", "msg": f"{os.path.splitext(self.scene_name)[0]} is not in {LIST_NAME}: "
                                                          "the game's menu does not show it (Game & files > Maps in the "
                                                          "game's menu)", "pos": None})
                out = [r for r in out if r["level"] != "ok"]
        except Exception:
            pass
        return out

    # ================================================================================== zip install: its scenes
    def install_map_zip(self, zip_path: str) -> str:
        import zipfile
        msg = super().install_map_zip(zip_path)
        try:
            with zipfile.ZipFile(zip_path) as z:
                self.last_installed_scenes = [n.replace("\\", "/").split("/")[-1] for n in z.namelist()
                                              if n.replace("\\", "/").lower().startswith("scns/") and n.lower().endswith(".scn")]
        except Exception:
            self.last_installed_scenes = []
        try:
            self.last_installed_lines = self.install_scene_lines(zip_path)       # its scenes.txt line(s), if it has them
            self.last_installed_zip = zip_path
        except Exception:
            self.last_installed_lines = {}
        return msg

    # ================================================================================== every map at once
    def check_all_maps(self, progress=None, stop=None) -> List[dict]:
        """The map check of every scene of the game (loaded one by one in an editor of its own; the open map is not
        touched): [{'scene', 'errors', 'warnings', 'msgs', 'listed', 'seconds'}].  ``progress(i, n, name)``;
        ``stop()`` True ends it early."""
        from .state import EditorState
        names = sorted(self.scene_names(), key=str.lower)
        lst = self.scenes_list()
        listed = {e["scene"].upper() for e in lst["entries"] if e["kind"] == "map"} if lst["exists"] else None
        other = EditorState(self.fs.root)
        other.game_dir = getattr(self, "game_dir", "")
        out = []
        for i, name in enumerate(names):
            if stop is not None and stop():
                break
            if progress is not None:
                progress(i, len(names), name)
            t0 = time.time()
            stem = os.path.splitext(name)[0].upper()
            try:
                other.load(name)
                res = [r for r in other.validate_map() if r["level"] in ("error", "warning")]
            except Exception as e:
                res = [{"level": "error", "msg": f"does not open: {e}", "pos": None}]
            out.append({"scene": name, "errors": sum(r["level"] == "error" for r in res),
                        "warnings": sum(r["level"] == "warning" for r in res), "msgs": [r["msg"] for r in res],
                        "listed": None if listed is None else stem in listed, "seconds": time.time() - t0})
        return out


def _is_utf8(b: bytes) -> bool:
    try:
        b.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False
