"""Panels of the extra map tools (state_more.py): path, object brush, drop / align, fall finder, start points, load map,
collision clean-up, textures, sectors, animations."""
from __future__ import annotations

import copy
import os
import threading

import numpy as np
from imgui_bundle import imgui

from . import ui
from ..language import tr

F = np.array([1.0, 1.0, -1.0])


def _V4(r, g, b, a):
    return imgui.ImVec4(r, g, b, a)


def _V2(x, y):
    return imgui.ImVec2(x, y)


from .editor_plus import PlusPanels
from .modes_ui import ModePanels


class MorePanels(ModePanels, PlusPanels):
    def more_init(self) -> None:
        self.path_pts = []
        self.path_pick = False
        self.path = dict(shape=4, width=12.0, height=110.0, tex="tablones.tex", tile=128.0, closed=False, every=500.0,
                         turn=True, floor=True)
        self.brush_on = False
        self.brush = dict(radius=600.0, count=8, gap=150.0, smin=0.85, smax=1.2, turn=True)
        self.brush_palette = []
        self.brush_at = None
        self.fall_res = None
        self.spawn_res = None
        self.load_res = None
        self.load_show = True
        self.clean_res = None
        self.tex_old, self.tex_new, self.tex_sel = "", "", False
        self.key_sel, self.key_speed, self.key_new, self.key_use = "", 1.5, "", True
        self._job = None
        self.sim_res = None
        self.sim_show = True
        self.shp = dict(kind=0, size=[200.0, 200.0, 200.0], yaw=0.0, sides=16, steps=8, tex="tablones.tex", tile=128.0,
                        col=True, height=200.0, preview=True)
        self.shape_at = None
        self._shape_key = None
        self._shape_edges = None
        self.gap_res = None
        self.buried_res = None
        self.anim_show = False
        self.anim_scale, self.anim_off, self.anim_new = 1.5, [0.0, 0.0, 0.0], ""
        self.change_res = None
        self.layout = dict(mode=0, per=8, radius=350.0, health=4)
        self.layout_a = None
        self.layout_b = None
        self.weather_lights = True
        self.pal_open, self.pal_text, self.pal_sel = False, "", 0
        self.sc_cmd, self.sc_key = 0, "Ctrl+1"
        self.bsp = dict(path="", yaw=90.0, scale=2.54, at=None, col=True, spawns=True, dmt=True, clear=True, rows=None,
                        err="", foot=None, fkey=None, wads="", mode=1, per=0, texmode=0, rep=None)
        self.csnew = dict(path="", wads="", rep=None, rows=None, err="", mode=1, name="", per=16.0, water=0)
        try:
            from .. import settings as _settings
            self.bsp["wads"] = self.csnew["wads"] = str(_settings.get("cs_wads", "") or "")
        except Exception:
            pass

    def more_sections(self):
        return (self.sec_path, self.sec_brush, self.sec_arrange, self.sec_layout, self.sec_falls, self.sec_spawns,
                self.sec_sim, self.sec_gaps, self.sec_load, self.sec_clean, self.sec_textures, self.sec_sectors,
                self.sec_weather, self.sec_keys, self.sec_changes, self.sec_shortcuts)

    # ------------------------------------------------------------------------------ background jobs (slow searches)
    def _bg(self, name: str, fn, done) -> None:
        if self._job is not None:
            self.log("wait: another search is running")
            return
        box = {}

        def run():
            try:
                box["r"] = fn()
            except Exception as e:
                box["e"] = e
        th = threading.Thread(target=run, daemon=True)
        self._job = (name, th, box, done)
        th.start()

    def _job_poll(self) -> None:
        if self._job is None:
            return
        name, th, box, done = self._job
        if th.is_alive():
            imgui.text_colored(_V4(1, 0.8, 0.2, 1), tr("working: {0} ...").replace("{0}", tr(name)))
            return
        self._job = None
        if "e" in box:
            self.log(f"{name}: {box['e']}")
        else:
            done(box["r"])

    # ------------------------------------------------------------------------------ view clicks
    def more_press(self, o, d) -> bool:
        st = self.state
        if self.path_pick:
            import glfw
            o_, d_ = np.asarray(o, np.float64), np.asarray(d, np.float64)
            d_ = d_ / max(np.linalg.norm(d_), 1e-12)
            k = self.path_point_at(o_, d_)
            alt = self.key(glfw.KEY_LEFT_ALT) or self.key(glfw.KEY_RIGHT_ALT)
            if k is not None and alt:                          # Alt+click a point: take it away
                self.path_pts.pop(k)
                return True
            if k is not None:                                  # click a point: grab it (drag to move it)
                self.drag = dict(tool="path", idx=k)
                return True
            seg = self.path_segment_at(o_, d_)
            if seg is not None:                                # click a line between two points: a new point there
                i, q = seg
                self.path_pts.insert(i + 1, q)
                self.drag = dict(tool="path", idx=i + 1)
                return True
            p = st.pick_point(o, d)
            if p is not None:
                self.path_pts.append(np.asarray(p, np.float64))
                self.drag = dict(tool="path", idx=len(self.path_pts) - 1)
            return True
        if self.brush_on:
            p = st.pick_point(o, d)
            if p is not None:
                b = self.brush
                self.brush_at = np.asarray(p, np.float64)
                self._try(st.scatter, self.brush_palette, p, b["radius"], int(b["count"]), b["turn"], (b["smin"], b["smax"]),
                          b["gap"])
                self._col_key = None
            return True
        return False

    # ------------------------------------------------------------------------------ path points: grab / move / insert
    def path_point_at(self, o, d):
        """Number of the path point under the mouse (None: none)."""
        from .tools import point_under_ray
        return point_under_ray(o, d, self.path_pts)

    def path_segment_at(self, o, d):
        """(index of the first point, engine point) of the path line under the mouse."""
        from .tools import segment_under_ray
        return segment_under_ray(o, d, self.path_pts, bool(self.path.get("closed")))

    def path_drag(self, o, d) -> None:
        """Move the grabbed point: it slides at its own height; with Ctrl it sticks to what is under the mouse."""
        import glfw
        from . import tools
        k = self.drag.get("idx", -1)
        if not (0 <= k < len(self.path_pts)):
            return
        p = self.path_pts[k]
        if self.key(glfw.KEY_LEFT_CONTROL) or self.key(glfw.KEY_RIGHT_CONTROL):
            q = self.state.pick_point(o, d)
            if q is not None:
                self.path_pts[k] = np.asarray(q, np.float64)
            return
        hit = tools.ray_plane_y(o, d, float(p[1]))
        if hit is not None:
            e = tools.display_to_engine(hit)
            self.path_pts[k] = np.array([float(e[0]), float(p[1]), float(e[2])])

    def more_draw3d(self) -> None:
        gl = self.gl
        if self.path_pts:
            pts = [p * F for p in self.path_pts]
            gl.draw_boxes([(p, np.full(3, 18.0)) for p in pts], (0.3, 0.9, 1.0, 1), False)
            k = self.drag.get("idx") if isinstance(getattr(self, "drag", None), dict) and self.drag.get("tool") == "path" else None
            if k is not None and 0 <= k < len(pts):
                gl.draw_boxes([(pts[k], np.full(3, 30.0))], (1.0, 1.0, 0.2, 1), False)
            seg = list(zip(pts[:-1], pts[1:]))
            if self.path.get("closed") and len(pts) > 2:
                seg.append((pts[-1], pts[0]))
            if seg:
                gl.draw_lines(seg, (0.3, 0.9, 1.0, 1), False)
        if self.brush_on and self.brush_at is not None:
            from .. import particles
            c = np.asarray(particles.sphere_circles(self.brush_at * F, self.brush["radius"], 32), np.float64).reshape(-1, 2, 3)
            gl.draw_lines(c[: len(c) // 3], (0.4, 1.0, 0.4, 1), False)
        for res, col in ((self.fall_res and self.fall_res.get("voids"), (1.0, 0.2, 0.2, 1)),
                         (self.fall_res and self.fall_res.get("traps"), (1.0, 0.6, 0.1, 1))):
            if res:
                gl.draw_boxes([(d["pos"] * F + [0, 60, 0], np.full(3, 60.0 + min(d["count"], 40) * 3)) for d in res[:60]], col, False)
        if self.spawn_res:
            gl.draw_boxes([(np.asarray(d["pos"], np.float64) * F + [0, 90, 0], np.array([60.0, 180.0, 60.0])) for d in self.spawn_res],
                          (1.0, 0.3, 0.8, 1), False)
        if self.load_res and self.load_show:
            try:
                for segs, col in self.state.load_overlay(self.load_res):
                    gl.draw_lines(segs, col, False)
            except Exception:
                pass
        if self.shp.get("preview") and self._shape_edges is not None and len(self._shape_edges):
            q = self._shape_edges * F
            gl.draw_lines(list(map(tuple, q)), (1.0, 0.85, 0.2, 1), False)
        if self.sim_res and self.sim_show:
            cols = [(0.95, 0.85, 0.2, 1), (1.0, 0.3, 0.3, 1), (0.3, 0.6, 1.0, 1), (0.6, 1.0, 0.4, 1)]
            for r in self.sim_res["routes"]:
                p = r["points"] * F + [0, 40, 0]
                gl.draw_lines(list(zip(p[:-1], p[1:])), cols[int(r["team"]) % len(cols)], False)
            if self.sim_res["meets"]:
                gl.draw_boxes([(m["pos"] * F + [0, 80, 0], np.full(3, 90.0)) for m in self.sim_res["meets"]], (1, 1, 1, 1), False)
        if self.gap_res:
            gl.draw_boxes([(d["pos"] * F + [0, 30, 0], np.full(3, 50.0)) for d in self.gap_res[:80]], (1.0, 0.2, 0.9, 1), False)
        if self.buried_res:
            gl.draw_boxes([(d["pos"] * F, np.maximum(d["size"], 30.0)) for d in self.buried_res[:80]], (0.6, 0.4, 1.0, 1), False)
        if self.change_res:
            col = {"+": (0.3, 1.0, 0.3, 1), "-": (1.0, 0.25, 0.25, 1), "~": (1.0, 0.9, 0.2, 1)}
            for sign in "+-~":
                bx = [(np.asarray(p, np.float64) * F, np.full(3, 80.0)) for _k, sg, p in self.change_res if sg == sign]
                if bx:
                    gl.draw_boxes(bx, col[sign], False)
        if self.anim_show:
            try:
                for _r, pts, _k in self.state.animation_paths():
                    q = pts * F
                    gl.draw_lines(list(zip(q[:-1], q[1:])), (0.4, 1.0, 1.0, 1), False)
            except Exception:
                pass
        for q, col in ((self.layout_a, (1.0, 0.85, 0.1, 1)), (self.layout_b, (1.0, 0.3, 0.3, 1))):
            if q is not None:
                gl.draw_boxes([(np.asarray(q, np.float64) * F + [0, 100, 0], np.array([80.0, 200.0, 80.0]))], col, False)
        if self.clean_res and self.clean_res.get("_show"):
            boxes = self.clean_res.get("_boxes", [])
            if boxes:
                gl.draw_boxes(boxes, (1.0, 0.1, 0.1, 1), False)

    # ------------------------------------------------------------------------------ 1. path of several points
    def sec_path(self) -> None:
        from .. import solids
        st = self.state
        if not self._header("Path of several points (railings, rows of objects)", False):
            return
        p = self.path
        ch, v = ui.checkbox("Click points in the view (A, B, C ...)", self.path_pick)
        if ch:
            self.path_pick = v
            if v:
                self.brush_on = False
        imgui.text_disabled("Click: a new point (or grab a point and drag it, like the Pen). Click a line: a point in the middle. "
                            "Alt+click a point: remove it. Ctrl while dragging: stick it to what is under the mouse. "
                            "Turn it off to select again.")
        if imgui.button("Add point here (where the view looks)"):
            self.path_pts.append(np.asarray(self.here_point(False), np.float64))
        imgui.same_line()
        if imgui.button("Remove last") and self.path_pts:
            self.path_pts.pop()
        imgui.same_line()
        if imgui.button("Clear##path"):
            self.path_pts = []
        imgui.text(tr("{0} points, {1} m").replace("{0}", str(len(self.path_pts)))
                   .replace("{1}", f"{st.path_length(self.path_pts) / 100:.1f}" if len(self.path_pts) > 1 else "0"))
        for k, q in enumerate(self.path_pts[:12]):
            ch, nv = ui.drag_float3(f"{chr(65 + k) if k < 26 else k}##pp{k}", q, 1.0)
            if ch:
                self.path_pts[k] = np.asarray(nv, np.float64)
        _, p["closed"] = ui.checkbox("Closed (last point back to the first)", p["closed"])
        imgui.separator()
        imgui.text("A solid along it (each stretch with its collision)")
        labels = ["Plank (walk on it)", "Block (crate, pillar)", "Wall", "Ramp", "Handrail", "Ship railing (bars + wooden rail)"]
        ch, i = ui.combo("shape##path", p["shape"], labels)
        if ch and i != p["shape"]:
            p["shape"] = i
            dl = solids.DEFAULTS[solids.SHAPES[i]]
            p["width"], p["height"] = float(dl[1]), float(dl[2])
        _, p["width"] = ui.drag_float("width##path", p["width"], 1.0, 1.0, 5000.0)
        _, p["height"] = ui.drag_float("height##path", p["height"], 1.0, 1.0, 5000.0)
        _, p["tex"] = ui.input_text("texture##path", p["tex"])
        self.tex_pick_button("path", lambda v: p.__setitem__("tex", v))
        _, p["only_col"] = ui.checkbox("Only collision (invisible, no texture)", bool(p.get("only_col", False)))
        if not p["only_col"] and not p["tex"].strip():
            imgui.text_colored(_V4(1.0, 0.7, 0.3, 1), tr("no texture: tick 'Only collision' to make it invisible"))
        if imgui.button("Create along the path") and len(self.path_pts) >= 2:
            if p["only_col"] or not p["tex"].strip():
                self._try(st.add_collision_path, self.path_pts, p["width"], p["height"], p["closed"])
            else:
                self._try(st.add_solid_path, solids.SHAPES[p["shape"]], self.path_pts, p["width"], p["height"], p["tex"].strip(),
                          p["tile"], p["closed"])
            self._col_key = None
        imgui.text_disabled("Only collision: invisible walls along the points (over a railing that has none, for example). "
                            "See them with 'Show collision boxes'.")
        imgui.separator()
        imgui.text("Copies of the selected object along it")
        _, p["every"] = ui.drag_float("every (units, 100 = 1 m)##path", p["every"], 10.0, 10.0, 100000.0)
        _, p["turn"] = ui.checkbox("turned like the path", p["turn"])
        imgui.same_line()
        _, p["floor"] = ui.checkbox("on the floor##path", p["floor"])
        if imgui.button("Place copies along the path") and len(self.path_pts) >= 2:
            self._try(st.place_along_path, self.path_pts, p["every"], p["turn"], p["floor"])

    # ------------------------------------------------------------------------------ 2. object brush
    def sec_brush(self) -> None:
        st = self.state
        if not self._header("Object brush (trees, bushes, rocks)", False):
            return
        if imgui.button("Use the selected objects as the brush"):
            self.brush_palette = [s for s in st._selected() if s.kind in ("prop", "module", "mesh")]
            self.log(tr("brush: {0} objects").replace("{0}", str(len(self.brush_palette))))
        imgui.text_disabled("Select one object, or several with Ctrl+click: each spot gets one of them at random.")
        imgui.text(tr("brush: {0} objects").replace("{0}", str(len(self.brush_palette))))
        b = self.brush
        _, b["radius"] = ui.drag_float("radius##br", b["radius"], 10.0, 50.0, 20000.0)
        _, b["count"] = ui.drag_float("objects per click##br", float(b["count"]), 1.0, 1.0, 200.0)
        _, b["gap"] = ui.drag_float("at least this far apart##br", b["gap"], 5.0, 0.0, 5000.0)
        _, b["smin"] = ui.drag_float("smallest size##br", b["smin"], 0.01, 0.1, 5.0)
        _, b["smax"] = ui.drag_float("biggest size##br", b["smax"], 0.01, 0.1, 5.0)
        _, b["turn"] = ui.checkbox("turned at random##br", b["turn"])
        ch, v = ui.checkbox("Paint: each click in the view scatters them", self.brush_on)
        if ch:
            self.brush_on = v and bool(self.brush_palette)
            if v and not self.brush_palette:
                self.log("choose the brush objects first")
            if self.brush_on:
                self.path_pick = False
        if imgui.button("Scatter here (where the view looks)") and self.brush_palette:
            at = self.here_point(False)
            self.brush_at = np.asarray(at, np.float64)
            self._try(st.scatter, self.brush_palette, at, b["radius"], int(b["count"]), b["turn"], (b["smin"], b["smax"]), b["gap"])
        imgui.text_disabled("They stand on the floor (.hm). Ctrl+Z undoes one click.")

    # ------------------------------------------------------------------------------ 3 + 4. drop, align, distribute
    def sec_arrange(self) -> None:
        st = self.state
        if not self._header("Drop to the floor / align / distribute", False):
            return
        if imgui.button("Drop the selection to the floor"):
            self._try(st.drop_to_floor)
        imgui.text_disabled("Selection + group (Ctrl+click). The floor is the one players walk on (.hm).")
        self.group_move_ui()
        imgui.text("Align (same value as the first selected):")
        for ax in ("x", "y", "z"):
            imgui.same_line()
            if imgui.small_button(f"{ax.upper()}##al"):
                self._try(st.align, ax, "first")
        imgui.text("Align to the lowest / highest:")
        imgui.same_line()
        if imgui.small_button("lowest Y"):
            self._try(st.align, "y", "min")
        imgui.same_line()
        if imgui.small_button("highest Y"):
            self._try(st.align, "y", "max")
        if imgui.button("Same distance between them (the two ends stay)"):
            self._try(st.distribute)

    def group_move_ui(self) -> None:
        """Move here / move by / turn for the selection and its group (map meshes, props, modules...)."""
        st = self.state
        if imgui.button("Move here##grp"):
            self._try(st.group_move_to, self.here_point(False))
        imgui.same_line()
        imgui.text_disabled("(where the middle of the view looks; the first selected stands there, the group keeps its places)")
        if not hasattr(self, "_grp_off"):
            self._grp_off = [0.0, 0.0, 0.0]
            self._grp_turn = 90.0
        _, self._grp_off = ui.drag_float3("move by x y z##grp", self._grp_off, 1.0)
        imgui.same_line()
        if imgui.button("Move##grpby"):
            self._try(st.group_move, list(self._grp_off))
        _, self._grp_turn = ui.drag_float("degrees##grp", float(self._grp_turn), 0.5, -360.0, 360.0)
        imgui.same_line()
        if imgui.button("Turn left##grp"):
            self._try(st.group_turn, float(self._grp_turn))
        imgui.same_line()
        if imgui.button("Turn right##grp"):
            self._try(st.group_turn, -float(self._grp_turn))

    # ------------------------------------------------------------------------------ weight of the map
    def sec_map_weight(self) -> None:
        """Pieces, triangles and textures of the map; join small pieces, name its own textures after it, shrink the
        textures of little surface."""
        st = self.state
        if st.opt is None or not self._header("Weight of the map (pieces, triangles, textures)", False):
            return
        if imgui.button("Count##weight"):
            try:
                from .. import meshmerge
                tris = sum(len(sm.indices) // 3 for me in st.opt.meshes for sm in me.render_submeshes()
                           if sm.indices is not None)
                texs = {str(m.textures[0]).lower() for me in st.opt.meshes for m in me.materials if m.textures}
                self._weight = (len(st.opt.meshes), len(st.opt.props), tris, len(texs), len(meshmerge.plan(st.opt)))
            except Exception as e:
                self.log(f"count failed: {e}")
        w = getattr(self, "_weight", None)
        if w:
            imgui.text(tr("{0} meshes, {1} props, {2} triangles, {3} textures; {4} groups of small pieces to join")
                       .replace("{0}", str(w[0])).replace("{1}", str(w[1])).replace("{2}", str(w[2]))
                       .replace("{3}", str(w[3])).replace("{4}", str(w[4])))
            imgui.text_disabled("The game's own maps: up to about 1000 meshes and 40000 triangles.")
        if imgui.button("Join small pieces##weight"):
            self._try(st.merge_small_pieces)
            self._weight = None
            self.rebake()
        imgui.same_line()
        imgui.text_disabled("(meshes of the same material near each other become one, up to the size of the game's own)")
        if imgui.button("Name the map's own textures after it##weight"):
            self._try(st.name_textures_after_map)
            self.gl.invalidate_textures(); self.rebake()
        imgui.same_line()
        imgui.text_disabled("(<map>_<name>.tex: never in the place of another map's or the game's; the game's are left alone)")
        if imgui.button("Make small textures 256##weight"):
            self._try(st.shrink_small_textures)
            self.gl.invalidate_textures(); self.rebake()
        imgui.same_line()
        imgui.text_disabled("(the map's own textures, named after it, that cover less than 25 m2)")

    # ------------------------------------------------------------------------------ 5. falls
    def sec_falls(self) -> None:
        st = self.state
        if not self._header("Fall / trap finder", False):
            return
        imgui.text_wrapped("Walks the map like a player from every start point. Red = an edge with no floor beyond it (you fall "
                           "out of the map). Orange = a place you can fall into but not walk out of.")
        if imgui.button("Search (takes a few seconds)"):
            self._bg("fall finder", st.fall_report, self._fall_done)
        self._job_poll()
        r = self.fall_res
        if r:
            imgui.text(tr("{0} edges without floor, {1} traps").replace("{0}", str(len(r["voids"]))).replace("{1}", str(len(r["traps"]))))
            for label, lst in (("edge", r["voids"]), ("trap", r["traps"])):
                for k, d in enumerate(lst[:15]):
                    imgui.push_id(f"fr{label}{k}")
                    if imgui.small_button("Go to"):
                        self.go_to(d["pos"])
                    imgui.same_line()
                    p = d["pos"]
                    imgui.text(f"{tr(label)}  {p[0]:.0f} {p[1]:.0f} {p[2]:.0f}  ({d['count']})")
                    imgui.pop_id()
            if imgui.button("Hide the marks##fall"):
                self.fall_res = None
        imgui.text_wrapped("Close the traps: an invisible wall on the edge where a player drops into a place he cannot "
                           "walk out of (a pit CS players crawl out of: Torrente's player cannot crouch).")
        if imgui.button("Close the traps##fall"):
            self._bg("close traps", st.trap_boxes, lambda r: (self.log(st.apply_trap_boxes(*r)),
                                                              setattr(self, "fall_res", None)))
        imgui.same_line()
        if imgui.button("Stairs out of the traps##fall"):
            self._try(st.trap_stairs)
            self.fall_res = None
            self.rebake()
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("Instead of walls: an invisible stair (40 cm steps) from the floor of each trap up to where "
                                 "one dropped from, one every 15 m of its edge (the tracks of a metro, a pit CS players jump "
                                 "out of). Takes up to a minute."))

    def _fall_done(self, r) -> None:
        self.fall_res = r
        self.log(f"fall finder: {len(r['voids'])} edges without floor, {len(r['traps'])} traps")

    # ------------------------------------------------------------------------------ 6. start points
    def sec_spawns(self) -> None:
        st = self.state
        if not self._header("Start point check", False):
            return
        if imgui.button("Check the start points"):
            def done(r):
                self.spawn_res = r
                self.log(tr("{0} start point problems").replace("{0}", str(len(r))))
            self._bg("start point check", st.spawn_report, done)
        imgui.text_disabled("Inside a wall, in the air, no floor under it, or in sight of the other team's start points.")
        self._job_poll()
        for k, d in enumerate(self.spawn_res or []):
            imgui.push_id(f"sp{k}")
            if imgui.small_button("Go to"):
                self.go_to(d["pos"])
            imgui.same_line()
            imgui.text_wrapped(f"{d['name']}: {tr(d['problem'])}")
            imgui.pop_id()
        if self.spawn_res == []:
            imgui.text_colored(_V4(0.3, 1, 0.4, 1), tr("no problems"))
        imgui.separator()
        if not hasattr(self, "spread_n"):
            self.spread_n = 32.0
        imgui.set_next_item_width(120)
        _, self.spread_n = ui.drag_float("start points##spread", float(self.spread_n), 1.0, 2.0, 128.0)
        imgui.same_line()
        if imgui.button("Spread them over the whole floor##spread"):
            self._try(st.spread_spawns, int(self.spread_n))
        imgui.text_disabled("For a deathmatch: the start points are replaced by new ones as far apart as possible on every "
                            "floor you can walk to (and back) from the current ones, always on the floor itself, with room "
                            "around them. Locked ones stay.")

    # ------------------------------------------------------------------------------ 7. load map
    def sec_load(self) -> None:
        st = self.state
        if not self._header("Load map (where the map is heavy)", False):
            return
        if imgui.button("Measure the load"):
            self.load_res = self._try(st.load_report)
        r = self.load_res
        if r:
            imgui.text(tr("{0} triangles, {1} see-through").replace("{0}", str(r["total"])).replace("{1}", str(r["transparent"])))
            _, self.load_show = ui.checkbox("Show the squares (green = light, red = heavy)", self.load_show)
            imgui.text_disabled("See-through triangles (leaves, fences, glass) cost the most: they are sorted one by one.")
            for k, d in enumerate(r["cells"][:10]):
                imgui.push_id(f"ld{k}")
                if imgui.small_button("Go to"):
                    self.go_to(np.array([d["x"], d["y"], d["z"]]))
                imgui.same_line()
                imgui.text(tr("{0} triangles ({1} see-through)").replace("{0}", str(d["tris"])).replace("{1}", str(d["transparent"])))
                imgui.pop_id()

    # ------------------------------------------------------------------------------ 8. collision clean-up
    def sec_clean(self) -> None:
        st = self.state
        if not self._header("Collision clean-up", False):
            return
        if imgui.button("Look for useless boxes"):
            def done(r):
                self.clean_res = r
                self._clean_boxes()
                self.log(tr("{0} duplicated, {1} inside another, {2} alone").replace("{0}", str(len(r["duplicate"])))
                         .replace("{1}", str(len(r["inside"]))).replace("{2}", str(len(r["alone"]))))
            self._bg("collision clean-up", st.collision_cleanup_report, done)
        self._job_poll()
        r = self.clean_res
        if not r:
            return
        imgui.text(tr("{0} duplicated, {1} inside another, {2} alone").replace("{0}", str(len(r["duplicate"])))
                   .replace("{1}", str(len(r["inside"]))).replace("{2}", str(len(r["alone"]))))
        ch, v = ui.checkbox("Show them in red", bool(r.get("_show")))
        if ch:
            r["_show"] = v
        if (r["duplicate"] or r["inside"]) and imgui.button("Remove the duplicated and the ones inside another"):
            self._try(st.remove_boxes, r["duplicate"] + r["inside"])
            self.clean_res = None
            self._col_key = None
            return
        if r["alone"]:
            imgui.text_wrapped(tr("'Alone' = nothing of the map near them: often an invisible wall on purpose (the edge of the "
                                  "map). Look before removing:"))
            for k, i in enumerate(r["alone"][:25]):
                imgui.push_id(f"cl{k}")
                c, h = st.collision_box(i)
                if imgui.small_button("Go to"):
                    self.go_to(c)
                imgui.same_line()
                if imgui.small_button("Remove"):
                    self._try(st.remove_boxes, [i])
                    self.clean_res = None
                    self._col_key = None
                    imgui.pop_id()
                    return
                imgui.same_line()
                imgui.text(f"box {i}  {2 * h[0]:.0f}x{2 * h[1]:.0f}x{2 * h[2]:.0f}")
                imgui.pop_id()

    def _clean_boxes(self) -> None:
        st, r = self.state, self.clean_res
        out = []
        for i in r["duplicate"] + r["inside"] + r["alone"]:
            try:
                c, h = st.collision_box(i)
                out.append((np.asarray(c, np.float64) * F, np.abs(np.asarray(h, np.float64)) * 2 + 4))
            except Exception:
                pass
        r["_boxes"] = out

    # ------------------------------------------------------------------------------ 9. textures
    def cs_light_block(self) -> None:
        """The light of a CS map: show it, add it from the .bsp, take it off (Textures panel and DEBUG window)."""
        st = self.state
        imgui.text("The light of a CS map (its lightmaps: sun, shadows)")
        try:
            from .. import lightmap as _lm
            n_lit = _lm.lit_meshes(st.opt) if st.opt is not None else 0
        except Exception:
            n_lit = 0
        imgui.text(tr("This map: {0}").replace("{0}", tr("{0} meshes with the CS light").replace("{0}", str(n_lit))
                                                if n_lit else tr("no CS light")))
        ch, v = ui.checkbox("show the CS light in the editor (as the game draws it)##lm",
                            bool(getattr(self.gl, "show_lightmaps", True)))
        if ch:
            self.gl.show_lightmaps = bool(v)
        key = st.map_stem() if st.opt is not None else ""
        if getattr(self, "_lmbsp_for", None) != key or not hasattr(self, "tex_lmbsp"):
            self._lmbsp_for = key                     # another map: its own .bsp (remembered per map)
            self.tex_lmbsp = st.cs_bsp_path() if st.opt is not None else ""
        src = st.cs_source() if st.opt is not None else ""
        if src:
            imgui.text_disabled(tr("made from: {0}").replace("{0}", src))
            if not src.lower().endswith(".bsp"):
                imgui.text_disabled("The light is in the compiled map: pick the .bsp made from that .rmf / .map.")
        _, self.tex_lmbsp = ui.input_text("the .bsp this map was made from##lm", self.tex_lmbsp)
        imgui.same_line()
        if imgui.small_button("...##lmbsp"):
            from .editor import pick_file
            got = pick_file("Counter-Strike / Half-Life map", [("CS 1.6 / CS: Source map", "*.bsp")])
            if got:
                self.tex_lmbsp = got
        if imgui.button("Add the light of the .bsp (sun, shadows)##lm") and self.tex_lmbsp.strip():
            path = self.tex_lmbsp.strip().strip('"')
            if self._try(st.bsp_light, path):
                st.remember_cs_source(path)
            self.rebake()
        if n_lit:
            imgui.same_line()
            if imgui.button("Take the CS light off##lm"):
                self._try(st.remove_bsp_light)
                self.rebake()
        imgui.text_wrapped(tr("The map is saved as it is shown: with the CS light (save) or without it (take it off, "
                              "save). For a map made from a CS map whose walls look flat grey (de_dust2_cs2, "
                              "de_mirage_cs2): in CS the colour of those walls comes from the map's light. Its lightmaps "
                              "become a second texture of each mesh (drawn x 2 by the game, like its own glow textures); "
                              "its models (cars, palm trees, crates) take the light of the floor under them, as in CS."))

    def sec_textures(self) -> None:
        st = self.state
        if not self._header("Textures: search / replace", False):
            return
        nb = len(st.black_materials())
        if nb:
            imgui.text_colored(_V4(1.0, 0.45, 0.3, 1), tr("{0} materials without colour: the game draws them black").replace("{0}", str(nb)))
            if imgui.button("Fix black materials"):
                self._try(st.fix_black_materials)
                self.rebake()
        if not hasattr(self, "tex_fill"):
            self.tex_fill = "black.tex"
        _, self.tex_fill = ui.input_text("texture to cover with the ones around it", self.tex_fill)
        if imgui.button("Use the textures around it##fill"):
            self._try(st.retexture_from_neighbours, self.tex_fill)
            self.rebake()
        imgui.text_wrapped(tr("For the black squares of an imported CS map (\"black\" in gaps between crates): each face "
                              "takes the texture of the faces it touches. Only the drawing changes - the collision "
                              "(stairs, walls) stays, unlike deleting the mesh."))
        imgui.separator()
        if not hasattr(self, "tex_water"):
            self.tex_water = ""
            try:
                names = sorted({str(m.materials[0].diffuse) for m in st.opt.meshes if m.materials and
                                any(w in str(m.materials[0].diffuse).lower() for w in ("water", "agua", "mar_"))})
                self.tex_water = names[0] if names else ""
            except Exception:
                pass
        _, self.tex_water = ui.input_text("water texture##wl", self.tex_water)
        self.tex_pick_button("wl", lambda v: setattr(self, "tex_water", v))
        if imgui.button("Water that flickers in the game: draw only its top##wl") and self.tex_water.strip():
            self._try(st.fix_water_layers, self.tex_water.strip())
            self.rebake()
        imgui.text_wrapped(tr("A water volume of a CS map (de_aztec) came with every face: its top from above and from "
                              "below, its bottom lying on the pool's floor (the same plane: it flickers) and its sides "
                              "under the water. Only the top stays (seen from both sides); the collision is the same."))
        imgui.separator()
        self.cs_light_block()
        if imgui.button("Walls with no texture (see-through): draw again the faces of the .bsp missing##lmfill") \
                and self.tex_lmbsp.strip():
            self._try(st.restore_bsp_faces, self.tex_lmbsp.strip().strip('"'))
            self.rebake()
        if imgui.button("Cut meshes too big for the game (the game closes after loading)##lmcut"):
            self._try(st.split_big_meshes)
            self.rebake()
        if imgui.button("Blinking decals / dark see-through sheets: fix them from the .bsp##lmdec") \
                and self.tex_lmbsp.strip():
            self._try(st.fix_bsp_overlays, self.tex_lmbsp.strip().strip('"'))
            self.rebake()
        imgui.text_wrapped(tr("Signs, trims and stains of the CS map lie one unit in front of their wall: in the game "
                              "they blink. They move a little further out. A beam of sunlight (an additive brush) "
                              "looks like a dark see-through sheet with black edges: it is taken out."))
        imgui.text_wrapped(tr("Thin slabs (fences, straw under a roof, planks) have two faces back to back; the game "
                              "draws each from both sides, so they blink: one of the two is taken out."))
        if imgui.button("Bars, grilles, railings: bullets through the gaps (from the .bsp)##lmgr") \
                and self.tex_lmbsp.strip():
            self._try(st.open_bsp_grilles, self.tex_lmbsp.strip().strip('"'))
        imgui.text_wrapped(tr("The collision of a CS map fills the gaps between bars narrower than a player: bullets "
                              "stopped at an invisible slab. It is cut down to the bars and the wall round them, as in "
                              "CS: bullets fly through the gaps, players still cannot get through."))
        if imgui.button("Stairs: make the floor collision again from the .bsp##lmfloor") and self.tex_lmbsp.strip():
            self._try(st.rebuild_bsp_floor, self.tex_lmbsp.strip().strip('"'))
        imgui.text_wrapped(tr("The floor collision (.hm) is made again from the .bsp with today's rules: a staircase is one even slope with nothing under it, a small step without a riser gets a ramp, the floor inside solid entities (a staircase, a crate) goes, walls of the crouching hull standing out of a floor are cut down and the lintels of crouch passages go (with their collision boxes). Then press the bars button again if the map has bars or railings."))
        imgui.text_wrapped(tr("A wall, ceiling or floor of the CS map that is not in this map (made with an older "
                              "editor, or deleted): one sees out of the map through it. Every face of the .bsp no mesh "
                              "draws, not even in part, becomes a new mesh with its texture (and the CS light if the "
                              "map has it); the collision stays the same."))
        imgui.separator()
        _, self.tex_old = ui.input_text("texture to replace", self.tex_old)
        _, self.tex_new = ui.input_text("new texture", self.tex_new)
        self.tex_pick_button("rep", lambda v: setattr(self, "tex_new", v))
        _, self.tex_sel = ui.checkbox("only in the selection (and group)", self.tex_sel)
        if imgui.button("Replace"):
            self._try(st.replace_texture, self.tex_old, self.tex_new, self.tex_sel)
        if imgui.tree_node("Textures of the map (most used first)"):
            for k, d in enumerate(st.texture_usage()[:80]):
                imgui.push_id(f"tu{k}")
                if imgui.small_button("Use"):
                    self.tex_old = d["texture"]
                imgui.same_line()
                imgui.text(tr("{0}: {1} triangles in {2} objects").replace("{0}", d["texture"]).replace("{1}", str(d["tris"]))
                           .replace("{2}", str(d["objects"])))
                imgui.pop_id()
            imgui.tree_pop()
        un = st.unused_textures()
        imgui.text(tr("{0} textures named but not used by any triangle (not exported)").replace("{0}", str(len(un))))
        if un and imgui.tree_node("which##unused"):
            for t in un[:60]:
                imgui.text(t)
            imgui.tree_pop()

    # ------------------------------------------------------------------------------ 10. sectors
    def sec_sectors(self) -> None:
        st = self.state
        if not self._header("Sectors (what the game draws from where)", False):
            return
        imgui.text_wrapped("The game splits the map in sectors and draws what each sector lists. Something moved far away may "
                           "not be listed where it is now: the game skips it from there. This adds what is missing.")
        if imgui.button("Rebuild the sectors"):
            self._try(st.rebuild_sectors)

    # ------------------------------------------------------------------------------ 11. animations
    def sec_keys(self) -> None:
        st = self.state
        if not self._header("Animations (.key): speed and route", False):
            return
        names = st.key_names()
        if names:
            labels = names
            cur = names.index(self.key_sel) if self.key_sel in names else 0
            _, i = ui.combo("animation of the scene", cur, labels)
            self.key_sel = names[i]
        _, self.key_sel = ui.input_text("animation (keys/...)", self.key_sel)
        if self.key_sel:
            try:
                info = st.key_info(self.key_sel)
                imgui.text(tr("{0} frames, {1} parts, {2} events").replace("{0}", str(info["frames"]))
                           .replace("{1}", str(info["nodes"])).replace("{2}", str(info["events"])))
            except Exception as e:
                imgui.text_disabled(str(e))
        _, self.key_speed = ui.drag_float("speed (2 = twice as fast)", self.key_speed, 0.05, 0.05, 20.0)
        _, self.key_new = ui.input_text("new name (empty = automatic)", self.key_new)
        sel = st.selection
        is_mod = sel is not None and sel.kind == "module"
        if is_mod:
            _, self.key_use = ui.checkbox("the selected module uses the new one", self.key_use)
        if imgui.button("Make the faster / slower copy"):
            self._try(st.retime_key, self.key_sel, self.key_speed, self.key_new,
                      sel.ref if (is_mod and self.key_use) else None)
        imgui.text_disabled("A new .key next to the old one (never over it). Sounds of the animation move with it.")
        imgui.separator()
        self.sec_keys_paths()

    # ------------------------------------------------------------------------------ fair game-mode layout
    LAYOUT_MODES = (("B", "Capture the flag"), ("DO", "Destroy the target"), ("DMT", "Team deathmatch"), ("DM", "Deathmatch"),
                    ("CONT", "Congelados (Freeze Tag)"))

    def sec_layout(self) -> None:
        st = self.state
        if not self._header("Game mode layout (fair for both teams)", False):
            return
        L = self.layout
        _, L["mode"] = ui.combo("mode##lay", L["mode"], [tr(n) for _c, n in self.LAYOUT_MODES])
        for name, attr in (("A", "layout_a"), ("B", "layout_b")):
            if imgui.button(f"Base {name} = here##lay"):
                setattr(self, attr, np.asarray(self.here_point(False), np.float64))
            imgui.same_line()
            q = getattr(self, attr)
            imgui.text(f"{q[0]:.0f} {q[1]:.0f} {q[2]:.0f}" if q is not None else tr("not chosen"))
        imgui.text_disabled("Base A = team 0 (its flag), base B = team 1. In deathmatch they only mark the area.")
        _, L["per"] = ui.drag_float("start points per team##lay", float(L["per"]), 1.0, 1.0, 32.0)
        _, L["radius"] = ui.drag_float("around the base (radius)##lay", L["radius"], 10.0, 50.0, 5000.0)
        _, L["health"] = ui.drag_float("health packs (pairs, only if the map has none)##lay", float(L["health"]), 2.0, 0.0, 16.0)
        if imgui.button("Lay it out") and self.layout_a is not None and self.layout_b is not None:
            self._try(st.symmetric_layout, self.LAYOUT_MODES[L["mode"]][0], self.layout_a, self.layout_b, int(L["per"]),
                      L["radius"], int(L["health"]))
        imgui.text_disabled("The old start points (and flags / target) are replaced; locked ones stay. Ctrl+Z undoes it.")

    # ------------------------------------------------------------------------------ match simulation
    def sec_sim(self) -> None:
        st = self.state
        if not self._header("Match simulation (every game mode)", False):
            return
        imgui.text_wrapped("Every start point runs to what its game mode makes it go to, along the shortest way: capture the "
                           "flag = to the enemy flag and back, destroy the target = to the target, team deathmatch = towards "
                           "the other team, deathmatch = to a health pack and the middle.")
        if imgui.button("Simulate (takes a few seconds)"):
            def done(r):
                self.sim_res = r
                self.log(tr("simulation ({0}): {1} routes, first meeting after {2} s").replace("{0}", r["mode"])
                         .replace("{1}", str(len(r["routes"]))).replace("{2}", f"{r['first']:.1f}" if r["first"] is not None else "-"))
            self._bg("match simulation", st.simulate_match, done)
        self._job_poll()
        r = self.sim_res
        if not r:
            return
        _, self.sim_show = ui.checkbox("Show the routes (colour = team, white = where they meet)", self.sim_show)
        if r["first"] is not None:
            imgui.text(tr("first meeting after {0} s").replace("{0}", f"{r['first']:.1f}"))
        for k, m in enumerate(r["meets"][:10]):
            imgui.push_id(f"sm{k}")
            if imgui.small_button("Go to"):
                self.go_to(m["pos"])
            imgui.same_line()
            imgui.text(f"{m['time']:.1f} s  {m['who']}")
            imgui.pop_id()
        if imgui.tree_node("busiest places##sim"):
            for k, d in enumerate(r["busy"][:10]):
                imgui.push_id(f"sb{k}")
                if imgui.small_button("Go to"):
                    self.go_to(d["pos"])
                imgui.same_line()
                imgui.text(tr("{0} routes go through here").replace("{0}", str(d["routes"])))
                imgui.pop_id()
            imgui.tree_pop()
        if imgui.button("Hide##sim"):
            self.sim_res = None

    # ------------------------------------------------------------------------------ gaps in the floor, buried objects
    def sec_gaps(self) -> None:
        st = self.state
        if not self._header("Floor gaps and buried objects", False):
            return
        if imgui.button("Look for gaps in the floor collision"):
            self.gap_res = self._try(st.floor_gaps)
            if self.gap_res is not None:
                self.log(tr("{0} gaps in the floor").replace("{0}", str(len(self.gap_res))))
        imgui.text_disabled("A crack between two floors where a foot gets stuck or a player falls through (pink).")
        for k, d in enumerate((self.gap_res or [])[:12]):
            imgui.push_id(f"gp{k}")
            if imgui.small_button("Go to"):
                self.go_to(d["pos"])
            imgui.same_line()
            p = d["pos"]
            imgui.text(f"{p[0]:.0f} {p[1]:.0f} {p[2]:.0f}  ({d['count']})")
            imgui.pop_id()
        imgui.separator()
        if imgui.button("Look for objects under the floor"):
            self.buried_res = self._try(st.buried_objects)
            if self.buried_res is not None:
                self.log(tr("{0} objects under the floor").replace("{0}", str(len(self.buried_res))))
        imgui.text_disabled("Completely under the floor: nobody sees them, but the game still draws them (purple).")
        for k, d in enumerate((self.buried_res or [])[:12]):
            imgui.push_id(f"bu{k}")
            if imgui.small_button("Go to"):
                self.go_to(d["pos"])
            imgui.same_line()
            if imgui.small_button("Select"):
                from .state import Selection
                ref = st.opt.meshes[d["index"]] if d["kind"] == "mesh" else st.opt.props[d["index"]]
                st.selection, st.multi = Selection(d["kind"], ref, f"{d['kind']} {d['index']}"), []
            imgui.same_line()
            imgui.text(tr("{0} {1}, {2} m under the floor").replace("{0}", d["kind"]).replace("{1}", str(d["index"]))
                       .replace("{2}", f"{d['depth'] / 100:.1f}"))
            imgui.pop_id()

    # ------------------------------------------------------------------------------ weather / sky presets
    def sec_weather(self) -> None:
        st = self.state
        if not self._header("Weather and sky (presets)", False):
            return
        _, self.weather_lights = ui.checkbox("also the ambient light and the suns", self.weather_lights)
        for key, label in (("day", "Day"), ("sunset", "Sunset"), ("night", "Night"), ("storm", "Storm"), ("fog", "Fog")):
            if imgui.button(f"{tr(label)}##wp"):
                self._try(st.weather_preset, key, self.weather_lights)
                self.opts["sky"] = self.opts["scene_fog"] = True
                if self.weather_lights:
                    self.opts["lit"] = True
            imgui.same_line()
        imgui.new_line()
        imgui.text_disabled("Sky, fog colour and distance (and light colours). The view shows it as the game; Ctrl+Z undoes it.")

    # ------------------------------------------------------------------------------ animation paths (routes)
    def sec_keys_paths(self) -> None:
        st = self.state
        _, self.anim_show = ui.checkbox("Show where the animated models go (cyan)", self.anim_show)
        if self.key_sel:
            imgui.text("Change its route (a new .key):")
            _, self.anim_scale = ui.drag_float("route size (1 = as it is)##anim", self.anim_scale, 0.01, 0.05, 20.0)
            _, self.anim_off = ui.drag_float3("move the route##anim", self.anim_off, 5.0)
            _, self.anim_new = ui.input_text("new name##anim", self.anim_new)
            sel = st.selection
            is_mod = sel is not None and sel.kind == "module"
            if imgui.button("Make the new route"):
                self._try(st.transform_key, self.key_sel, self.anim_scale, self.anim_off, self.anim_new,
                          sel.ref if (is_mod and self.key_use) else None)

    # ------------------------------------------------------------------------------ changes since a saved version
    def sec_changes(self) -> None:
        st = self.state
        if not self._header("Changes since a saved version", False):
            return
        try:
            hist = st.history()
        except Exception:
            hist = []
        if not hist:
            imgui.text_disabled("No saved versions yet (they are kept each time you save).")
            return
        for k, e in enumerate(hist[:10]):
            stamp, ent = (e[0], e[1]) if isinstance(e, tuple) else (e, {})
            imgui.push_id(f"ch{k}")
            if imgui.small_button("Show changes"):
                self.change_res = self._try(st.version_marks, stamp)
                if self.change_res is not None:
                    self.log(tr("{0} changes since {1}").replace("{0}", str(len(self.change_res))).replace("{1}", str(stamp)))
            imgui.same_line()
            imgui.text(str(stamp) + ("  " + str(ent.get("note", "")) if isinstance(ent, dict) and ent.get("note") else ""))
            imgui.pop_id()
        r = self.change_res
        if r is not None:
            imgui.text_colored(_V4(0.3, 1, 0.3, 1), tr("green = new"))
            imgui.same_line()
            imgui.text_colored(_V4(1, 0.3, 0.3, 1), tr("red = taken away"))
            imgui.same_line()
            imgui.text_colored(_V4(1, 0.9, 0.2, 1), tr("yellow = moved"))
            for k, (kind, sign, p) in enumerate(r[:25]):
                imgui.push_id(f"cg{k}")
                if imgui.small_button("Go to"):
                    self.go_to(p)
                imgui.same_line()
                imgui.text(f"{sign} {tr(kind)}  {p[0]:.0f} {p[1]:.0f} {p[2]:.0f}")
                imgui.pop_id()
            if imgui.button("Hide##chg"):
                self.change_res = None

    # ------------------------------------------------------------------------------ command search (Ctrl+P) and shortcuts
    def commands(self) -> list:
        """[(name, function)] of everything the search and the shortcuts can run."""
        st = self.state
        out = [
            ("Save scene", lambda: self.save_scene_checked()),
            ("Undo", self.do_undo), ("Redo", self.do_redo),
            ("Check the map", lambda: setattr(self, "check_res", self._try(st.validate_map) or [])),
            ("Drop the selection to the floor", lambda: self._try(st.drop_to_floor)),
            ("Same distance between them", lambda: self._try(st.distribute)),
            ("Rebuild the sectors", lambda: self._try(st.rebuild_sectors)),
            ("Measure the load", lambda: setattr(self, "load_res", self._try(st.load_report))),
            ("Look for gaps in the floor collision", lambda: setattr(self, "gap_res", self._try(st.floor_gaps))),
            ("Show / hide Map tools", lambda: setattr(self, "show_tools", not self.show_tools)),
            ("Lit view on / off", lambda: self.opts.__setitem__("lit", not self.opts.get("lit"))),
            ("Show floor collision (.hm)", lambda: self.opts.__setitem__("hm", not self.opts.get("hm"))),
            ("Undo history", lambda: setattr(self, "show_undo_hist", not self.show_undo_hist)),
            ("Radar on / off", lambda: self.opts.__setitem__("radar", not self.opts.get("radar"))),
            ("Isolate the selection", self.do_isolate),
            ("Grid in the view", lambda: self.opts.__setitem__("grid", not self.opts.get("grid"))),
            ("Saved views", lambda: self._open("Saved views (Ctrl+1 ... 9)")),
            ("Replace everywhere", lambda: self._open("Replace everywhere (every copy of an object)")),
            ("Height cut", self.toggle_cut),
            ("Lines of sight between start points", lambda: self._open("Lines of sight between start points (spawn killing)")),
            ("Video of the map", lambda: self._open("Video of the map (camera path)")),
        ]
        for i, t in enumerate(("select", "move", "rotate", "scale", "pen", "fill", "measure", "collision", "paint", "shoot")):
            out.append((f"Tool {(i + 1) % 10}: {t}", (lambda t=t: setattr(self, "tool", t))))
        for h in sorted(getattr(self, "_seen_headers", set())):
            out.append((h, (lambda h=h: self._open(h))))
        return out

    def _open(self, header: str) -> None:
        self.show_tools = True
        self._open_section = header
        self.tools_cat = 0                                    # 'All': every section is drawn, so the chosen one opens

    def _run(self, name: str) -> None:
        for n, fn in self.commands():
            if n == name:
                try:
                    fn()
                except Exception as e:
                    self.log(f"{name}: {e}")
                return
        self.log(tr("command not found: {0}").replace("{0}", name))

    def palette_ui(self) -> None:
        if not self.pal_open:
            return
        imgui.open_popup("Find a tool")
        if imgui.begin_popup("Find a tool"):
            if imgui.is_window_appearing():
                imgui.set_keyboard_focus_here()
            ch, v = ui.input_text("##palq", self.pal_text)
            if ch:
                self.pal_text, self.pal_sel = v, 0
            words = [w for w in self.pal_text.lower().split() if w]
            hits = [n for n, _f in self.commands() if all(w in (n + " " + tr(n)).lower() for w in words)][:15]
            run = None
            for k, n in enumerate(hits):
                if ui.selectable(tr(n), k == self.pal_sel):
                    run = n
            import glfw
            if hits and self.key_edge(glfw.KEY_ENTER):
                run = hits[min(self.pal_sel, len(hits) - 1)]
            if self.key_edge(glfw.KEY_DOWN):
                self.pal_sel = min(self.pal_sel + 1, max(len(hits) - 1, 0))
            if self.key_edge(glfw.KEY_UP):
                self.pal_sel = max(self.pal_sel - 1, 0)
            if run or self.key_edge(glfw.KEY_ESCAPE):
                self.pal_open = False
                imgui.close_current_popup()
                if run:
                    self._run(run)
            imgui.end_popup()
        else:
            self.pal_open = False

    def palette_keys(self, ctrl: bool, shift: bool) -> None:
        import glfw
        if self.hotkey("palette"):
            self.pal_open, self.pal_text, self.pal_sel = True, "", 0
            return
        from .. import settings
        sc = settings.get("shortcuts") or {}
        alt = self.key(glfw.KEY_LEFT_ALT) or self.key(glfw.KEY_RIGHT_ALT)
        for combo, name in sc.items():
            parts = [p.strip().lower() for p in str(combo).split("+") if p.strip()]
            if not parts:
                continue
            key = getattr(glfw, "KEY_" + parts[-1].upper(), None)
            if key is None:
                continue
            mods = set(parts[:-1])
            if ("ctrl" in mods) != bool(ctrl) or ("shift" in mods) != bool(shift) or ("alt" in mods) != bool(alt):
                continue
            if self.key_edge(key):
                self._run(name)

    def sec_shortcuts(self) -> None:
        from .. import settings
        if not self._header("Shortcuts and command search (Ctrl+P)", False):
            return
        imgui.text_wrapped("Ctrl+P opens a search: type part of a tool's name and press Enter. Below, give any of them your "
                           "own key.")
        names = [n for n, _f in self.commands()]
        if not names:
            return
        _, self.sc_cmd = ui.combo("command##sc", min(self.sc_cmd, len(names) - 1), [tr(n) for n in names])
        _, self.sc_key = ui.input_text("key (Ctrl+1, Shift+F5, Alt+G ...)##sc", self.sc_key)
        if imgui.button("Add shortcut"):
            combo = self.sc_key.strip()
            last = combo.split("+")[-1].strip().upper() if combo else ""
            import glfw
            if not combo or getattr(glfw, "KEY_" + last, None) is None:
                self.log(tr("unknown key: {0}").replace("{0}", combo))
            else:
                d = dict(settings.get("shortcuts") or {})
                d[combo] = names[min(self.sc_cmd, len(names) - 1)]
                settings.set("shortcuts", d)
        sc = dict(settings.get("shortcuts") or {})
        for k, (combo, name) in enumerate(sorted(sc.items())):
            imgui.push_id(f"sc{k}")
            if imgui.small_button("x"):
                sc.pop(combo, None)
                settings.set("shortcuts", sc)
                imgui.pop_id()
                break
            imgui.same_line()
            imgui.text(f"{combo}  ->  {tr(name)}")
            imgui.pop_id()
        imgui.text_disabled("Saved in vtoy_editor.json ('shortcuts'). Keys the editor already uses (WASD, G, R, T, Q, H ...) still do their job.")

    # ------------------------------------------------------------------------------ shapes (like a drawing program)
    SHAPE_LIST = (("box", "Box / cube / rectangle"), ("cylinder", "Cylinder (round column)"), ("cone", "Cone"),
                  ("ramp", "Ramp"), ("stairs", "Stairs"), ("pyramid", "Pyramid"), ("wall", "Wall"),
                  ("disc", "Disc (round platform)"),
                  ("tube", "Tube, hollow and standing (chimney, silo, well)"),
                  ("pipe", "Pipe lying down (a tunnel you walk through)"),
                  ("half_pipe", "Half pipe (U channel)"), ("quarter_pipe", "Quarter pipe (curved ramp)"),
                  ("arch", "Arch (wall with a round gate)"), ("doorway", "Wall with a door"),
                  ("room", "Room / hut (walls, roof, door)"), ("dome", "Dome"), ("sphere", "Sphere / ball"),
                  ("spiral", "Spiral staircase"), ("ring", "Ring / tyre lying down"), ("star", "Star (raised)"),
                  ("podium", "Stepped pyramid / podium"), ("bridge", "Arched bridge"), ("roof", "Gable roof (wedge)"),
                  ("terrain", "Ground with hills (terrain)"),
                  ("polygon", "Outline by points A, B, C ... (raised)"),
                  ("rect", "Rectangle by 2 points (opposite corners)"), ("circle", "Circle by 2 points (centre, edge)"))

    def _cs_file_ui(self, b, tag: str) -> bool:
        """The CS map file of the importer / creator: path, browse, and what its textures need (the .wad files it names,
        found next to it or not, how many textures nobody has).  True when a readable map is chosen."""
        st = self.state
        ch, v = ui.input_text("file (.bsp, .rmf or .map)##" + tag, b["path"])
        if ch:
            b["path"], b["rows"], b["err"], b["rep"] = v.strip().strip('"'), None, "", None
        if imgui.button("Browse...##" + tag):
            from .editor import pick_file
            pth = pick_file("Counter-Strike / Half-Life map", [("CS 1.6 / CS: Source map", "*.bsp *.rmf *.map"), ("BSP", "*.bsp"),
                                                               ("Hammer RMF", "*.rmf"), ("Hammer / J.A.C.K. MAP", "*.map"),
                                                               (tr("All files"), "*.*")])
            if pth:
                b["path"], b["rows"], b["err"], b["rep"] = pth, None, "", None
        if not b["path"] or not os.path.isfile(b["path"]):
            imgui.text_disabled("A compiled map (.bsp) or a Hammer map (.rmf / .map) of Counter-Strike 1.6 / Half-Life, or a compiled map of Counter-Strike: Source (.bsp).")
            return False
        wads = [w for w in b["wads"].split(";") if w.strip()]
        key = (b["path"], tuple(wads))
        if b.get("rep") is None or b.get("rep_key") != key:
            b["rep_key"] = key
            try:
                b["rep"] = st.cs_wad_report(b["path"], wads)
                b["err"] = ""
            except Exception as e:
                b["rep"], b["err"] = {}, str(e)
        if b["err"]:
            imgui.text_colored(_V4(1.0, 0.4, 0.3, 1), tr(b["err"]))
            return False
        rep = b["rep"]
        given = {os.path.basename(w).lower() for w in wads}
        if rep.get("listed"):
            imgui.text(tr("The map uses these texture packs (.wad):"))
            for n in rep["listed"]:
                if n.lower() in given:
                    imgui.text_colored(_V4(0.5, 0.9, 0.5, 1), "  " + n + "  " + tr("loaded"))
                elif n in rep.get("found", {}):
                    imgui.text_colored(_V4(1.0, 0.85, 0.3, 1), "  " + n + "  " + tr("found next to the map, not loaded"))
                else:
                    imgui.text_colored(_V4(1.0, 0.5, 0.4, 1), "  " + n + "  " + tr("not loaded"))
            if rep.get("found") and imgui.button(tr("Load the {0} found").replace("{0}", str(len(rep["found"]))) + "##" + tag):
                low = {w.lower() for w in wads}
                wads += [p for p in rep["found"].values() if p.lower() not in low]
                b["wads"], b["rep"] = ";".join(wads), None
        n_tex = rep.get("textures", 0)
        miss = rep.get("missing", [])
        imgui.text(tr("{0} textures: {1} inside the map, {2} in the loaded .wad files, {3} missing")
                   .replace("{0}", str(n_tex)).replace("{1}", str(rep.get("inside", 0)))
                   .replace("{2}", str(rep.get("in_wads", 0))).replace("{3}", str(len(miss))))
        if miss:
            imgui.text_colored(_V4(1.0, 0.75, 0.3, 1), tr(
                "Load the .wad files this map needs (Half-Life folders valve and cstrike: halflife.wad, cs_dust.wad ...) "
                "to get its own textures. Without them, the missing ones are drawn with Torrente textures that look alike "
                "(a CS: Source map: with a CS: Source texture that looks alike, when its .vpk files are there)."))
            if imgui.is_item_hovered():
                imgui.set_tooltip(", ".join(miss[:40]) + (" ..." if len(miss) > 40 else ""))
        mods, mmiss = rep.get("models", []), rep.get("models_missing", [])
        if mods or mmiss:
            imgui.text(tr("Models (.mdl: cars, palm trees ...): {0} found, {1} missing")
                       .replace("{0}", str(len(mods))).replace("{1}", str(len(mmiss))))
            if mmiss:
                imgui.text_colored(_V4(1.0, 0.75, 0.3, 1), tr(
                    "Missing models are looked for in the folder over the map's maps folder (cstrike/models/...) and next "
                    "to the .wad files; put them there to bring them too."))
                if imgui.is_item_hovered():
                    imgui.set_tooltip(", ".join(mmiss[:30]) + (" ..." if len(mmiss) > 30 else ""))
        if rep.get("source") == "vbsp":
            if miss:
                imgui.text(tr("{0} of the missing textures get a CS: Source texture that looks alike")
                           .replace("{0}", str(rep.get("alike", 0))))
            if rep.get("skyname"):
                imgui.text(tr("Sky: {0}").replace("{0}", rep["skyname"]) + "  " +
                           (tr("found") if rep.get("sky_found") else tr("not found: a day sky of CS: Source instead")))
            if rep.get("hl2_missing"):
                imgui.text_colored(_V4(1.0, 0.75, 0.3, 1), tr(
                    "What is missing is most likely Half-Life 2's: add hl2_textures_dir.vpk and hl2_misc_dir.vpk (folder hl2 "
                    "of Counter-Strike Source, next to cstrike) with 'Add Counter-Strike: Source .vpk...'."))
            st = self.state
            _, st.vbsp_skip_foliage = imgui.checkbox(tr("Leave out the plants of the models (trees, bushes, ivy, ferns)")
                                                     + "##" + tag, bool(getattr(st, "vbsp_skip_foliage", False)))
            light = int(getattr(st, "vbsp_prop_lod", -1)) < 0
            ch, light = imgui.checkbox(tr("Models in their lightest level of detail (the one CS: Source draws far away)")
                                       + "##" + tag, light)
            if ch:
                st.vbsp_prop_lod = -1 if light else 0
        self._wad_list_ui(b)
        return True

    def sec_bsp(self) -> None:
        """A Counter-Strike 1.6 / Half-Life map (.bsp / .rmf / .map) laid into this map."""
        st = self.state
        if not self._header("Import a Counter-Strike 1.6 map (.bsp / .rmf / .map)", False):
            return
        b = self.bsp
        if not self._cs_file_ui(b, "bsp"):
            return
        wads = [w for w in b["wads"].split(";") if w.strip()]
        if imgui.button("Put it where the view looks##bsp") or b["at"] is None:
            b["at"] = np.asarray(self.here_point(False), np.float64)
        imgui.same_line()
        _, b["at"] = ui.drag_float3("place (middle of its floor)##bsp", b["at"], 5.0)
        _, b["yaw"] = ui.drag_float("turn (degrees)##bsp", b["yaw"], 5.0, -360.0, 360.0)
        _, b["scale"] = ui.drag_float("units per CS unit (2.54 = real size)##bsp", b["scale"], 0.01, 0.1, 20.0)
        key = (b["path"], tuple(np.round(b["at"], 1)), round(b["yaw"], 2), round(b["scale"], 3), tuple(wads))
        if key != b["fkey"]:
            b["fkey"] = key
            try:
                b["foot"] = st.bsp_footprint(b["path"], b["at"], b["yaw"], b["scale"], wads)
            except Exception:
                b["foot"] = None
        if b["foot"] is not None:
            lo, hi = b["foot"]
            imgui.text(tr("It covers {0} x {1} m, {2} m high").replace("{0}", f"{(hi[0] - lo[0]) / 100:.1f}")
                       .replace("{1}", f"{(hi[2] - lo[2]) / 100:.1f}").replace("{2}", f"{(hi[1] - lo[1]) / 100:.1f}"))
        _, b["texmode"] = ui.combo("textures##bsp", int(b.get("texmode", 0)),
                                   [tr("its own (from the map and the .wad files)"),
                                    tr("Torrente textures (choose one for each)")])
        if b["texmode"] == 1:
            if b["rows"] is None:
                try:
                    b["rows"] = [[n, g, c, 1.0] for n, g, c in st.bsp_textures(b["path"], wads)]
                except Exception as e:
                    b["rows"], b["err"] = [], str(e)
            imgui.text("CS texture -> Torrente texture (repeats)")
            imgui.begin_child("##bsptex", _V2(0, 150))
            ft = getattr(self, "fill_tex", "")
            for k, row in enumerate(b["rows"]):
                imgui.push_id(9000 + k)
                imgui.text(f"{row[0]} ({row[2]})")
                imgui.set_next_item_width(170)
                _, row[1] = ui.input_text("##t", row[1])
                imgui.same_line()
                imgui.set_next_item_width(70)
                _, row[3] = ui.drag_float("##r", float(row[3]), 0.05, 0.05, 32.0)
                if ft:
                    imgui.same_line()
                    if imgui.small_button(tr("Fill texture")):
                        row[1] = ft
                imgui.pop_id()
            imgui.end_child()
        _, b["clear"] = ui.checkbox("empty the place first (what stands there; the floor stays)##bsp", b["clear"])
        _, b["col"] = ui.checkbox("solid (collision boxes and floor / wall faces)##bsp", b["col"])
        _, b["light"] = ui.checkbox("its light: sun, shadows, lamps (the lightmaps of the .bsp)##bsp", b.get("light", True))
        _, b["water"] = ui.combo("water (pools)##bsp", int(b.get("water", 0)),
                                 [tr("a floor: walk on the water"), tr("a hole: whoever goes in falls out of the map")])
        _, b["spawns"] = ui.checkbox("start points from its player starts (CT team 0, T team 1)##bsp", b["spawns"])
        if b["spawns"]:
            modes = ["keep the scene's mode", "team deathmatch", "destroy the target (its bomb sites A and B)",
                     "deathmatch (start points all over the floor)", "Congelados (Freeze Tag)"]
            _, b["mode"] = ui.combo("game mode##bsp", int(b["mode"]), [tr(m) for m in modes])
            _, b["per"] = ui.drag_float("start points per team (0 = all of them)##bsp", float(b["per"]), 1.0, 0.0, 64.0)
        if imgui.button("Import##bsp"):
            def go():
                msgs = []
                if int(b.get("texmode", 0)) == 0:            # its own textures: converted from the map / the .wad files
                    texmap, rep_ = st.bsp_wad_textures(b["path"], wads), None
                    missing = len(b.get("rep", {}).get("missing", []))
                    msgs.append(tr("{0} textures of its own").replace("{0}", str(len(texmap)))
                                + (", " + tr("{0} like it (Torrente)").replace("{0}", str(missing)) if missing else ""))
                else:
                    if wads:                          # a texture of the table named as one of the .wad: converted now
                        asked = [r[1] for r in b["rows"] if r[1].strip() and st.fs.texture(r[1].strip()) is None]
                        got = st.wad_textures(asked, wads) if asked else {}
                        for r in b["rows"]:
                            if r[1] in got:
                                r[1] = got[r[1]]
                    texmap, rep_ = {r[0]: r[1] for r in b["rows"]}, {r[0]: float(r[3]) for r in b["rows"]}
                if b["clear"] and b["foot"] is not None:
                    lo, hi = b["foot"]
                    msgs.append(st.clear_area(np.asarray(lo) - 100.0, np.asarray(hi) + 100.0))
                mode = ["", "DMT", "DO", "DM", "DMT"][int(b["mode"])] if b["spawns"] else ""
                msgs.append(st.import_bsp(b["path"], b["at"], b["yaw"], b["scale"], texmap, rep_, b["col"], b["spawns"],
                                          bool(mode), mode=mode, per_team=int(b["per"]) or None,
                                          water=("floor", "hole")[int(b.get("water", 0))], wads=wads,
                                          light=bool(b.get("light", True))))
                if b["spawns"] and int(b["mode"]) == 4:
                    st.set_game_mode("CONT")
                if mode in ("DM", "CA"):             # anywhere on the floor: as many as both teams had (or 2 x per team)
                    n = 2 * int(b["per"]) if int(b["per"]) else sum(
                        1 for r in st.scene.modules if r.clean_name.lower() == "mp_cstartpoint")
                    msgs.append(st.spread_spawns(max(n, 2), avoid=st.last_bsp_water))
                return " | ".join(msgs)
            self._try(go)
            self._col_key = None
        imgui.text_disabled("Then save the map and the scene. To empty a bigger place (a whole pitch), use 'Empty an area' "
                            "with two Measure points first.")
        if len(self.meas) >= 2 and imgui.button("Empty an area: between Measure points A and B##bsp"):
            self._try(st.clear_area, self.meas[0], self.meas[1])
            self._col_key = None
        imgui.separator()
        if imgui.button("A whole new map from it...##bsp"):
            self.csnew["path"], self.csnew["wads"], self.csnew["rep"] = b["path"], b["wads"], None
            self._open("Create from .bsp / .rmf / .map (a whole new map from a CS 1.6 map)")

    def sec_cscreate(self) -> None:
        """A whole new map from a Counter-Strike 1.6 map: its geometry, textures, collision, start points and the mode."""
        st = self.state
        if not self._header("Create from .bsp / .rmf / .map (a whole new map from a CS 1.6 map)", False):
            return
        c = self.csnew
        imgui.text_wrapped(tr("A new map of the game made from a Counter-Strike 1.6 map: at real size, with its own textures, "
                              "the collision a player meets in CS (stairs, clip walls, crates), its start points, health "
                              "packs and what the mode needs. The sky, sun and settings come from the Madrid scene of that "
                              "mode."))
        if not self._cs_file_ui(c, "csnew"):
            return
        stem = os.path.splitext(os.path.basename(c["path"]))[0].lower()
        modes = ["DM", "DMT", "B", "DO", "CONT"]
        if not c.get("name") or c.get("name_for") != (c["path"], c["mode"]):
            c["name_for"] = (c["path"], c["mode"])
            short = stem.split("_", 1)[1] if "_" in stem else stem
            c["name"] = ("mp_dm_", "mp_dmt_", "mp_b_", "mp_do_", "mp_cont_")[c["mode"]] + short
        ch, c["mode"] = ui.combo("game mode##csnew", int(c["mode"]), [tr("deathmatch"), tr("team deathmatch"),
                                                                      tr("capture the flag"), tr("destroy the target"),
                                                                      tr("Congelados (Freeze Tag)")])
        _, c["name"] = ui.input_text("name of the new map##csnew", c["name"])
        _, c["per"] = ui.drag_float(("players per team" if c["mode"] else "players (x2 start points)") + "##csnew",
                                    float(c["per"]), 1.0, 1.0, 32.0)
        _, c["water"] = ui.combo("water (pools)##csnew", int(c.get("water", 0)),
                                 [tr("a floor: walk on the water"), tr("a hole: whoever goes in falls out of the map")])
        _, c["light"] = ui.checkbox("its light: sun, shadows, lamps (the lightmaps of the .bsp)##csnew", c.get("light", True))
        if c["mode"] == 3:
            imgui.text_disabled("Its bomb sites A and B become the bomb zones; the bomb lies by the terrorists' start.")
        miss = len((c.get("rep") or {}).get("missing", []))
        if miss:
            imgui.text_colored(_V4(1.0, 0.75, 0.3, 1), tr("{0} textures are missing: load the .wad files above, or create "
                                                          "it with Torrente textures that look alike.").replace("{0}", str(miss)))
        name = c["name"].strip()
        exists = name and (name + ".scn").lower() in {n.lower() for n in st.scene_names()}
        if exists:
            imgui.text_colored(_V4(1.0, 0.5, 0.4, 1), tr("A map with that name already exists: choose another name."))
        if imgui.button("Create the new map##csnew") and name and not exists:
            wads = [w for w in c["wads"].split(";") if w.strip()]
            msg = self._try(st.new_map_from_cs, c["path"], name, modes[int(c["mode"])], wads, int(c["per"]),
                            ("floor", "hole")[int(c.get("water", 0))], "", 0, bool(c.get("light", True)))
            if msg:
                self.load(st.scene_name)
                self._col_key = None

    def sec_blank(self) -> None:
        """A new map from zero: floor of a shape, walls, and what the mode needs."""
        st = self.state
        if not self._header("New map from zero (floor and walls)", False):
            return
        if not hasattr(self, "blank"):
            self.blank = dict(name="mp_dm_nuevo", mode=0, shape=0, w=4000.0, d=3000.0, h=400.0, t=40.0,
                              floor="SUELOS_03.tex", wall="muro_liso.tex", players=16.0)
        p = self.blank
        modes = ["DM", "DMT", "B", "DO", "CONT"]
        _, p["name"] = ui.input_text("name of the new map##blank", p["name"])
        ch, p["mode"] = ui.combo("game mode##blank", p["mode"], [tr("deathmatch"), tr("team deathmatch"),
                                                                  tr("capture the flag"), tr("destroy the target"),
                                                                  tr("Congelados (Freeze Tag)")])
        if ch:                                                   # the usual prefix of that mode
            stem = p["name"].split("_", 2)[-1] if p["name"].count("_") >= 2 else p["name"]
            p["name"] = ("mp_dm_", "mp_dmt_", "mp_b_", "mp_do_", "mp_cont_")[p["mode"]] + stem
        names = [tr("rectangle"), tr("square"), tr("circle"), tr("octagon"), tr("L shape")]
        _, p["shape"] = ui.combo("shape##blank", p["shape"], names)
        kind = st.BLANK_SHAPES[p["shape"]]
        if kind in ("square", "circle", "octagon"):
            _, p["w"] = ui.drag_float(("side (cm)" if kind == "square" else "diameter (cm)") + "##blank", p["w"], 10.0, 600.0, 100000.0)
        else:
            _, p["w"] = ui.drag_float("width (cm)##blank", p["w"], 10.0, 600.0, 100000.0)
            _, p["d"] = ui.drag_float("depth (cm)##blank", p["d"], 10.0, 600.0, 100000.0)
        _, p["h"] = ui.drag_float("wall height (cm)##blank", p["h"], 5.0, 50.0, 5000.0)
        _, p["t"] = ui.drag_float("wall thickness (cm)##blank", p["t"], 1.0, 5.0, 500.0)
        _, p["floor"] = ui.input_text("floor texture##blank", p["floor"])
        self.tex_pick_button("blf", lambda v: p.__setitem__("floor", v))
        _, p["wall"] = ui.input_text("wall texture##blank", p["wall"])
        self.tex_pick_button("blw", lambda v: p.__setitem__("wall", v))
        ft = getattr(self, "fill_tex", "")
        if ft:
            if imgui.small_button(tr("Fill texture") + " -> " + tr("floor") + "##blank"):
                p["floor"] = ft
            imgui.same_line()
            if imgui.small_button(tr("Fill texture") + " -> " + tr("walls") + "##blank"):
                p["wall"] = ft
        _, p["players"] = ui.drag_float(("players per team" if p["mode"] else "players (x2 start points)") + "##blank",
                                        float(p["players"]), 1.0, 1.0, 32.0)
        imgui.text_disabled("Sky, sun and settings come from the Madrid scene of that mode. 100 cm = 1 m.")
        if imgui.button("Create the new map##blank"):
            msg = self._try(st.new_blank_map, p["name"].strip(), modes[p["mode"]], kind, p["w"], p["d"], p["h"], p["t"],
                            p["floor"].strip(), p["wall"].strip(), int(p["players"]))
            if msg:
                self.load(st.scene_name)
                self._col_key = None

    SNOW_WINDS = (("none", "no sound"), ("hush", "quiet snowfall (the hiss of the flakes)"), ("night", "still night (something far away)"),
                  ("breeze", "very soft breeze"), ("snow", "falling snow (a soft wind)"), ("trees", "wind in the trees"),
                  ("creak", "loaded branches that creak"), ("gusts", "gusts that come and go"), ("drift", "loose snow dragged by the wind"),
                  ("sleet", "sleet (grains of ice that tap)"), ("whistle", "whistling wind"), ("gap", "wind through a window ajar"),
                  ("mountain", "mountain wind (wide, it swells)"), ("blizzard", "blizzard (howling wind with gusts)"),
                  ("gale", "storm (it roars and howls)"))

    def snow_sound_ui(self) -> None:
        """The snow's sound: which, how loud, and listening to it here (over and over, as in the game)."""
        kinds = [k for k, _l in self.SNOW_WINDS]
        _, k = ui.combo("sound of the snow##wxss", kinds.index(self._wx_ssnd) if self._wx_ssnd in kinds else 0, [tr(x) for _k, x in self.SNOW_WINDS])
        self._wx_ssnd = kinds[k]
        if not k:
            if getattr(self, "snd_name", "") == "wxsnow":
                self.audio.stop()
                self.snd_name = ""
            return
        _, v = imgui.slider_int(tr("volume of the snow %") + "##wxsv", int(self._wx_svol), 5, 100)
        self._wx_svol = int(v)
        self._wx_listen("wxsnow", (self._wx_ssnd, self._wx_svol), self.state.snow_preview, bool(imgui.is_item_active()))
        imgui.same_line()
        imgui.text_disabled(tr("(over and over, at the volume chosen, as in the game)"))

    def _wx_sync(self) -> None:
        """What the panel starts from: the weather the open map's mode DLL makes (read again when the map or its DLL changes)."""
        st = self.state
        wkey = (st.scene_name, str(st.scene.main_module_name))
        if getattr(self, "_wx_key", None) == wkey:
            return
        self._wx_key = wkey
        try:
            self._wx = st.weather_settings()
        except Exception:
            self._wx = {"kind": None, "can": False, "rain": False, "storm": True, "splash": False, "thunder": 100, "rain_vol": 100, "dll": ""}
        w = self._wx
        self._wx_kind = "" if not w["rain"] else "snow" if w.get("snow") else "sand" if w.get("sand") else "storm" if w["storm"] else "rain"
        self._wx_splash = bool(w["splash"])
        self._wx_thunder, self._wx_rainvol, self._wx_amount = int(w["thunder"]), int(w["rain_vol"]), int(w.get("amount", 100))
        self._wx_rsnd, self._wx_tsnd = w.get("rain_sound", "game"), w.get("thunder_sound", "game")
        from .. import lightning
        self._wx_bolt, self._wx_bolts = bool(w.get("bolts")), lightning.full(w.get("bolts"))
        self._wx_tw = bool(w.get("tornado"))
        self._wx_twist = lightning.full({"tornado": w.get("tornado") or {"giant": 10, "merge": 50}})["tornado"]
        k = w.get("look")
        if not k:
            self._wx_rpic = "game"
            return
        pz = k.get("pause")
        self._wx_stops = bool(pz)
        self._wx_on, self._wx_off = (int(pz[0]), int(pz[1])) if pz else (60, 30)
        if k["kind"] == "snow":
            self._wx_ssnd, self._wx_svol = w.get("snow_sound", "none"), int(w.get("snow_vol", 100))
            self._wx_pic, self._wx_size, self._wx_ssp, self._wx_swind, self._wx_sturn = k["picture"], float(k["size"] or 8.0), int(k["fall"]), int(k["wind"]), int(k["turn"])
        elif k["kind"] == "sand":
            self._wx_asnd, self._wx_avol = w.get("sand_sound", "none"), int(w.get("sand_vol", 100))
            self._wx_apic, self._wx_asize, self._wx_alen = k["picture"], float(k["size"] or 34.0), float(k["length"])
            self._wx_afall, self._wx_awind, self._wx_aturn, self._wx_adust = int(k["fall"]), int(k["wind"]), int(k["turn"]), float(k["dust"])
        else:
            self._wx_rpic, self._wx_rsize, self._wx_rlen = k["picture"], float(k["size"] or 3.0), float(k["length"])
            self._wx_rfall, self._wx_rwind, self._wx_rturn = int(k["fall"]), int(k["wind"]), int(k["turn"])

    def sec_climate(self) -> None:
        """Weather: rain, storm or calm rain, quieter thunder, snow, sandstorm - any mode (DO, DM, DMT, flags)."""
        import time
        st = self.state
        if not self._header("Weather: rain, storm, snow, sandstorm (this map)", False):
            return
        self._wx_sync()
        self._wx_seen = time.time()
        w = self._wx
        modes = [("", tr("this map's mode DLL ({0})").replace("{0}", w["dll"] or "?")),
                 ("DM", tr("Deathmatch") + " (mp_deathMatch)"), ("DMT", tr("Team deathmatch") + " (mp_deathMatchTeam)"),
                 ("B", tr("Capture the flag") + " (mp_CaptureTheFlag)"),
                 ("DO", tr("Destroy the target") + " (mp_DestroyTheTarget)"),
                 ("CONT", tr("Congelados (Freeze Tag)") + " (mp_FreezeTag)")]
        if not w["can"]:
            self._wx_mode_ui(modes)
        code = modes[int(self._wx_mode)][0]
        if code:
            imgui.text_wrapped(tr("Each mode DLL makes the rain its own way (destroy the target: the editor's own shower; "
                                  "deathmatch, teams, flags: Marbella's rain, set to this map). The map then plays in "
                                  "that mode: check its start points, flags or bomb zones."))
            w = dict(w, can=True, kind="DO" if code == "DO" else "other", dll=modes[int(self._wx_mode)][1])
        if not w["can"]:
            imgui.text_wrapped(tr("The map's mode DLL ({0}) cannot make rain. Rain comes from Marbella's shower: the "
                                  "destroy-the-target DLL (any DO map) and the DLLs that rain on Marbella / the church "
                                  "(mp_deathMatch, mp_deathMatchTeam, mp_CaptureTheFlag, mp_CaptureChucrch ...) can have it.")
                               .replace("{0}", w["dll"] or "?"))
        else:
            now = tr("no rain")
            if w["rain"]:
                now = tr("snow") if w.get("snow") else tr("sandstorm") if w.get("sand") else \
                    tr("rain") + (tr(" with storm (thunder, lightning)") if w["storm"] else tr(" without storm")) + \
                    (tr(" + lightning that falls every {0} to {1} s").replace("{0}", f"{w['bolts']['every'][0]:g}").replace("{1}", f"{w['bolts']['every'][1]:g}")
                     if w.get("bolts") else "")
                if w.get("amount", 100) < 100:
                    now += tr(" ({0} % of the drops)").replace("{0}", str(w["amount"]))
                if w.get("splash"):
                    now += tr(" + splashes on the floor")
                if w["thunder"] < 100 or w["rain_vol"] < 100:
                    now += tr(" (thunder {0} %, rain {1} %)").replace("{0}", str(w["thunder"])).replace("{1}", str(w["rain_vol"]))
            if w.get("tornado"):
                now += tr(" + tornado ({0})").replace("{0}", ", ".join(f"F{f}" for f in w["tornado"]["force"]))
            imgui.text(tr("Now ({0}): {1}").replace("{0}", w["dll"]).replace("{1}", now))
            gone = self._wx_not_packed() if (w["rain"] or w.get("tornado")) and not code else []
            if gone:
                imgui.push_style_color(imgui.Col_.text.value, _V4(1.0, 0.8, 0.3, 1.0))
                imgui.text_wrapped(tr("Not in {1} yet: {0}. Until it is repackaged the game shows rain drops instead of the flakes, or goes without that sound.")
                                   .replace("{0}", ", ".join(gone)).replace("{1}", os.path.basename(self.vpk_out)))
                imgui.pop_style_color()
                if imgui.button(tr("Repackage VPK") + "##wxpack"):
                    self._try(st.repack, self.vpk_out)
                    self._wx_gone = None
            imgui.separator()
            imgui.text(tr("The weather of this map:"))
            for k, label in (("rain", "Rain"), ("storm", "Storm"), ("snow", "Snow"), ("sand", "Sandstorm")):
                ch, on = imgui.checkbox(tr(label) + "##wxk" + k, self._wx_kind == k)
                if ch:                                       # (one at a time; none ticked: no weather)
                    self._wx_kind = k if on else ""
                    if on and k in ("snow", "sand"):
                        self._wx_splash = False
                if k != "sand":
                    imgui.same_line()
            kind = self._wx_kind
            if kind or self._wx_tw:
                imgui.text(tr("How strong:"))
                for k, (label, tip) in enumerate((
                        ("Soft", "The weather ticked, light. Without lightning that falls and without a tornado."),
                        ("Normal", "The weather ticked, as usual. A storm brings its lightning; no tornado."),
                        ("Extreme", "The weather ticked, at its strongest: a storm with lightning that falls often, and tornados of all the strengths with any weather."))):
                    imgui.same_line()
                    if imgui.button(tr(label) + f"##wxhow{k}"):
                        self._wx_preset(k)
                    if imgui.is_item_hovered():
                        imgui.set_tooltip(tr(tip) + "\n" + tr("With only the tornado ticked: how strong the tornado is and how often it comes. Apply puts it in the map; the fine options below can still be changed."))
            if kind:
                _, self._wx_view = imgui.checkbox(tr("preview it in the 3D view") + "##wxview", bool(self._wx_view))
                if imgui.is_item_hovered():
                    imgui.set_tooltip(tr("An idea of it as it is set here, before applying it. In the view it also falls under the roofs; in the game it does not."))
                if imgui.tree_node(tr({"snow": "Options of the snow", "sand": "Options of the sandstorm"}.get(kind, "Options of the rain and its sounds")) + "###wxfine"):
                    {"snow": self._wx_snow_ui, "sand": self._wx_sand_ui}.get(kind, self._wx_rain_ui)(kind, w)
                    imgui.tree_pop()
                if kind == "storm":
                    self._wx_bolts_ui(w)
            else:
                imgui.text_disabled(tr("Nothing ticked: Apply leaves the map without rain, storm, snow or sand."))
            self._wx_tornado_ui()
            imgui.separator()
            if imgui.tree_node(tr("In which mode DLL it goes") + "###wxwhere"):
                self._wx_mode_ui(modes)
                imgui.tree_pop()
            if kind:
                if imgui.tree_node(tr("If something fails (tests)") + "###wxtests"):
                    if kind in ("snow", "sand"):
                        _, self._wx_flake = imgui.checkbox(tr("the chosen flakes (unticked: the game's drop picture, a test)")
                                                           + "##wxfl", bool(getattr(self, "_wx_flake", True)))
                    _, self._wx_log = imgui.checkbox(tr("write vtoy_clima.log (the game's folder) step by step: to find a crash")
                                                     + "##wxlog", bool(getattr(self, "_wx_log", False)))
                    if imgui.is_item_hovered():
                        imgui.set_tooltip(tr("One letter a step as the map makes its rain / snow: A start, S snow, T / t / n the flake "
                                             "asked / got / not found, C calm, V / v a sound, Z done. Ends in Z and the game "
                                             "closes: it closes while drawing it. Untick it and apply again when done."))
                    imgui.tree_pop()
            if imgui.button("Apply the weather to this map##wx"):
                self.weather_apply(code)
            imgui.same_line()
            if imgui.button(tr("Put it on several maps...") + "##wxmany"):
                self.show_wxmany = True
            if imgui.is_item_hovered():
                imgui.set_tooltip(tr("The same weather on the maps you tick, without opening them: on a copy of each one, or on the maps themselves."))
            if w["kind"] == "DO":
                imgui.text_disabled("Destroy the target: the bomb zones, the HUD, the minimap and the bomb time of the "
                                    "map's DLL stay as they are.")
            else:
                imgui.text_disabled("Deathmatch / teams / flags: a copy of the mode DLL that rains on this map; the weapon "
                                    "groups chosen for the map stay.")

    def _wx_mode_ui(self, modes: list) -> None:
        _, self._wx_mode = ui.combo("put the rain code into the mode DLL of##wxmode", int(getattr(self, "_wx_mode", 0)), [m[1] for m in modes])

    def _wx_preset(self, how: int) -> None:
        """The three buttons at the top: 0 soft, 1 normal, 2 extreme - the whole weather that is ticked, with its lightning and its tornado."""
        from .. import lightning
        kind = self._wx_kind
        if kind == "snow":
            self._wx_snow_set((0, 1, 4)[how])
        elif kind == "sand":
            self._wx_sand_set((0, 1, 4)[how])
        elif kind:
            self._wx_rain_set([k for k, one in enumerate(self.RAIN_SETS) if one[0] == kind][how])
        self._wx_stops = False
        if kind == "storm":
            self._wx_bolt = how > 0
            self._wx_bolts = lightning.full({"every": [10, 20], "near": 50} if how > 1 else None)
        if kind:
            self._wx_tw = how > 1
        if self._wx_tw:
            t = ({"force": [1, 2], "every": [150, 240]}, {"force": [1, 2, 3], "every": [120, 180], "more": [20, 0], "merge": 50},
                 {"force": [1, 2, 3, 4, 5], "every": [60, 90], "more": [30, 20], "merge": 75, "giant": 10})[how]
            looks = {"snow": ["snow"], "sand": ["sand"], "": ["earth", "gray"]}.get(kind, ["earth", "gray", "water"])
            self._wx_twist = lightning.full({"tornado": {**t, "looks": looks, "siren": (self._wx_twist or {}).get("siren", 0)}})["tornado"]

    def _wx_not_packed(self) -> list:
        """The weather's files of this map that demo.vpk has not got (looked at every two seconds)."""
        import time
        st, now = self.state, time.time()
        if getattr(self, "_wx_gone", None) is None or self._wx_gone[0] != self._wx_key or now - self._wx_gone[1] > 2.0:
            self._wx_gone = (self._wx_key, now, st.not_packed(st.weather_files(st.mode_dll_source()), self.vpk_out))
        return self._wx_gone[2]

    def _wx_args(self, code: str = "") -> tuple:
        """What the panel says, as make_weather_dll takes it."""
        k = self._wx_kind
        look = None
        if k == "sand" or (k in ("rain", "storm") and self._wx_rpic != "game"):
            n = self.wx_look()
            look = {**n["set"], "kind": n["kind"], "picture": n["picture"], "size": n["size"]}
            if k == "sand":
                look.update(sound=self._wx_asnd, vol=int(self._wx_avol))
        return ((bool(k), k == "storm", bool(self._wx_splash) and bool(k),
                 int(self._wx_thunder) if k == "storm" else 100, int(self._wx_rainvol) if k in ("rain", "storm") else 100, code,
                 int(self._wx_amount), k == "snow", float(self._wx_ssp), float(self._wx_swind), str(self._wx_ssnd),
                 bool(getattr(self, "_wx_flake", True)), bool(getattr(self, "_wx_log", False)),
                 (int(self._wx_on), int(self._wx_off)) if self._wx_stops and (look or k == "snow") else None, int(self._wx_svol),
                 self._wx_pic, float(self._wx_size), self._wx_rsnd, self._wx_tsnd),
                dict(look=look, snow_turn=float(self._wx_sturn), bolts=copy.deepcopy(self._wx_bolts) if k == "storm" and self._wx_bolt else None,
                     tornado=copy.deepcopy(self._wx_twist) if self._wx_tw else None))

    def weather_apply(self, code: str = "") -> None:
        args, kwargs = self._wx_args(code)
        self._try(self.state.make_weather_dll, *args, **kwargs)
        self._wx_mode = 0
        self._wx_key = self._bz_key = self._bomb_key = self._do_old_key = None

    def win_wxmany(self) -> None:
        """The weather of the panel on several maps at once: on copies of them, or on themselves."""
        if not getattr(self, "show_wxmany", False):
            return
        import threading
        from .. import lightning
        st = self.state
        imgui.set_next_window_size(_V2(640, 700), imgui.Cond_.first_use_ever.value)
        opened, self.show_wxmany = imgui.begin("Weather on several maps", self.show_wxmany)
        if opened:
            if not hasattr(self, "_wm"):
                self._wm = {"pick": {}, "q": "", "copies": True, "end": st.WX_SUFFIX, "sky": True, "list": True, "game": True, "zips": False,
                            "bots": bool(st.bots_dir()), "pack": False, "job": None}
            t = self._wm
            job = t["job"]
            running = job is not None and job["t"].is_alive()
            k = self._wx_kind
            what = [tr({"rain": "Rain", "storm": "Storm", "snow": "Snow", "sand": "Sandstorm"}[k])] if k else []
            if k == "storm" and self._wx_bolt:
                what.append(tr("lightning that falls"))
            if self._wx_tw and self._wx_twist:
                what.append(tr("tornado") + " (" + ", ".join("F" + str(f) for f in self._wx_twist["force"]) + ")")
            imgui.text_wrapped(tr("The weather of the panel, as it is set there now, the same for all the ticked maps: {0}").replace("{0}", " + ".join(what) or tr("none")))
            if imgui.radio_button(tr("on a copy of each map: the first one stays as it is") + "##wmc", t["copies"]):
                t["copies"] = True
            if t["copies"]:
                imgui.indent()
                imgui.set_next_item_width(160)
                _, t["end"] = ui.input_text("added to its name##wmend", t["end"])
                imgui.text_disabled(tr("mp_dmt_garaje -> {0}, with the same .opt and .hm. A copy made here before gets the new weather.")
                                    .replace("{0}", st.weather_copy_name("mp_dmt_garaje", t["end"].strip())))
                imgui.unindent()
            if imgui.radio_button(tr("on the maps themselves (each .scn as it was stays as .bak)") + "##wms", not t["copies"]):
                t["copies"] = False
            try:
                codes = {n: c for n, c in st.scene_mode_codes().items() if c}
            except Exception:
                codes = {}
            scenes = sorted(codes, key=str.lower)
            _, t["q"] = ui.input_text("search##wmq", t["q"])
            shown = [n for n in scenes if t["q"].lower() in n.lower()]
            if imgui.button(tr("All") + "##wmall"):
                t["pick"].update({n: True for n in shown})
            imgui.same_line()
            if imgui.button(tr("None") + "##wmnone"):
                t["pick"].update({n: False for n in shown})
            for c in ("DM", "DMT", "B", "DO", "CONT"):
                if c in codes.values():
                    imgui.same_line()
                    if imgui.button(c + "##wmm" + c):
                        t["pick"].update({n: True for n in shown if codes[n] == c})
            picked = [n for n in scenes if t["pick"].get(n)]
            imgui.same_line()
            imgui.text_disabled(tr("{0} ticked").replace("{0}", str(len(picked))))
            imgui.begin_child("##wmlist", _V2(0, 230 * self.ui_scale()))
            for n in shown:
                to = st.weather_copy_name(n, t["end"].strip()) if t["copies"] else ""
                _, t["pick"][n] = ui.checkbox(n + (f"  ->  {to}" if to and to + ".scn" != n else "") + "##wm" + n, bool(t["pick"].get(n)))
            imgui.end_child()
            if k in ("storm", "sand"):
                _, t["sky"] = ui.checkbox(tr("the storm's sky and dark fog too" if k == "storm" else "the haze of the sand too (its fog)") + "##wm0", t["sky"])
            if t["copies"]:
                _, t["list"] = ui.checkbox(tr("the copies in the game's menu too (scenes.txt)") + "##wm1", t["list"])
                _, t["bots"] = ui.checkbox(tr("the ways for the bots too (TOL Revival)") + "##wm5", t["bots"])
            _, t["game"] = ui.checkbox(tr("the DLLs in the game's folder too") + "##wm2", t["game"])
            _, t["zips"] = ui.checkbox(tr("each map's zip too, to share it") + "##wm3", t["zips"])
            _, t["pack"] = ui.checkbox(tr("repackage demo.vpk at the end: ready to play") + "##wm6", t["pack"])
            if running:
                imgui.progress_bar(float(job["f"]), _V2(-1, 0), str(job["what"]))
                if imgui.button(tr("Stop after this map") + "##wmstop"):
                    job["stop"] = True
            elif t["copies"] and not what:
                imgui.text_disabled(tr("Tick a weather or the tornado in the panel first."))
            elif imgui.button(tr("Put it on {0} maps").replace("{0}", str(len(picked))) + "##wmgo") and picked:
                args, kwargs = self._wx_args()
                info = self.export_info() if t["zips"] and hasattr(self, "export_info") else None
                sky = {"storm": "storm", "sand": "sand"}.get(k, "") if t["sky"] else ""
                haze = (self._wx_apic, float(self._wx_haze)) if sky == "sand" else ()
                o = dict(copies=t["copies"], suffix=t["end"].strip(), sky=sky, haze=haze, to_list=t["list"], to_game=t["game"], zips=t["zips"], info=info, bots=t["bots"])
                pack = t["pack"]
                job = t["job"] = {"f": 0.0, "what": "", "res": None, "stop": False}

                def run():
                    try:
                        job["res"] = st.weather_many(picked, args, kwargs, progress=lambda f, w: job.update(f=f, what=w), cancel=lambda: job["stop"], **o)
                        if pack and any(not r["error"] for r in job["res"]):
                            job.update(f=1.0, what="demo.vpk")
                            try:
                                st.repack(self.vpk_out)
                                job["packed"] = ""
                            except Exception as e:
                                job["packed"] = str(e) or repr(e)
                    except Exception as e:
                        job["res"] = [{"scene": "", "new": "", "dll": "", "zip": "", "notes": [], "error": str(e) or repr(e)}]
                job["t"] = threading.Thread(target=run, daemon=True)
                job["t"].start()
            if job is not None and not job["t"].is_alive() and job["res"] is not None:
                ok = [r for r in job["res"] if not r["error"]]
                imgui.text_colored(_V4(0.5, 1.0, 0.6, 1.0), tr("{0} of {1} maps with the new weather").replace("{0}", str(len(ok))).replace("{1}", str(len(job["res"]))))
                if job.get("packed"):
                    imgui.text_colored(_V4(1.0, 0.8, 0.3, 1.0), tr("demo.vpk was not packed (is the game open?): {0}").replace("{0}", job["packed"]))
                elif "packed" in job:
                    imgui.text_wrapped(tr("demo.vpk packed: ready to play"))
                elif ok:
                    imgui.text_wrapped(tr("Repackage demo.vpk before playing: the game reads only that file."))
                for r in job["res"]:
                    if r["error"]:
                        imgui.push_style_color(imgui.Col_.text.value, _V4(1.0, 0.8, 0.3, 1.0))
                        imgui.text_wrapped(f"{r['scene']}: {tr(r['error'])[:200]}")
                        imgui.pop_style_color()
                    else:
                        imgui.text_wrapped(f"{r['new']}  ({r['dll']})" + "".join("\n    " + tr(x) for x in r["notes"]))
        imgui.end()

    # what the panel has when the map has none of it (each map's own over it: _wx_sync)
    _wx_mode = 0
    _wx_bolt, _wx_bolts, _wx_tw, _wx_twist = False, None, False, None
    _wx_kind, _wx_view, _wx_amount, _wx_splash, _wx_rainvol, _wx_thunder = "", True, 100, False, 100, 100
    _wx_rsnd, _wx_tsnd, _wx_ssnd, _wx_svol = "game", "game", "breeze", 50
    _wx_pic, _wx_size, _wx_ssp, _wx_swind, _wx_sturn, _wx_stops, _wx_on, _wx_off = "real", 8.0, 120, 0, 0, False, 60, 30
    _wx_rpic, _wx_rsize, _wx_rlen, _wx_rfall, _wx_rwind, _wx_rturn = "game", 3.2, 13.0, 1500, 0, 0
    _wx_apic, _wx_asize, _wx_alen, _wx_awind, _wx_afall, _wx_aturn, _wx_adust, _wx_asnd, _wx_avol = "earth", 34.0, 1.0, 900, 40, 0, 0.5, "wind", 80
    _wx_haze = 60                                            # metres one sees through the sandstorm's fog

    def weather_in_view(self) -> str:
        """What the 3D view shows: '' (nothing), 'rain' (the game's), 'drops' (rain with a picture of its own), 'snow' or 'sand', as set in the
        panel of the open map while it is open - or, with View > Weather preview, all the time, as its mode DLL has it."""
        import time
        if self.state.scene is None:
            return ""
        if getattr(self, "_wx_key", None) != (self.state.scene_name, str(self.state.scene.main_module_name)):
            if not self.opts.get("rain"):
                return ""
            self._wx_sync()
        elif not (self._wx_view and time.time() - getattr(self, "_wx_seen", 0.0) < 1.5) and not self.opts.get("rain"):     # (while its panel is open)
            return ""
        k = "rain" if self._wx_kind == "storm" else self._wx_kind
        return "drops" if k == "rain" and self._wx_rpic != "game" else k

    def wx_look(self) -> dict:
        """The snow, drops or sand as set in the panel: {'kind', 'picture', 'texture' (its file), 'size', 'speed' (x, y, z), 'shape', 'set'}."""
        from .. import weatherlooks as wl
        k = {"storm": "rain"}.get(self._wx_kind, self._wx_kind)
        if k == "snow":
            pic, size, st = self._wx_pic, self._wx_size, {"fall": self._wx_ssp, "wind": self._wx_swind, "turn": self._wx_sturn, "length": 0.0, "dust": 0.0}
        elif k == "sand":
            pic, size, st = self._wx_apic, self._wx_asize, {"fall": self._wx_afall, "wind": self._wx_awind, "turn": self._wx_aturn, "length": self._wx_alen,
                                                            "dust": self._wx_adust}
        else:
            pic, size, st = self._wx_rpic, self._wx_rsize, {"fall": self._wx_rfall, "wind": self._wx_rwind, "turn": self._wx_rturn, "length": self._wx_rlen,
                                                            "dust": 0.0}
        st = {n: float(v) for n, v in st.items()}
        return {"kind": k, "picture": pic, "texture": wl.PICTURES[k].get(pic, (pic,))[0], "size": float(size),
                "speed": wl.wind_vector(st["fall"], st["wind"], st["turn"]), "shape": wl.shape(k, st["length"], st["dust"]), "set": st}

    def _wx_texture(self, name: str, alpha: float = 1.0) -> int:
        """A picture of the weather for the view, with its alpha times ``alpha`` (in 20 steps): from the editor's own files, or somebody's own."""
        from ..tex import Texture
        q = int(round(max(0.0, min(1.0, alpha)) * 20))
        made = self.__dict__.setdefault("_wx_texs", {})
        if q and (name, q) not in made:
            try:
                rgba = np.array(Texture.load(self.state.weather_picture_file(name)).decode(), np.uint8)
                rgba[..., 3] = (rgba[..., 3].astype(np.uint16) * q // 20).astype(np.uint8)
                if len(made) > 24:
                    self.gl.delete_later(list(made.values()))
                    made.clear()
                made[name, q] = self.gl.upload_rgba(rgba)
            except Exception as e:
                made[name, q] = 0
                self.log(f"{name}: {e}")
        return made.get((name, q), 0)

    def _wx_listen(self, tag: str, want: tuple, make, held: bool = False, loop: bool = True) -> None:
        """Listen / Stop of one of the weather's sounds; another sound or volume chosen while it is heard: heard at once."""
        on = bool(self.audio.playing) and getattr(self, "snd_name", "") == tag
        if imgui.button((tr("Stop") if on else tr("Listen to it")) + "##" + tag):
            if on:
                self.audio.stop()
                self.snd_name = ""
                return
        elif not (on and want != getattr(self, "_wx_heard", None) and not held):
            return
        self._wx_heard = want
        try:
            msg = self.audio.play(make(*want), loop=loop)
        except Exception as e:
            msg = str(e) or repr(e)
        self.snd_name = "" if msg else tag
        if msg:
            self.log(msg)

    def _wx_splash_ui(self, w: dict) -> None:
        if w["kind"] == "DO":
            if self._wx_kind not in ("snow", "sand"):
                _, self._wx_splash = ui.checkbox("drops splash on the floor round the player (like Marbella)##wx", bool(self._wx_splash))
        else:
            _, self._wx_splash = ui.checkbox("drops / flakes bounce off the floor (the mode's own splashes)##wx2", bool(self._wx_splash))

    RAIN_KINDS = (("game", "the game's rain"), ("drizzle", "drizzle"), ("steady", "even rain"), ("heavy", "downpour"),
                  ("roof", "on a sheet metal roof"), ("leaves", "on trees and plants"), ("windy", "rain and wind"),
                  ("puddles", "dripping and puddles"), ("flood", "cloudburst (it roars)"), ("window", "on a window pane"), ("gutter", "rain and a gutter"),
                  ("inside", "heard from indoors"), ("hail", "hail"))
    THUNDER_KINDS = (("game", "the game's thunder"), ("both", "near and far"), ("near", "near (they crack)"), ("far", "far away (they roll)"),
                     ("dry", "dry cracks, right here"), ("roll", "very far, long rolls"), ("all", "of every kind"))

    RAIN_LOOKS = (("game", "the game's drop"), ("real", "real: long drops, as filmed"), ("fine", "fine lines"), ("heavy", "thick, several together"),
                  ("glass", "round drops (one sees them)"), ("mist", "a curtain of water"), ("hail", "hail (grains of ice)"))

    GAME_DROP = ("gota_lluvia.tex", 10.0, 5.0, 1500.0)        # vtShower's own: its picture, 10 cm wide, speed x 0.004 x 10 = 60 long, cm/s

    def _wx_game_rain(self) -> None:
        """The rain (or the storm) as the game makes it on Marbella: its drop, all of them, its splashes, its sounds at their volume."""
        self._wx_rpic, self._wx_amount, self._wx_splash, self._wx_stops = "game", 100, True, False
        self._wx_rsnd = self._wx_tsnd = "game"
        self._wx_rainvol = self._wx_thunder = 100

    # kind, name, % of the drops, sound, volume, splashes, picture, its size, how long, how fast it falls, wind
    RAIN_SETS = (("rain", "Drizzle", 35, "drizzle", 80, False, "fine", 1.8, 14, 900, 0), ("rain", "Rain", 75, "steady", 80, True, "real", 3.2, 13, 1500, 60),
                 ("rain", "Downpour", 100, "heavy", 100, True, "heavy", 7.0, 7, 1800, 150), ("rain", "Hail", 45, "hail", 100, True, "hail", 4.5, .2, 1600, 100),
                 ("storm", "Far storm", 60, "steady", 70, True, "real", 3.2, 13, 1500, 120), ("storm", "Strong storm", 100, "windy", 100, True, "heavy", 7.0, 8, 1800, 600),
                 ("storm", "Cloudburst", 100, "flood", 100, True, "mist", 24.0, 3, 1900, 850))

    def _wx_rain_set(self, k: int) -> None:
        kind, _label, self._wx_amount, snd, self._wx_rainvol, self._wx_splash, self._wx_rpic, self._wx_rsize, length, self._wx_rfall, self._wx_rwind = self.RAIN_SETS[k]
        self._wx_rsnd, self._wx_rlen = snd, float(length)
        if kind == "storm":
            self._wx_tsnd, self._wx_thunder = {"steady": ("roll", 70), "windy": ("both", 100), "flood": ("all", 100)}[snd]

    def _wx_rain_ui(self, kind: str, w: dict) -> None:
        if imgui.button(tr("The game's storm" if kind == "storm" else "The game's rain") + "##wxgame"):
            self._wx_game_rain()
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("As on the game's Marbella: its drop, its splashes and its sounds, all as the game brings them."))
        imgui.same_line()
        for k, (name, label, *_rest) in enumerate(self.RAIN_SETS):
            if name == kind:
                if imgui.button(tr(label) + f"##wxr{k}"):
                    self._wx_rain_set(k)
                imgui.same_line()
        imgui.new_line()
        self._wx_picture_ui("rain", "_wx_rpic", "_wx_rsize", self.RAIN_LOOKS, "picture of the drops", "_wx_rlen")
        if self._wx_rpic != "game":
            _, v = ui.drag_float("width of the drops (cm)##wxrz", float(self._wx_rsize), 0.05, 0.5, 60.0)
            self._wx_rsize = float(max(0.5, min(60.0, v)))
            _, v = ui.drag_float("how long they are drawn (times their width)##wxrl", float(self._wx_rlen), 0.1, 0.0, 40.0)
            self._wx_rlen = float(max(0.0, min(40.0, v)))
            _, v = imgui.slider_int(tr("how fast the drops fall (cm/s)") + "##wxrf", int(self._wx_rfall), 300, 3000)
            self._wx_rfall = int(v)
            self._wx_wind_ui("_wx_rwind", "_wx_rturn", 1500)
            self._wx_stops_ui("rain")
        else:
            imgui.text_disabled(tr("The game's own drop: straight down, its size fixed. With another picture: size, speed and wind."))
        _, v = imgui.slider_int(tr("how much it rains (% of the drops)") + "##wxamt", int(self._wx_amount), 10, 100)
        self._wx_amount = int(v)
        self._wx_splash_ui(w)
        names = [k for k, _l in self.RAIN_KINDS]
        _, i = ui.combo("sound of the rain##wxrs", names.index(self._wx_rsnd) if self._wx_rsnd in names else 0, [tr(x) for _k, x in self.RAIN_KINDS])
        self._wx_rsnd = names[i]
        _, v = imgui.slider_int(tr("rain volume %") + "##wx", int(self._wx_rainvol), 0, 100)
        self._wx_rainvol = int(v)
        self._wx_listen("wxrain", (self._wx_rsnd, self._wx_rainvol), self.state.rain_preview, bool(imgui.is_item_active()))
        if kind == "storm":
            names = [k for k, _l in self.THUNDER_KINDS]
            _, i = ui.combo("thunder##wxts", names.index(self._wx_tsnd) if self._wx_tsnd in names else 0, [tr(x) for _k, x in self.THUNDER_KINDS])
            self._wx_tsnd = names[i]
            _, v = imgui.slider_int(tr("thunder volume %") + "##wx", int(self._wx_thunder), 0, 100)
            self._wx_thunder = int(v)
            self._wx_listen("wxthunder", (self._wx_tsnd, self._wx_thunder), self.state.thunder_preview, bool(imgui.is_item_active()), False)
            if imgui.button("Storm look (cielo_war sky + dark fog)##wx"):
                self._try(self.state.storm_preset)
                self.rebake()
        imgui.text_wrapped(tr("The sounds go with the map's zip, for this map only: the game's own and the other maps stay as they are."))

    def _wx_bolts_ui(self, w: dict) -> None:
        """The storm's lightning that falls on the map (vtoy/lightning.py)."""
        _, self._wx_bolt = imgui.checkbox(tr("Lightning that falls on the map") + "##wxbolt", bool(self._wx_bolt))
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("Now and then a bolt strikes the floor under the open sky: a second of sparks on the spot, the bolt, its thunder and a "
                                 "burnt mark that smokes and fades. All the players see the same one. Under a roof nothing happens to anybody."))
        imgui.same_line()
        if imgui.button(tr("Try a bolt") + "##wxbolttry"):
            self._try(self.bolt_try)
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("One falls in front of the camera, with its sounds, as the game will draw it. Nothing of the map changes."))
        if not self._wx_bolt:
            return
        b = self._wx_bolts
        if not imgui.tree_node(tr("Options of the lightning") + "###wxboltfine"):
            return
        lo, hi = (int(round(x)) for x in b["every"])
        imgui.set_next_item_width(240)
        _, v = imgui.slider_int(tr("seconds between bolts, at least") + "##wxb0", lo, 3, 300)
        lo = int(v)
        hi = max(hi, lo)
        imgui.set_next_item_width(240)
        _, v = imgui.slider_int(tr("seconds between bolts, at most") + "##wxb1", hi, 3, 300)
        b["every"] = [lo, max(lo, int(v))]
        imgui.set_next_item_width(240)
        _, v = imgui.slider_int(tr("% that falls near somebody outdoors") + "##wxb2", int(b["near"]), 0, 100)
        b["near"] = int(v)
        imgui.set_next_item_width(240)
        _, v = imgui.slider_float(tr("none nearer than this to a start point (metres)") + "##wxb6", float(b["starts"]), 0.0, 30.0, "%.1f")
        b["starts"] = round(float(v), 1)
        imgui.set_next_item_width(240)
        _, v = imgui.slider_int(tr("seconds to the first one of the match") + "##wxb7", int(round(b["first"])), 1, 300)
        b["first"] = float(v)
        imgui.set_next_item_width(240)
        _, v = imgui.slider_float(tr("seconds of warning before it falls") + "##wxb8", float(b["warn"]), 0.2, 5.0, "%.1f")
        b["warn"] = round(float(v), 1)
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("The time there is to run away from the spot."))
        _, b["sparks"] = imgui.checkbox(tr("sparks on the spot where it will fall") + "##wxb11", bool(b["sparks"]))
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("Unticked: nothing is seen before it falls. Only its sound is heard, coming from the spot."))
        imgui.set_next_item_width(240)
        _, v = imgui.slider_int(tr("seconds the burnt mark stays") + "##wxb9", int(round(b["mark"])), 3, 300)
        b["mark"] = float(v)
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("It fades in its last 6 seconds. At most 8 marks are seen at the same time: with a new one, the oldest goes."))
        _, b["damage"] = imgui.checkbox(tr("it burns whoever it hits") + "##wxb3", bool(b["damage"]))
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("He dies burnt, as by the flamethrower. Nobody gets a point for it and none is taken off him. "
                                 "In Congelados (Freeze Tag) he is left in the ice. Unticked: only to be seen."))
        if b["damage"]:
            imgui.set_next_item_width(240)
            _, v = imgui.slider_float(tr("it kills up to (metres)") + "##wxb4", float(b["radius"]), 0.5, 10.0, "%.1f")
            b["radius"] = round(float(v), 1)
            if imgui.is_item_hovered():
                imgui.set_tooltip(tr("Whoever is this near dies at once."))
            imgui.set_next_item_width(240)
            _, v = imgui.slider_float(tr("it takes some life up to (metres)") + "##wxb5", float(max(b["hurt"], b["radius"])), 0.5, 20.0, "%.1f")
            b["hurt"] = round(float(max(v, b["radius"] + 0.1)), 1)
            imgui.set_next_item_width(240)
            _, v = imgui.slider_int(tr("life it takes off without killing, at most") + "##wxb10", int(b["most"]), 0, 99)
            b["most"] = int(v)
            if imgui.is_item_hovered():
                imgui.set_tooltip(tr("Right beside where it kills; the farther, the less. He burns for some 3 seconds and it goes little by little; it never takes the last point."))
        imgui.tree_pop()

    TORNADO_LOOKS = (("earth", "earth and dust (brown)"), ("gray", "cloud (grey)"), ("sand", "sand"), ("water", "water"), ("snow", "snow"))
    TORNADO_TIPS = ("3 m wide. It draws whoever is nearer than 3 m, lifts him a little and drops him near. The fall does no harm.",
                    "5 m wide. It draws from 5 m, lifts to some 4 m and throws some 10 m away. The fall does hardly any harm.",
                    "8 m wide. It draws from 8 m, takes him round several times up to 8 m high and throws him far. The fall takes off some 40 of life.",
                    "12 m wide. It draws from 12 m, lifts to some 13 m. The fall takes off half the life or more: it kills whoever was hurt.",
                    "18 m wide. It draws from 20 m, takes him across the map from more than 15 m high. The fall nearly always kills.")

    def _wx_tornado_ui(self) -> None:
        """A tornado now and then, with any weather or with none (vtoy/lightning.py, TORNADO)."""
        from .. import lightning
        if self._wx_twist is None:
            self._wx_twist = lightning.full({"tornado": {}})["tornado"]
        t = self._wx_twist
        imgui.separator()
        _, self._wx_tw = imgui.checkbox(tr("Tornado") + "##wxtw", bool(self._wx_tw))
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("With any weather or with none. It goes about the part of the map that is played, the same one for all the players. Whoever is "
                                 "near is drawn to it, lifted, taken round and thrown somewhere else. Under a roof it catches nobody. The bots too are lifted and thrown."))
        imgui.same_line()
        if imgui.button(tr("Try a tornado") + "##wxtwtry"):
            self._try(self.tornado_try)
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("One in front of the camera, with its sound, as the game will draw it (there it goes about the map): one of the strengths and pictures ticked. Nothing of the map changes."))
        if getattr(self, "_twist", None):
            imgui.same_line()
            if imgui.button(tr("Stop") + "##wxtwstop"):
                self.tornado_stop()
        if not self._wx_tw:
            return
        if not imgui.tree_node(tr("Options of the tornado") + "###wxtwfine"):
            return
        imgui.text(tr("Strength:"))
        for f in range(1, 6):
            imgui.same_line()
            ch, on = imgui.checkbox("F" + str(f) + f"##wxtwf{f}", f in t["force"])
            if imgui.is_item_hovered():
                imgui.set_tooltip(tr(self.TORNADO_TIPS[f - 1]))
            if ch and (on or len(t["force"]) > 1):           # (one at least)
                t["force"] = sorted(set(t["force"]) | {f}) if on else [x for x in t["force"] if x != f]
        imgui.same_line()
        if imgui.button(tr("any, by chance") + "##wxtwany"):
            t["force"] = [1, 2, 3, 4, 5]
        imgui.set_next_item_width(240)
        _, v = imgui.slider_int(tr("% of being the giant one (three times the F5)") + "##wxtw8", int(t["giant"]), 0, 100)
        t["giant"] = int(v)
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("Each one that is born has this chance of being the giant one instead of the strengths ticked. 54 m wide: it draws from 40 m, lifts "
                                 "more than 25 m high and the fall kills. On a small map it may find no room: then an ordinary one comes."))
        imgui.same_line()
        if imgui.button(tr("Try the giant one") + "##wxtwbig"):
            self._try(self.tornado_try, True)
        imgui.text(tr("Picture:"))
        for k, label in self.TORNADO_LOOKS:
            imgui.same_line()
            ch, on = imgui.checkbox(tr(label) + "##wxtwl" + k, k in t["looks"])
            if ch and (on or len(t["looks"]) > 1):
                t["looks"] = [x for x in lightning.LOOKS if (x in t["looks"] or x == k) and (on or x != k)]
        if len(t["force"]) > 1 or len(t["looks"]) > 1:
            imgui.text_disabled(tr("Several ticked: each time one of them, by chance, the same for all the players."))
        two, three = t["more"]
        imgui.text(tr("At the same time:"))
        imgui.set_next_item_width(240)
        _, v = imgui.slider_int(tr("% of the times two come together") + "##wxtw6", two, 0, 100)
        two, three = (int(v), min(three, 100 - int(v))) if int(v) != two else (two, three)
        imgui.set_next_item_width(240)
        _, v = imgui.slider_int(tr("% of the times three come together") + "##wxtw7", three, 0, 100)
        two, three = (min(two, 100 - int(v)), int(v)) if int(v) != three else (two, three)
        t["more"] = [two, three]
        imgui.set_next_item_width(240)
        _, v = imgui.slider_int(tr("% of the times two that are together meet and become a stronger one") + "##wxtw9", int(t["merge"]), 0, 100)
        t["merge"] = int(v)
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("Only when two or three come at the same time. The stronger one takes the other one in and grows to the next strength: two F2, or an F2 and an F1, "
                                 "make an F3; with an F5 the giant one is made. Whoever goes round in the weaker one goes on in the other. At 0 they never cross."))
        imgui.same_line()
        if imgui.button(tr("Try two that meet") + "##wxtwmeet"):
            self._try(self.tornado_try, False, True)
        if t["merge"] and not two + three:
            imgui.text_disabled(tr("Only one comes each time: raise the chances of two or three for them to meet."))
        imgui.text_disabled(tr("Each time, by chance: one {0} %, two {1} %, three {2} %. Each one has its own strength, picture and way.")
                            .replace("{0}", str(100 - two - three)).replace("{1}", str(two)).replace("{2}", str(three)))
        lo, hi = (int(round(x)) for x in t["every"])
        ch, on = imgui.checkbox(tr("there is always one") + "##wxtw0", hi <= 0)
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("As one goes, the next one is born somewhere else. Unticked: it comes now and then."))
        if ch:
            lo, hi = (0, 0) if on else (120, 180)
        if hi > 0:
            imgui.set_next_item_width(240)
            _, v = imgui.slider_int(tr("seconds without a tornado, at least") + "##wxtw1", max(5, lo), 5, 900)
            lo = int(v)
            hi = max(hi, lo)
            imgui.set_next_item_width(240)
            _, v = imgui.slider_int(tr("seconds without a tornado, at most") + "##wxtw2", hi, 5, 900)
            hi = max(lo, int(v))
        t["every"] = [float(lo), float(hi)]
        imgui.set_next_item_width(240)
        _, v = imgui.slider_int(tr("seconds to the first one of the match") + "##wxtw3", int(round(t["first"])), 1, 600)
        t["first"] = float(v)
        imgui.set_next_item_width(240)
        _, v = imgui.slider_int(tr("seconds it lasts") + "##wxtw4", int(round(t["lasts"])), 12, 300)
        t["lasts"] = float(v)
        _, t["fall"] = imgui.checkbox(tr("the fall takes life off, by its height") + "##wxtw5", bool(t["fall"]))
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("Unticked: it takes him somewhere else and he lands unharmed, whatever the strength."))
        ch, on = imgui.checkbox(tr("a siren before it comes") + "##wxtws", t["siren"] > 0)
        if ch:
            t["siren"] = 8 if on else 0
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("The town's siren is heard all over the map some seconds before, so that there is time to get under a roof. When several come together it sounds once."))
        if t["siren"]:
            imgui.set_next_item_width(240)
            _, v = imgui.slider_int(tr("seconds before the tornado") + "##wxtws2", int(t["siren"]), 3, 30)
            t["siren"] = int(v)
            self._wx_listen("wxsiren", (0,), lambda _n: lightning._assets("sounds", lightning.SIREN + ".ogg"), False, False)
        imgui.tree_pop()

    def tornado_try(self, giant: bool = False, meet: bool = False) -> str:
        """Tornados in front of the camera of the 3D view, for 20 seconds: as many, as strong and as they look by the chances chosen.  ``giant``: that one, alone;
        ``meet``: two that go to each other and become one."""
        import random
        import time
        from .. import lightning, tornadoview
        t = self._wx_twist
        r = random.randrange(100)
        n = 1 if giant else 2 if meet else 3 if r < t["more"][1] else 2 if r < sum(t["more"]) else 1
        out = []
        for i in range(n):
            force, look = random.choice(t["force"]), random.choice(t["looks"])
            if giant or random.randrange(100) < t["giant"]:
                force = lightning.GIANT
            near = {1: 900, 2: 1400, 3: 2200, 4: 3200, 5: 4500, lightning.GIANT: 8500}[force]
            side = (0.0,) if n == 1 else (-0.8, 0.8) if meet else (-0.45, 0.45) if n == 2 else (0.0, -0.6, 0.6)
            try:
                out.append(self._in_front([near, near * 3 // 4, near * 5 // 4, near // 2, near * 2],
                                          lambda x, z, height: tornadoview.Tornado(x, z, height, force, look, 20.0, True), side[i]))
            except ValueError:                               # (no floor on that side)
                if i == n - 1 and not out:
                    raise
        meets = 0
        if meet:
            if len(out) < 2:
                raise ValueError(tr("there is no room for two in front of the camera"))
            a, b = sorted(out, key=lambda o: -o.force)
            half = tuple((p + q) / 2 for p, q in zip(a.a, b.a))
            a.goes, b.goes = (half, 3000, 8000), (half, 3000, 8000)
            near = (a.l0[0] + b.l0[0] + 8) * 100
            meets = next((k for k in range(3500, 8001, 50) if np.hypot(*np.subtract(a.place(k), b.place(k))) < near), 8000)
        self._twist = [out, time.time(), False, meets]
        return ""

    def tornado_stop(self) -> None:
        self._twist = None
        if getattr(self, "snd_name", "") == "tornado":
            self.audio.stop()
            self.snd_name = ""

    def _twist_draw(self, cam, right, up) -> None:
        import time
        from .. import lightning
        some, t0, said, meets = self._twist
        t = int((time.time() - t0) * 1000)
        if meets and t >= meets:                             # (the first one, not the weaker)
            a, b = sorted(some, key=lambda o: -o.force)
            a.goes, a.a, a.stay = None, a.place(meets), True
            b.goes, b.a = None, b.place(meets)
            a.take_in(b, meets)
            self._twist[2:] = said, meets = False, 0
        some = [one for one in some if not one.over(t)]
        if not some:
            self.tornado_stop()
            return
        if not said:
            self._twist[2] = True
            self.snd_name = "tornado"
            self.audio.play(lightning._assets("sounds", lightning.TORNADO_SOUNDS[max(one.force for one in some) - 1] + ".ogg"), loop=True)
        F = np.array([1.0, 1.0, -1.0])
        c = np.asarray(cam, float) * F
        for one in sorted(some, key=lambda o: -float(np.hypot(o.place(t)[0] - c[0], o.place(t)[1] - c[2]))):      # the farthest first
            tex = self._wx_texture(one.texture)
            for q in one.frame(t, c, np.asarray(right) * F, np.asarray(up) * F):
                q[..., 2] *= -1
                self.gl.draw_quads(tex, q)

    def bolt_try(self) -> str:
        """A bolt in front of the camera of the 3D view."""
        import time
        from .. import boltview
        b = self._wx_bolts or {}
        self._bolt = [self._in_front((1400, 1000, 1900, 700, 2600, 400, 3500, 5000), lambda x, z, height: boltview.Bolt(
            x, z, height, float(b.get("warn", 1.0)), min(20.0, float(b.get("mark", 40.0))), bool(b.get("sparks", True)))), time.time(), 0]
        return ""

    def _in_front(self, how_far, make, side: float = 0.0):
        """What ``make``(x, z, height) makes on the floor in front of the camera, the first of ``how_far`` (cm) where one sees it;
        ``side``: to the right (or to the left, below 0) of there, as many times as far."""
        from .. import boltview
        st = self.state
        hm = st.heightmap_seen() if st.scene is not None else None
        if hm is None:
            raise ValueError(tr("open a map first"))
        F = np.array([1.0, 1.0, -1.0])
        cam = np.asarray(st.camera.pos, float) * F
        view = getattr(self.gl, "_view", None)
        ahead = -np.asarray(view[2, :3], float) * F if view is not None else np.array([0.0, 0.0, 1.0])
        way = ahead * [1, 0, 1]
        n = float(np.linalg.norm(way))
        way = way / n if n > 0.05 else np.array([0.0, 0.0, 1.0])
        height = boltview.top_of(hm.triangles())
        first = None
        for far in how_far:                                  # on the floor one sees, better than on a roof or far below
            p = cam + (way + np.array([way[2], 0.0, -way[0]]) * side) * far
            y = height(p[0], p[2])
            if y is None:
                continue
            one = make(p[0], p[2], height)
            first = first or one
            if -4000 < y - cam[1] < 50:
                first = one
                break
        if first is None:
            raise ValueError(tr("there is no floor in front of the camera: look at the map from inside"))
        return first

    def _bolt_draw(self, cam, right, up) -> None:
        import time
        from .. import lightning
        bolt, t0, said = self._bolt
        t = int((time.time() - t0) * 1000)
        if bolt.over(t):
            self._bolt = None
            return
        F = np.array([1.0, 1.0, -1.0])
        c = np.asarray(cam, float) * F
        thunder = bolt.warn + float(np.hypot(bolt.x - c[0], bolt.z - c[2])) / 34.0
        if said == 0 or said == 1 and t >= thunder:
            self._bolt[2] += 1
            self.snd_name = ""
            self.audio.play(lightning._assets("sounds", lightning.SOUNDS[said] + ".ogg"), loop=False)
        tex = self._wx_texture(lightning.TEXTURE)
        view = self.gl._view
        for kind, q in bolt.frame(t, c, np.asarray(right) * F, np.asarray(up) * F, -np.asarray(view[2, :3], float) * F):
            q = q.copy()
            q[..., 2] *= -1
            self.gl.draw_quads(tex, q, kind != "over", kind == "flash")

    SNOW_KINDS = (("real", "real: loose flakes"), ("big", "real: big wet flakes"), ("fine", "real: fine, like powder"),
                  ("soft", "real: out of focus, as filmed"), ("crystals", "drawn crystals (HD)"))

    # name, how fast it falls, wind, sound, % of the flakes, picture, its size
    SNOW_SETS = (("Light snow", 80, 0, "breeze", 50, "fine", 6.0), ("Snowfall", 120, 60, "snow", 80, "real", 8.0), ("Big flakes", 90, 20, "hush", 80, "big", 11.0),
                 ("Moderate snow", 300, 90, "snow", 100, "real", 8.0), ("Blizzard", 600, 1300, "blizzard", 100, "soft", 6.0))

    def _wx_snow_set(self, k: int) -> None:
        _label, self._wx_ssp, self._wx_swind, self._wx_ssnd, self._wx_amount, self._wx_pic, self._wx_size = self.SNOW_SETS[k]
        self._wx_splash = False

    def _wx_snow_ui(self, kind: str, w: dict) -> None:
        st = self.state
        for k, one in enumerate(self.SNOW_SETS):
            if k:
                imgui.same_line()
            if imgui.button(tr(one[0]) + f"##wxp{k}"):
                self._wx_snow_set(k)
        self._wx_picture_ui("snow", "_wx_pic", "_wx_size", self.SNOW_KINDS, "picture of the snow")
        _, v = ui.drag_float("size of the flakes (cm)##wxsz", float(self._wx_size), 0.1, 2.0, 30.0)
        self._wx_size = float(max(2.0, min(30.0, v)))
        _, v = imgui.slider_int(tr("how much it snows (% of the flakes)") + "##wxamt", int(self._wx_amount), 10, 100)
        self._wx_amount = int(v)
        _, v = imgui.slider_int(tr("how fast the flakes fall (cm/s)") + "##wxsp", int(self._wx_ssp), 20, 1500)
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("80 light snow, 300 moderate, 600 and up a blizzard."))
        self._wx_ssp = int(v)
        self._wx_wind_ui("_wx_swind", "_wx_sturn", 1500)
        self._wx_stops_ui("snow")
        self._wx_splash_ui(w)
        self.snow_sound_ui()
        imgui.text_disabled(tr("The wind sounds are made by the editor and go with the map's zip (hqwavs/, lqwavs/)."))

    SAND_LOOKS = (("earth", "earth (brown)"), ("desert", "desert sand"), ("red", "reddish soil"), ("dust", "pale dust, few grains"), ("straw", "dust with straws and dry leaves"),
                  ("ash", "ash and soot"))
    SAND_WINDS = (("none", "no sound"), ("wind", "wind full of sand"), ("waves", "gusts of sand that come and go"), ("grains", "grains that tap and hiss"),
                  ("storm", "strong sandstorm (it roars)"), ("howl", "it howls between the houses"), ("dunes", "soft, over the dunes"),
                  ("canyon", "canyon (wide and hollow)"), ("street", "empty town (shutters, signs, sheet metal)"))

    # name, picture, wind, fall, % of sand, dust, sound, volume, metres one sees
    SAND_SETS = (("Blowing dust", "dust", 350, 25, 45, 0.30, "dunes", 80, 120), ("Wind with earth", "earth", 750, 40, 70, 0.45, "wind", 80, 80),
                 ("Empty town", "straw", 600, 45, 55, 0.35, "street", 90, 100), ("Sandstorm", "desert", 1200, 40, 100, 0.65, "waves", 100, 45),
                 ("Strong sandstorm", "earth", 1900, 50, 100, 0.90, "storm", 100, 25))

    def _wx_sand_set(self, k: int) -> None:
        from ..weatherlooks import PICTURES
        _label, self._wx_apic, self._wx_awind, self._wx_afall, self._wx_amount, self._wx_adust, self._wx_asnd, self._wx_avol, self._wx_haze = self.SAND_SETS[k]
        self._wx_asize, self._wx_alen, self._wx_splash = *PICTURES["sand"][self._wx_apic][2:], False

    def _wx_sand_ui(self, kind: str, w: dict) -> None:
        """The sandstorm: earth or sand that crosses from one side, its clouds of dust, its sound and its haze."""
        st = self.state
        for k, one in enumerate(self.SAND_SETS):
            if k not in (0, 3):
                imgui.same_line()
            if imgui.button(tr(one[0]) + f"##wxa{k}"):
                self._wx_sand_set(k)
        self._wx_picture_ui("sand", "_wx_apic", "_wx_asize", self.SAND_LOOKS, "picture of the sand", "_wx_alen")
        self._wx_wind_ui("_wx_awind", "_wx_aturn", 3000, "how fast it crosses (cm/s, from one side to the other)")
        _, v = imgui.slider_int(tr("how much it falls as it goes (cm/s)") + "##wxaf", int(self._wx_afall), 0, 400)
        self._wx_afall = int(v)
        _, v = imgui.slider_int(tr("how much sand (%)") + "##wxamt", int(self._wx_amount), 10, 100)
        self._wx_amount = int(v)
        _, v = imgui.slider_int(tr("how thick the clouds of dust are (%)") + "##wxad", int(round(self._wx_adust * 100)), 0, 100)
        self._wx_adust = v / 100.0
        _, v = ui.drag_float("size of the handfuls of sand (cm)##wxaz", float(self._wx_asize), 0.2, 5.0, 90.0)
        self._wx_asize = float(max(5.0, min(90.0, v)))
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("The clouds of dust are 9 times as big."))
        self._wx_stops_ui("sand")
        self._wx_splash_ui(w)
        kinds = [k for k, _l in self.SAND_WINDS]
        _, k = ui.combo("sound of the sandstorm##wxas", kinds.index(self._wx_asnd) if self._wx_asnd in kinds else 0, [tr(x) for _k, x in self.SAND_WINDS])
        self._wx_asnd = kinds[k]
        if k:
            _, v = imgui.slider_int(tr("volume of the sandstorm %") + "##wxav", int(self._wx_avol), 5, 100)
            self._wx_avol = int(v)
            self._wx_listen("wxsand", (self._wx_asnd, self._wx_avol), st.sand_preview, bool(imgui.is_item_active()))
        elif getattr(self, "snd_name", "") == "wxsand":
            self.audio.stop()
            self.snd_name = ""
        imgui.separator()
        _, v = imgui.slider_int(tr("haze: one sees this far (metres)") + "##wxah", int(self._wx_haze), 10, 200)
        self._wx_haze = int(v)
        if imgui.button("Put the haze on this map (its fog)##wx"):
            self._try(st.sand_haze, self._wx_apic, float(self._wx_haze))
            self.rebake()
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("The map's fog in the colour of the sand: what is far away fades into the dust. It is the scene's fog: Undo or Sky and fog change it back."))
        imgui.text_disabled(tr("It crosses from one side, not from the sky, and none is seen under a roof. Its sound and picture go with the map's zip."))

    def _wx_wind_ui(self, wind: str, turn: str, most: int, label: str = "wind (sideways, cm/s; 0 = straight down)") -> None:
        _, v = imgui.slider_int(tr(label) + "##" + wind, int(getattr(self, wind)), 0, most)
        setattr(self, wind, int(v))
        if v:
            _, v = imgui.slider_int(tr("side it comes from (degrees)") + "##" + turn, int(getattr(self, turn)), 0, 355)
            setattr(self, turn, int(v))

    def _wx_stops_ui(self, kind: str) -> None:
        _, self._wx_stops = imgui.checkbox(tr("it stops now and then (unticked: it never stops)") + "##wxstp", bool(self._wx_stops))
        if self._wx_stops:
            _, v = imgui.slider_int(tr({"snow": "seconds it snows", "sand": "seconds it blows"}.get(kind, "seconds it rains")) + "##wxon", int(self._wx_on), 10, 600)
            self._wx_on = int(v)
            _, v = imgui.slider_int(tr("seconds without snow" if kind == "snow" else "seconds it stops") + "##wxoff", int(self._wx_off), 5, 600)
            self._wx_off = int(v)
            imgui.text_disabled(tr("It comes and goes little by little (4 s), the wind with it."))

    def _wx_picture_ui(self, kind: str, at: str, size: str, looks: tuple, label: str, length: str = "") -> None:
        """Which picture (the editor's or one's own), seen here at once; choosing it writes nothing: Apply does."""
        from .. import weatherlooks as wl
        st = self.state
        names, own = [k for k, _l in looks], st.own_snow_pictures(kind)
        cur = getattr(self, at)
        if cur not in names and cur not in own:
            own.append(cur)
        every = names + own
        ch, i = ui.combo(f"{label}##{at}", every.index(cur), [tr(x) for _k, x in looks] + [tr("mine: {0}").replace("{0}", x[len(wl.OWN[kind]):-4]) for x in own])
        cur = every[i]
        setattr(self, at, cur)
        if ch and cur in wl.PICTURES[kind]:
            setattr(self, size, wl.PICTURES[kind][cur][2])
            if length:
                setattr(self, length, wl.PICTURES[kind][cur][3])
        name = self.GAME_DROP[0] if cur == "game" else wl.PICTURES[kind].get(cur, (cur,))[0]
        if cur != "game" or st.fs.find("texs/" + name):
            self._wx_picture(kind, name)
        if imgui.button(tr("My own picture...") + "##wxown" + kind):
            from .editor import pick_file
            p = pick_file("Picture of the snow, the drop or the sand", [("Pictures", "*.png *.jpg *.jpeg *.bmp *.tga *.dds *.tex"), (tr("All files"), "*.*")])
            if p:
                self._wx_own(p, kind)
        self.tex_pick_button("wx" + kind, lambda p, k=kind: self._wx_own(p, k))
        imgui.same_line()
        _, self._wx_four = imgui.checkbox(tr("it has 4 pictures (2 x 2)") + "##wxfour" + kind, bool(getattr(self, "_wx_four", False)))
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr({"rain": "A drop as one sees it fall, on a transparent background. With 4: the lower end of each drop up.",
                                  "sand": "A cloud of dust, on a transparent background: its grains are made in its colour. With 4: two clouds above, two handfuls of "
                                          "grains below."}.get(kind, "White on a transparent background is best; without transparency the background is taken off by itself.")))

    def _wx_own(self, src: str, kind: str = "snow") -> None:
        name = self._try(self.state.own_snow_picture, src, bool(getattr(self, "_wx_four", False)), kind)
        if name:
            self.gl.forget_texture(name)                    # (made again from another picture of the same name)
            made = self.__dict__.setdefault("_wx_texs", {})
            self.gl.delete_later([made.pop(k) for k in [k for k in made if k[0] == name]])
            self._wx_shown = ("", getattr(self, "_wx_shown", ("", 0))[1])
            setattr(self, {"snow": "_wx_pic", "rain": "_wx_rpic", "sand": "_wx_apic"}[kind], name)

    def _wx_picture(self, kind: str, name: str) -> None:
        """The picture chosen, over grey (a drop's the way it is seen falling)."""
        from ..tex import Texture
        from .editor import image
        if getattr(self, "_wx_shown", ("",))[0] != name:
            old = getattr(self, "_wx_shown", ("", 0))[1]
            self._wx_shown = (name, 0)
            if old:
                self.gl.delete_later([old])
            try:
                a = np.asarray(Texture.load(self.state.weather_picture_file(name)).decode(), np.float32)
                if name == self.GAME_DROP[0]:                 # (32 x 32, hardly there: larger and stronger, to be seen here)
                    from PIL import Image
                    a = np.array(Image.fromarray(a.astype(np.uint8), "RGBA").resize((256, 256), Image.BICUBIC), np.float32)
                    a[..., 3] *= 255.0 / max(1.0, float(a[..., 3].max()))
                else:
                    a = a[::2, ::2]
                if kind == "rain":
                    a = a[::-1]
                al = a[..., 3:] / 255.0
                rgba = np.dstack([a[..., :3] * al + np.array([62.0, 70.0, 84.0]) * (1 - al), np.full(a.shape[:2], 255.0)]).astype(np.uint8)
                self._wx_shown = (name, self.gl.upload_rgba(np.ascontiguousarray(rgba)))
            except Exception as e:
                self.log(f"{name}: {e}")
        if self._wx_shown[1]:
            image(self._wx_shown[1], 160 * self.ui_scale())

    def sec_bombs(self) -> None:
        """Destroy the target with two bomb sites."""
        st = self.state
        if not self._header("Destroy the target: bomb sites and the bomb", False):
            return
        zones = [r for r in st.scene.modules if r.clean_name.lower() == "mp_bombzone"]
        okey = (st.scene_name, str(st.scene.main_module_name))
        if getattr(self, "_do_old_key", None) != okey:
            self._do_old_key = okey
            try:
                self._do_old = st.do_dll_outdated()
            except Exception:
                self._do_old = []
        if self._do_old:
            imgui.text_colored(_V4(1.0, 0.85, 0.2, 1), tr("This map's DLL was made by an older editor: {0}.")
                               .replace("{0}", "; ".join(tr(x) for x in self._do_old)))
            if imgui.button("Update the map's DLL##doold"):
                self._try(st.update_do_dll)
                self._do_old_key = self._bz_key = self._bomb_key = None
        imgui.text(tr("Bomb zones: {0}").replace("{0}", ", ".join(str(r.object_name).rstrip("\0") for r in zones) or "-"))
        zkey = (st.scene_name, str(st.scene.main_module_name), len(zones))
        if getattr(self, "_bz_key", None) != zkey:
            self._bz_key = zkey
            try:
                self._bz_rule = st.bomb_zone_rules()
            except Exception:
                self._bz_rule = None
            if self._bz_rule is not None:
                self._bz_all = bool(self._bz_rule[1])
                self._bz_hud = bool(self._bz_rule[2]) if len(self._bz_rule) > 2 else True
                self._bz_radar = bool(self._bz_rule[3]) if len(self._bz_rule) > 3 else True
        rule = self._bz_rule
        if rule is None:
            imgui.text_disabled("Now: the game's DLL - only the zone called 'bombZone' ends the round.")
        else:
            imgui.text(tr("Now: {0}").replace("{0}", tr("ALL must be blown up: {0}") if rule[1] else tr("any one wins: {0}"))
                       .replace("{0}", ", ".join(["bombZone"] + list(rule[0])))
                       + (tr(" (on the HUD)") if len(rule) > 2 and rule[2] else "")
                       + (tr(" (minimap: the nearest)") if len(rule) > 3 and rule[3] else ""))
        imgui.text_disabled("The game's DO mode only ends the round when the zone called 'bombZone' blows up. With a copy "
                            "of its DLL made here, the other zones (bombZone_B, _C...) count too.")
        if imgui.button("Another bomb zone here (copy of bombZone)##bz"):
            def go():
                first = next((r for r in zones if str(r.object_name).rstrip("\0").lower() == "bombzone"), None)
                if first is None:
                    raise ValueError("there is no bomb zone called 'bombZone' to copy")
                import struct as _s

                def site(r):
                    n = _s.unpack_from("<I", r.parsed.tail, 0)[0]
                    rad = _s.unpack_from("<f", r.parsed.tail, 4 + n + 64)[0] if len(r.parsed.tail) >= 4 + n + 68 else 300.0
                    return np.asarray(r.parsed.transform, np.float64)[3, :3], rad
                order = [first] + [r for r in zones if r is not first and r.parsed is not None]
                sites = [site(r) for r in order]
                sites.append((np.asarray(self.here_point(False), np.float64), sites[0][1]))
                return st.add_bomb_sites(sites, all_sites=bool(getattr(self, "_bz_all", False)),
                                         hud=bool(getattr(self, "_bz_hud", True)),
                                         radar=bool(getattr(self, "_bz_radar", True)))
            self._try(go)
            self._bz_key = None
        _, self._bz_all = ui.checkbox("to win, blow up ALL the bomb zones before the time runs out##bz",
                                      bool(getattr(self, "_bz_all", False)))
        imgui.text_wrapped(tr("Unticked (like the game): the attackers win when any zone blows up. Ticked: a zone that "
                              "blows up does not end the round; the attackers win when the last one blows up, and if "
                              "the clock runs out first, the defenders win. A planted bomb is used up, so the scene gets "
                              "one bomb to pick up per zone (copies of the first one, at the same place)."))
        _, self._bz_hud = ui.checkbox("show the bomb zones on the HUD (icons, like mp_do_plaza)##bz",
                                      bool(getattr(self, "_bz_hud", True)))
        imgui.text_wrapped(tr("One icon per zone at the top right of the screen; it changes to the destroyed one when "
                              "its zone blows up (the icons of mp_do_plaza's objectives)."))
        _, self._bz_radar = ui.checkbox("the minimap points at the nearest bomb zone still standing##bz",
                                        bool(getattr(self, "_bz_radar", True)))
        imgui.text_wrapped(tr("The game's minimap always points at 'bombZone'. Ticked: at the zone nearest to you that "
                              "has not blown up yet, changing as you move or as zones blow up."))
        if imgui.button("Make the DLL that counts all the zones##bz"):
            self._try(st.make_bomb_zones_dll, None, bool(self._bz_all), "", bool(self._bz_hud), bool(self._bz_radar))
            self._bz_key = None
        imgui.separator()
        imgui.text_disabled("Rain / storm on this map: Gameplay > Weather (it keeps the bomb zones and the bomb time).")
        imgui.separator()
        imgui.text("The bomb")
        key = (st.scene_name, str(st.scene.main_module_name),
               tuple(str(r.module_name) for r in st.scene.modules if r.clean_name.lower() == "mp_bomba"))
        if getattr(self, "_bomb_key", None) != key:
            self._bomb_key = key
            try:
                self._bomb = st.bomb_settings()
            except Exception:
                self._bomb = {"bombs": [], "fuse": None, "overtime": False, "can_overtime": False}
            self._bomb_secs = float(self._bomb["fuse"] or 20.0)
            self._bomb_ot = bool(self._bomb["overtime"])
        bs = self._bomb
        if not bs["bombs"]:
            imgui.text_disabled("This scene has no bomb (mp_Bomba).")
            return
        imgui.text(tr("Now: it explodes {0} s after it is planted; at 0:00 {1}.")
                   .replace("{0}", f"{bs['fuse']:g}" if bs["fuse"] is not None else "?")
                   .replace("{1}", tr("the round waits for it") if bs["overtime"] else tr("the round ends")))
        _, self._bomb_secs = ui.drag_float("seconds from planting to the explosion (game: 20)##bomb", float(self._bomb_secs),
                                           1.0, 5.0, 600.0)
        if bs["can_overtime"]:
            _, self._bomb_ot = ui.checkbox("at 0:00 wait for a planted bomb: the clock shows its seconds##bomb",
                                           bool(self._bomb_ot))
        imgui.text_wrapped(tr("In the game the bomb's time is not added to the round's clock: if the clock reaches 0:00 "
                              "with the bomb planted, the round ends at once and the defenders win, even if the bomb "
                              "had a second left. With the box ticked the round goes on until the bomb explodes "
                              "(attackers win) or is defused and the clock runs out (defenders win), like in CS."))
        if imgui.button("Apply to this map##bomb"):
            self._try(st.make_bomb_dll, float(self._bomb_secs), bool(self._bomb_ot))
            self._bomb_key = None

    def _wad_list_ui(self, b) -> None:
        """The texture packs (.wad) of the importer: a list (add several at once, a whole folder, take one out), and how many
        of the map's textures each one has."""
        import os as _os
        st = self.state
        wads = [w for w in b["wads"].split(";") if w.strip()]
        imgui.text(tr("Texture packs (.wad): {0}").replace("{0}", str(len(wads))))
        need = [n.lower() for n in ((b.get("rep") or {}).get("names") or [r[0] for r in (b.get("rows") or [])])]
        key = (tuple(wads), tuple(need))
        if getattr(self, "_wad_info_key", None) != key:           # what each .wad has (read once per change)
            self._wad_info_key = key
            info = {}
            from .. import wad as _wad
            for w in wads:
                if _os.path.isdir(w) or w.lower().endswith(".vpk"):     # CS: Source materials (vbsp.MaterialPool)
                    info[w] = (0, 0, "")
                    continue
                try:
                    names = set(_wad.read_wad(w))
                    info[w] = (len(names), sum(1 for n in need if n in names), "")
                except Exception as e:
                    info[w] = (0, 0, str(e))
            self._wad_info = info
            found = set()
            for w in wads:
                try:
                    found |= {n for n in need if n in set(_wad.read_wad(w))}
                except Exception:
                    pass
            self._wad_found = len(found)
        drop = None
        for k, w in enumerate(wads):
            imgui.push_id(9500 + k)
            if imgui.small_button("x"):
                drop = k
            imgui.same_line()
            n, hits, err = self._wad_info.get(w, (0, 0, ""))
            if err:
                imgui.text_colored(_V4(1.0, 0.4, 0.3, 1), f"{_os.path.basename(w)}: {err}")
            elif _os.path.isdir(w) or w.lower().endswith(".vpk"):
                imgui.text(tr("{0}: materials of Counter-Strike: Source").replace("{0}", _os.path.basename(w.rstrip("/\\")) or w))
            else:
                imgui.text(tr("{0}: {1} textures, {2} of this map").replace("{0}", _os.path.basename(w))
                           .replace("{1}", str(n)).replace("{2}", str(hits)))
            imgui.pop_id()
        if drop is not None:
            del wads[drop]
            b["wads"] = ";".join(wads)
        if need and wads:
            imgui.text_disabled(tr("{0} of the {1} textures of the map are in these packs")
                                .replace("{0}", str(self._wad_found)).replace("{1}", str(len(need))))
        add = []
        if imgui.button("Add .wad (several at once)...##bsp"):
            from .editor import pick_files
            add = pick_files("Half-Life texture packs", [("WAD", "*.wad"), (tr("All files"), "*.*")])
        imgui.same_line()
        if imgui.button("Add every .wad of a folder...##bsp"):
            from .editor import pick_folder
            d = pick_folder("Folder with .wad files (e.g. cstrike or valve)")
            if d:
                try:
                    add = sorted(_os.path.join(d, f) for f in _os.listdir(d) if f.lower().endswith(".wad"))
                except OSError:
                    add = []
        if imgui.button("Add Counter-Strike: Source .vpk...##bsp"):
            from .editor import pick_files
            add = pick_files("Valve packs (cstrike_pak_dir.vpk, hl2_textures_dir.vpk ...)", [("VPK", "*_dir.vpk"), (tr("All files"), "*.*")])
        imgui.same_line()
        if imgui.button("Add a CS: Source folder...##bsp"):
            from .editor import pick_folder
            d = pick_folder("Folder with a 'materials' folder (e.g. cstrike)")
            if d:
                add = [d]
        imgui.text_disabled("Counter-Strike: Source maps (.bsp VBSP) also take their materials from the map itself, the "
                            "cstrike folder over its maps folder and the .vpk files there - nothing to add when the map "
                            "is in the game's maps folder.")
        if wads:
            imgui.same_line()
            if imgui.button("Clear##bspwads"):
                wads = []
                b["wads"] = ""
        if add:
            low = {w.lower() for w in wads}
            wads += [w for w in add if w.lower() not in low]
            b["wads"] = ";".join(wads)
        if b["wads"] != b.get("_saved_wads"):                 # remembered for the next time (both panels)
            b["_saved_wads"] = b["wads"]
            try:
                from .. import settings as _settings
                if _settings.get("cs_wads", "") != b["wads"]:
                    _settings.set("cs_wads", b["wads"])
            except Exception:
                pass
        imgui.text_disabled("When two packs have a texture with the same name, the first one in the list is used.")

    def sec_shapes(self) -> None:
        from .. import shapes
        st = self.state
        if not self._header("Shapes (box, cylinder, ramp, stairs ... or by points)", False):
            return
        p = self.shp
        ch, i = ui.combo("shape##shp", p["kind"], [tr(n) for _k, n in self.SHAPE_LIST])
        if ch and i != p["kind"]:
            p["kind"] = i
            k = self.SHAPE_LIST[i][0]
            if k in shapes.DEFAULT_SIZE:
                p["size"] = list(shapes.DEFAULT_SIZE[k])
            p["sides"] = shapes.DEFAULT_SIDES.get(k, 16)
            p["steps"] = shapes.DEFAULT_STEPS.get(k, 8)
            p["thick"] = shapes.DEFAULT_THICK.get(k, 20.0)
        p.setdefault("thick", 20.0)
        kind = self.SHAPE_LIST[p["kind"]][0]
        by_points = kind in shapes.POINT_KINDS
        if by_points:
            imgui.text_wrapped(tr("Uses the points of Measure (tool 7): {0} marked.").replace("{0}", str(len(self.meas))))
            if imgui.button("Measure tool (7)##shp"):
                self.tool = "measure"
            imgui.same_line()
            if imgui.button("Clear points##shp"):
                self.meas = []
            _, p["height"] = ui.drag_float("height##shp", p["height"], 2.0, 1.0, 20000.0)
            if kind == "circle":
                _, p["sides"] = ui.drag_float("sides (more = rounder)##shp", float(p["sides"]), 1.0, 3.0, 96.0)
        else:
            _, p["size"] = ui.drag_float3("width / height / depth##shp", p["size"], 2.0)
            _, p["yaw"] = ui.drag_float("turn (degrees)##shp", p["yaw"], 1.0, -360.0, 360.0)
            if kind == "star":
                _, p["sides"] = ui.drag_float("points of the star##shp", float(p["sides"]), 1.0, 3.0, 24.0)
            elif kind == "terrain":
                _, p["sides"] = ui.drag_float("grid (cells per side)##shp", float(p["sides"]), 1.0, 4.0, 96.0)
                self.terrain_controls(p)
            elif kind in shapes.SIDES_KINDS:
                _, p["sides"] = ui.drag_float("sides (more = rounder)##shp", float(p["sides"]), 1.0, 3.0, 96.0)
            if kind in shapes.STEPS_KINDS:
                _, p["steps"] = ui.drag_float("steps##shp", float(p["steps"]), 1.0, 1.0, 64.0)
            if kind in shapes.THICK_KINDS:
                lab = {"arch": "pillar width##shp", "spiral": "column radius##shp", "bridge": "deck thickness##shp"}.get(
                    kind, "wall thickness##shp")
                _, p["thick"] = ui.drag_float(lab, float(p["thick"]), 1.0, 2.0, 500.0)
            hint = {"pipe": "Width and height: its round section; depth: its length. The inside is walked on (no boxes).",
                    "half_pipe": "Width: from lip to lip; height: its depth; depth: its length.",
                    "quarter_pipe": "It rises towards its depth: flat at the front, upright at the back.",
                    "arch": "Depth: the thickness of the wall. The gate is the width minus both pillars.",
                    "doorway": "The door is 1.2 x 2.2 m (smaller in a small wall), in the middle.",
                    "room": "The door is at the front (where the turn points to with 0 degrees: -depth).",
                    "spiral": "One full turn; each step rises height / steps (keep it under ~30).",
                    "ring": "Height: the thickness of the ring.",
                    "bridge": "It goes along its depth, its ends on the floor; height: the top of the arch.",
                    "terrain": "Height: its highest hill. Its border stays flat, to meet the floor around it."}.get(kind)
            if hint:
                imgui.text_disabled(tr(hint))
            if kind in shapes.RAIL_KINDS:
                _, p["rails"] = ui.checkbox("with handrails (collision as high as the rail)##shp", bool(p.get("rails")))
            if imgui.button("Put it where the view looks##shp") or self.shape_at is None:
                self.shape_at = np.asarray(self.here_point(False), np.float64)
            imgui.same_line()
            _, self.shape_at = ui.drag_float3("place (bottom centre)##shp", self.shape_at, 2.0)
        _, p["tex"] = ui.input_text("texture (fill)##shp", p["tex"])
        self.tex_pick_button("shp", lambda v: p.__setitem__("tex", v))
        ft = getattr(self, "fill_tex", "")
        if ft and imgui.button("Use the Fill texture##shp"):
            p["tex"] = ft
        _, p["tile"] = ui.drag_float("texture repeats every##shp", p["tile"], 4.0, 8.0, 4096.0)
        _, p["col"] = ui.checkbox("solid (with collision)##shp", p["col"])
        _, p["preview"] = ui.checkbox("preview in the view (yellow lines)##shp", p["preview"])
        args = dict(kind=kind, size=[max(1.0, float(v)) for v in p["size"]], at=self.shape_at, yaw=float(p["yaw"]),
                    sides=int(p["sides"]), steps=int(p["steps"]), points=[q.copy() for q in self.meas] if by_points else None,
                    height=float(p["height"]), thick=float(p["thick"]),
                    rails=bool(p.get("rails")) and kind in shapes.RAIL_KINDS,
                    terrain={"seed": int(p.get("seed", 1)), "hills": int(p.get("hills", 6)),
                             "bumps": [tuple(b) for b in p.get("bumps", [])]} if kind == "terrain" else None)
        key = repr((args["kind"], args["size"], None if args["at"] is None else np.round(args["at"], 1).tolist(), args["yaw"],
                    args["sides"], args["steps"], [np.round(q, 1).tolist() for q in (args["points"] or [])], args["height"],
                    args["thick"], args["rails"], repr(args["terrain"])))
        if key != self._shape_key:
            self._shape_key = key
            try:
                fs = st.shape_faces(**args)
                self._shape_edges = shapes.edges(fs)
                self._shape_err = ""
            except Exception as e:
                self._shape_edges, self._shape_err = None, str(e)
        if getattr(self, "_shape_err", ""):
            imgui.text_colored(_V4(1.0, 0.7, 0.3, 1), tr(self._shape_err))
        _, p["tprev"] = ui.checkbox("textured preview with its collision (cyan)##shp", p.get("tprev", True))
        if p["tprev"] and self._shape_edges is not None:
            self.piece_preview(key + repr((p["tex"].strip(), round(float(p["tile"]), 1), bool(p["col"]))),
                               lambda: st.shape_preview(args["kind"], args["size"], args["at"], args["yaw"], p["tex"].strip(),
                                                        p["tile"], p["col"], args["sides"], args["steps"], args["points"],
                                                        args["height"], args["thick"], args["rails"], args["terrain"]))
        if imgui.button("Create##shp") and self._shape_edges is not None:
            self._try(st.add_shape, args["kind"], args["size"], args["at"], args["yaw"], p["tex"].strip(), p["tile"], p["col"],
                      args["sides"], args["steps"], args["points"], args["height"], args["thick"], args["rails"],
                      args["terrain"])
            self._col_key = None
        imgui.text_disabled("Ramp, stairs, cone, pyramid, pipes, dome, spiral, ring, podium, bridge and roof get only floor "
                            "faces (you walk up or through them); tube, arch, doorway and room get boxes round their hollow; "
                            "the rest boxes that fit them. After creating it, it is selected: move / turn / scale it like any "
                            "mesh, its collision goes with it.")
