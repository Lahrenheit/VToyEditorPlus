"""The panels of the two modes that are not the game's: Congelados (vtoy/freezetag.py) and Carrera Armada (vtoy/gungame.py)."""
from __future__ import annotations

from imgui_bundle import imgui

from . import ui
from .. import settings as _settings
from ..language import tr


def _amber(text: str) -> None:
    imgui.push_style_color(imgui.Col_.text.value, imgui.ImVec4(1.0, 0.8, 0.3, 1.0))
    imgui.text_wrapped(text)
    imgui.pop_style_color()


def _preset(key: str):
    v = _settings.load().get(key)
    return v if isinstance(v, dict) else None


def _keep_preset(key: str, value: dict) -> None:
    d = _settings.load()
    d[key] = value
    _settings.save(d)


# the words of Congelados: (its name in freezetag.MESSAGES / BOARD, when it is said, what {1} .. are)
WORDS = (
    ("frozen", "to who is frozen", ""),
    ("thawing", "while a team mate frees him", "{1} = the seconds left"),
    ("rescue", "when somebody is freed, to all", "{1} = who frees him, {2} = who is freed"),
    ("rescue2", "when two or more free somebody, to all", "{1} and {2} = two of those who free him, {3} = who is freed"),
    ("thawed", "to who is freed (without the one before)", ""),
    ("count", "after each one frozen", "{1} red ones frozen, {2} red ones in all, {3} and {4} the yellow ones"),
    ("last", "to the last one standing of a team", ""),
    ("last_red", "one left in the red team", ""),
    ("last_yellow", "one left in the yellow team", ""),
    ("red", "the red team wins the round", ""),
    ("yellow", "the yellow team wins the round", ""),
    ("draw", "all frozen at once", ""),
    ("time_red", "time is up: the red team wins", ""),
    ("time_yellow", "time is up: the yellow team wins", ""),
    ("time_draw", "time is up: nobody wins", ""),
    ("sudden", "the last seconds of a round: nobody can be freed", ""),
    ("rounds", "how the match goes, after each round", "{1} = rounds of the red team, {2} = of the yellow one"),
)
TABLE = (("title", "title"), ("team_red", "line of the red team"), ("team_yellow", "line of the yellow team"),
         ("points", "heading of the points"), ("deaths", "heading of the deaths"))
HEARD = ("when somebody is frozen", "when the ice breaks", "the ice of a frozen mate")


# the rules of Congelados that one seldom changes (under Advanced)
ADVANCED = ("thaw", "radius", "hold", "together", "shielded", "auto", "always", "win", "sudden", "no_death", "orbit")


