"""Panels of batch 28 (state_plus4.py): holes in walls and floors, moving / turning / fitting the texture of faces,
the orthographic views, snapping a corner to a corner (V), notes on the map, recent maps and the size of the editor's
letters.  Mixin of ``Editor`` (under PlusPanels3)."""
from __future__ import annotations

import time

import numpy as np
from imgui_bundle import imgui

from . import ui
from .. import settings as _settings
from ..language import tr

F = np.array([1.0, 1.0, -1.0])
HOLE_PRESETS = [  # name, mode, shape, w, h, depth, ragged, on the floor (walls: the bottom of the hole on the floor)
    ("Door", "through", "rect", 120.0, 210.0, 0.0, 0.0, True),
    ("Arched door", "through", "arch", 120.0, 240.0, 0.0, 0.0, True),
    ("Window", "through", "rect", 100.0, 100.0, 0.0, 0.0, False),
    ("Arched window", "through", "arch", 90.0, 140.0, 0.0, 0.0, False),
    ("Round window", "through", "round", 80.0, 80.0, 0.0, 0.0, False),
    ("Octagonal window", "through", "octagon", 90.0, 90.0, 0.0, 0.0, False),
    ("Arched gap", "through", "arch", 140.0, 220.0, 0.0, 0.0, True),
    ("Pothole", "pit", "round", 90.0, 70.0, 12.0, 0.25, False),
    ("Pit", "pit", "rect", 150.0, 150.0, 120.0, 0.0, False),
    ("Hatch (through the floor)", "through", "rect", 90.0, 90.0, 0.0, 0.0, False),
    ("Niche in a wall", "pit", "rect", 80.0, 120.0, 30.0, 0.0, False),
    ("Arched niche", "pit", "arch", 70.0, 120.0, 30.0, 0.0, False),
    ("Open manhole (falls in, dies)", "fall", "round", 90.0, 90.0, 250.0, 0.0, False),
    ("Trench (falls in, dies)", "fall", "rect", 120.0, 600.0, 300.0, 0.15, False),
]
HOLE_MODES = ("through", "pit", "fall")
HOLE_SHAPE_LABELS = ("rectangle", "round", "arch (round top)", "half round", "octagon", "hexagon", "triangle", "diamond")
VIEWS = [("perspective", None), ("top", "top"), ("front", "front"), ("side", "side")]


def _V2(x, y):
    return imgui.ImVec2(x, y)


def _V4(r, g, b, a):
    return imgui.ImVec4(r, g, b, a)


def _u32(r, g, b, a=1.0):
    return imgui.get_color_u32(_V4(r, g, b, a))


from .editor_plus5 import PlusPanels5


