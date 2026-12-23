"""Panels of batch 30 (state_plus6.py): holes in the floor a player falls into, moving a hole along X / Z, the
textures of holes offered for every map, and a crosshair in the middle of the view.  Mixin of ``Editor`` (under
PlusPanels5)."""
from __future__ import annotations

import os
import time

import numpy as np
from imgui_bundle import imgui

from . import ui
from .editor_plus7 import PlusPanels7
from ..language import tr

F = np.array([1.0, 1.0, -1.0])
CROSS_STYLES = ("dot", "cross", "circle", "cross and circle")


def _V2(x, y):
    return imgui.ImVec2(x, y)


def _V4(r, g, b, a):
    return imgui.ImVec4(r, g, b, a)


def _u32(r, g, b, a=1.0):
    return imgui.get_color_u32(_V4(r, g, b, a))


class PlusPanels6(PlusPanels7):
    def plus6_init(self) -> None:
        self.fh = None                         # state.find_floor_holes() shown in the panel
        self.fh_tick = {}
        self.fh_black = True
        self.mm = {"zoom": 30.0, "other": False, "back": False, "mx": False, "mz": False}
        self._mm_status = (None, None)
        self._mm_preview = None
        self._hole_aim_seen = None
        self._hts = (0.0, None, [])           # (time, key, hole texture suggestions)
        self._xh = (0.0, None, None)          # (time, camera key, what the crosshair looks at)
        self.opts.setdefault("crosshair", False)
        self.opts.setdefault("crosshair_style", 1)
        self.opts.setdefault("crosshair_info", True)
        self.plus7_init()
        self.tutorial_init()
        self.search_init()

    # ------------------------------------------------------------------------------ moving the hole
    def hole_moved(self, p, n) -> np.ndarray:
        """The marked spot moved by the X / Z of the panel (on a wall: sideways / up) and snapped to its grid."""
        from .. import holecut
        h = self.hole
        return holecut.move_on_surface(p, n, float(h.get("ox", 0.0)), float(h.get("oz", 0.0)), float(h.get("snap", 0.0)))

    def hole_move_ui(self) -> None:
        h = self.hole
        a = self.hole_aim
        if a is not self._hole_aim_seen:                    # a new spot: start from it
            self._hole_aim_seen = a
            h["ox"] = h["oz"] = 0.0
        wall = a is not None and abs(a["normal"][1]) < 0.7
        imgui.text(tr("Move it from the spot (cm)"))
        _, h["ox"] = ui.drag_float("sideways along the wall##holeox" if wall else "along X##holeox",
                                   float(h.get("ox", 0.0)), 1.0, -20000.0, 20000.0)
        _, h["oz"] = ui.drag_float("up##holeoz" if wall else "along Z##holeoz", float(h.get("oz", 0.0)), 1.0,
                                   -20000.0, 20000.0)
        for lab, k, d in (("-10", "ox", -10.0), ("+10", "ox", 10.0)):
            if imgui.small_button(f"{'X' if not wall else '<>'} {lab}##hmx{lab}"):
                h[k] = float(h.get(k, 0.0)) + d
            imgui.same_line()
        for lab, k, d in (("-10", "oz", -10.0), ("+10", "oz", 10.0)):
            if imgui.small_button(f"{'Z' if not wall else '^v'} {lab}##hmz{lab}"):
                h[k] = float(h.get(k, 0.0)) + d
            imgui.same_line()
        if imgui.small_button("back to the spot##hm0"):
            h["ox"] = h["oz"] = 0.0
        _, h["snap"] = ui.drag_float("snap its centre to a grid of (cm, 0 = off)##holesnap", float(h.get("snap", 0.0)),
                                     1.0, 0.0, 2000.0)
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("Holes in a row line up: windows of a facade, manholes along a street"))
        if a is not None:
            args = self._hole_args()
            if args is not None:
                c = args["point"]
                imgui.text_disabled(tr("its centre: {0}").replace("{0}", f"{c[0]:.0f}, {c[1]:.0f}, {c[2]:.0f}"))

    # ------------------------------------------------------------------------------ textures of holes
    def hole_tex_suggestions_ui(self) -> None:
        st = self.state
        t, key, sug = self._hts
        k2 = (st.scene_name, id(getattr(st, "floor_holes", None)))
        if time.time() - t > 2.0 or key != k2:
            try:
                sug = st.hole_texture_suggestions()
            except Exception:
                sug = []
            self._hts = (time.time(), k2, sug)
        if not sug:
            imgui.text_disabled(tr("Textures of holes: none yet ('Holes in the floor a player falls into' finds this "
                                   "map's, and the textures you give holes are kept for every map)"))
            return
        imgui.text_disabled(tr("Textures of holes (this map's first, then those of other maps):"))
        for i, d in enumerate(sug[:12]):
            if i % 3:
                imgui.same_line()
            name = d["tex"][:-4] if d["tex"].lower().endswith(".tex") else d["tex"]
            if d.get("here"):
                imgui.push_style_color(imgui.Col_.button.value, _V4(0.20, 0.45, 0.25, 1))
            if imgui.small_button(f"{name}##hts{i}"):
                self.hole["tex"] = d["tex"]
            if d.get("here"):
                imgui.pop_style_color()
            if imgui.is_item_hovered():
                tip = tr("from {0}").replace("{0}", d.get("from") or "?")
                if not d.get("ok"):
                    tip += " - " + tr("not found: it cannot be used")
                imgui.set_tooltip(tip)

    # ------------------------------------------------------------------------------ holes one falls into
    def sec_floorholes(self) -> None:
        st = self.state
        if st.opt is None or not self._header("Holes in the floor a player falls into", False):
            return
        imgui.text_disabled("Trenches, open manholes, pits: where the map shows a hole but its floor collision (.hm) "
                            "still covers it, a player walks over it. Find them and tick the ones to open: the floor "
                            "collision (and the boxes) over them goes, and far under each lies a floor nobody survives "
                            "landing on. Their textures are kept for the hole tool.")
        if imgui.button("Find the holes the floor collision covers##fh"):
            res = self._try(st.find_floor_holes)
            if res is not None:
                self.fh = res
                self.fh_tick = {h["n"]: bool(h.get("street")) for h in res}
                self.log(tr("{0} holes covered by the floor collision").replace("{0}", str(len(res))))
        if imgui.button("Deadly floors 11 m under (a shorter fall, back sooner)##fhd"):
            if self._try(st.set_deadly_depth) is not None:
                self._col_key = None
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("The game takes (fall - 5.5 m) x 0.2 of health on landing: from 10.5 m nobody "
                                 "survives. Maps made before had them 60 m under."))
        if self.fh is None:
            return
        if not self.fh:
            imgui.text_colored(_V4(0.5, 1.0, 0.6, 1), tr("No hole covered by the floor collision: a player falls into "
                                                         "every hole one sees."))
            return
        k = sum(1 for h in self.fh if self.fh_tick.get(h["n"]))
        imgui.text(tr("{0} holes, {1} ticked").replace("{0}", str(len(self.fh))).replace("{1}", str(k)))
        imgui.same_line()
        if imgui.small_button("all##fh"):
            self.fh_tick = {h["n"]: True for h in self.fh}
        imgui.same_line()
        if imgui.small_button("in the street##fh"):
            self.fh_tick = {h["n"]: bool(h.get("street")) for h in self.fh}
        imgui.same_line()
        if imgui.small_button("none##fh"):
            self.fh_tick = {h["n"]: False for h in self.fh}
        imgui.begin_child("##fhlist", _V2(0, min(260.0, 26.0 * len(self.fh) + 8)))
        for h in self.fh:
            n = h["n"]
            bottom = tr("the void") if h["bottom"] is None else f"{h['bottom']:.0f}"
            lab = (tr("#{0}  {1} m2  floor {2}  bottom {3}").replace("{0}", str(n)).replace("{1}", f"{h['area']:.1f}")
                   .replace("{2}", f"{h['floor']:.0f}").replace("{3}", bottom))
            if not h.get("street"):
                lab += "  " + tr("(up high)")
            _, self.fh_tick[n] = ui.checkbox(f"{lab}##fht{n}", bool(self.fh_tick.get(n)))
            if imgui.is_item_hovered() and h["textures"]:
                imgui.set_tooltip(", ".join(f"{t} ({a:.1f} m2)" for t, a in h["textures"][:4]))
            imgui.same_line()
            if imgui.small_button(f"go##fhg{n}"):
                self.go_to(h["centre"])
        imgui.end_child()
        imgui.text_disabled("Yellow outlines in the view: ticked; grey: not ticked.")
        _, self.fh_black = ui.checkbox("a black bottom (the sky does not show through)##fh", bool(self.fh_black))
        if k and imgui.button("Let players fall into the ticked holes (and die)##fh"):
            sel = [h for h in self.fh if self.fh_tick.get(h["n"])]
            if self._try(st.open_floor_holes, sel, None, self.fh_black) is not None:
                self.fh = None
                self._col_key = None

    def floorholes_draw3d(self) -> None:
        if not self.fh or self.state.opt is None:
            return
        on, off = [], []
        for h in self.fh:
            y = float(h["floor"]) + 3.0
            for p in h["pieces"]:
                ring = np.c_[p[:, 0], np.full(len(p), y), p[:, 1]] * F
                segs = [(ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring))]
                (on if self.fh_tick.get(h["n"]) else off).extend(segs)
        if on:
            self.gl.draw_lines(on, (1.0, 0.85, 0.1, 1), False)
        if off:
            self.gl.draw_lines(off, (0.6, 0.6, 0.6, 1), False)

    # ------------------------------------------------------------------------------ crosshair
    def view_menu_more(self) -> None:
        """More of the View menu: the crosshair and back-face culling."""
        o = self.opts
        if imgui.menu_item("Crosshair (where the view looks)", "", bool(o.get("crosshair")))[0]:
            o["crosshair"] = not o.get("crosshair")
        if imgui.begin_menu("Crosshair style"):
            for i, name in enumerate(CROSS_STYLES):
                if imgui.menu_item(name, "", int(o.get("crosshair_style", 1)) == i)[0]:
                    o["crosshair_style"] = i
                    o["crosshair"] = True
            imgui.separator()
            if imgui.menu_item("Show what it looks at (distance, texture)", "", bool(o.get("crosshair_info", True)))[0]:
                o["crosshair_info"] = not o.get("crosshair_info", True)
            imgui.end_menu()
        if imgui.menu_item("Back-face culling", "", bool(o.get("cull")))[0]:
            o["cull"] = not o.get("cull")

    def crosshair_target(self):
        """(distance cm, texture, point) of what the middle of the view looks at, or None (looked up 5 times a second)."""
        st = self.state
        cam = st.camera
        key = tuple(np.round(np.asarray(cam.pos, np.float64), 0)) + (round(cam.yaw, 2), round(cam.pitch, 2),
                                                                      id(st.opt))
        t, k, val = self._xh
        if k == key or (time.time() - t < 0.2 and k is not None and k[-1] == key[-1]):
            return val                                  # the view did not move, or it was looked up just now
        val = None
        try:
            if st.opt is not None:
                hit = st.surface_at(np.asarray(cam.pos, np.float64), np.asarray(cam.front, np.float64))
                if hit is not None:
                    d = float(np.linalg.norm(np.asarray(hit["point"]) - np.asarray(cam.pos, np.float64) * F))
                    val = (d, hit.get("texture") or "", np.asarray(hit["point"], np.float64))
        except Exception:
            val = None
        self._xh = (time.time(), key, val)
        return val

    def crosshair_overlay(self) -> None:
        o = self.opts
        if not o.get("crosshair"):
            return
        io = imgui.get_io()
        w, h = io.display_size.x, io.display_size.y
        cx, cy = w / 2.0, h / 2.0
        dl = imgui.get_foreground_draw_list()
        style = int(o.get("crosshair_style", 1))
        white, black = _u32(1.0, 1.0, 1.0, 0.95), _u32(0.0, 0.0, 0.0, 0.75)
        for col, th in ((black, 3.5), (white, 1.5)):
            if style in (1, 3):
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    dl.add_line(_V2(cx + dx * 4, cy + dy * 4), _V2(cx + dx * 14, cy + dy * 14), col, th)
            if style in (2, 3):
                dl.add_circle(_V2(cx, cy), 10.0, col, 24, th)
        dl.add_circle_filled(_V2(cx, cy), 3.0, black)
        dl.add_circle_filled(_V2(cx, cy), 1.8, white)
        if o.get("crosshair_info", True):
            tgt = self.crosshair_target()
            if tgt is not None:
                d, tex, p = tgt
                txt = f"{d / 100.0:.1f} m"
                if tex:
                    txt += "  " + tex.replace("\\", "/").split("/")[-1]
                txt += f"   {p[0]:.0f}, {p[1]:.0f}, {p[2]:.0f}"
                dl.add_text(_V2(cx + 17, cy + 9), black, txt)
                dl.add_text(_V2(cx + 16, cy + 8), _u32(1.0, 1.0, 0.7, 1.0), txt)

    # ------------------------------------------------------------------------------ minimap (DO)
    def sec_minimap(self) -> None:
        st = self.state
        if st.scene is None or st.opt is None or not self._header("Minimap in the radar (DO)", False):
            return
        if st.game_mode() != "DO":
            imgui.text_disabled("Only the DO mode (destroy the target) has a radar.")
            return
        key = (st.scene_name, str(st.scene.main_module_name), len(getattr(st, "custom_dlls", {}) or {}))
        if self._mm_status[0] != key:
            try:
                self._mm_status = (key, st.minimap_status())
            except Exception:
                self._mm_status = (key, {"mode_dll": "", "radar": None, "settings": None})
        status = self._mm_status[1]
        has = bool(status.get("radar")) and status["radar"].lower() != "mp_radar.dll"
        imgui.text_wrapped(tr("The map from above in the radar's circle, turning with the player (where he looks is up), "
                              "as in CS:GO: the floor one walks on lighter the higher, the bomb zones marked A / B, the "
                              "targets' points where they are and the radar's arrow on the edge, pointing to the target."))
        if has:
            imgui.text_colored(_V4(0.5, 1.0, 0.6, 1), tr("This map has a minimap: {0} loads {1}.")
                               .replace("{0}", status["mode_dll"]).replace("{1}", status["radar"]))
        else:
            imgui.text_disabled(tr("Now: the game's radar ({0}).").replace("{0}", status.get("mode_dll") or "-"))
        m = self.mm
        _, m["zoom"] = ui.drag_float("metres from the centre to the edge##mm", float(m["zoom"]), 0.5, 8.0, 200.0)
        _, m["other"] = ui.checkbox("it turns the other way (tick it if, in the game, it turns wrong)##mm", m["other"])
        _, m["back"] = ui.checkbox("upside down (tick it if, in the game, what is ahead shows below)##mm", m["back"])
        _, m["mx"] = ui.checkbox("mirrored left / right##mm", m["mx"])
        _, m["mz"] = ui.checkbox("mirrored up / down##mm", m["mz"])
        if imgui.button("Make the minimap##mm"):
            r = self._try(st.make_minimap, float(m["zoom"]) * 100.0, m["mx"], m["mz"], m["other"], m["back"])
            if r is not None:
                self._mm_status = (None, None)
                self._mm_preview = None
        if has:
            imgui.same_line()
            if imgui.button("Remove the minimap##mm"):
                if self._try(st.remove_minimap) is not None:
                    self._mm_status = (None, None)
        imgui.text_disabled("Make it, save the scene and export the map: the zip carries the picture, the radar DLL "
                            "(mp_Radar_<map>.dll) and the map's copy of the mode DLL. The server and every player need "
                            "both DLLs in the game folder. The game's DLLs are not changed.")
        if imgui.button("Picture of the minimap (PNG)##mm"):
            def save():
                from PIL import Image
                rgba, _x0, _z1, _span = st.minimap_picture(float(m["zoom"]) * 100.0, m["mx"], m["mz"])
                p = os.path.join(st.export_dir(), st.map_stem() + "-radar.png")
                os.makedirs(os.path.dirname(p), exist_ok=True)
                Image.fromarray(rgba).save(p)
                return p
            p = self._try(save)
            if p:
                self.log(tr("picture: {0}").replace("{0}", p))
