"""Panels of batch 27 (state_plus3.py): saved views (Ctrl+1..9), rotation steps, the grid in the view, replacing every
copy of an object, the map's information sheet when exporting and the map preview made on the first save.  Mixin of
``Editor`` (under PlusPanels2)."""
from __future__ import annotations

import numpy as np
from imgui_bundle import imgui

from . import ui
from .. import settings as _settings
from ..language import tr

F = np.array([1.0, 1.0, -1.0])
ROT_STEPS = (0.0, 5.0, 15.0, 45.0, 90.0)
GRID_HALF = 30                         # lines each side of the middle


def _V2(x, y):
    return imgui.ImVec2(x, y)


def _V4(r, g, b, a):
    return imgui.ImVec4(r, g, b, a)


from .editor_plus4 import PlusPanels4


class PlusPanels3(PlusPanels4):
    def plus3_init(self) -> None:
        self.plus4_init()
        self.rot_snap = float(_settings.get("rot_snap", 0.0) or 0.0)
        self.opts.setdefault("grid", False)
        self._grid_c, self._grid_n = None, 0
        self._view_names = [""] * 9
        self._rep_what = None
        self._auto_prev = False
        self.info_author = str(_settings.get("map_author", "") or "")
        self.info_version, self.info_notes, self.info_on = "1.0", "", True

    # ------------------------------------------------------------------------------ saved views
    def view_key(self, n: int, save: bool) -> None:
        st = self.state
        if st.scene is None:
            return
        self.log(st.save_view(n) if save else st.go_view(n))

    def sec_views(self) -> None:
        st = self.state
        if st.scene is None or not self._header("Saved views (Ctrl+1 ... 9)", False):
            return
        imgui.text_disabled("Ctrl+1 ... 9 goes to a view; Ctrl+Shift+1 ... 9 saves where the camera is. Each map has its own.")
        for k, v in enumerate(st.saved_views()):
            imgui.push_id(f"view{k}")
            imgui.text(f"{k + 1}")
            imgui.same_line()
            if v is None:
                imgui.text_disabled(tr("(empty)"))
                imgui.same_line()
                imgui.set_next_item_width(140)
                _, self._view_names[k] = imgui.input_text("##vn", self._view_names[k])
                imgui.same_line()
                if imgui.small_button("Save here"):
                    self.log(st.save_view(k, self._view_names[k].strip()))
            else:
                if imgui.small_button(v["name"] + "##go"):
                    self.log(st.go_view(k))
                imgui.same_line()
                if imgui.small_button("Save here##again"):
                    self.log(st.save_view(k, v["name"]))
                imgui.same_line()
                if imgui.small_button("x"):
                    st.delete_view(k)
            imgui.pop_id()

    # ------------------------------------------------------------------------------ rotation steps / grid (Group / snap)
    def snap_extra(self) -> None:
        o = self.opts
        i = ROT_STEPS.index(self.rot_snap) if self.rot_snap in ROT_STEPS else 0
        ch, i = ui.combo("turn in steps of (Rotate tool)##rs", i, [tr("free")] + [f"{s:g}°" for s in ROT_STEPS[1:]])
        if ch:
            self.rot_snap = ROT_STEPS[i]
            _settings.set("rot_snap", self.rot_snap)
        _, o["grid"] = ui.checkbox("show the grid in the view##grid", bool(o.get("grid")))
        if o.get("grid"):
            imgui.same_line()
            imgui.text_disabled(tr("every {0} cm").replace("{0}", f"{self.grid_step():g}"))

    def grid_step(self) -> float:
        g = float(getattr(self, "snap_grid", 0.0) or 0.0)
        return g if g > 0 else 100.0

    def grid_draw3d(self) -> None:
        """A grid on the floor where the view looks (or under the object being moved), as big as the snapping grid."""
        if not self.opts.get("grid"):
            return
        st = self.state
        step = self.grid_step()
        c = None
        if self.drag is not None and st.selection is not None:
            try:
                c = np.asarray(st.position_of(st.selection), np.float64) + np.asarray(self.pend_pos, np.float64)
                b = st.engine_bounds(st.selection)
                if b is not None:
                    c[1] = float(b[0][1]) + float(self.pend_pos[1])
            except Exception:
                c = None
        if c is None:
            self._grid_n -= 1
            if self._grid_c is None or self._grid_n <= 0:
                self._grid_n = 15                          # the floor point is looked for every 15 frames
                try:
                    p = self.here_point(False)
                    self._grid_c = None if p is None else np.asarray(p, np.float64)
                except Exception:
                    self._grid_c = None
            c = self._grid_c
        if c is None:
            return
        n = GRID_HALF
        while n * step > 6000.0 and n > 6:
            n -= 2
        cx, cz = np.round(c[0] / step) * step, np.round(c[2] / step) * step
        y = float(c[1]) + 1.0
        lines, major = [], []
        for k in range(-n, n + 1):
            x = cx + k * step
            z = cz + k * step
            a = (np.array([x, y, cz - n * step]) * F, np.array([x, y, cz + n * step]) * F)
            b = (np.array([cx - n * step, y, z]) * F, np.array([cx + n * step, y, z]) * F)
            (major if abs(round(x / step)) % 10 == 0 else lines).append(a)
            (major if abs(round(z / step)) % 10 == 0 else lines).append(b)
        self.gl.draw_lines(lines, (0.55, 0.75, 0.95, 1), True)
        if major:
            self.gl.draw_lines(major, (0.95, 0.95, 1.0, 1), True)

    # ------------------------------------------------------------------------------ replace every copy
    def sec_replace(self) -> None:
        st = self.state
        if st.scene is None or not self._header("Replace everywhere (every copy of an object)", False):
            return
        imgui.text_disabled("1) Select one of the objects to replace (a barrel, a car, a prop) and press 'This one'. "
                            "2) Select what to put instead and press 'Replace'. Every copy changes, in its place and "
                            "turned like it; collision goes and comes with them. Ctrl+Z undoes it all.")
        sel = st.selection
        if imgui.button("This one is to be replaced##rep"):
            if sel is None:
                self.log("select an object first")
            elif not st.copies_of(sel):
                self.log("only objects that repeat: modules (cars, barrels, health ...) and props (copies of a mesh)")
            else:
                self._rep_what = sel
        w = self._rep_what
        if w is not None:
            n = len(st.copies_of(w))
            try:
                what = (st.describe(w) or [w.kind])[0]
            except Exception:
                what = w.kind
            imgui.text(tr("To replace: {0} ({1} copies)").replace("{0}", what).replace("{1}", str(n)))
            if sel is not None and sel.ref is not w.ref:
                if imgui.button(tr("Replace the {0} copies by the selection").replace("{0}", str(n)) + "##rep"):
                    if self._try(st.replace_everywhere, w, sel) is not None:
                        self._rep_what = None
                        self._col_key = None
            else:
                imgui.text_disabled("Now select what to put instead.")
            if imgui.small_button("Forget it##rep"):
                self._rep_what = None

    # ------------------------------------------------------------------------------ the information sheet (export)
    def export_info_fields(self) -> None:
        _, self.info_on = ui.checkbox("add an information sheet (LEEME) and pictures##inf", self.info_on)
        if not self.info_on:
            return
        ch, self.info_author = ui.input_text("author##inf", self.info_author)
        if ch:
            _settings.set("map_author", self.info_author)
        _, self.info_version = ui.input_text("version##inf", self.info_version)
        _, self.info_notes = imgui.input_text_multiline("##infonotes", self.info_notes, _V2(520, 60))
        imgui.text_disabled("Notes / changes of this version (they go in the sheet). Pictures: the map's menu picture and "
                            "your newest screenshot of it (F12).")

    def export_info(self):
        if not self.info_on:
            return None
        return {"author": self.info_author.strip(), "version": self.info_version.strip(), "notes": self.info_notes}

    # ------------------------------------------------------------------------------ map preview on the first save
    def auto_preview_after_save(self) -> None:
        """After saving: a map without its menu picture (texs/<map>-tbn.tex) gets one, framed automatically."""
        st = self.state
        if not bool(_settings.get("auto_preview", True)):
            return
        try:
            if st.fs.find(f"texs/{st.preview_name()}.tex") is None:
                self._auto_prev = True
                self.want_capture = "auto"
        except Exception as e:
            print(f"auto preview: {e!r}")

    def auto_preview_done(self, img) -> None:
        if not self._auto_prev:
            return
        self._auto_prev = False
        try:
            p = self.state.save_preview(img, "tex")
            self.log(tr("the map had no preview for the game's menu: one was made automatically ({0}); Map preview "
                        "changes it").replace("{0}", p))
        except Exception as e:
            self.log(f"automatic preview: {e!r}")