class PlusPanels4(PlusPanels5):
    def plus4_init(self) -> None:
        self.plus5_init()
        self.hole = {"preset": 0, "mode": 0, "shape": 0, "w": 120.0, "h": 210.0, "depth": 40.0, "ragged": 0.0, "seed": 1,
                     "angle": 0.0, "tex": "", "tile": 128.0, "col": True, "floor": True, "ox": 0.0, "oz": 0.0, "snap": 0.0}
        self.hole_aim = None                   # state.surface_at() where the hole goes
        self.note_text = ""
        self._recent_pending = None
        self.tx_step = 0.25

    # ------------------------------------------------------------------------------ holes
    def _hole_args(self):
        from .. import holecut
        h = self.hole
        a = self.hole_aim
        if a is None:
            return None
        p, n = np.asarray(a["point"], np.float64).copy(), np.asarray(a["normal"], np.float64)
        wall = abs(n[1]) < 0.7
        p = self.hole_moved(p, n)
        if wall and h["floor"]:                             # a door / an arch: its bottom on the floor under the aim
            fy = self.state.floor_below(p[0], p[2], p[1] + 10.0)
            if fy is not None:
                p[1] = float(fy) + h["h"] / 2.0 + 0.5
        return dict(point=p, normal=n, shape=holecut.SHAPES[min(h["shape"], len(holecut.SHAPES) - 1)], w=h["w"],
                    h=h["h"], mode=HOLE_MODES[min(h["mode"], 2)], depth=h["depth"], ragged=h["ragged"],
                    seed=int(h["seed"]), angle=h["angle"], texture=h["tex"], tile=h["tile"], collision=h["col"])

    def sec_holes(self) -> None:
        st = self.state
        if st.opt is None or not self._header("Holes in walls and floors (door, window, pothole, pit)", False):
            return
        h = self.hole
        imgui.text_disabled("Look at a wall or a floor of the map (its own meshes) and mark the spot; the yellow outline "
                            "shows the hole. The meshes, the floor collision (.hm) and the collision boxes are cut, and "
                            "the hole gets its sides (and a bottom, a pit).")
        from .. import holecut
        names = [tr(p[0]) for p in HOLE_PRESETS]
        ch, h["preset"] = ui.combo("kind##hole", h["preset"], names)
        if ch:
            _n, mode, shape, w, hh, dp, rg, fl = HOLE_PRESETS[h["preset"]]
            h.update(mode=HOLE_MODES.index(mode), shape=holecut.SHAPES.index(shape), w=w, h=hh, depth=dp,
                     ragged=rg, floor=fl)
        if imgui.button("Mark the spot where the view looks##hole"):
            cam = st.camera
            self.hole_aim = st.surface_at(np.asarray(cam.pos, np.float64), np.asarray(cam.front, np.float64))
            if self.hole_aim is None:
                self.log("the view does not look at a surface of the map")
            elif self.hole_aim["kind"] == "prop":
                self.log("that is a prop (a copy of a mesh): holes are cut in the map's own meshes")
                self.hole_aim = None
        a = self.hole_aim
        if a is not None:
            wall = abs(a["normal"][1]) < 0.7
            imgui.same_line()
            imgui.text_colored(_V4(0.5, 1.0, 0.6, 1), tr("a wall") if wall else (tr("a floor") if a["normal"][1] > 0 else
                                                                              tr("a ceiling")))
            th = st.wall_thickness(a["point"], a["normal"])
            imgui.text_disabled(tr("texture {0}; behind it: {1}").replace("{0}", a["texture"] or "?").replace(
                "{1}", f"{th:.0f} cm" if th > 0 else tr("nothing (the void)")))
        _, h["mode"] = ui.combo("the hole##hole", h["mode"], ["goes through (door, window, hatch)",
                                                                "has a bottom (pothole, pit, niche)",
                                                                "a player falls in and dies (manhole, trench)"])
        if h["mode"] == 2 and a is not None and a["normal"][1] < 0.7:
            imgui.text_colored(_V4(1.0, 0.7, 0.3, 1), tr("a hole to fall into goes in a floor: look down at one"))
        _, h["shape"] = ui.combo("shape##hole", h["shape"], list(HOLE_SHAPE_LABELS))
        _, h["w"] = ui.drag_float("width##hole", h["w"], 2.0, 5.0, 5000.0)
        _, h["h"] = ui.drag_float("height / length##hole", h["h"], 2.0, 5.0, 5000.0)
        if h["mode"] >= 1:
            _, h["depth"] = ui.drag_float("depth##hole" if h["mode"] == 1 else "its shaft, lined##hole", h["depth"], 1.0,
                                          2.0, 3000.0)
        _, h["angle"] = ui.drag_float("turned (degrees)##hole", h["angle"], 1.0, -180.0, 180.0)
        _, h["ragged"] = ui.slider_float("ragged edge (broken)##hole", h["ragged"], 0.0, 0.35)
        if h["ragged"] > 0:
            imgui.same_line()
            if imgui.small_button("other##holeseed"):
                h["seed"] = int(h["seed"]) + 1
        if a is not None and abs(a["normal"][1]) < 0.7:
            _, h["floor"] = ui.checkbox("its bottom on the floor (doors)##hole", h["floor"])
        self.hole_move_ui()
        _, h["tex"] = ui.input_text("texture of its sides (empty: the wall's / floor's)##hole", h["tex"])
        self.tex_pick_button("hole", lambda v: h.__setitem__("tex", v))
        self.hole_tex_suggestions_ui()
        _, h["tile"] = ui.drag_float("texture repeats every##hole", h["tile"], 4.0, 8.0, 4096.0)
        _, h["col"] = ui.checkbox("cut the collision too##hole", h["col"])
        if a is not None and imgui.button("Cut the hole##hole"):
            args = self._hole_args()
            if self._try(st.cut_hole, **args) is not None:
                self.hole_aim = None
                self._col_key = None

    def hole_draw3d(self) -> None:
        if self.hole_aim is None:
            return
        st = self.state
        args = self._hole_args()
        if args is None:
            return
        from .. import holecut
        pts = st.hole_outline(args["shape"], args["w"], args["h"], args["ragged"], args["seed"], args["angle"])
        hole = holecut.Hole(args["point"], args["normal"], pts, 0.0)
        ring = hole.to3(pts, 0.5)
        segs = [(ring[i] * F, ring[(i + 1) % len(ring)] * F) for i in range(len(ring))]
        self.gl.draw_lines(segs, (1.0, 0.9, 0.2, 1), False)
        deep = args["depth"] if args["mode"] in ("pit", "fall") else st.wall_thickness(args["point"], args["normal"])
        if deep > 1:
            ring2 = hole.to3(pts, -deep)
            self.gl.draw_lines([(ring2[i] * F, ring2[(i + 1) % len(ring2)] * F) for i in range(len(ring2))]
                               + [(ring[i] * F, ring2[i] * F) for i in range(0, len(ring), max(1, len(ring) // 8))],
                               (1.0, 0.6, 0.1, 1), True)

    # ------------------------------------------------------------------------------ texture of faces
    def texture_align_ui(self) -> None:
        """At the end of Paint faces: move / turn / fit the texture of what the middle of the view looks at."""
        from ..facepaint import MODES
        st = self.state
        imgui.separator()
        imgui.text("Move / turn the texture")
        imgui.text_disabled("On the face the middle of the view looks at ('what to paint' above: one triangle, the flat "
                            "area or the whole material).")
        _, self.tx_step = ui.drag_float("step##tx", self.tx_step, 0.01, 0.01, 1.0)

        def go(op, val=0.0):
            cam = st.camera
            hit = st.paint_pick(np.asarray(cam.pos, np.float64), np.asarray(cam.front, np.float64))
            if hit is None:
                self.log("the view does not look at a face of the map")
                return
            self._try(st.texture_faces, hit, MODES[self.paint_mode], op, val)
        if imgui.button("<##tx"):
            go("u", self.tx_step)
        imgui.same_line()
        if imgui.button(">##tx"):
            go("u", -self.tx_step)
        imgui.same_line()
        if imgui.button("^##tx"):
            go("v", self.tx_step)
        imgui.same_line()
        if imgui.button("v##tx"):
            go("v", -self.tx_step)
        imgui.same_line()
        if imgui.button("Turn 90##tx"):
            go("rot")
        imgui.same_line()
        if imgui.button("Mirror##tx"):
            go("flip")
        if imgui.button("Bigger##tx"):
            go("scale", 1.25)
        imgui.same_line()
        if imgui.button("Smaller##tx"):
            go("scale", 0.8)
        imgui.same_line()
        if imgui.button("Once over the face (fit)##tx"):
            go("fit")
        if imgui.button("Line it up with the faces beside it##tx"):
            go("world", self.paint_tile if self.paint_tile > 0 else 128.0)
        imgui.same_line()
        imgui.text_disabled(tr("(every {0} cm)").replace("{0}", f"{self.paint_tile if self.paint_tile > 0 else 128.0:.0f}"))

    # ------------------------------------------------------------------------------ orthographic views
    def set_ortho(self, mode) -> None:
        cam = self.state.camera
        if mode and not getattr(cam, "ortho", None):
            self._persp = (np.asarray(cam.pos, np.float64).copy(), cam.yaw, cam.pitch)
            try:                                          # look at what the view looked at
                p = self.here_point(False)
            except Exception:
                p = None
            if p is not None:
                cam.pos = np.asarray(p, np.float64) * F
            cam.ortho_h = float(getattr(cam, "ortho_h", 2000.0) or 2000.0)
        if not mode and getattr(cam, "ortho", None) and getattr(self, "_persp", None):
            cam.pos, cam.yaw, cam.pitch = self._persp[0].copy(), self._persp[1], self._persp[2]
        cam.ortho = mode
        self.log(tr("view: {0}").replace("{0}", tr(mode or "perspective")))

    def ortho_menu(self) -> None:
        cam = self.state.camera
        cur = getattr(cam, "ortho", None)
        for label, mode in VIEWS:
            if imgui.menu_item(tr("View from the {0}").replace("{0}", tr(label)) if mode else tr("Perspective view"),
                               {"top": "F6", "front": "F7", "side": "F8"}.get(mode, "F5"), cur == mode)[0]:
                self.set_ortho(mode)

    def ortho_keys(self) -> None:
        for action, mode in (("persp", None), ("top", "top"), ("front", "front"), ("side", "side")):
            if self.hotkey(action):
                self.set_ortho(mode)

    def ortho_badge(self) -> None:
        cam = self.state.camera
        mode = getattr(cam, "ortho", None)
        if not mode:
            return
        dl = imgui.get_foreground_draw_list()
        w = 2.0 * float(getattr(cam, "ortho_h", 2000.0)) * self.win_w / max(self.win_h, 1) / 100.0
        dl.add_text(_V2(12, self.win_h - 46), _u32(0.6, 0.9, 1.0),
                    tr("{0} view - the screen is {1} m wide - wheel: zoom, right button: move, F5: back").replace(
                        "{0}", tr(mode)).replace("{1}", f"{w:.0f}"))

    # ------------------------------------------------------------------------------ notes on the map
    def sec_notes(self) -> None:
        st = self.state
        if st.scene is None or not self._header("Notes on the map (to do)", False):
            return
        imgui.text_disabled("Only in the editor, never in the game: 'collision missing here', 'change this texture'...")
        _, self.note_text = ui.input_text("note##note", self.note_text)
        if imgui.button("Add it where the view looks##note"):
            p = self.here_point(False)
            if p is None:
                p = np.asarray(st.camera.pos, np.float64) * F
            self._try(st.add_note, self.note_text, p)
            self.note_text = ""
        _, self.opts["notes"] = ui.checkbox("show them in the view##note", bool(self.opts.get("notes", True)))
        lst = st.notes()
        if not lst:
            return
        imgui.text(tr("{0} notes, {1} done").replace("{0}", str(len(lst))).replace("{1}", str(sum(n["done"] for n in lst))))
        for i, n in enumerate(lst):
            imgui.push_id(f"note{i}")
            ch, done = imgui.checkbox("##done", bool(n["done"]))
            if ch:
                st.set_note(i, done=done)
            imgui.same_line()
            if imgui.small_button("Go to"):
                self.go_to(n["pos"])
            imgui.same_line()
            if imgui.small_button("x"):
                st.delete_note(i)
                imgui.pop_id()
                break
            imgui.same_line()
            if n["done"]:
                imgui.text_disabled(n["text"])
            else:
                imgui.text(n["text"])
            imgui.pop_id()

    def notes_draw3d(self) -> None:
        st = self.state
        if st.scene is None or not self.opts.get("notes", True):
            return
        lst = [n for n in st.notes() if not n["done"]]
        if lst:
            self.gl.draw_boxes([((n["pos"] + [0, 60, 0]) * F, np.array([18.0, 18.0, 18.0])) for n in lst],
                               (1.0, 0.85, 0.2, 1), False)
            self.gl.draw_lines([(n["pos"] * F, (n["pos"] + [0, 60, 0]) * F) for n in lst], (1.0, 0.85, 0.2, 1), True)

    def notes_overlay(self) -> None:
        st = self.state
        if st.scene is None or not self.opts.get("notes", True):
            return
        lst = [n for n in st.notes() if not n["done"]]
        if not lst:
            return
        pts = np.array([(n["pos"] + [0, 90, 0]) * F for n in lst])
        xy, ok = self.to_screen(pts)
        cam = np.asarray(st.camera.pos, np.float64)
        dl = imgui.get_foreground_draw_list()
        for n, (x, y), vis, p in zip(lst, xy, ok, pts):
            if not vis or np.linalg.norm(p - cam) > 6000.0:
                continue
            t = n["text"][:60]
            dl.add_rect_filled(_V2(x - 4, y - 2), _V2(x + 7.2 * len(t) + 4, y + 16), _u32(0.1, 0.08, 0.0, 0.75))
            dl.add_text(_V2(x, y), _u32(1.0, 0.85, 0.3), t)

    # ------------------------------------------------------------------------------ recent maps / letter size
    def recent_menu(self) -> None:
        st = self.state
        names = st.recent_scenes()
        if imgui.begin_menu("Recent maps", bool(names)):
            for name in names:
                if imgui.menu_item(name, "", name == st.scene_name)[0] and name != st.scene_name:
                    if st.dirty_scene or st.dirty_map:
                        self._recent_pending = name
                        self.pending_popup = "recentload"
                    else:
                        self.load(name)
            imgui.end_menu()

    def recent_popup(self) -> None:
        title = "Unsaved changes##recent"
        if getattr(self, "pending_popup", None) == "recentload":
            imgui.open_popup(title)
            self.pending_popup = None
        if not imgui.begin_popup_modal(title, None, imgui.WindowFlags_.always_auto_resize.value)[0]:
            return
        imgui.text(tr("This map has unsaved changes. Open {0} anyway?").replace("{0}", str(self._recent_pending)))
        if imgui.button("Save, then open##recent"):
            if self.save_scene_checked() is not False:
                self.load(self._recent_pending)
            imgui.close_current_popup()
        imgui.same_line()
        if imgui.button("Open without saving##recent"):
            self.load(self._recent_pending)
            imgui.close_current_popup()
        imgui.same_line()
        if imgui.button("Cancel##recent"):
            imgui.close_current_popup()
        imgui.end_popup()

    def ui_scale_settings(self) -> None:
        v = self.ui_scale()
        ch, nv = ui.slider_float("Size of the editor's letters##uisc", v, 0.75, 2.0)
        if ch:
            _settings.set("ui_scale", round(float(nv), 2))

    def ui_scale(self) -> float:
        try:
            return float(min(max(float(_settings.get("ui_scale", 1.0) or 1.0), 0.75), 2.0))
        except Exception:
            return 1.0

    def apply_ui_scale(self) -> None:
        try:
            style = imgui.get_style()
            if hasattr(style, "font_scale_main"):            # imgui 1.92 and later
                style.font_scale_main = self.ui_scale()
            else:
                imgui.get_io().font_global_scale = self.ui_scale()
        except Exception:
            pass
