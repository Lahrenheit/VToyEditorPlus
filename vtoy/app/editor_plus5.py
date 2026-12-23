"""Panels of batch 29 (state_plus5.py): the game's list of maps (scenes.txt) and checking every map at once.  Mixin of
``Editor`` (under PlusPanels4)."""
from __future__ import annotations

import copy
import os
import threading

from imgui_bundle import imgui

from . import ui
from .. import settings as _settings
from .editor_plus6 import PlusPanels6
from ..language import tr

MODES = ("DM", "DMTEAM", "CAPTURE", "DESTROY")
MODE_LABEL = {"DM": "Deathmatch", "DMTEAM": "Team deathmatch", "CAPTURE": "Capture the flag", "DESTROY": "Destroy the target"}


def _V2(x, y):
    return imgui.ImVec2(x, y)


def _V4(r, g, b, a):
    return imgui.ImVec4(r, g, b, a)


class PlusPanels5(PlusPanels6):
    def plus5_init(self) -> None:
        self.plus6_init()
        self.sl = None                         # scenes.txt being edited: state.scenes_list() + 'dirty'
        self.sl_find = ""
        self.sl_problems = None
        self.allchk = None                     # {'thread', 'i', 'n', 'name', 'res', 'stop'}
        self.allchk_res = None
        self._inst_scenes = []

    # ------------------------------------------------------------------------------ scenes.txt
    def _sl_load(self) -> None:
        st = self.state
        self.sl = st.scenes_list()
        self.sl["dirty"] = False
        self.sl_problems = st.scenes_list_problems(self.sl["entries"])

    def sec_sceneslist(self) -> None:
        st = self.state
        if not self._header("Maps in the game's menu (scenes.txt)", False):
            return
        if self.sl is None:
            self._sl_load()
        sl = self.sl
        imgui.text_disabled(tr("The game shows in its menu the maps listed in {0}. Empty lines separate groups and stay as "
                               "they are. Saving keeps the file it replaces as scenes.txt.bak.").replace("{0}", sl["path"]))
        if not sl["exists"]:
            imgui.text_colored(_V4(1.0, 0.7, 0.3, 1), tr("There is no scenes.txt there: saving creates it."))
        ents = sl["entries"]
        n = sum(1 for e in ents if e["kind"] == "map")
        imgui.text(tr("{0} maps").replace("{0}", str(n)) + ("  " + tr("(changed, not saved)") if sl.get("dirty") else ""))
        if st.scene is not None:
            stem = os.path.splitext(st.scene_name)[0].upper()
            listed = any(e["kind"] == "map" and e["scene"].upper() == stem for e in ents)
            if not listed:
                imgui.same_line()
                if imgui.button("Add this map##sl"):
                    from .state_plus5 import entry_for, insert_entry
                    mode = st.scene_list_mode(st.scene_name) or "DM"
                    sl["entries"] = insert_entry(ents, entry_for(stem, mode))
                    sl["dirty"] = True
        _, self.sl_find = ui.input_text("search##sl", self.sl_find)
        q = self.sl_find.strip().upper()
        imgui.begin_child("##sllist", _V2(0, 260))
        drop = move = None
        for i, e in enumerate(ents):
            imgui.push_id(f"sl{i}")
            if e["kind"] == "blank":
                if not q:
                    imgui.text_disabled("------")
                    imgui.same_line()
                    if imgui.small_button("x"):
                        drop = i
            elif e["kind"] == "other":
                if not q or q in e["raw"].upper():
                    imgui.text_colored(_V4(1.0, 0.6, 0.3, 1), e["raw"][:70])
            elif not q or q in e["name"].upper() or q in e["scene"].upper() or q in e["mode"]:
                imgui.set_next_item_width(90)
                ch, k = imgui.combo("##m", MODES.index(e["mode"]) if e["mode"] in MODES else 0, list(MODES))
                if ch:
                    e["mode"] = MODES[k]
                    sl["dirty"] = True
                imgui.same_line()
                imgui.set_next_item_width(170)
                ch, v = imgui.input_text("##n", e["name"])
                if ch:
                    e["name"] = v.replace(" ", "_")
                    sl["dirty"] = True
                imgui.same_line()
                imgui.set_next_item_width(190)
                ch, v = imgui.input_text("##s", e["scene"])
                if ch:
                    e["scene"] = v.replace(" ", "_").upper()
                    sl["dirty"] = True
                imgui.same_line()
                if imgui.small_button("^") and i > 0:
                    move = (i, -1)
                imgui.same_line()
                if imgui.small_button("v") and i < len(ents) - 1:
                    move = (i, 1)
                imgui.same_line()
                if imgui.small_button("x"):
                    drop = i
            imgui.pop_id()
        imgui.end_child()
        if drop is not None:
            ents.pop(drop)
            sl["dirty"] = True
        if move is not None:
            i, d = move
            ents[i], ents[i + d] = ents[i + d], ents[i]
            sl["dirty"] = True
        if imgui.button("Add an empty line (separator)##sl"):
            ents.append({"kind": "blank"})
            sl["dirty"] = True
        imgui.same_line()
        if imgui.button("Check##sl"):
            self.sl_problems = st.scenes_list_problems(ents)
        imgui.same_line()
        if imgui.button("Save scenes.txt##sl"):
            r = self._try(st.save_scenes_list, ents, sl["newline"])
            if r is not None:
                self._sl_load()
        imgui.same_line()
        if imgui.button("Read it again##sl"):
            self._sl_load()
        probs = self.sl_problems or []
        if probs:
            errs = [p for p in probs if p["level"] != "info"]
            missing = [p for p in probs if p["level"] == "info"]
            for p in errs[:30]:
                imgui.text_colored(_V4(1.0, 0.4, 0.3, 1) if p["level"] == "error" else _V4(1.0, 0.8, 0.3, 1), p["msg"])
            if missing:
                if imgui.tree_node(tr("{0} scenes of the game are not in the menu").replace("{0}", str(len(missing)))):
                    for p in missing:
                        imgui.push_id("mis" + p["scene"])
                        if imgui.small_button("Add"):
                            from .state_plus5 import entry_for, insert_entry
                            mode = st.scene_list_mode(p["scene"]) or "DM"
                            sl["entries"] = insert_entry(sl["entries"],
                                                         entry_for(os.path.splitext(p["scene"])[0], mode))
                            sl["dirty"] = True
                            self.sl_problems = [x for x in self.sl_problems if x is not p]
                        imgui.same_line()
                        imgui.text(p["scene"])
                        imgui.pop_id()
                    imgui.tree_pop()
        elif self.sl_problems is not None:
            imgui.text_colored(_V4(0.4, 1.0, 0.5, 1), tr("The list is fine."))

    # ------------------------------------------------------------------------------ after installing a zip
    def after_install(self) -> None:
        """Called after File > Install map from zip: its scenes into the game's menu (scenes.txt) - by itself with
        Settings > 'Add installed maps to scenes.txt' (the zip's own line when it brings one), otherwise asked - and its
        server DLLs into the server's comun/bin/release (the folder is asked once)."""
        st = self.state
        new = []
        for sc in getattr(st, "last_installed_scenes", []) or []:
            try:
                if st.in_scenes_list(sc) is False or (st.in_scenes_list(sc) is None):
                    new.append(sc)
                elif _settings.get("auto_scenes_txt", True):
                    fixed = st.fix_cont_line(sc)
                    if fixed:
                        self.log(fixed)
            except Exception:
                pass
        st.last_installed_scenes = []
        lines = getattr(st, "last_installed_lines", {}) or {}
        zp = getattr(st, "last_installed_zip", "")
        if zp and st.zip_server_dlls(zp):                 # the map's DLLs for the server
            if st.server_dll_dir():
                self._try(st.install_server_dlls, zp)
            else:
                self._srv_zip = zp
                self._srv_after = True
        if new and _settings.get("auto_scenes_txt", True):
            for m in st.add_installed_to_scenes_list(new, lines):
                self.log(m)
            self.sl = None
            new = []
        if new:
            self._inst_scenes = new
            self.pending_popup = "addscenes"
        elif getattr(self, "_srv_after", False):
            self._srv_after = False
            self.pending_popup = "serverdir"

    def server_dir_popup(self) -> None:
        """Where the server is installed: its comun/bin/release receives the map's server DLLs."""
        st = self.state
        title = "Where is the server installed?##srvdir"
        if getattr(self, "pending_popup", None) == "serverdir":
            imgui.open_popup(title)
            self.pending_popup = None
        if not imgui.begin_popup_modal(title, None, imgui.WindowFlags_.always_auto_resize.value)[0]:
            return
        imgui.text_wrapped(tr("This map brings DLLs for the server. Choose the folder where the SERVER is installed (the "
                              "one with comun/bin/release): they go into its release folder. The game's DLLs went to {0}.")
                           .replace("{0}", st.client_dll_dir() or "?"))
        if imgui.button("Choose the server folder...##srv"):
            from .editor import pick_folder
            d = pick_folder("Server folder (it has comun/bin/release)")
            if d:
                r = self._try(st.set_server_dir, d)
                if r and getattr(self, "_srv_zip", ""):
                    self._try(st.install_server_dlls, self._srv_zip)
                    self._srv_zip = ""
                    imgui.close_current_popup()
        imgui.same_line()
        if imgui.button("Not now##srv"):
            self._srv_zip = ""
            imgui.close_current_popup()
        imgui.end_popup()

    def install_popup(self) -> None:
        st = self.state
        self.server_dir_popup()
        title = "Put it in the game's menu?##inst"
        if getattr(self, "pending_popup", None) == "addscenes":
            imgui.open_popup(title)
            self.pending_popup = None
        if not imgui.begin_popup_modal(title, None, imgui.WindowFlags_.always_auto_resize.value)[0]:
            return
        imgui.text(tr("The map is installed but scenes.txt does not list it: the game's menu will not show it."))
        for sc in self._inst_scenes:
            imgui.bullet_text(f"{sc}  ({st.scene_list_mode(sc) or '?'})")
        if imgui.button("Add to scenes.txt##inst"):
            for m in st.add_installed_to_scenes_list(self._inst_scenes, getattr(st, "last_installed_lines", {}) or {}):
                self.log(m)
            self.sl = None
            imgui.close_current_popup()
            if getattr(self, "_srv_after", False):
                self._srv_after = False
                self.pending_popup = "serverdir"
        imgui.same_line()
        if imgui.button("Not now##inst"):
            imgui.close_current_popup()
            if getattr(self, "_srv_after", False):
                self._srv_after = False
                self.pending_popup = "serverdir"
        imgui.end_popup()

    # ------------------------------------------------------------------------------ every map at once
    def sec_checkall(self) -> None:
        st = self.state
        if not self._header("Check every map", False):
            return
        imgui.text_disabled("The map check of every scene of the game, one after the other (in the background; the map "
                            "you are editing is not touched). It can take a few minutes.")
        job = self.allchk
        if job is None:
            if imgui.button("Check every map##all"):
                job = self.allchk = {"i": 0, "n": 0, "name": "", "res": None, "stop": False, "err": None}

                def run():
                    try:
                        job["res"] = st.check_all_maps(lambda i, n, name: job.update(i=i, n=n, name=name),
                                                       lambda: job["stop"])
                    except Exception as e:
                        job["err"] = e
                job["thread"] = threading.Thread(target=run, daemon=True)
                job["thread"].start()
        else:
            if job["thread"].is_alive():
                imgui.text(tr("{0} / {1}: {2}").replace("{0}", str(job["i"] + 1)).replace("{1}", str(job["n"]))
                           .replace("{2}", job["name"]))
                imgui.progress_bar(job["i"] / max(job["n"], 1), _V2(300, 0))
                if imgui.button("Stop##all"):
                    job["stop"] = True
            else:
                self.allchk = None
                if job["err"] is not None:
                    self.log(f"check every map: {job['err']!r}")
                else:
                    self.allchk_res = job["res"]
                    bad = sum(1 for r in job["res"] if r["errors"])
                    self.log(tr("{0} maps checked: {1} with errors").replace("{0}", str(len(job["res"])))
                             .replace("{1}", str(bad)))
        res = self.allchk_res
        if not res:
            return
        only = getattr(self, "_all_only", True)
        _, self._all_only = ui.checkbox("only the maps with something##all", only)
        imgui.begin_child("##allres", _V2(0, 220))
        for r in res:
            nl = r["listed"] is False and r["scene"].upper().startswith("MP_")
            if self._all_only and not (r["errors"] or r["warnings"]):
                continue
            imgui.push_id("ar" + r["scene"])
            if imgui.small_button("Open"):
                self.load(r["scene"])
            imgui.same_line()
            col = _V4(1.0, 0.4, 0.3, 1) if r["errors"] else (_V4(1.0, 0.8, 0.3, 1) if r["warnings"] else _V4(0.5, 1.0, 0.6, 1))
            label = tr("{0}: {1} errors, {2} warnings").replace("{0}", r["scene"]).replace("{1}", str(r["errors"])) \
                .replace("{2}", str(r["warnings"]))
            if imgui.tree_node(label + ("  " + tr("(not in the menu)") if nl else "") + "##t"):
                for m in r["msgs"][:40]:
                    imgui.text_colored(col, m)
                imgui.tree_pop()
            imgui.pop_id()
        imgui.end_child()
