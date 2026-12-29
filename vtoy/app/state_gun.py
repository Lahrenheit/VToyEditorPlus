"""Carrera Armada (gun game) of a map: its levels and its title, kept in the map's own pair of DLLs (vtoy/gungame.py)."""
from __future__ import annotations

import os
import shutil
from typing import Optional

from .. import gungame
from ..binutil import VStr


def _read(p: str) -> bytes:
    with open(p, "rb") as f:
        return f.read()


class GunOps:
    def gun_settings(self, path: str = "") -> Optional[dict]:
        """{"title", "armas"} of a Carrera Armada mode DLL changed here (the map's, or ``path``); None: not one, or as it came."""
        path = path or self.mode_dll_source()
        try:
            return gungame.settings(_read(path)) if path else None
        except OSError:
            return None

    def gun_levels(self, path: str = "") -> tuple:
        """(levels, title) the map plays with: [(weapon, kills, rounds)] x 12, and "" for the game's own title.  Levels None:
        the mode's DLLs are not there."""
        path = path or self.mode_dll_source() or self.find_game_dll(gungame.MODE)
        try:
            data = _read(path) if path else b""
        except OSError:
            data = b""
        r = gungame.settings(data) or {} if data else {}
        name = r.get("armas") or gungame.ARMAS
        beside = os.path.join(os.path.dirname(path), name) if path else ""
        armas = beside if beside and os.path.isfile(beside) and name != gungame.ARMAS else self.find_game_dll(name)
        try:
            return (gungame.levels(_read(armas)) if armas else None), r.get("title", "")
        except OSError:
            return None, r.get("title", "")

    def _gun_pair(self, stem: str, levels, title: str, out_dir: str = "", weather=None, bolts=None) -> tuple:
        """The pair of DLLs of the map ``stem``, from the mode's own.  -> (mode DLL's name, {name: path})"""
        src, arm = self.find_game_dll(gungame.MODE), self.find_game_dll(gungame.ARMAS)
        if not src or not arm:
            raise ValueError(f"{gungame.MODE} and {gungame.ARMAS} were not found: pick the game folder that has Carrera Armada")
        usual = gungame.levels(_read(arm))
        if usual is None:
            raise ValueError(f"this is not the {gungame.ARMAS} the editor knows")
        levels = gungame.check(levels or usual)
        own = [tuple(x) for x in levels] != [tuple(x) for x in usual]
        std = (gungame.settings(_read(src)) or {}).get("title", "")       # (the installed one can have a title already)
        if not own and title == std and not (weather and weather[0]) and not (bolts and bolts["tornado"]):
            return gungame.MODE, {}
        out_dir = out_dir or self.export_dir()
        os.makedirs(out_dir, exist_ok=True)
        name = f"{gungame.MODE[:-4]}_{stem}.dll"
        aname = f"{gungame.ARMAS[:-4]}_{stem}.dll" if own else gungame.ARMAS
        out = {name.lower(): os.path.join(out_dir, name)}
        tmp = os.path.join(out_dir, name + ".tmp")
        shutil.copyfile(src, tmp)
        try:
            if weather is not None:
                self._apply_weather_other(tmp, weather)
            gungame.patch_mode(tmp, tmp, title, aname)
            self._put_bolts(tmp, bolts)
            if own:
                a = os.path.join(out_dir, aname)
                gungame.patch_armas(arm, a + ".tmp", levels, name)
                os.replace(a + ".tmp", a)
                out[aname.lower()] = a
            os.replace(tmp, out[name.lower()])
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        return name, out

    def make_gun_dll(self, levels=None, title: str = gungame.TITLE) -> str:
        """Carrera Armada on THIS map with those levels and title: its own pair of DLLs in the export folder (they go in its
        zip); everything as the mode comes: the mode's own DLLs."""
        src = self.mode_dll_source()
        weather = None
        if self.game_mode() == "CA" and src:
            try:
                weather = self._weather_other(_read(src))
            except (OSError, ValueError):
                weather = None
        title = gungame.clean_text(title)[:40]
        name, made = self._gun_pair(self.map_stem(), levels, title, weather=weather, bolts=self.bolt_settings(src) if src else None)
        self.push_undo(False, "Carrera Armada")
        gone = (gungame.MODE[:-4].lower() + "_", gungame.ARMAS[:-4].lower() + "_")
        self.custom_dlls = {**{k: v for k, v in getattr(self, "custom_dlls", {}).items() if not k.startswith(gone)}, **made}
        self.scene.main_module_name = VStr((name + "\0").encode("cp1252"))
        self.dirty_scene = True
        self._wg_key = None
        lv, _t = self.gun_levels()
        n = sum(k for _w, k, _r in lv or [])
        if not made:
            return f"{name}: Carrera Armada as it comes ({n} kills to win)"
        return (f"{', '.join(sorted(os.path.basename(p) for p in made.values()))}: Carrera Armada with this map's own levels and title "
                f"({n} kills to win). Save the scene and export the map: its zip takes them, with their server copies. The mode's "
                f"own DLLs stay as they were")

    def _gun_renamed(self, path: str, rep: list) -> None:
        """The map was renamed: its copy of the mode DLL (already at ``path``, its new name) and the weapons' one go together."""
        made = {os.path.basename(path).lower(): path}
        old = (gungame.settings(_read(path)) or {}).get("armas", "")
        a = gungame.relink(path, self.find_game_dll(old))
        if a:
            made[os.path.basename(a).lower()] = a
        self.scene.main_module_name = VStr((os.path.basename(path) + "\0").encode("cp1252"))
        self.custom_dlls = dict(getattr(self, "custom_dlls", {}), **made)
        rep += ["dll/" + os.path.basename(p) for p in made.values() if "dll/" + os.path.basename(p) not in rep]
