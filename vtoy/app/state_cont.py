"""Team deathmatch maps turned into Congelados ones, several at once and without opening them: a new scene for each
(mp_dmt_x -> mp_cont_x) that uses the same .opt and .hm as the first one, with the mode's DLL."""
from __future__ import annotations

import os
import shutil
from typing import List, Optional

from .. import freezetag, gamemode
from ..binutil import VStr
from ..language import tr


def _read(p: str) -> bytes:
    with open(p, "rb") as f:
        return f.read()


class ContOps:
    def cont_name_of(self, scene: str) -> str:
        """mp_dmt_garaje.scn -> mp_cont_garaje"""
        stem = os.path.splitext(os.path.basename(scene))[0]
        low = stem.lower()
        cut = len("mp_dmt_") if low.startswith("mp_dmt_") else len("mp_") if low.startswith("mp_") else 0
        return freezetag.PREFIX + stem[cut:]

    def dmt_scenes(self) -> List[str]:
        """The team deathmatch maps: by the DLL they run, or by their name (mp_dmt_chalet runs one of its own)."""
        codes = self.scene_mode_codes()
        return sorted((n for n in self.scene_names() if codes.get(n) == "DMT" or n.lower().startswith("mp_dmt_") and codes.get(n) != "CONT"),
                      key=str.lower)

    def _other_state(self, name: str):
        """An editor of its own on the scene ``name`` (as it is on disk): the open map stays as it is."""
        o = type(self).__new__(type(self))
        o.__dict__.update(fs=self.fs, log=lambda *a: None, scene=None, scene_name="", opt=None, geometry=None, selection=None,
                          dirty_scene=False, dirty_map=False, needs_rebake=False, library=None, _catalog=None, _undo_off=True)
        for k in ("game_dir", "dll_dirs"):
            if k in self.__dict__:
                o.__dict__[k] = self.__dict__[k]
        if name.lower() == str(getattr(self, "scene_name", "") or "").lower():
            o.__dict__["_custom_dlls"] = dict(self.custom_dlls)          # (the DLLs made this session)
        o.scene, o.scene_name = self.fs.scene(name), name
        return o

    def convert_to_cont(self, names, rules: Optional[dict] = None, to_list: bool = True, to_game: bool = True, zips: bool = False,
                        info: Optional[dict] = None, progress=None, cancel=None, bots: bool = False) -> List[dict]:
        """Each team deathmatch scene of ``names`` as a Congelados one, beside it: mp_cont_<name>.scn, with the same .opt / .hm
        (nothing of the first map is written), its menu picture, and mp_FreezeTag.dll (a DLL of its own when the map had
        weapons, rain or ``rules`` of its own).  ``to_list``: its DMTEAM line in scenes.txt; ``to_game``: the DLL in the
        game's folder (and the server's, when it is chosen); ``zips``: each map's zip too; ``bots``: its ways for the bots
        (the ones of its deathmatch map when it has them).  A map without a menu picture gets one made.
        -> [{'scene', 'new', 'dll', 'zip', 'notes', 'error'}]"""
        names = [n for n in (names or []) if n]
        out, n = [], max(1, len(names))
        for i, name in enumerate(names):
            if cancel is not None and cancel():
                break
            new = self.cont_name_of(name)
            res = {"scene": name, "new": new + ".scn", "dll": "", "zip": "", "notes": [], "error": ""}
            out.append(res)
            if progress:
                progress(i / n, name)
            made = []
            try:
                if self._file_named("scns", new + ".scn"):
                    raise ValueError(tr("there is already a {0}: it stays as it was").replace("{0}", new + ".scn"))
                o = self._other_state(name)
                was = str(o.scene.main_module_name).rstrip("\0")
                if gamemode.mode_of(o.scene) == "CONT":
                    raise ValueError(tr("it plays Congelados already"))
                path = os.path.join(os.path.dirname(o.scene.path), new + ".scn")
                src = o.mode_dll_source()                 # (a team deathmatch one, whatever its name: with all that it does)
                src = src if o.is_dmt_dll(src) else ""
                weather = o._weather_other(_read(src)) if src else None
                o.scene.path, o.scene_name = path, new + ".scn"               # (from here on it is the new map)
                there = o.mode_dll_source() or ""
                stock = o.find_game_dll(freezetag.BASE_DLL)
                if not src:
                    src = stock
                    if was.lower() != freezetag.BASE_DLL.lower():
                        res["notes"].append((tr("{0} is another mode's: what it did on that map is not in this one") if there else
                                             tr("{0} was not found: what it did on that map (rain, weapons...) is not in this one")).replace("{0}", was))
                elif stock and not self._same_dll(src, stock):
                    res["notes"].append(tr("it keeps what {0} does").replace("{0}", was))
                if not src:
                    raise ValueError(tr("the game's {0} was not found: pick the game folder").replace("{0}", freezetag.BASE_DLL))
                dll, dst, _b = o._build_mode_dll(src, weather=weather, frozen=freezetag.full(rules))
                o.scene.main_module_name = VStr((dll + "\0").encode("cp1252"))
                freezetag.make_ice(self.fs.root, o.freeze_settings(dst))
                o.scene.save(path)                       # (not looked over: only its DLL is another; two of the game's own maps have
                #                                          no mp_CameraStartPosition and play well)
                made.append(path)
                pic = self._cont_picture(os.path.splitext(name)[0], new)
                made += pic
                res["dll"] = dll
                self.write_server_dll(dst, dll)
                self.fs.rescan()
                if not self.fs.find(f"texs/{new}-tbn.tex"):
                    self._cont_draw_picture(o, new, res["notes"])
                if to_game:
                    self._put_freeze_dll(dst, dll, res["notes"])
                if to_list:
                    self.add_to_scenes_list(new + ".scn", "DMTEAM")
                if bots:
                    from .. import botnav
                    k, k0 = botnav.key_of(new), botnav.key_of(name)
                    r = self.make_bot_ways([k], keep=True, to_game=to_game, like={k: k0})[0]
                    res["notes"] += [r["error"]] if r["error"] else r["notes"]
                    res["bots"] = r["file"]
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

    @staticmethod
    def _same_dll(a: str, b: str) -> bool:
        return os.path.abspath(a) == os.path.abspath(b) or _read(a) == _read(b)

    def _cont_picture(self, old: str, new: str) -> List[str]:
        """The map's picture in the game's menu (texs/<map>-tbn.tex), under the new name; wherever it is under texs, and from
        its .dds when there is no .tex (the game reads only .tex).  -> the files written."""
        dst = os.path.join(self.fs.root, "texs", f"{new}-tbn.tex")
        if self.fs.find(f"texs/{new}-tbn.tex"):
            return []
        src = self.fs.find(f"texs/{old}-tbn.tex") or self._file_named("texs", f"{old}-tbn.tex")
        if src:
            shutil.copyfile(src, dst)
            return [dst]
        src = self._file_named("texs", f"{old}-tbn.dds")
        if src:
            try:
                from ..tex import Texture
                Texture.from_dds(src).save(dst)
                return [dst]
            except Exception as e:
                self.log(f"{os.path.basename(src)}: {e!r}")
        return []

    def _cont_draw_picture(self, o, new: str, notes: list) -> None:
        """The first map has no picture for the game's menu: one is drawn of the map from above, to change it later."""
        from .. import legacy
        try:
            rel = legacy.resolve_map(o.scene, lambda x: self.fs.find(x) is not None)
            had = set(self.fs._opt)
            o.opt = self.fs.map(rel)
            for k in set(self.fs._opt) - had:
                del self.fs._opt[k]
            o.save_preview(o.map_preview_picture(), "tex")
            notes.append(tr("it had no picture for the game's menu: one was made (Map preview changes it)"))
        except Exception as e:
            notes.append(tr("it has no picture for the game's menu ({0})").replace("{0}", str(e) or repr(e)))

    def _put_freeze_dll(self, src: str, name: str, notes: list) -> None:
        """The mode's DLL where the game (and the server) loads it from.  A newer mp_FreezeTag.dll there stays."""
        srv = os.path.join(self.server_copy_dir(), name)
        done = False
        for where, p in ((self.std_dlls_folder("game"), src), (self.std_dlls_folder("server"), srv)):
            if not where or not os.path.isdir(where) or not os.path.isfile(p):
                continue
            done = True
            data, dst = _read(p), os.path.join(where, name)
            old = _read(dst) if os.path.isfile(dst) else b""
            if old == data or old and name.lower() == freezetag.STANDARD.lower() and freezetag.version(old) > freezetag.version(data):
                continue
            with open(dst + ".tmp", "wb") as f:
                f.write(data)
            os.replace(dst + ".tmp", dst)
        if not done:
            notes.append(tr("the game's folder was not found: copy {0} by hand").replace("{0}", src))
