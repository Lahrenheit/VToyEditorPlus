"""Panels of batch 25 (state_plus.py): the test shot (tool 0), copies round a circle and snapping to edges (in Group /
snap / copies), pieces shared as files, the undo history window, the texture picker (thumbnails, search, favourites) and
the radar of destroy-the-target maps.  Mixin of ``Editor`` (under MorePanels)."""
from __future__ import annotations

import math
import time

import numpy as np
from imgui_bundle import imgui

from . import ui
from .. import settings as _settings
from ..language import tr

F = np.array([1.0, 1.0, -1.0])
PICK_PAGE = 120            # thumbnails drawn at once in the picker (each one is a texture to load)


def _V2(x, y):
    return imgui.ImVec2(x, y)


def _V4(r, g, b, a):
    return imgui.ImVec4(r, g, b, a)


def save_file(title: str, name: str, types) -> str:
    """Native save-file dialog. Returns '' when cancelled or unavailable."""
    try:
        from tkinter import filedialog
        from .appicon import tk_root
        r = tk_root()
        p = filedialog.asksaveasfilename(title=tr(title), initialfile=name, filetypes=types)
        r.destroy()
        return p or ""
    except Exception:
        return ""


def _u32(r, g, b, a=1.0):
    return imgui.get_color_u32(_V4(r, g, b, a))


from .editor_plus2 import PlusPanels2


