"""Panels of batch 26 (state_plus2.py): autosave + recovery, isolate / height cut, lines of sight between start points,
the terrain controls of Shapes and the video of the map along a camera path.  Mixin of ``Editor`` (under PlusPanels)."""
from __future__ import annotations

import copy
import math
import os
import shutil
import subprocess
import threading
import time

import numpy as np
from imgui_bundle import imgui

from . import ui
from .. import settings as _settings
from ..language import tr

F = np.array([1.0, 1.0, -1.0])
VIDEO_SIZES = [(640, 360), (854, 480), (1280, 720), (1920, 1080)]
VIDEO_FPS = (15, 24, 30)


def _V2(x, y):
    return imgui.ImVec2(x, y)


def _V4(r, g, b, a):
    return imgui.ImVec4(r, g, b, a)


from .editor_plus3 import PlusPanels3


class PlusPanels2(PlusPanels3):
    def plus2_init(self) -> None:
        self.plus3_init()
        self._as_last = time.time()
        self._rec_check = False                # look for a working copy after a map is opened
        self._rec_info = None
        self.sight = None                      # state.spawn_sightlines()
        self.opts.setdefault("cut", False)
        self.opts.setdefault("cut_y", 300.0)
        self.opts.setdefault("sight_lines", True)
        self.cam_keys = []                     # [(pos display, yaw, pitch)]
        self.vid_secs, self.vid_size, self.vid_fps, self.vid_fmt = 12.0, 1, 1, 0
        self.vid_play = None                   # (start time) while the path plays in the view
        self.vid_job = None                    # the frames being written: dict

    # ------------------------------------------------------------------------------ autosave
    def autosave_minutes(self) -> float:
        try:
            return max(0.0, float(_settings.get("autosave_minutes", 3)))
        except Exception:
            return 3.0

    def autosave_tick(self) -> None:
        """Called every frame: the working copy every few minutes while something is not saved (never mid-drag)."""
        st = self.state
        mins = self.autosave_minutes()
        now = time.time()
        if not mins or st.scene is None or self.drag is not None or self.vid_job is not None:
            return
        if not (st.dirty_scene or st.dirty_map):
            self._as_last = now
            return
        if now - self._as_last < mins * 60.0:
            return
        self._as_last = now
        try:
            p = st.autosave()
            if p:
                self.log(tr("working copy saved (autosave): {0}").replace("{0}", os.path.basename(p)))
        except Exception as e:
            self.log(f"autosave: {e!r}")

    def autosave_settings(self) -> None:
        """In the Settings menu."""
        v = self.autosave_minutes()
        ch, nv = ui.drag_float("Autosave every (minutes, 0 = off)##as", v, 0.2, 0.0, 60.0)
        if ch:
            _settings.set("autosave_minutes", round(float(nv), 1))

    def recovery_popup(self) -> None:
        st = self.state
        title = "Unsaved work found"
        if self._rec_check:
            self._rec_check = False
            try:
                self._rec_info = st.autosave_info()
            except Exception:
                self._rec_info = None
            if self._rec_info:
                imgui.open_popup(title)
        if not imgui.begin_popup_modal(title, None, imgui.WindowFlags_.always_auto_resize.value)[0]:
            return
        info = self._rec_info or {}
        when = time.strftime("%d/%m/%Y %H:%M", time.localtime(info.get("time", 0)))
        imgui.text_wrapped(tr("This map has changes that were not saved (working copy of {0}): the editor closed before "
                              "saving them.").replace("{0}", when))
        imgui.text_disabled("Recover: they are put back (Ctrl+Z undoes it); then save the scene and the map.")
        if imgui.button("Recover them##rec"):
            self._try(st.recover_autosave)
            imgui.close_current_popup()
        imgui.same_line()
        if imgui.button("Throw them away##rec"):
            st.drop_autosave()
            self.log("working copy thrown away")
            imgui.close_current_popup()
        imgui.same_line()
        if imgui.button("Later##rec"):
            imgui.close_current_popup()
        imgui.end_popup()

    # ------------------------------------------------------------------------------ isolate / height cut
    def do_isolate(self) -> None:
        self.log(self.state.isolate_selection())

    def toggle_cut(self) -> None:
        o = self.opts
        if not o.get("cut"):
            cam = self.state.camera
            o["cut_y"] = float(cam.pos[1]) - 20.0 if not o.get("_cut_set") else o["cut_y"]
            o["_cut_set"] = True
        o["cut"] = not o.get("cut")

    def view_extra(self) -> None:
        """In View options: isolate and the height cut."""
        st = self.state
        o = self.opts
        imgui.separator()
        if imgui.button("Show everything again##iso" if st.isolating() else "Isolate the selection (I)##iso"):
            self.do_isolate()
        imgui.same_line()
        imgui.text_disabled("only what is selected is drawn")
        _, o["cut"] = ui.checkbox("Height cut (K): nothing above this height is drawn##cut", bool(o.get("cut")))
        if o.get("cut"):
            _, o["cut_y"] = ui.drag_float("cut height##cut", float(o["cut_y"]), 5.0, -20000.0, 20000.0)
            if imgui.small_button("at my eyes##cut"):
                o["cut_y"] = float(st.camera.pos[1]) - 20.0
            imgui.same_line()
            if imgui.small_button("2.5 m over what I look at##cut"):
                p = self.here_point(False)
                if p is not None:
                    o["cut_y"] = float(p[1]) + 250.0

    def cut_window(self) -> None:
        """A small bar at the top of the view while the height cut is on."""
        o = self.opts
        if not o.get("cut"):
            return
        imgui.set_next_window_pos(_V2(self.win_w / 2 - 190, 34), imgui.Cond_.always.value)
        imgui.set_next_window_bg_alpha(0.8)
        flags = (imgui.WindowFlags_.no_title_bar.value | imgui.WindowFlags_.always_auto_resize.value
                 | imgui.WindowFlags_.no_move.value | imgui.WindowFlags_.no_saved_settings.value)
        if imgui.begin("##cutbar", None, flags):
            imgui.text(tr("Height cut"))
            imgui.same_line()
            imgui.set_next_item_width(180)
            _, o["cut_y"] = imgui.drag_float("##cuty", float(o["cut_y"]), 5.0, -20000.0, 20000.0, "%.0f")
            imgui.same_line()
            if imgui.small_button("-1 m##cut"):
                o["cut_y"] -= 100.0
            imgui.same_line()
            if imgui.small_button("+1 m##cut"):
                o["cut_y"] += 100.0
            imgui.same_line()
            if imgui.small_button("Off##cut"):
                o["cut"] = False
        imgui.end()

    # ------------------------------------------------------------------------------ lines of sight
    def sec_sight(self) -> None:
        st = self.state
        if st.scene is None or not self._header("Lines of sight between start points (spawn killing)", False):
            return
        imgui.text_disabled("From the eyes of each start point to the chest of the enemies' ones, both ways: which can "
                            "shoot at which as the round starts. Deathmatch: every one against every one. Fences, glass "
                            "and collision boxes count as walls; cars and other models of the scene do not hide anything. "
                            "(Start point check also says it, eyes to eyes; here: every pair, lines in the view.)")
        if imgui.button("Check the lines of sight##sight"):
            t0 = time.time()
            self.sight = self._try(st.spawn_sightlines)
            if self.sight is not None:
                self.log(tr("lines of sight: {0} pairs checked, {1} see each other ({2} s)")
                         .replace("{0}", str(self.sight["checked"])).replace("{1}", str(len(self.sight["pairs"])))
                         .replace("{2}", f"{time.time() - t0:.1f}"))
        r = self.sight
        if not r:
            return
        _, self.opts["sight_lines"] = ui.checkbox("draw them in the view##sight", bool(self.opts.get("sight_lines")))
        from .state_plus2 import SIGHT_NEAR
        near = [p for p in r["pairs"] if p[6] < SIGHT_NEAR]
        if not r["pairs"]:
            imgui.text_colored(_V4(0.4, 1.0, 0.5, 1), tr("No start point sees an enemy's start point."))
            return
        imgui.text_colored(_V4(1.0, 0.8, 0.2, 1) if near else _V4(0.8, 0.85, 0.9, 1),
                           tr("{0} pairs see each other ({1} closer than 40 m)").replace("{0}", str(len(r["pairs"])))
                           .replace("{1}", str(len(near))))
        worst = sorted(((v, k) for k, v in r["exposed"].items() if v), reverse=True)[:5]
        if worst:
            imgui.text_disabled(tr("Most seen: {0}").replace("{0}", ", ".join(f"{k} ({v})" for v, k in worst)))
        imgui.begin_child("##sight", _V2(0, 150))
        for k, (na, ta, pa, nb, tb, pb, d) in enumerate(r["pairs"][:200]):
            imgui.push_id(f"sg{k}")
            if imgui.small_button("Go to"):
                self.go_to(pa)
            imgui.same_line()
            col = _V4(1.0, 0.45, 0.35, 1) if d < 4000.0 else _V4(0.85, 0.85, 0.85, 1)
            imgui.text_colored(col, f"{na} ({ta})  <->  {nb} ({tb})   {d / 100:.0f} m")
            imgui.pop_id()
        imgui.end_child()

    def sight_draw3d(self) -> None:
        r = self.sight
        if not r or not r["pairs"] or not self.opts.get("sight_lines"):
            return
        up = np.array([0.0, 140.0, 0.0])
        near = [((pa + up) * F, (pb + up) * F) for _na, _ta, pa, _nb, _tb, pb, d in r["pairs"] if d < 4000.0]
        far = [((pa + up) * F, (pb + up) * F) for _na, _ta, pa, _nb, _tb, pb, d in r["pairs"] if d >= 4000.0]
        if far:
            self.gl.draw_lines(far, (1.0, 0.85, 0.3, 1), True)
        if near:
            self.gl.draw_lines(near, (1.0, 0.25, 0.2, 1), False)

    # ------------------------------------------------------------------------------ terrain (Shapes)
    def terrain_controls(self, p: dict) -> None:
        from .. import shapes
        p.setdefault("seed", 1)
        p.setdefault("hills", 6)
        p.setdefault("bumps", [])
        p.setdefault("bump_r", 400.0)
        p.setdefault("bump_h", 250.0)
        _, h = ui.drag_float("hills##ter", float(p["hills"]), 0.2, 0.0, 40.0)
        p["hills"] = int(round(h))
        if imgui.button("Other hills##ter"):
            p["seed"] = int(p["seed"]) + 1
        imgui.same_line()
        imgui.text_disabled(tr("(arrangement {0})").replace("{0}", str(p["seed"])))
        _, p["bump_r"] = ui.drag_float("hill / hollow radius##ter", float(p["bump_r"]), 5.0, 50.0, 5000.0)
        _, p["bump_h"] = ui.drag_float("hill / hollow height##ter", float(p["bump_h"]), 2.0, 5.0, 3000.0)

        def local(sign):
            if self.shape_at is None:
                return
            q = self.here_point(False)
            if q is None:
                self.log("look at the ground of the preview first")
                return
            R = shapes._rot_y(float(p["yaw"]))
            loc = (np.asarray(q, np.float64) - np.asarray(self.shape_at, np.float64)) @ R.T
            p["bumps"].append([float(loc[0]), float(loc[2]), sign * float(p["bump_h"]), float(p["bump_r"])])
        if imgui.button("Raise a hill where the view looks##ter"):
            local(1.0)
        imgui.same_line()
        if imgui.button("Dig a hollow##ter"):
            local(-1.0)
        if p["bumps"]:
            imgui.text(tr("{0} hills / hollows of yours").replace("{0}", str(len(p["bumps"]))))
            imgui.same_line()
            if imgui.small_button("Undo the last##ter"):
                p["bumps"].pop()
            imgui.same_line()
            if imgui.small_button("Clear##ter"):
                p["bumps"] = []
        imgui.text_disabled("Look at the yellow preview and press Raise / Dig; when it looks right, create it. It gets "
                            "only floor collision: you walk over it.")

    # ------------------------------------------------------------------------------ video of the map
    def sec_video(self) -> None:
        st = self.state
        if st.scene is None or not self._header("Video of the map (camera path)", False):
            return
        imgui.text_disabled("Fly to a spot and add it; the video goes smoothly through every spot, in order, at an even "
                            "speed. GIF always; MP4 when ffmpeg is installed.")
        cam = st.camera
        if imgui.button("Add this camera spot##vid"):
            self.cam_keys.append((np.asarray(cam.pos, np.float64).copy(), float(cam.yaw), float(cam.pitch)))
        imgui.same_line()
        if self.cam_keys and imgui.button("Remove the last##vid"):
            self.cam_keys.pop()
        imgui.same_line()
        if self.cam_keys and imgui.button("Clear##vid"):
            self.cam_keys = []
            self.vid_play = None
        imgui.text(tr("{0} spots").replace("{0}", str(len(self.cam_keys))))
        for k, (pos, yaw, pitch) in enumerate(self.cam_keys):
            imgui.push_id(f"ck{k}")
            if imgui.small_button(f"{k + 1}"):
                cam.pos, cam.yaw, cam.pitch = np.asarray(pos, np.float64).copy(), yaw, pitch
            imgui.same_line()
            imgui.text_disabled(f"({pos[0]:.0f}, {pos[1]:.0f}, {-pos[2]:.0f})")
            imgui.pop_id()
        _, self.vid_secs = ui.drag_float("length (seconds)##vid", float(self.vid_secs), 0.2, 1.0, 300.0)
        _, self.vid_size = ui.combo("size##vid", self.vid_size, [f"{w} x {h}" for w, h in VIDEO_SIZES])
        _, self.vid_fps = ui.combo("frames per second##vid", self.vid_fps, [str(f) for f in VIDEO_FPS])
        ff = shutil.which("ffmpeg")
        fmts = ["GIF"] + (["MP4"] if ff else [])
        self.vid_fmt = min(self.vid_fmt, len(fmts) - 1)
        _, self.vid_fmt = ui.combo("format##vid", self.vid_fmt, fmts)
        if len(self.cam_keys) >= 2:
            if self.vid_play is None:
                if imgui.button("Play it in the view##vid"):
                    self.vid_play = time.time()
            elif imgui.button("Stop##vidplay"):
                self.vid_play = None
            imgui.same_line()
        job = self.vid_job
        if job is None:
            if len(self.cam_keys) >= 2 and imgui.button("Make the video##vid"):
                self.start_video(fmts[self.vid_fmt])
        else:
            if job.get("state") == "frames":
                imgui.text(tr("Frames: {0} / {1}").replace("{0}", str(job["i"])).replace("{1}", str(job["n"])))
                imgui.progress_bar(job["i"] / max(job["n"], 1), _V2(300, 0))
                if imgui.button("Cancel##vid"):
                    job["cancel"] = True
            elif job.get("state") == "writing":
                imgui.text("Writing the file...")
            if job.get("state") in ("done", "error"):
                self.vid_job = None
        if getattr(self, "_vid_last", None):
            imgui.text_disabled(self._vid_last)
            if imgui.small_button("Open the folder##vid"):
                self.open_folder(os.path.dirname(self._vid_last))
        if len(self.cam_keys) < 2:
            imgui.text_disabled("At least 2 spots.")

    def cam_keys_draw3d(self) -> None:
        if len(self.cam_keys) < 2 or self.vid_play is not None:
            return
        st = self.state
        pts = [st.camera_path_sample(self.cam_keys, t)[0] for t in np.linspace(0, 1, 80)]
        self.gl.draw_lines(list(zip(pts[:-1], pts[1:])), (0.4, 0.9, 1.0, 1), True)
        self.gl.draw_boxes([(np.asarray(k[0]), np.full(3, 25.0)) for k in self.cam_keys], (0.4, 0.9, 1.0, 1), False)

    def video_tick(self) -> None:
        """Every frame, before the view is drawn: the camera follows the path while it plays; while a video is being made
        one frame of it is drawn and read back (then the view is drawn over it as usual)."""
        st = self.state
        if self.vid_play is not None and len(self.cam_keys) >= 2:
            t = (time.time() - self.vid_play) / max(float(self.vid_secs), 0.1)
            if t >= 1.0:
                self.vid_play = None
            else:
                pos, yaw, pitch = st.camera_path_sample(self.cam_keys, t)
                st.camera.pos, st.camera.yaw, st.camera.pitch = pos, yaw, pitch
        job = self.vid_job
        if job is None or job.get("state") != "frames":
            return
        if job.get("cancel"):
            job["state"] = "done"
            self.log("video cancelled")
            return
        o = self.opts
        w, h = job["w"], job["h"]
        cam = copy.copy(st.camera)
        pos, yaw, pitch = st.camera_path_sample(self.cam_keys, job["i"] / max(job["n"] - 1, 1))
        cam.pos, cam.yaw, cam.pitch = np.asarray(pos, np.float64), yaw, pitch
        try:
            img = self.gl.capture_wh(cam, st.scene, st.opt, w, h, cull=o["cull"],
                                     sort_mode=("triangle", "texture")[o["mode"]], show_decals=o["decals"],
                                     gamma=o["gamma"], use_scene_fog=o["scene_fog"], show_sky=o["sky"])
        except Exception as e:
            job["state"] = "error"
            self.log(f"video: {e!r}")
            return
        job["write"](img[..., :3])
        job["i"] += 1
        if job["i"] >= job["n"]:
            job["state"] = "writing"
            threading.Thread(target=job["finish"], daemon=True).start()

    def start_video(self, fmt: str) -> None:
        from PIL import Image
        st = self.state
        w, h = VIDEO_SIZES[self.vid_size]
        w, h = min(w, int(self.win_w) // 2 * 2), min(h, int(self.win_h) // 2 * 2)   # drawn in the window's own buffer
        fps = VIDEO_FPS[self.vid_fps]
        n = max(2, int(round(float(self.vid_secs) * fps)))
        name = f"{st.map_stem()}_video_{time.strftime('%Y%m%d_%H%M%S')}.{fmt.lower()}"
        path = os.path.join(self.screenshot_dir(), name)
        job = {"state": "frames", "i": 0, "n": n, "w": w, "h": h, "path": path}
        if fmt == "MP4":
            proc = subprocess.Popen([shutil.which("ffmpeg"), "-y", "-loglevel", "error", "-f", "rawvideo",
                                     "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
                                     "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", path],
                                    stdin=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            job["write"] = lambda img: proc.stdin.write(np.ascontiguousarray(img, np.uint8).tobytes())

            def finish():
                try:
                    proc.stdin.close()
                    proc.wait(600)
                    self._video_done(job, proc.returncode == 0)
                except Exception as e:
                    job["state"] = "error"
                    self.log(f"video: {e!r}")
        else:
            frames = []
            job["write"] = lambda img: frames.append(Image.fromarray(np.ascontiguousarray(img, np.uint8)))

            def finish():
                try:
                    pal = [f.convert("P", palette=Image.ADAPTIVE, colors=256) for f in frames]
                    pal[0].save(path, save_all=True, append_images=pal[1:], duration=int(round(1000 / fps)), loop=0,
                                optimize=False)
                    self._video_done(job, True)
                except Exception as e:
                    job["state"] = "error"
                    self.log(f"video: {e!r}")
        job["finish"] = finish
        self.vid_play = None
        self.vid_job = job
        self.log(tr("making the video: {0} frames of {1} x {2}").replace("{0}", str(n)).replace("{1}", str(w))
                 .replace("{2}", str(h)))

    def _video_done(self, job, ok: bool) -> None:
        job["state"] = "done" if ok else "error"
        if ok and os.path.isfile(job["path"]):
            self._vid_last = job["path"]
            self.log(tr("video: {0}").replace("{0}", job["path"]))
        else:
            self.log("video: the file could not be written")
