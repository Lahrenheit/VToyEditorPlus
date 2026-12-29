"""The weather of the panel put on several maps at once, without opening them: on a copy of each one beside it (mp_dmt_x ->
mp_dmt_x_clima, with the same .opt and .hm) or on the maps themselves."""
from __future__ import annotations

import os
import re
from typing import List, Optional

from ..language import tr


class WeatherManyOps:
    WX_SUFFIX = "_clima"
    WX_LONGEST = 23                                          # (texs/<map>-tbn.tex: 31 letters, as the longest of the game's)

    def weather_copy_name(self, scene: str, suffix: str = "") -> str:
        """mp_dmt_garaje.scn -> mp_dmt_garaje_clima; one that ends so already: itself."""
        stem, end = os.path.splitext(os.path.basename(scene))[0], suffix or self.WX_SUFFIX
        return stem if stem.lower().endswith(end.lower()) else stem + end

    def weather_many(self, names, args=(), kwargs: Optional[dict] = None, copies: bool = True, suffix: str = "", sky: str = "", haze: tuple = (),
                     to_list: bool = True, to_game: bool = True, zips: bool = False, info: Optional[dict] = None, bots: bool = False,
                     progress=None, cancel=None) -> List[dict]:
        """``args``, ``kwargs``: what make_weather_dll takes, the same for all.  ``copies``: each scene of ``names`` gets one beside it
        (<name><suffix>.scn, the same .opt / .hm; nothing of the first one is written) - one made here before gets the new weather; else the
        scenes themselves, whose .scn as it was stays as .bak.  ``sky``: 'storm' (dark sky and fog) or 'sand' (``haze``: picture, metres one sees);
        both are the scene's.  ``to_list``: a copy's line in scenes.txt; ``to_game``: the DLL in the game's folder (and the server's);
        ``zips``: each map's zip; ``bots``: a copy's ways for the bots, those of its first map.
        -> [{'scene', 'new', 'dll', 'zip', 'notes', 'error'}]"""
        end = suffix or self.WX_SUFFIX
        if copies and not re.fullmatch(r"[A-Za-z0-9_\-]+", end):
            raise ValueError(tr("the name may only contain letters, digits, _ and -"))
        names = [n for n in (names or []) if n]
        out, n = [], max(1, len(names))
        for i, name in enumerate(names):
            if cancel is not None and cancel():
                break
            old = os.path.splitext(name)[0]
            new = self.weather_copy_name(name, end) if copies else old
            copy = new.lower() != old.lower()
            res = {"scene": name, "new": new + ".scn", "dll": "", "zip": "", "notes": [], "error": ""}
            out.append(res)
            if progress:
                progress(i / n, name)
            made = []
            try:
                there = self._file_named("scns", new + ".scn") if copy else ""
                if (new + ".scn").lower() == str(getattr(self, "scene_name", "") or "").lower():
                    raise ValueError(tr("it is the open map: put the weather on it with Apply, or open another one"))
                if copy and len(new) > self.WX_LONGEST:
                    raise ValueError(tr("{0} is too long a name for its menu picture ({1} letters at most): use a shorter ending")
                                     .replace("{0}", new).replace("{1}", str(self.WX_LONGEST)))
                o = self._other_state(name)
                if there:                                # made here before: the new weather in place of the one it has
                    c = self._other_state(os.path.basename(there))
                    if str(c.scene.map_name).lower() != str(o.scene.map_name).lower() or \
                            not str(c.scene.main_module_name).rstrip("\0").lower().endswith(f"_{new.lower()}.dll"):
                        raise ValueError(tr("there is already a {0}: it stays as it was").replace("{0}", new + ".scn"))
                    o = c
                elif copy:
                    src = o.mode_dll_source()
                    if src and o.gun_settings(src):
                        raise ValueError(tr("it plays Carrera Armada, with two DLLs of its own: open it, save it under another name and put the weather there"))
                    if src and o.scene.main_module_name:                    # (its DLL is found by its name; from here on it is the new map)
                        o.__dict__["_custom_dlls"] = {str(o.scene.main_module_name).rstrip("\0").lower(): src}
                    o.scene.path = os.path.join(os.path.dirname(o.scene.path), new + ".scn")
                    o.scene_name = new + ".scn"
                msg = o.make_weather_dll(*args, **(kwargs or {}))
                res["notes"] += [w.split(";")[0].split(". Copy it")[0].strip() for w in msg.split("WARNING:")[1:]]
                dll = str(o.scene.main_module_name).rstrip("\0")
                if sky == "storm":
                    o.storm_preset()
                elif sky == "sand" and haze:
                    o.sand_haze(*haze)
                path = o.scene.path
                if not copy or there:
                    self._backup(path)
                else:
                    made.append(path)
                o.scene.save(path)
                if copy:
                    made += self._cont_picture(old, new)
                res["dll"] = dll
                self.fs.rescan()
                if copy and not self.fs.find(f"texs/{new}-tbn.tex"):
                    self._cont_draw_picture(o, new, res["notes"])
                dst = o.custom_dlls.get(dll.lower(), "")
                if to_game and dst:
                    self._put_freeze_dll(dst, dll, res["notes"])
                if to_list and copy:
                    self.add_to_scenes_list(new + ".scn")
                if bots and copy:
                    from .. import botnav
                    k, k0 = botnav.key_of(new), botnav.key_of(old)
                    if k in self.bot_groups():
                        r = self.make_bot_ways([k], keep=True, to_game=to_game, like={k: k0})[0]
                        res["notes"] += [r["error"]] if r["error"] else r["notes"]
                if zips:
                    r = self.export_scene_zips([new + ".scn"], "", info)[0]
                    res["zip"] = r["zip"]
                    if r["error"]:
                        res["notes"].append(r["error"])
            except Exception as e:                       # one map that fails does not stop the others
                res["error"] = str(e) or repr(e)
                if not res["dll"]:
                    for p in made:
                        if os.path.exists(p):
                            os.remove(p)
                    self.fs.rescan()
            self.log(f"{name} -> {res['new']}: " + (res["error"] or ", ".join([res["dll"]] + res["notes"])))
            if progress:
                progress((i + 1.0) / n, name)
        return out