class PlusPanels(PlusPanels2):
    def plus_init(self) -> None:
        self.plus2_init()
        self.shot = None                       # last test shot (state.test_shot)
        self.ring_n, self.ring_deg, self.ring_turn = 7, 360.0, True
        self.snap_edges, self.snap_tol = False, 20.0
        self.show_undo_hist = False
        self.tp_open, self.tp_set, self.tp_search, self.tp_tab = False, None, "", 0
        self.tp_page = 0
        self.opts.setdefault("radar", False)

    # ------------------------------------------------------------------------------ test shot
    def shoot_press(self, o, d) -> bool:
        st = self.state
        try:
            self.shot = st.test_shot(o, d)
            self.log(self.shot["msg"])
        except Exception as e:
            self.log(f"test shot: {e}")
        return True

    def sec_shot(self) -> None:
        st = self.state
        if not self._header("Test shot (invisible walls)", False):
            return
        on = self.tool == "shoot"
        if imgui.button("Stop shooting##shot" if on else "Shoot with the click (tool 0)##shot"):
            self.tool = "select" if on else "shoot"
        imgui.same_line()
        if imgui.button("Shoot at the middle of the view##shot"):
            cam = st.camera
            self.shoot_press(np.asarray(cam.pos, np.float64), np.asarray(cam.front, np.float64))
        imgui.text_disabled("Fires along the view and shows where the bullet stops: on a collision box, on a floor / wall "
                            "of the height map, or on what you see. Red = the shot stops in the air (an invisible wall).")
        r = self.shot
        if r is None:
            return
        col = {"ok": _V4(0.4, 1.0, 0.5, 1), "no_collision": _V4(1.0, 0.8, 0.2, 1),
               "nothing": _V4(0.7, 0.7, 0.7, 1)}.get(r["verdict"], _V4(1.0, 0.35, 0.3, 1))
        imgui.push_style_color(imgui.Col_.text.value, col)
        imgui.text_wrapped(r["msg"])
        imgui.pop_style_color()
        if r["visible"]:
            imgui.text(tr("what you see: {0} m  {1}").replace("{0}", f"{r['visible'][0] / 100:.2f}")
                       .replace("{1}", r["visible"][2]))
        if r["box"]:
            imgui.text(tr("collision box #{0}: {1} m").replace("{0}", str(r["box"][1]))
                       .replace("{1}", f"{r['box'][0] / 100:.2f}"))
            if imgui.small_button("Edit this box##shot"):
                self.col_sel = int(r["box"][1])
                self.tool = "collision"
                self._open("Collision editing")
            imgui.same_line()
            if imgui.small_button("Delete this box##shot"):
                self._try(st.delete_collision_box, int(r["box"][1]))
                self._col_key = None
                self.shot = None
                return
        if r["hm"]:
            kind = "floor" if r["hm"][2][1] > 0.7 else ("ceiling" if r["hm"][2][1] < -0.7 else "wall")
            imgui.text(tr("height map ({0}): {1} m").replace("{0}", tr(kind)).replace("{1}", f"{r['hm'][0] / 100:.2f}"))
        if imgui.small_button("Clear##shot"):
            self.shot = None

    def shot_draw3d(self) -> None:
        r = self.shot
        if r is None:
            return
        o, d = r["origin"], r["dir"]
        ts = [x[0] for x in (r["visible"], r["box"], r["hm"]) if x]
        end = o + d * (min(ts) if ts else 3000.0)
        start = o + d * 30.0
        self.gl.draw_lines([(start * F, end * F)], (1.0, 0.9, 0.2, 1), False)
        if r["visible"]:
            self.gl.draw_boxes([(r["visible"][1] * F, np.full(3, 10.0))], (1.0, 1.0, 1.0, 1), False)
        if r["box"]:
            self.gl.draw_boxes([(r["box"][2] * F, np.full(3, 14.0))], (1.0, 0.25, 0.2, 1), False)
            try:
                from .. import crop, regioncopy
                lo, hi = regioncopy._box_bounds(crop.read_block(self.state.opt).boxes[r["box"][1]])
                self.gl.draw_boxes([((lo + hi) / 2 * F, np.abs(hi - lo) + 2.0)], (1.0, 0.25, 0.2, 1), False)
            except Exception:
                pass
        if r["hm"]:
            self.gl.draw_boxes([(r["hm"][1] * F, np.full(3, 12.0))], (1.0, 0.55, 0.1, 1), False)

    # ------------------------------------------------------------------------------ circle copies / edge snapping
    def group_extra(self) -> None:
        st = self.state
        imgui.separator()
        imgui.text("Copies round a circle")
        _, n = ui.drag_float("copies##ring", float(self.ring_n), 0.2, 1.0, 64.0)
        self.ring_n = int(max(1, round(n)))
        _, self.ring_deg = ui.drag_float("spread over (degrees)##ring", self.ring_deg, 5.0, -360.0, 360.0)
        _, self.ring_turn = ui.checkbox("turn each copy towards its place##ring", self.ring_turn)
        imgui.text_disabled("Centre: the last measured point (Measure, tool 7), or what the middle of the view looks at.")
        if imgui.button("Copies round the centre##ring"):
            c = self.meas[-1] if self.meas else self.here_point(False)
            self._try(st.ring_copy, self.ring_n, c, self.ring_deg, self.ring_turn)
            self._col_key = None
        imgui.separator()
        _, self.snap_edges = ui.checkbox("stick to the sides of what is near when moved##snap", self.snap_edges)
        if self.snap_edges:
            _, self.snap_tol = ui.drag_float("within (cm)##snap", self.snap_tol, 1.0, 2.0, 200.0)
        imgui.text_disabled("Grid, floor and sides work while you drag (Move tool), not only when you let go. Hold V while "
                            "dragging: the nearest corner sticks to another object's corner.")
        self.snap_extra()

    def live_snap(self, pend) -> np.ndarray:
        """The move being dragged (engine offset) with the grid / floor / sides snapping applied (one object)."""
        st = self.state
        sel = st.selection
        try:
            import glfw
            vkey = bool(self.key(glfw.KEY_V))                 # V held: a corner sticks to another object's corner
        except Exception:
            vkey = False
        if sel is None or not (self.snap_grid > 0 or self.snap_floor or self.snap_edges or vkey):
            return pend
        if len(st.multi_list()) > 1:
            return pend
        try:
            p0 = np.asarray(st.position_of(sel), np.float64)
            p = p0 + pend
            if self.snap_grid > 0 or self.snap_floor:
                p = st.snap_position(sel, p, self.snap_grid, self.snap_floor)
            if self.snap_edges:
                p = st.snap_to_edges(sel, p, self.snap_tol)
            if vkey:
                p = st.snap_to_vertex(sel, p)
            return p - p0
        except Exception:
            return pend

    # ------------------------------------------------------------------------------ pieces as files
    def pieces_extra(self) -> None:
        from .editor import pick_file
        st = self.state
        if imgui.button("Add a piece file (.vtpf)...##piece"):
            p = pick_file("Piece", [("Pieces", "*.vtpf")])
            if p:
                self._try(st.import_prefab, p)
        names = st.prefab_names()
        if names:
            imgui.same_line()
            if imgui.button("Share a piece...##piece"):
                self._share_piece = True
            if getattr(self, "_share_piece", False):
                for name in names:
                    imgui.push_id("sh" + name)
                    if imgui.small_button(name):
                        dst = save_file("Save the piece", name + ".vtpf", [("Pieces", "*.vtpf")])
                        if dst:
                            self._try(st.export_prefab, name, dst)
                        self._share_piece = False
                    imgui.same_line()
                    imgui.text_disabled(st.prefab_info(name))
                    imgui.pop_id()
        imgui.text_disabled("A piece keeps its collision boxes turned as they were, whatever turn you place it with.")

    # ------------------------------------------------------------------------------ undo history
    def win_undo_history(self) -> None:
        if not self.show_undo_hist:
            return
        st = self.state
        imgui.set_next_window_size(_V2(330, 380), imgui.Cond_.first_use_ever.value)
        opened, self.show_undo_hist = imgui.begin("Undo history", self.show_undo_hist)
        if opened:
            undo, redo = st.undo_history()
            imgui.text_disabled("Click a step to go back to just after it. Grey ones were undone: click to redo up to there.")
            if imgui.selectable(tr("(start: before every step)") + "##uh0", False)[0] and undo:
                self._try(st.undo_to, 0)
            for i, (label, wall) in enumerate(undo):
                when = time.strftime("%H:%M:%S", time.localtime(wall)) if wall else "--:--:--"
                cur = i == len(undo) - 1
                if imgui.selectable(f"{when}  {tr(label)}##u{i}", cur)[0] and not cur:
                    self._try(st.undo_to, i + 1)
            for j, (label, wall) in enumerate(reversed(redo)):
                when = time.strftime("%H:%M:%S", time.localtime(wall)) if wall else "--:--:--"
                imgui.push_style_color(imgui.Col_.text.value, _V4(0.55, 0.55, 0.55, 1))
                if imgui.selectable(f"{when}  {tr(label)}##r{j}", False)[0]:
                    self._try(st.redo_n, j + 1)
                imgui.pop_style_color()
        imgui.end()

    # ------------------------------------------------------------------------------ texture picker
    def tex_pick_button(self, key: str, setter) -> None:
        """A small "..." button after a texture field: opens the picker, which writes the chosen name with ``setter``."""
        imgui.same_line()
        if imgui.small_button(f"...##tp{key}"):
            self.tp_open, self.tp_set, self.tp_page = True, setter, 0
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("Choose from the textures (pictures, search, favourites)"))

    def _favs(self) -> list:
        v = _settings.get("tex_favourites", []) or []
        return [str(x) for x in v] if isinstance(v, list) else []

    def win_tex_picker(self) -> None:
        if not self.tp_open:
            return
        from .editor import image
        st = self.state
        imgui.set_next_window_size(_V2(560, 520), imgui.Cond_.first_use_ever.value)
        opened, self.tp_open = imgui.begin("Choose a texture", self.tp_open)
        if opened:
            ch, i = ui.combo("show##tp", self.tp_tab, ["this map's textures", "all the game's textures", "favourites"])
            if ch:
                self.tp_tab, self.tp_page = i, 0
            ch, self.tp_search = ui.input_text("search##tp", self.tp_search)
            if ch:
                self.tp_page = 0
            favs = self._favs()
            if self.tp_tab == 0:
                names = []
                for n in st.scene_textures():                  # the scene names them with or without ".tex"
                    b = n.replace("\\", "/").split("/")[-1]
                    b = b if b.lower().endswith(".tex") else b.rsplit(".", 1)[0] + ".tex" if "." in b else b + ".tex"
                    if b not in names:
                        names.append(b)
            elif self.tp_tab == 1:
                names = st.all_textures()
            else:
                names = list(favs)
            q = self.tp_search.strip().lower()
            if q:
                names = [n for n in names if q in n.lower()]
            pages = max(1, (len(names) + PICK_PAGE - 1) // PICK_PAGE)
            self.tp_page = min(self.tp_page, pages - 1)
            imgui.text(tr("{0} textures").replace("{0}", str(len(names))))
            if pages > 1:
                imgui.same_line()
                if imgui.small_button("<##tp") and self.tp_page > 0:
                    self.tp_page -= 1
                imgui.same_line()
                imgui.text(f"{self.tp_page + 1} / {pages}")
                imgui.same_line()
                if imgui.small_button(">##tp") and self.tp_page < pages - 1:
                    self.tp_page += 1
            imgui.text_disabled("Click: use it. Right click: add to / take out of the favourites.")
            size = 72.0
            imgui.begin_child("##tpgrid", _V2(0, 0))
            cols = max(1, int(imgui.get_content_region_avail().x // (size + 10)))
            for k, n in enumerate(names[self.tp_page * PICK_PAGE:(self.tp_page + 1) * PICK_PAGE]):
                try:
                    tid = self.gl.texture(n)
                except Exception:
                    tid = 0
                image(tid, size)
                fav = n in favs
                if fav:
                    dl = imgui.get_window_draw_list()
                    a = imgui.get_item_rect_min()
                    dl.add_text(_V2(a.x + 2, a.y + 1), _u32(1.0, 0.85, 0.1), "*")
                if imgui.is_item_hovered():
                    imgui.set_tooltip(n + ("  *" if fav else ""))
                    if imgui.is_mouse_clicked(0) and self.tp_set is not None:
                        self.tp_set(n)
                        self.log(tr("texture: {0}").replace("{0}", n))
                        self.tp_open = False
                    if imgui.is_mouse_clicked(1):
                        favs = [f for f in favs if f != n] if fav else favs + [n]
                        _settings.set("tex_favourites", favs)
                if (k + 1) % cols:
                    imgui.same_line()
            imgui.end_child()
        imgui.end()

    # ------------------------------------------------------------------------------ radar (destroy the target)
    def sec_radar(self) -> None:
        st = self.state
        if st.scene is None or not self._header("Radar (destroy the target)", False):
            return
        plan = st.radar_plan()
        _, self.opts["radar"] = ui.checkbox("show the radar in the view##radar", bool(self.opts.get("radar")))
        if not plan["zones"]:
            imgui.text_colored(_V4(1.0, 0.7, 0.3, 1), tr("The map has no bomb zone (mp_BombZone): the radar points at nothing."))
            return
        imgui.text_wrapped(tr("The radar points at the nearest bomb zone still standing (this map's DLL).") if plan["nearest"]
                           else tr("The radar points at {0} (the game's DLL: always the first zone).").replace("{0}", plan["zones"][0][0]))
        if len(plan["zones"]) > 1 and not plan["nearest"]:
            imgui.text_disabled("With more zones: Gameplay > bomb zones, 'the minimap points at the nearest zone'.")
        imgui.text_disabled("In the view: a radar like the game's, from where the camera is; lines from each start point "
                            "to the zone its radar points at.")
        imgui.begin_child("##radar", _V2(0, 120))
        for name, team, p, zone, dist in plan["spawns"]:
            imgui.push_id("rd" + name)
            if imgui.small_button("Go to"):
                self.go_to(p)
            imgui.same_line()
            imgui.text(tr("{0} (team {1}) -> {2}, {3} m").replace("{0}", name).replace("{1}", str(team))
                       .replace("{2}", zone).replace("{3}", f"{dist / 100:.0f}"))
            imgui.pop_id()
        imgui.end_child()

    def radar_draw3d(self) -> None:
        st = self.state
        if not self.opts.get("radar") or st.scene is None:
            return
        plan = st.radar_plan()
        if not plan["zones"]:
            return
        zp = {n: p for n, p in plan["zones"]}
        segs = {0: [], 1: []}
        for _n, team, p, zone, _d in plan["spawns"]:
            segs.setdefault(team, []).append(((p + [0, 40, 0]) * F, (zp[zone] + [0, 40, 0]) * F))
        for team, s in segs.items():
            if s:
                self.gl.draw_lines(s, (1.0, 0.35, 0.3, 1) if team == 0 else (0.35, 0.6, 1.0, 1), False)
        self.gl.draw_boxes([(p * F + [0, 60, 0], np.array([120.0, 120.0, 120.0])) for p in zp.values()], (1.0, 0.2, 0.1, 1), False)

    def radar_overlay(self) -> None:
        """A radar in the corner of the view, like the game's: turned with the camera (ahead is up), its arrow at the zone
        the minimap would point at from where the camera is."""
        st = self.state
        if not self.opts.get("radar") or st.scene is None:
            return
        cam = st.camera
        at = np.asarray(cam.pos, np.float64) * F
        tgt = st.radar_target(at)
        if tgt is None:
            return
        name, zp = tgt
        dl = imgui.get_foreground_draw_list()
        r = 46.0
        cx, cy = self.win_w - r - 24.0, self.win_h - r - 40.0
        dl.add_circle_filled(_V2(cx, cy), r, _u32(0.05, 0.08, 0.05, 0.75))
        dl.add_circle(_V2(cx, cy), r, _u32(0.3, 1.0, 0.4, 0.9), 0, 2.0)
        fwd = np.asarray(cam.front, np.float64) * F
        yaw_cam = math.atan2(fwd[2], fwd[0])
        v = zp - at
        ang = math.atan2(v[2], v[0]) - yaw_cam              # 0 = straight ahead (up on the radar)
        dx, dy = math.sin(ang), -math.cos(ang)
        tip = _V2(cx + dx * (r - 6), cy + dy * (r - 6))
        dl.add_line(_V2(cx, cy), tip, _u32(1.0, 0.3, 0.2), 3.0)
        dl.add_circle_filled(tip, 5.0, _u32(1.0, 0.3, 0.2))
        dist = float(np.hypot(v[0], v[2])) / 100.0
        dl.add_text(_V2(cx - r, cy + r + 4), _u32(0.8, 1.0, 0.8), f"{name}  {dist:.0f} m")