class ModePanels:
    # ------------------------------------------------------------------------------------------------------ Congelados
    def sec_freeze(self) -> None:
        """Gameplay > Congelados (Freeze Tag): this map played with its rules (a copy of the team deathmatch DLL), its ice,
        its words and its sounds."""
        st = self.state
        if st.scene is None or not self._header("Congelados (Freeze Tag)", False):
            return
        from .. import freezetag
        key = (st.scene_name, str(st.scene.main_module_name))
        if getattr(self, "_ft_key", None) != key:
            self._ft_key = key
            self._ft_on = st.freeze_settings()
            self._ft_load(freezetag.full(self._ft_on))
        f = self._ft
        imgui.text_wrapped(tr("Who is beaten is held in a solid block of ice. A team mate that stays next to him frees him; the "
                              "team that is all in the ice loses the round."))
        imgui.text(tr("This map plays Congelados") if self._ft_on else tr("This map does not play Congelados"))
        if imgui.tree_node(tr("Rules") + "##ftrules"):
            imgui.push_item_width(110 * self.ui_scale())      # (long labels at their right)
            self._ft_rules(f)
            imgui.pop_item_width()
            imgui.tree_pop()
        if imgui.tree_node(tr("Messages") + "##ftwords"):
            self._ft_words(f)
            imgui.tree_pop()
        if imgui.tree_node(tr("Table of points (TAB)") + "##fttable"):
            self._ft_table(f)
            imgui.tree_pop()
        if imgui.tree_node(tr("Ice and sounds") + "##ftice"):
            imgui.push_item_width(190 * self.ui_scale())
            self._ft_ice(f)
            imgui.pop_item_width()
            imgui.tree_pop()
        go = imgui.button((tr("Apply") if self._ft_on else tr("Play Congelados on this map")) + "##ftgo")
        off = False
        if self._ft_on:
            imgui.same_line()
            off = imgui.button(tr("Plain team deathmatch again") + "##ftoff")
        if imgui.button(tr("As it comes") + "##ftusual"):
            self._ft_load(freezetag.full(None))
        imgui.same_line()
        if imgui.button(tr("Keep as mine") + "##ftkeep"):
            _keep_preset("freeze_preset", self._ft_rules_now())
            self.log(tr("kept: 'Use mine' puts it on any other map"))
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("Remembers all this (rules, messages, sounds), to put it on other maps"))
        mine = _preset("freeze_preset")
        if mine:
            imgui.same_line()
            if imgui.button(tr("Use mine") + "##ftmine"):
                self._ft_load(freezetag.full(mine))
        if go or off:
            try:
                self.log(st.make_freeze_dll(True, **self._ft_rules_now()) if go else st.make_freeze_dll(False))
            except Exception as e:
                self.log(f"Congelados: {e}")
            self._ft_key = self._wg_for = None
        if imgui.small_button(tr("Several team deathmatch maps at once...") + "##ftmany"):
            self.show_tocont = True
        if self._ft_on and not st.map_stem().lower().startswith("mp_cont_"):
            new = st.freeze_name()
            if imgui.button(tr("Save it as {0}").replace("{0}", new) + "##ftname"):
                try:
                    st.save_scene_as(new)
                    self.log(tr("this map is now {0} (the old one stays as it was)").replace("{0}", new))
                except Exception as e:
                    self.log(f"Congelados: {e}")
            imgui.text_disabled(tr("Congelados maps are called mp_cont_... (CONT_ in the game's list of maps)."))
        imgui.text_wrapped(tr("Nothing changes in the map until Apply. The copy of the mode DLL, the blocks of ice and their sounds go into "
                              "the map's zip; the game's files are not touched. Every player and the server need it."))

    def win_tocont(self) -> None:
        """File > Team deathmatch maps to Congelados: tick the maps; each gets its mp_cont_ scene, with the same .opt / .hm."""
        if not getattr(self, "show_tocont", False):
            return
        import threading
        from .. import freezetag
        st = self.state
        imgui.set_next_window_size(imgui.ImVec2(600, 620), imgui.Cond_.first_use_ever.value)
        opened, self.show_tocont = imgui.begin("Team deathmatch maps to Congelados", self.show_tocont)
        if opened:
            if not hasattr(self, "_tc"):
                self._tc = {"pick": {}, "q": "", "list": True, "game": True, "zips": False, "mine": False, "job": None, "bots": bool(st.bots_dir()),
                            "pack": False}
            t = self._tc
            job = t["job"]
            running = job is not None and job["t"].is_alive()
            imgui.text_wrapped(tr("Each ticked map gets a Congelados one beside it: mp_dmt_garaje -> mp_cont_garaje. It uses the same .opt and "
                                  ".hm (the map and its floor are not copied) and mp_FreezeTag.dll. The first map stays as it is."))
            imgui.text_wrapped(tr("A map with a DLL of its own (rain, snow, weapons...) keeps all that: it gets its own "
                                  "mp_FreezeTag_<map>.dll, made from that DLL."))
            try:
                scenes = st.dmt_scenes()
                there = {n.lower() for n in st.scene_names()}
            except Exception:
                scenes, there = [], set()
            free = [n for n in scenes if (st.cont_name_of(n) + ".scn").lower() not in there]
            _, t["q"] = ui.input_text("search##tcq", t["q"])
            shown = [n for n in scenes if t["q"].lower() in n.lower()]
            if imgui.button(tr("All") + "##tcall"):
                t["pick"].update({n: True for n in shown if n in free})
            imgui.same_line()
            if imgui.button(tr("None") + "##tcnone"):
                t["pick"].update({n: False for n in shown})
            picked = [n for n in free if t["pick"].get(n)]
            imgui.same_line()
            imgui.text_disabled(tr("{0} ticked").replace("{0}", str(len(picked))))
            imgui.begin_child("##tclist", imgui.ImVec2(0, 230 * self.ui_scale()))
            for n in shown:
                if n in free:
                    _, t["pick"][n] = ui.checkbox(f"{n}  ->  {st.cont_name_of(n)}##tc{n}", bool(t["pick"].get(n)))
                else:
                    imgui.text_disabled(f"      {n}  ->  " + tr("there is already a {0}").replace("{0}", st.cont_name_of(n)))
            imgui.end_child()
            _, t["list"] = ui.checkbox(tr("in the game's menu too (its DMTEAM line in scenes.txt)") + "##tc1", t["list"])
            _, t["game"] = ui.checkbox(tr("mp_FreezeTag.dll in the game's folder too") + "##tc2", t["game"])
            _, t["zips"] = ui.checkbox(tr("each map's zip too, to share it") + "##tc3", t["zips"])
            _, t["bots"] = ui.checkbox(tr("the ways for the bots too (TOL Revival)") + "##tc5", t["bots"])
            _, t["pack"] = ui.checkbox(tr("repackage demo.vpk at the end: ready to play") + "##tc6", t["pack"])
            mine = _preset("freeze_preset")
            if mine:
                _, t["mine"] = ui.checkbox(tr("with my rules and messages (the ones of 'Keep as mine')") + "##tc4", t["mine"])
            if running:
                imgui.progress_bar(float(job["f"]), imgui.ImVec2(-1, 0), str(job["what"]))
                if imgui.button(tr("Stop after this map") + "##tcstop"):
                    job["stop"] = True
            elif imgui.button(tr("Convert {0} maps").replace("{0}", str(len(picked))) + "##tcgo") and picked:
                if (st.dirty_scene or st.dirty_map) and st.scene_name in picked:
                    self.log("note: the open map has unsaved changes: the scene saved on disk is the one converted")
                rules = freezetag.full(mine) if mine and t["mine"] else None
                info = self.export_info() if t["zips"] and hasattr(self, "export_info") else None
                job = t["job"] = {"f": 0.0, "what": "", "res": None, "stop": False}

                def run():
                    try:
                        job["res"] = st.convert_to_cont(picked, rules, t["list"], t["game"], t["zips"], info,
                                                        lambda f, w: job.update(f=f, what=w), lambda: job["stop"], t["bots"])
                        if t["pack"] and any(not r["error"] for r in job["res"]):
                            job.update(f=1.0, what="demo.vpk")
                            try:
                                st.repack(self.vpk_out)
                                job["packed"] = ""
                            except Exception as e:
                                job["packed"] = str(e) or repr(e)
                    except Exception as e:
                        job["res"] = [{"scene": "", "new": "", "dll": "", "zip": "", "notes": [], "error": repr(e)}]
                job["t"] = threading.Thread(target=run, daemon=True)
                job["t"].start()
            if job is not None and not job["t"].is_alive() and job["res"] is not None:
                ok = [r for r in job["res"] if not r["error"]]
                imgui.text_colored(imgui.ImVec4(0.5, 1.0, 0.6, 1.0), tr("{0} of {1} maps converted").replace("{0}", str(len(ok)))
                                   .replace("{1}", str(len(job["res"]))))
                if "packed" in job:
                    if job["packed"]:
                        _amber(tr("demo.vpk was not packed (is the game open?): {0}").replace("{0}", job["packed"]))
                    else:
                        imgui.text_wrapped(tr("demo.vpk packed: ready to play"))
                for r in job["res"]:
                    if r["error"]:
                        _amber(f"{r['scene']}: {r['error'][:160]}")
                    else:
                        imgui.text_wrapped(f"{r['new']}  ({r['dll']})" + "".join("\n    " + x for x in r["notes"]))
        imgui.end()

    # ------------------------------------------------------------------------------------- what the game does not see yet
    PACK_EVERY = 6.0

    def pack_notice(self) -> None:
        """In the menu bar: how many files of the unpacked data are not in demo.vpk yet (the game reads only that).  Looked at
        in the background; a click packs them."""
        import os
        import threading
        import time
        st = self.state
        d = self.__dict__.setdefault("_pn", {"at": 0.0, "t": None, "list": [], "same": {}, "vpk": None})
        now = time.time()
        if now - d["at"] > self.PACK_EVERY and (d["t"] is None or not d["t"].is_alive()):
            d["at"] = now

            def look():
                from .. import vpk
                try:
                    on = _settings.load().get("pack_notice", True) and os.path.isfile(self.vpk_out)
                    d["list"] = [] if not on else vpk.pending(st.fs.root, self.vpk_out, d["same"])
                except Exception:                       # (being written, or not one of the game's)
                    d["list"] = []
                d["at"] = time.time()
            d["t"] = threading.Thread(target=look, daemon=True)
            d["t"].start()
        n = len(d["list"])
        if not n:
            return
        imgui.push_style_color(imgui.Col_.text.value, imgui.ImVec4(1.0, 0.75, 0.25, 1.0))
        go = imgui.menu_item(tr("Changes to repackage: {0}").replace("{0}", str(n)) + "##packnotice", "", False, True)[0]
        imgui.pop_style_color()
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("The game reads demo.vpk, not the unpacked folder. A click packs it now (with the game closed).") + "\n\n"
                              + "\n".join(d["list"][:15]) + ("\n..." if n > 15 else ""))
        if go:
            self._try(st.repack, self.vpk_out)
            d["list"], d["at"] = [], 0.0

    def win_bots(self) -> None:
        """File > Ways for the bots: which maps, the recorded routes, where the files go; drawn in the view."""
        if not getattr(self, "show_bots", False):
            return
        import os
        import threading
        from .. import botnav
        st = self.state
        imgui.set_next_window_size(imgui.ImVec2(620, 680), imgui.Cond_.first_use_ever.value)
        opened, self.show_bots = imgui.begin("Ways for the bots (TOL Revival)", self.show_bots)
        if opened:
            if not hasattr(self, "_bw"):
                self._bw = {"pick": {}, "q": "", "objects": True, "keep": False, "game": False, "also": "", "job": None, "groups": None,
                            "mode": 0}
            t = self._bw
            job = t["job"]
            running = job is not None and job["t"].is_alive()
            imgui.text_wrapped(tr("The bots walk by a map of ways, data/dev/maps/<map>.txt, that BOTS.DLL reads. This makes it from the floor (.hm) and "
                                  "the collision of each map, with its start points, flags and bomb zones. What they learn while playing "
                                  "(aprendizado, exploracao) is not touched."))
            names = tuple(st.scene_names())
            done = job is not None and not running and job["res"] is not None
            tag = (names, st.bots_dir(), done and id(job))      # (looked at again after making some, not at each frame)
            if t["groups"] is None or t["groups"][0] != tag:
                g = st.bot_groups()
                t["groups"] = (tag, g, st.bot_status(g))
            groups, status = t["groups"][1:]
            where = st.bots_dir()
            modes = [m for m in ("DM", "B", "DO", "CONT") if any(botnav.mode_of_key(k) == m for k in groups)]
            t["mode"] = min(t["mode"], len(modes))
            says = {"DM": "DM / DMT / CA", "B": "B", "DO": "DO", "CONT": "CONT"}
            _, t["mode"] = ui.combo(tr("mode") + "##bwmode", t["mode"], [tr("all the modes")] + [says[m] for m in modes])
            _, t["q"] = ui.input_text("search##bwq", t["q"])
            keys = sorted(k for k, v in groups.items() if t["q"].lower() in (k + " " + " ".join(v)).lower()
                          and (not t["mode"] or botnav.mode_of_key(k) == modes[t["mode"] - 1]))
            none = [k for k in keys if status.get(k) == "none"]
            other = [k for k in keys if status.get(k) == "other"]
            here = botnav.key_of(st.scene_name) if st.scene is not None else ""
            if here in groups:
                if imgui.button(tr("The open map") + "##bwthis"):
                    t["pick"] = {here: True}
                imgui.same_line()
            if imgui.button(tr("The ones without a file ({0})").replace("{0}", str(len(none))) + "##bwmiss"):
                t["pick"], t["keep"] = {k: True for k in none}, False
            imgui.same_line()
            if imgui.button(tr("All") + "##bwall"):
                t["pick"].update({k: True for k in keys})
            imgui.same_line()
            if imgui.button(tr("None") + "##bwnone"):
                t["pick"] = {}
            if other:
                if imgui.button(tr("The ones with another map's start points ({0})").replace("{0}", str(len(other))) + "##bwother"):
                    t["pick"], t["keep"] = {k: True for k in other}, True
                if imgui.is_item_hovered():
                    imgui.set_tooltip(tr("Copies of another map's file: the bots know where to walk, not where that map's start points, flags and "
                                         "bomb zones are. Their ways are left, only that is written again."))
            picked = [k for k in sorted(groups) if t["pick"].get(k)]
            imgui.text_disabled(tr("{0} ticked").replace("{0}", str(len(picked))))
            imgui.begin_child("##bwlist", imgui.ImVec2(0, 200 * self.ui_scale()))
            for k in keys:
                what = {"none": "  - " + tr("without a file"), "other": "  - " + tr("another map's start points")}.get(status.get(k), "")
                _, t["pick"][k] = ui.checkbox(f"{k}.txt   ({', '.join(os.path.splitext(n)[0] for n in groups[k])}){what}##bw{k}", bool(t["pick"].get(k)))
            imgui.end_child()
            _, t["objects"] = ui.checkbox(tr("go round the scene's solid objects too (cars, RenderNFO...)") + "##bw1", t["objects"])
            _, t["keep"] = ui.checkbox(tr("leave the ways of the file there is: only its start points, flags...") + "##bw2", t["keep"])
            imgui.text_wrapped(tr("The files go to {0}: that folder 'maps' is copied into the game's data/dev.").replace("{0}", st.bots_maps_out()))
            if where:
                _, t["game"] = ui.checkbox(tr("in the game at once too: {0} (the one there stays as .bak)").replace("{0}", where) + "##bw3", t["game"])
            else:
                _amber(tr("The game's data/dev/maps was not found: pick it to know which maps have their file, and to use the recorded routes."))
            if imgui.button(tr("Pick the data/dev/maps folder...") + "##bwdir"):
                from .editor import pick_folder
                d = pick_folder("Folder data/dev/maps of the game")
                if d:
                    _settings.set("bots_dir", d)
            z = bool(_settings.load().get("bots_zip"))
            ch, z = ui.checkbox(tr("also in the zip of each map that is exported") + "##bw4", z)
            if ch:
                _settings.set("bots_zip", z)
            _, self.bots_draw = ui.checkbox(tr("draw the open map's ways in the view") + "##bw5", getattr(self, "bots_draw", True))
            if imgui.tree_node(tr("Routes recorded while playing") + "##bwrec"):
                imgui.text_wrapped(tr("They add what the floor does not tell: jumps, ladders, drops of one way. Recorded with gravar_proprio=1 in "
                                      "data/dev/bots_servidor.ini; each map takes its own by itself."))
                imgui.text_wrapped(st.bots_records() or tr("(no folder of recordings)"))
                if imgui.button(tr("Pick the folder...") + "##bwrecdir"):
                    from .editor import pick_folder
                    d = pick_folder("Folder of the recorded routes (gravacoes)")
                    if d:
                        _settings.set("bots_rec_dir", d)
                _, t["also"] = ui.input_text(tr("of other scenes too") + "##bwalso", t["also"])
                imgui.text_disabled(tr("e.g. MP_B_CYR for MP_B_CYR_NAVIDAD; several: with commas"))
                imgui.tree_pop()
            if running:
                imgui.progress_bar(float(job["f"]), imgui.ImVec2(-1, 0), str(job["what"]))
                if imgui.button(tr("Stop after this map") + "##bwstop"):
                    job["stop"] = True
            elif imgui.button(tr("Make {0} maps").replace("{0}", str(len(picked))) + "##bwgo") and picked:
                job = t["job"] = {"f": 0.0, "what": "", "res": None, "stop": False}
                also = [a for a in t["also"].replace(";", ",").split(",") if a.strip()]

                def run():
                    try:
                        job["res"] = st.make_bot_ways(picked, t["objects"], t["keep"], also, t["game"], lambda f, w: job.update(f=f, what=w),
                                                      lambda: job["stop"])
                    except Exception as e:
                        job["res"] = [{"key": "", "error": repr(e)}]
                job["t"] = threading.Thread(target=run, daemon=True)
                job["t"].start()
            if job is not None and not job["t"].is_alive() and job["res"] is not None:
                for r in job["res"]:
                    if r["error"]:
                        _amber(f"{r['key']}: {r['error'][:200]}")
                        continue
                    imgui.text_wrapped(tr("{0}: {1} points, {2} ways").replace("{0}", r["key"] + ".txt").replace("{1}", str(r["nodes"]))
                                       .replace("{2}", str(r["edges"])) + (tr(", {0} recorded points").replace("{0}", str(r["recorded"]))
                                                                           if r["recorded"] else ""))
                    for x in r["notes"]:
                        _amber("    " + x)
                if any(not r["error"] for r in job["res"]) and imgui.button(tr("Open their folder (with a picture of each)") + "##bwopen"):
                    self.open_folder(st.bots_out())
        imgui.end()

    # ------------------------------------------------------------------------------------- what would go wrong in the game
    def win_check(self) -> None:
        """File > Check before playing: what is missing or old for the game's maps, and the button that mends each thing."""
        if not getattr(self, "show_check", False):
            return
        import threading
        st = self.state
        imgui.set_next_window_size(imgui.ImVec2(640, 620), imgui.Cond_.first_use_ever.value)
        opened, self.show_check = imgui.begin(tr("Check before playing") + "###chkwin", self.show_check)
        if opened:
            if not hasattr(self, "_ck"):
                self._ck = {"job": None, "kind": 0, "q": ""}
            t = self._ck
            job = t["job"]
            running = job is not None and job["t"].is_alive()
            again = False
            if running:
                imgui.progress_bar(float(job["f"]), imgui.ImVec2(-1, 0), str(job["what"]))
            else:
                again = imgui.button(tr("Look again") + "##ckgo")
            if job is not None and not running and job["error"]:
                _amber(job["error"])
            elif job is not None and not running:
                again = self._check_rows(t, job["res"]) or again
            if not running and (job is None or again):
                job = t["job"] = {"f": 0.0, "what": "", "res": None, "error": ""}

                def run():
                    try:
                        job["res"] = st.play_check(self.vpk_out, lambda f, w: job.update(f=f, what=w), lambda: not self.show_check)
                    except Exception as e:
                        job["error"] = repr(e)
                job["t"] = threading.Thread(target=run, daemon=True)
                job["t"].start()
        imgui.end()

    def win_play_stop(self) -> None:
        """"Save, pack the VPK and play" with something missing: what, and the choice to play all the same."""
        got = getattr(self, "play_stop", None)
        if not got:
            return
        imgui.set_next_window_size(imgui.ImVec2(520, 0), imgui.Cond_.appearing.value)
        opened, keep = imgui.begin(tr("The map is not ready to play") + "###playstop", True)
        if opened:
            imgui.text_wrapped(tr("The map is saved, but the game was not started:"))
            for m in got:
                _amber(m)
            if imgui.button(tr("Play all the same") + "##psgo"):
                self._try(self.play_in_game, True)
            imgui.same_line()
            if imgui.button(tr("Check before playing...") + "##pscheck"):
                self.show_check, keep = True, False
            imgui.same_line()
            if imgui.button(tr("Close") + "##psno"):
                keep = False
        imgui.end()
        if not keep:
            self.play_stop = []

    def _check_rows(self, t: dict, res: dict) -> bool:
        """What was found.  -> look again?"""
        st, again = self.state, False
        colour = {"error": imgui.ImVec4(1.0, 0.5, 0.4, 1.0), "warning": imgui.ImVec4(1.0, 0.8, 0.4, 1.0), "info": imgui.ImVec4(0.75, 0.8, 0.9, 1.0)}

        def say(level, text):
            imgui.push_style_color(imgui.Col_.text.value, colour[level])
            imgui.text_wrapped(text)
            imgui.pop_style_color()
        rows = [r for m in res["maps"] for r in m["rows"]]
        kinds = {r["kind"] for r in rows + res["general"]}
        bad = sum(any(r["level"] == "error" for r in m["rows"]) for m in res["maps"])
        if not rows and not res["general"]:
            imgui.text_colored(imgui.ImVec4(0.5, 1.0, 0.6, 1.0), tr("{0} maps: everything is in its place").replace("{0}", str(res["looked"])))
        else:
            imgui.text(tr("{0} maps: {1} with something to look at, {2} of them do not play well").replace("{0}", str(res["looked"]))
                       .replace("{1}", str(len(res["maps"]))).replace("{2}", str(bad)))
        for r in res["general"]:
            say(r["level"], r["msg"])
        old = [r for r in res["copies"] if r["state"] == "old"]
        if old and imgui.button(tr("Update the Congelados copies ({0})").replace("{0}", str(len(old))) + "##ckfreeze"):
            self._try(st.update_freeze_copies)
            again = True
        if "vpk" in kinds and imgui.button(tr("Repackage VPK") + "##ckpack"):
            self._try(st.repack, self.vpk_out)
            again = True
        if "bots" in kinds and imgui.button(tr("Make the bots' files...") + "##ckbots"):
            self.show_bots = True
        if "menu" in kinds and imgui.button(tr("Maps in the game's menu (scenes.txt)...") + "##ckmenu"):
            self._open("Maps in the game's menu (scenes.txt)")
        if rows:
            names = [("dll", tr("DLLs")), ("map", tr("map files")), ("bots", "bots"), ("picture", tr("pictures of the menu")), ("menu", "scenes.txt"), ("vpk", tr("weather"))]
            names = [(k, w) for k, w in names if any(r["kind"] == k for r in rows)]
            t["kind"] = min(t["kind"], len(names))
            _, t["kind"] = ui.combo(tr("show") + "##ckkind", t["kind"], [tr("everything")] + [f"{w} ({sum(r['kind'] == k for r in rows)})" for k, w in names])
            _, t["q"] = ui.input_text("search##ckq", t["q"])
            only = names[t["kind"] - 1][0] if t["kind"] else ""
            imgui.begin_child("##cklist", imgui.ImVec2(0, -30 * self.ui_scale()))
            for m in res["maps"]:
                got = [r for r in m["rows"] if not only or r["kind"] == only]
                if not got or t["q"].lower() not in m["scene"].lower():
                    continue
                imgui.text(m["scene"])
                imgui.same_line()
                if imgui.small_button(tr("Do not look at this one") + f"##ckskip{m['scene']}"):
                    st.check_skip(m["scene"], True)
                    again = True
                for r in got:
                    say(r["level"], "    " + r["msg"])
            imgui.end_child()
        skip = st.check_skipped()
        if skip and imgui.button(tr("Look at the {0} left out too").replace("{0}", str(len(skip))) + "##ckall"):
            for n in skip:
                st.check_skip(n, False)
            again = True
        return again

    def _ft_load(self, rules: dict) -> None:
        from .. import freezetag
        self._ft = dict(rules, sounds=list(rules["sounds"]), texts={**freezetag.MESSAGES, **freezetag.BOARD, **rules["texts"]})

    def _ft_rules_now(self) -> dict:
        from .. import freezetag
        r = freezetag.full(self._ft)
        return dict(r, sounds=list(r["sounds"]))

    def _ft_rules(self, f: dict) -> None:
        """The rules one changes from map to map; the others, closed, under Advanced."""
        from .. import freezetag
        _, f["clock"] = ui.drag_float(tr("minutes of a round (0 = no clock)") + "##ft7", float(f["clock"]), 0.1, 0.0, 60.0)
        _, v = ui.input_int(tr("rounds to win the map (0 = the server's MAX_POINTS)") + "##ft6", int(f["rounds"]))
        f["rounds"] = max(0, min(99, int(v)))
        imgui.text_wrapped(tr("At 00:00 the team with more players out of the ice wins the round; as many: nobody."))
        _, v = ui.input_int(tr("points for the player who freezes a rival") + "##ft12", int(f["points"]))
        f["points"] = max(0, min(20, int(v)))
        _, v = ui.input_int(tr("points for the player who frees a team mate") + "##ft14", int(f["rescue_points"]))
        f["rescue_points"] = max(0, min(20, int(v)))
        if f["rescue_points"]:
            _, v = ui.input_int(tr("points for each one when two or more free him together") + "##ft17", int(f["shared_points"]))
            f["shared_points"] = max(0, min(20, int(v)))
        _, v = ui.input_int(tr("points for each player of the team that wins the round") + "##ft13", int(f["round_points"]))
        f["round_points"] = max(0, min(20, int(v)))
        imgui.text_wrapped(tr("With 0 in the three only the teams have points: their rounds. Freezing a team mate takes off the points of freezing, and "
                              "who frees one that a mate froze gets none."))
        n = sum(f[k] != freezetag.DEFAULTS[k] for k in ADVANCED)
        if imgui.tree_node(tr("Advanced") + (": " + tr("{0} changed").replace("{0}", str(n)) if n else "") + "###ftadv"):
            self._ft_advanced(f)
            imgui.tree_pop()
        if f["sudden"] and f["sudden"] >= f["clock"] * 60:              # (seen with Advanced closed too)
            _amber(tr("sudden death") + ": " + (tr("the clock is not longer than that: nobody could be freed in the whole round") if f["clock"]
                                                else tr("it needs the clock of the round")))

    def _ft_advanced(self, f: dict) -> None:
        imgui.text_disabled(tr("Thaw"))
        _, f["thaw"] = ui.drag_float(tr("seconds next to him to thaw him") + "##ft1", float(f["thaw"]), 0.1, 0.5, 30.0)
        _, r = ui.drag_float(tr("how near (m)") + "##ft3", f["radius"] / 100.0, 0.05, 0.5, 10.0)
        f["radius"] = int(round(r * 100))
        _, f["hold"] = ui.drag_float(tr("if he goes away: seconds until the thaw is lost (0 = at once)") + "##ft16", float(f["hold"]), 0.1, 0.0, 60.0)
        _, f["together"] = ui.checkbox(tr("two team mates free him in half the time") + "##ft9", bool(f["together"]))
        _, f["shielded"] = ui.checkbox(tr("who has just come back can free others during his 4 seconds of protection") + "##ft18", bool(f["shielded"]))
        _, f["auto"] = ui.drag_float(tr("seconds to get out alone (0 = only a team mate frees him)") + "##ft2", float(f["auto"]), 1.0, 0.0, 600.0)
        imgui.text_disabled(tr("Rounds"))
        _, f["always"] = ui.checkbox(tr("those rounds always, whatever number the game's menu has") + "##ft10", bool(f["always"]))
        imgui.text_wrapped(tr("In the game's menu it is with the team deathmatch maps. The 99 points it puts by itself there are these rounds; another number chosen there is that many rounds."))
        _, f["win"] = ui.drag_float(tr("seconds between a round and the next one") + "##ft8", float(f["win"]), 0.1, 2.0, 30.0)
        _, v = ui.input_int(tr("sudden death: last seconds of the round in which nobody can be freed (0 = none)") + "##ft15", int(f["sudden"]))
        f["sudden"] = max(0, min(600, int(v)))
        imgui.text_disabled(tr("Who is frozen"))
        _, f["no_death"] = ui.checkbox(tr("without dying: held in the ice with 1 of life, all of it back when freed") + "##ftnd",
                                       bool(f["no_death"]))
        _, f["orbit"] = ui.checkbox(tr("who is frozen turns the camera round his ice with the mouse") + "##ft11", bool(f["orbit"]))
        imgui.text_wrapped(tr("Who leaves while he is frozen and comes back in the same round goes on frozen."))

    def _ft_words(self, f: dict) -> None:
        from .. import freezetag
        _, v = ui.input_int(tr("size of the letters") + "##ftsize", int(f["size"]))
        f["size"] = max(10, min(32, int(v)))
        room = 1024 // f["size"]
        imgui.text_wrapped(tr("Up to {0} letters fit across the screen. An empty message is not shown. {rojo} {amarillo} {verde} {celeste} "
                              "{blanco}: that colour from there on.").replace("{0}", str(room)))
        for name, when, blanks in WORDS:
            imgui.text_disabled(tr(when))
            imgui.push_item_width(-1)
            _, f["texts"][name] = ui.input_text(f"##ftw{name}", f["texts"][name])
            imgui.pop_item_width()
            if blanks:
                imgui.text_disabled("    " + tr(blanks))
            self._ft_written(f["texts"][name], freezetag.BLANKS.get(name, 0), room)

    def _ft_written(self, text: str, blanks: int, room: int) -> None:
        """What is not going to be as it is written: letters the game does not have, a line too long."""
        from .. import freezetag
        clean = freezetag.clean_text(text, blanks)
        if clean != text:
            _amber(tr("the game's letters do not have all of those: {0}").replace("{0}", clean))
        n = freezetag.shown_length(clean)
        if n > room:
            _amber(tr("too long: {0} letters").replace("{0}", str(n)))

    def _ft_table(self, f: dict) -> None:
        imgui.text_wrapped(tr("Empty: the game's own words."))
        for name, label in TABLE:
            _, f["texts"][name] = ui.input_text(tr(label) + f"##ftb{name}", f["texts"][name])
            self._ft_written(f["texts"][name], 0, 40 if name == "title" else 26 if name.startswith("team") else 8)
        c = int(f["names"], 16)
        rgb = [(c >> s & 255) / 255.0 for s in (16, 8, 0)]
        _, rgb = ui.color_edit3(tr("names of the frozen") + "##ftcol", rgb)
        f["names"] = "%02x%02x%02x" % tuple(int(round(max(0.0, min(1.0, x)) * 255)) for x in rgb[:3])

    def _ft_ice(self, f: dict) -> None:
        from .. import freezetag
        names = list(freezetag.ICE)
        shown = [tr("yellow ice"), tr("red ice"), tr("blue ice")]
        for t, label in ((0, tr("ice of the red team")), (1, tr("ice of the yellow team"))):
            k = names.index(f[f"ice{t}"]) if f.get(f"ice{t}") in names else 1 - t
            _, k = ui.combo(label + f"##ftice{t}", k, shown)
            f[f"ice{t}"] = names[k]
        if f["ice0"] == f["ice1"]:
            imgui.text_disabled(tr("Both teams with the same ice: it does not tell whose the frozen player is."))
        imgui.text_disabled(tr("The ice cracks from half the thaw on."))
        _, f["creak"] = ui.drag_float(tr("every how many seconds the ice of a frozen mate is heard (0 = never)") + "##ftcreak", float(f["creak"]), 0.5, 0.0, 60.0)
        for k, label in enumerate(HEARD):
            _, f["sounds"][k] = ui.input_text(tr(label) + f"##fts{k}", f["sounds"][k])
            imgui.same_line()
            if imgui.small_button(tr("Listen") + f"##ftl{k}"):
                self._try(self._ft_listen, f["sounds"][k])
        imgui.text_wrapped(tr("Any sound of the game, by its name without .wav or .ogg (Edit > Search everything finds them). Empty: no sound."))

    def _ft_listen(self, name: str) -> None:
        import os
        from .. import freezetag
        st = self.state
        if name in freezetag.SOUNDS and not st.fs.find(f"hqwavs/{name}.ogg"):
            freezetag.make_ice(st.fs.root, None)
            st.fs.rescan()
        p = st.fs.find(f"hqwavs/{name}.ogg") or st.wav_path(f"wavs/{name}.wav")
        if not name or not p:
            self.log(tr("that sound is not in the game: {0}").replace("{0}", name))
            return
        self.play_sound(os.path.relpath(p, st.fs.root).replace(os.sep, "/") if p.startswith(st.fs.root) else name + ".wav")

    # -------------------------------------------------------------------------------------------------- Carrera Armada
    def sec_gun(self) -> None:
        """Gameplay > Carrera Armada (gun game): which weapon each level gives, how many kills it takes, its title."""
        from .. import dllpatch, gungame
        st = self.state
        if st.scene is None or not self._header("Carrera Armada (gun game)", False):
            return
        if st.game_mode() != "CA":
            imgui.text_wrapped(tr("This map does not play Carrera Armada: its mode is chosen in DEBUG > Game mode."))
            return
        key = (st.scene_name, str(st.scene.main_module_name))
        if getattr(self, "_gg_key", None) != key:
            self._gg_key = key
            lv, title = st.gun_levels()
            self._gg_found = lv is not None
            self._gg = {"levels": [list(x) for x in lv or gungame.STOCK], "title": title if st.gun_settings() else gungame.TITLE}      # (as it comes: ours is proposed)
        g = self._gg
        if not self._gg_found:
            _amber(tr("mp_CArmas.dll was not found in the game folder: these are the levels it usually has."))
        lv = g["levels"]
        imgui.text_wrapped(tr("Every level has its weapon. With its kills you go up to the next one; who ends the last level wins the map."))
        ids = list(gungame.WEAPONS)
        shown = [tr("golden knife") if w == gungame.KNIFE else tr(dllpatch.WEAPON_IDS[w]) for w in ids]
        swap = None
        if imgui.begin_table("##gglv", 5):
            for t, w in ((tr("level"), 0.10), (tr("weapon"), 0.36), (tr("kills"), 0.20), (tr("rounds of ammo"), 0.20), ("##ggm", 0.14)):
                imgui.table_setup_column(t, imgui.TableColumnFlags_.width_stretch.value, w)
            imgui.table_headers_row()
            start = 0
            for k, row in enumerate(lv):
                imgui.table_next_row()
                imgui.table_set_column_index(0)
                imgui.text(str(k + 1))
                if imgui.is_item_hovered():
                    imgui.set_tooltip(tr("from {0} kills on").replace("{0}", str(start)))
                imgui.table_set_column_index(1)
                imgui.push_item_width(-1)
                _, i = ui.combo(f"##ggw{k}", ids.index(row[0]) if row[0] in ids else 0, shown)
                imgui.pop_item_width()
                if ids[i] != row[0]:
                    usual = {w: r for w, _k, r in gungame.STOCK}
                    row[0], row[2] = ids[i], usual[ids[i]]           # (with the rounds that weapon usually has)
                for c, at, top in ((2, 1, 50), (3, 2, 999)):
                    imgui.table_set_column_index(c)
                    if at == 2 and row[0] == gungame.KNIFE:
                        continue
                    imgui.push_item_width(-1)
                    _, v = ui.input_int(f"##gg{c}_{k}", int(row[at]), 0)
                    imgui.pop_item_width()
                    row[at] = max(0, min(top, int(v)))
                imgui.table_set_column_index(4)
                if k and imgui.small_button(tr("up") + f"##ggu{k}"):
                    swap = k
                start += row[1]
            imgui.end_table()
        if swap:
            lv[swap - 1], lv[swap] = lv[swap], lv[swap - 1]
        n = sum(r[1] for r in lv)
        imgui.text(tr("{0} kills to win").replace("{0}", str(n)))
        imgui.text_wrapped(tr("0 kills: that level is skipped. A kill with the knife gives no point and takes the other one a level down, "
                              "except in the last level: that is why the knife can only be there."))
        _, g["title"] = ui.input_text(tr("title of the table of points") + "##ggt", g["title"])
        if imgui.small_button(gungame.TITLE + "##ggput"):
            g["title"] = gungame.TITLE
        imgui.same_line()
        imgui.text_disabled(tr("Empty: the game's own words."))
        self._ft_written(g["title"], 0, 40)
        bad = ""
        try:
            gungame.check(lv)
        except ValueError as e:
            bad = str(e)
            _amber(tr(bad))
        if not bad and imgui.button(tr("Apply") + "##gggo"):
            try:
                self.log(st.make_gun_dll([tuple(r) for r in lv], g["title"]))
            except Exception as e:
                self.log(f"Carrera Armada: {e}")
            self._gg_key = self._wg_for = None
        if not bad:
            imgui.same_line()
        if imgui.button(tr("As it comes") + "##ggusual"):
            self._gg = {"levels": [list(x) for x in gungame.STOCK], "title": ""}
        imgui.same_line()
        if imgui.button(tr("Keep as mine") + "##ggkeep"):
            _keep_preset("gun_preset", {"levels": [list(r) for r in lv], "title": g["title"]})
            self.log(tr("kept: 'Use mine' puts it on any other map"))
        mine = _preset("gun_preset")
        if mine and len(mine.get("levels") or []) == gungame.LEVELS:
            imgui.same_line()
            if imgui.button(tr("Use mine") + "##ggmine"):
                self._gg = {"levels": [list(r) for r in mine["levels"]], "title": str(mine.get("title", ""))}
        imgui.text_wrapped(tr("Nothing changes until Apply: it makes this map's own copies of mp_CarreraArmada.dll and mp_CArmas.dll, which "
                              "go into its zip; the mode's own files are not touched. Every player and the server need them."))
