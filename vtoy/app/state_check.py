"""What would go wrong in the game, looked at before playing: DLLs that are not in its folder, old copies of Congelados, maps
without their bots' file, their picture or their line in scenes.txt, and what is left over in demo.vpk.  Mixin of EditorState."""
from __future__ import annotations

import os
from typing import List, Optional

from .. import audio, dllpatch, freezetag, legacy, lightning, vpk
from .. import settings as _settings
from ..language import tr


class CheckOps:
    def check_skipped(self) -> List[str]:
        """The maps the check leaves out (half done ones...), lower case."""
        got = _settings.load().get("check_skip")
        return [str(x).lower() for x in got] if isinstance(got, list) else []

    def check_skip(self, scene: str, on: bool) -> None:
        was = self.check_skipped()
        now = sorted(set(was) | {scene.lower()} if on else set(was) - {scene.lower()})
        _settings.set("check_skip", now)

    def _check_dlls(self) -> Optional[dict]:
        """{lower case name: name} of the game's DLL folder; None when it is not the game's (no team deathmatch DLL there)."""
        d = self.std_dlls_folder("game")
        try:
            have = {f.lower(): f for f in os.listdir(d)} if d else {}
        except OSError:
            return None
        return have if freezetag.BASE_DLL.lower() in have else None

    def play_check(self, vpk_out: str = "", progress=None, cancel=None) -> dict:
        """{'general': [row], 'maps': [{'scene', 'rows'}], 'looked': how many maps, 'copies': freeze_copies()}, row: {'kind', 'level'
        ('error': it does not open or play well, 'warning', 'info'), 'msg'}.  Kinds: dll, freeze, map, bots, picture, menu, vpk."""
        general: List[dict] = []
        row = lambda kind, level, msg: {"kind": kind, "level": level, "msg": msg}              # noqa: E731
        copies = self.freeze_copies()
        for r in copies:
            if r["state"] in ("old", "unknown"):
                general.append(row("freeze", "warning", tr("{0} ({1}): an old copy of Congelados").replace("{0}", r["name"]).replace(
                    "{1}", tr(r["where"])) + (": " + tr("convert its map again") if r["state"] == "unknown" else "")))
        have = self._check_dlls()
        if have is None:
            general.append(row("dll", "warning", tr("the game's DLL folder was not found: its DLLs were not looked at (Settings > Game DLL folder)")))
        listed = self._check_list(general, row)
        groups = self.bot_groups() if self._has_bots() else {}
        status = {n: s for k, s in self.bot_status(groups).items() for n in groups[k]} if groups else {}
        self._check_vpk(vpk_out, general, row)
        names = [n for n in self.scene_names() if n.lower().startswith("mp_")]
        skip, maps = set(self.check_skipped()), []
        for i, name in enumerate(names):
            if cancel is not None and cancel():
                break
            if progress:
                progress(i / max(1, len(names)), name)
            if name.lower() in skip:
                continue
            rows = self._check_scene(name, have, row)
            stem = os.path.splitext(name)[0]
            if have is not None:
                gone = self.not_packed(self.weather_files(os.path.join(self.std_dlls_folder("game"), self._main_dll(name))), vpk_out)
                if gone:
                    rows.append(row("vpk", "warning", tr("its weather is not whole: {0} not in {1} (repackage the VPK)")
                                    .replace("{0}", ", ".join(gone)).replace("{1}", os.path.basename(vpk_out))))
            if status.get(name) == "none":
                rows.append(row("bots", "warning", tr("the bots have no file for it: they stay still or go into the walls")))
            if not self.fs.find(f"texs/{stem}-tbn.tex") and not self._file_named("texs", f"{stem}-tbn.tex"):
                rows.append(row("picture", "info", tr("it has no picture for the game's menu")))
            if listed is not None:
                for level, msg in listed.get(stem.upper(), [("info", tr("it is not in scenes.txt: it does not come out in the game's menu"))]):
                    rows.append(row("menu", level, msg))
            if rows:
                maps.append({"scene": name, "rows": rows})
        worst = {"error": 0, "warning": 1, "info": 2}
        maps.sort(key=lambda m: (min(worst[r["level"]] for r in m["rows"]), m["scene"].lower()))
        return {"general": general, "maps": maps, "looked": len(names), "copies": copies}

    def check_to_play(self, scene: str) -> List[str]:
        """What keeps this map from opening or from being played (nothing of what is only worth a look)."""
        have = self._check_dlls() if scene.lower().startswith("mp_") else None               # (the campaign has its own DLLs)
        rows = self._check_scene(scene, have, lambda kind, level, msg: {"kind": kind, "level": level, "msg": msg})
        return [r["msg"] for r in rows if r["level"] == "error"]

    def _main_dll(self, scene: str) -> str:
        try:
            return str(self.fs.scene(scene).main_module_name).rstrip("\0") or "-"
        except Exception:
            return "-"

    def _has_bots(self) -> bool:
        d = self.bots_dir()
        return bool(d and os.path.isdir(d) and any(f.lower().endswith(".txt") for f in os.listdir(d)))

    def _check_list(self, general: list, row) -> Optional[dict]:
        """{STEM: [(level, message)]} of the maps scenes.txt lists; None without that file."""
        lst = self.scenes_list()
        if not lst["exists"]:
            general.append(row("menu", "warning", tr("scenes.txt was not found: what the game's menu shows was not looked at")))
            return None
        out: dict = {e["scene"].upper(): [] for e in lst["entries"] if e["kind"] == "map"}
        for p in self.scenes_list_problems(lst["entries"]):
            if p["index"] is None:
                continue
            e = lst["entries"][p["index"]]
            stem = e["scene"].upper() if e["kind"] == "map" else ""
            if stem and p["level"] != "error":
                out[stem].append((p["level"], "scenes.txt: " + tr(p["msg"])))
            else:
                general.append(row("menu", p["level"], "scenes.txt: " + tr(p["msg"])))
        return out

    def _check_vpk(self, vpk_out: str, general: list, row) -> None:
        if not vpk_out or not os.path.isfile(vpk_out):
            return
        base = os.path.basename(vpk_out)
        try:
            old = [e for e in vpk.table_of(vpk_out) if e.type == vpk.FILE and vpk.is_spare(e.name)]
            todo = vpk.pending(self.fs.root, vpk_out)
        except Exception as e:
            general.append(row("vpk", "warning", f"{base}: {e}"))
            return
        if todo:
            general.append(row("vpk", "warning", tr("{0} changes are not in {1} yet: the game does not see them").replace("{0}", str(len(todo)))
                               .replace("{1}", base)))
        if old:
            general.append(row("vpk", "info", tr("{0} has {1} old copies (.bak) the game does not use: {2} MB less when it is repackaged")
                               .replace("{0}", base).replace("{1}", str(len(old))).replace("{2}", f"{sum(e.size for e in old) / 1e6:.0f}")))

    @staticmethod
    def weather_files(dll: str) -> List[str]:
        """The files the weather of a mode DLL asks the game for: the snow's picture, its rain, wind and thunder."""
        try:
            with open(dll, "rb") as f:
                d = f.read()
            t = dllpatch.weather_snow(d).get("texture")
            out = ["texs/" + t] if t else []
            for n in dllpatch.shower_sound_names(d):
                out += [x for x in audio.game_ogg_names("wavs/" + os.path.basename(n.replace("\\", "/"))) if x not in out]
            falls = lightning.settings(d)
            if falls:
                out += lightning.files(falls)
            return out
        except (OSError, ValueError):
            return []

    def not_packed(self, files: List[str], vpk_out: str) -> List[str]:
        """Those of ``files`` that are not in demo.vpk, where the game reads them from ([] when it cannot be told)."""
        try:
            tag = (vpk_out, os.path.getmtime(vpk_out), os.path.getsize(vpk_out))
            if getattr(self, "_packed", (None,))[0] != tag:
                self._packed = (tag, {e.path.lower().lstrip("/") for e in vpk.table_of(vpk_out) if e.type == vpk.FILE})
        except (OSError, ValueError):
            return []
        return [f for f in files if f.lower() not in self._packed[1]]

    def _check_scene(self, name: str, have: Optional[dict], row) -> List[dict]:
        """The files the scene asks for: its map (.opt), its floor (.hm) and its DLLs."""
        rows: List[dict] = []
        try:
            sc = self.fs.scene(name)
        except Exception as e:
            return [row("map", "error", tr("the scene does not open: {0}").replace("{0}", str(e) or repr(e)))]
        try:
            rel = legacy.resolve_map(sc, lambda n: self.fs.find(n) is not None)
        except Exception:
            rel = ""
        for f in (str(rel).replace("\\", "/"), str(sc.heightmap_name).rstrip("\0").replace("\\", "/")):
            if f and self.fs.find(f) is None:
                rows.append(row("map", "error", tr("{0} is missing").replace("{0}", f)))
        if have is None:
            return rows
        main = str(sc.main_module_name).rstrip("\0")
        gone = {}
        for n in [main] + [str(r.module_name).rstrip("\0") for r in sc.modules]:
            if n.lower().endswith(".dll") and n.lower() not in have:
                gone.setdefault(n.lower(), n)
        for low, n in gone.items():
            what = tr("its game mode does not start") if low == main.lower() else tr("that object does not come out")
            rows.append(row("dll", "error", tr("{0} is not in the game's DLL folder: {1}").replace("{0}", n).replace("{1}", what)))
        if main.lower().startswith("mp_freezetag_") and freezetag.STANDARD.lower() not in have and self._has_bots():
            rows.append(row("dll", "warning", tr("{0} is not in the game's DLL folder: the bots do not know who is frozen on this map")
                            .replace("{0}", freezetag.STANDARD)))
        return rows
