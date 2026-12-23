"""The maps of ways for the bots of TOL Revival (vtoy/botnav.py): made from the maps of the game, one file for each
<KEY>, in the export folder and in the game's data/dev/maps when it has the bots."""
from __future__ import annotations

import os
import time
from typing import Dict, List, Optional, Sequence

import numpy as np

from .. import botnav, legacy
from .. import settings as _settings
from ..language import tr

ZIP_DIR = "data/dev/maps"


class BotOps:
    # what of the scene stops a bot besides the map's own collision: not what opens, breaks or moves
    BOT_SOLIDS = ("rendernfo", "mp_ccar", "mp_coxe", "mp_moto")

    def bots_dir(self) -> str:
        """data/dev/maps of the game (where BOTS.DLL reads them): the folder chosen, else the one found; '' without bots."""
        d = str(_settings.load().get("bots_dir") or "")
        if d and os.path.isdir(d):
            return d
        d = getattr(self, "game_dir", "") or os.path.dirname(os.path.abspath(self.fs.root))
        for _ in range(4):
            for sub in ("", "comun"):
                c = os.path.join(d, sub, "data", "dev")
                if os.path.isdir(c):
                    return os.path.normpath(os.path.join(c, "maps"))
            if os.path.dirname(d) == d:
                break
            d = os.path.dirname(d)
        return ""

    def bots_out(self) -> str:
        """``bots`` in the export folder: its ``maps`` goes as it is into the game's data/dev."""
        return os.path.join(self.export_dir(), "bots")

    def bots_maps_out(self) -> str:
        return os.path.join(self.bots_out(), "maps")

    def bots_records(self) -> str:
        """The folder of the recorded routes: the one chosen, else gravacoes beside the maps; '' when there is none."""
        d = str(_settings.load().get("bots_rec_dir") or "")
        if not d and self.bots_dir():
            d = os.path.join(self.bots_dir(), "gravacoes")
        return d if d and os.path.isdir(d) else ""

    def bot_groups(self) -> Dict[str, List[str]]:
        """{KEY: the scenes that share it} of the maps of the game (mp_...)."""
        out: Dict[str, List[str]] = {}
        order = {"MP_DM_": 0, "MP_DMT_": 1, "MP_CA_": 2}
        for n in self.scene_names():
            if n.lower().startswith("mp_"):
                out.setdefault(botnav.key_of(n), []).append(n)
        for v in out.values():
            v.sort(key=lambda n: (next((o for p, o in order.items() if n.upper().startswith(p)), 9), n.lower()))
        return out

    def bot_status(self, groups: Optional[Dict[str, List[str]]] = None) -> Dict[str, str]:
        """{KEY: ''} for the maps that have their file (in the game or in the export folder), 'none' for the ones that do not and
        'other' when it is another map's copy: it has no start points, flags... of one of the scenes that use it."""
        out = {}
        for key, scenes in (groups if groups is not None else self.bot_groups()).items():
            p = self._bot_file(key)
            if not p:
                out[key] = "none"
                continue
            said = self.__dict__.setdefault("_bot_said", {})
            tag = (p, os.path.getmtime(p), os.path.getsize(p))
            if tag not in said:
                with open(p, encoding="latin-1") as f:
                    said[tag] = {x.split()[1].upper() for x in f if x.startswith("cena ") and len(x.split()) > 1}
            out[key] = "" if {os.path.splitext(n)[0].upper() for n in scenes} <= said[tag] else "other"
        return out

    def _bot_state(self, name: str):
        """The editor on that scene: this one for the open map (as it is being edited), else one of its own."""
        if self.scene is not None and name.lower() == str(self.scene_name or "").lower() and self.opt is not None:
            return self
        o = self._other_state(name)
        rel = legacy.resolve_map(o.scene, lambda x: self.fs.find(x) is not None)
        if self.fs.find(rel) is None:
            raise ValueError(tr("its map {0} was not found").replace("{0}", rel))
        had = set(self.fs._opt)
        o.opt = self.fs.map(rel)
        for k in set(self.fs._opt) - had:                    # (many maps one after another: not all of them in memory)
            del self.fs._opt[k]
        return o

    def _bot_solids(self, gates: bool = False) -> list:
        """[(matrix, half sizes)] of the solid objects of the scene (cars, RenderNFO...), or of its ``gates``: the doors that
        never open."""
        self.__dict__["SOLID_MODULES"] = ("mp_door",) if gates else self.BOT_SOLIDS
        every = self.scene.modules
        try:
            self.scene.modules = [r for r in every if not getattr(r.parsed, "opens", False)]
            boxes = self.module_solids()[1]
        finally:
            self.scene.modules = every
            del self.__dict__["SOLID_MODULES"]
        out = []
        for b in boxes:
            v = np.frombuffer(b, "<f4", 19).astype(np.float64)
            out.append((v[:16].reshape(4, 4), v[16:]))
        return out

    def bot_ways(self, name: str, scenes: Sequence[str] = (), routes: Sequence = (), objects: bool = True, notes: Optional[list] = None):
        """The ways on the map of scene ``name``, reached from the start points of it and of ``scenes`` (the ones that share
        its file).  -> (Graph, [Aims], how many recorded points were used)."""
        notes = notes if notes is not None else []
        st = self._bot_state(name)
        hm, _faces = st._floor_faces()
        if hm is None:
            raise ValueError(tr("this map has no floor collision (.hm): nothing to walk on"))
        aims = [botnav.aims_of(name, st.scene)]
        same = str(st.scene.heightmap_name).rstrip("\0").replace("\\", "/").lower()
        other = []
        for n in scenes:
            if n.lower() == name.lower():
                continue
            sc = self.scene if self.scene is not None and n.lower() == str(self.scene_name or "").lower() else self.fs.scene(n)
            aims.append(botnav.aims_of(n, sc))
            if str(sc.heightmap_name).rstrip("\0").replace("\\", "/").lower() != same:
                other.append(n)
        order = [os.path.splitext(n)[0].upper() for n in scenes]
        aims.sort(key=lambda a: order.index(a.scene) if a.scene in order else -1)
        starts = [p for a in aims for p in a.of("spawn")]
        if not starts:
            raise ValueError(tr("the scene has no start points"))
        ground = botnav.Ground(hm)
        ground.close_boxes([(b.transform, b.half_extents) for b in st.opt.all_collision_boxes()])

        def work():
            whole, used = botnav.add_routes(ground.graph(), routes)
            whole, _n = botnav.join_starts(ground, whole, starts)
            g, _off = botnav.reached(whole, starts)
            return g, used, len(whole.nodes)
        g, used, total = work()
        goals = [x for a in aims for x in a.items]
        gates = st._bot_solids(gates=True) if objects else []
        if gates and len(g.nodes):                            # they can leave out a big part of the map: that is what they are for
            ground.close_boxes(gates)
            g2, used2, total2 = work()
            if len(g2.nodes) and sum(botnav.is_near(g2, goals)) >= sum(botnav.is_near(g, goals)):
                g, used, total = g2, used2, total2
            else:
                notes.append(tr("the gates of the scene closed a way: made without them"))
                ground = botnav.Ground(hm)
                ground.close_boxes([(b.transform, b.half_extents) for b in st.opt.all_collision_boxes()])
        solids = st._bot_solids() if objects else []
        if solids and len(g.nodes):
            ground.close_boxes(solids)
            g2, used2, total2 = work()
            if len(g2.nodes) >= 0.7 * len(g.nodes) and sum(botnav.is_near(g2, goals)) >= sum(botnav.is_near(g, goals)):
                g, used, total = g2, used2, total2
            else:
                notes.append(tr("the solid objects of the scene closed a way: made without them"))
        if not len(g.nodes):
            raise ValueError(tr("no way starts at the start points: check the map's floor collision (.hm)"))
        if len(g.nodes) < min(botnav.SHUT_IN, 0.3 * total) and len(starts) < 12:
            notes.append(tr("only {0} of the map's {1} points are reached from the start points: one leaves them by a jump, a drop or a door. "
                            "Record a route that goes out").replace("{0}", str(len(g.nodes))).replace("{1}", str(total)))
        if len(g.nodes) > botnav.MOST:
            was = len(g.nodes)
            g = botnav.trimmed(g, [p for a in aims for _k, _t, p in a.items] + [p for r in routes for p in r], botnav.MOST)
            notes.append(tr("very big: {0} points; the {1} nearest to where one plays were left").replace("{0}", str(was)).replace("{1}", str(len(g.nodes))))
        if other:
            notes.append(tr("{0} has another floor (.hm): the ways are the ones of {1}").replace("{0}", ", ".join(other)).replace("{1}", name))
        self._bot_goal_notes(g, aims, notes)
        n = botnav.shut_in(g, starts)
        if n:
            notes.append(tr("{0} of {1} start points are in a place with no way out on foot: record a route there").replace("{0}", str(n))
                         .replace("{1}", str(len(starts))))
        return g, aims, used

    @staticmethod
    def _bot_goal_notes(g, aims, notes: list) -> None:
        words = {"spawn": "start points", "bandeira": "flags", "zona": "bomb zones", "bomba": "bombs", "botao": "buttons"}
        for a in aims:
            for k, word in words.items():
                pts = [x for x in a.items if x[0] == k]
                n = botnav.is_near(g, pts).count(False) if pts else 0
                if n:
                    notes.append(tr("{0}: {1} of {2} cannot be reached on foot: {3}").replace("{0}", a.scene).replace("{1}", str(n))
                                 .replace("{2}", str(len(pts))).replace("{3}", tr(word)))

    def bot_routes(self, key: str, also: Sequence[str] = ()) -> list:
        d = self.bots_records()
        out = []
        for f in sorted(os.listdir(d)) if d else ():
            if f.lower().endswith(".txt") and botnav.recording_for(f, key, also):
                out += botnav.read_routes(os.path.join(d, f))
        return out

    def _bot_like(self, key: str, groups: Dict[str, List[str]], like: Optional[Dict[str, str]] = None) -> str:
        """Another key that is the same place: the one ``like`` says, or a Congelados map's deathmatch one (the same floor)."""
        k = (like or {}).get(key, "")
        if k or not key.startswith("CONT_"):
            return k
        k = "DM_" + key[5:]
        hm = lambda n: str(self.fs.scene(n).heightmap_name).rstrip("\0").replace("\\", "/").lower()        # noqa: E731
        try:
            return k if any(hm(n) == hm(groups[key][0]) for n in groups.get(k, ())) else ""
        except Exception:
            return ""

    def _bot_same_floor(self, key: str, groups: Dict[str, List[str]]) -> list:
        """The ways a player recorded in the other modes / maps that have the same floor (.hm): in their files and in their
        recordings."""
        floors = self.__dict__.setdefault("_bot_floors", {})

        def hm(k):
            n = groups[k][0]
            if n not in floors:
                try:
                    floors[n] = str(self.fs.scene(n).heightmap_name).rstrip("\0").replace("\\", "/").lower()
                except Exception:
                    floors[n] = ""
            return floors[n]
        out = []
        if key in groups and hm(key):
            for k in groups:
                if k == key or hm(k) != hm(key):
                    continue
                p = self._bot_file(k)
                if p:
                    try:
                        with open(p, encoding="latin-1") as f:
                            out += botnav.recorded_in(botnav.parse(f.read())[1])
                    except ValueError:
                        pass
                out += self.bot_routes(k)
        one = {}                                               # (the same way comes in several of them)
        for r in out:
            one.setdefault(tuple(tuple(int(round(v)) for v in p) for p in r), r)
        return list(one.values())

    def _bot_file(self, name: str) -> str:
        """The file there is for that key (the game's first), or ''."""
        for d in (self.bots_dir(), self.bots_maps_out()):
            p = os.path.join(d, name + ".txt") if d and name else ""
            if p and os.path.isfile(p):
                return p
        return ""

    def make_bot_ways(self, keys: Sequence[str], objects: bool = True, keep: bool = False, also: Sequence[str] = (), to_game: bool = False,
                      progress=None, cancel=None, like: Optional[Dict[str, str]] = None) -> List[dict]:
        """<KEY>.txt for each key of ``bot_groups``, in the export folder's ``bots/maps`` (and a picture of it in ``bots/vistas``) and,
        with ``to_game``, where the game reads them (the one there stays as .bak).  ``keep``: the ways of the file there is
        are left, only the start points, flags... of the scenes are written again; without it they are made from the map as
        it is now, with the ways a player recorded that the file there has.  ``also``: recordings of other scenes.
        ``like`` {KEY: another key that is the same place}: the file of that one when it has none (a Congelados map: its deathmatch one).
        -> [{'key', 'file', 'game', 'png', 'nodes', 'edges', 'recorded', 'notes', 'error', 'seconds'}]"""
        groups = self.bot_groups()
        out, n = [], max(1, len(keys))
        for i, key in enumerate(keys):
            if cancel is not None and cancel():
                break
            res = {"key": key, "file": "", "game": "", "png": "", "nodes": 0, "edges": 0, "recorded": 0, "notes": [], "error": "",
                   "seconds": 0.0}
            out.append(res)
            if progress:
                progress(i / n, key)
            t0 = time.time()
            try:
                scenes = groups.get(key) or []
                if not scenes:
                    raise ValueError(tr("there is no map for {0}").replace("{0}", key))
                was = self._bot_file(key) or self._bot_file(self._bot_like(key, groups, like))
                old = None
                if was:
                    try:
                        old = botnav.parse(open(was, encoding="latin-1").read())[1]
                    except ValueError:
                        old = None
                routes = []
                if keep and old is not None:
                    g = old
                    aims = [botnav.aims_of(s, self.scene if self.scene is not None and s.lower() == str(self.scene_name or "").lower()
                                           else self.fs.scene(s)) for s in scenes]
                    self._bot_goal_notes(g, aims, res["notes"])
                else:
                    routes = self.bot_routes(key, also)
                    kept = botnav.recorded_in(old) if old is not None else []
                    kept += self._bot_same_floor(key, groups)
                    cur = str(self.scene_name or "").lower()
                    base = next((s for s in scenes if s.lower() == cur), scenes[0])
                    g, aims, res["recorded"] = self.bot_ways(base, scenes, kept + routes, objects, res["notes"])
                    res["recorded"] = max(0, res["recorded"] - 2 * len(kept))
                data = botnav.text_of(key, aims, g).encode("latin-1", "replace")
                p = os.path.join(self.bots_maps_out(), key + ".txt")
                self._bot_write(p, data, False)
                res["file"] = p
                if to_game and self.bots_dir():
                    res["game"] = os.path.join(self.bots_dir(), key + ".txt")
                    self._bot_write(res["game"], data, True)
                res["png"] = os.path.join(self.bots_out(), "vistas", key + ".png")
                os.makedirs(os.path.dirname(res["png"]), exist_ok=True)
                botnav.picture(g, routes, aims).save(res["png"])
                res["nodes"], res["edges"] = len(g.nodes), len(g.edges)
                self._bot_graph = (key, g)                     # (drawn in the view)
            except Exception as e:                             # one map that fails does not stop the others
                res["error"] = str(e) or repr(e)
            res["seconds"] = time.time() - t0
            self.log(f"bots, {key}: " + (res["error"] or f"{res['nodes']} / {res['edges']} -> {res['game'] or res['file']}"
                                         + "".join("; " + x for x in res["notes"])))
            if progress:
                progress((i + 1.0) / n, key)
        return out

    @staticmethod
    def _bot_write(p: str, data: bytes, bak: bool) -> None:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if bak and os.path.isfile(p):
            with open(p, "rb") as f:
                if f.read() == data:
                    return
            os.replace(p, p + ".bak")
        with open(p + ".tmp", "wb") as f:
            f.write(data)
        os.replace(p + ".tmp", p)

    def bot_segments(self, at, far: float = 3500.0):
        """The ways near ``at`` (engine), (n, 2, 3), when they are the open map's; None when there are none."""
        got = getattr(self, "_bot_graph", None)
        if not got or self.scene is None or got[0] != botnav.key_of(self.scene_name):
            return None
        cell = (id(got[1]), int(at[0] // 500), int(at[2] // 500))
        if getattr(self, "_bot_seg_key", None) != cell:
            s = got[1].segments()
            mid = s.mean(1)
            self._bot_seg_key = cell
            self._bot_seg = s[np.hypot(mid[:, 0] - at[0], mid[:, 2] - at[2]) < far]
        return self._bot_seg

    def bot_zip_files(self) -> list:
        """[(name in the zip, path)] of the open map's ways, when 'also in the map's zip' is on; made again when the map is
        newer than they are."""
        if not _settings.load().get("bots_zip"):
            return []
        key = botnav.key_of(self.scene_name)
        p = os.path.join(self.bots_maps_out(), key + ".txt")
        mine = [self.scene.path, getattr(self.opt, "path", ""), self.fs.find(str(self.scene.heightmap_name).rstrip("\0").replace("\\", "/"))]
        newest = max([os.path.getmtime(x) for x in mine if x and os.path.isfile(x)] or [0.0])
        if not os.path.isfile(p) or os.path.getmtime(p) < newest:
            r = self.make_bot_ways([key])[0]
            if r["error"]:
                raise ValueError(r["error"])
        return [(f"{ZIP_DIR}/{key}.txt", p)]
