"""Panels of batch 32 (state_plus7.py): the Shortcuts menu (every key, changeable), image quality (antialiasing,
anisotropic filter, high quality screenshots), hide all / show all, aliases and finding by alias, turning start points.
Mixin of ``Editor`` (under PlusPanels6)."""
from __future__ import annotations

import os
import time

import numpy as np
from imgui_bundle import imgui

from . import keymap, ui
from .. import settings as _settings
from ..language import tr

F = np.array([1.0, 1.0, -1.0])
MSAA_STEPS = (0, 2, 4, 8)
ANISO_STEPS = (1, 2, 4, 8, 16)
HQ_STEPS = (1, 2, 3, 4)


def _V2(x, y):
    return imgui.ImVec2(x, y)


def _V4(r, g, b, a):
    return imgui.ImVec4(r, g, b, a)


IMG_TYPES = [("Pictures", "*.png *.jpg *.jpeg *.bmp *.tga *.gif *.webp *.dds *.tex *.vtf"), ("All files", "*.*")]
CONV_TO = ("tex", "dds", "png", "jpg", "bmp", "tga")
DXT_CHOICES = ("auto", "dxt1", "dxt5")
REPEATS = (32, 64, 128, 256, 512, 1024)


class TexturePanels7:
    def tex7_init(self) -> None:
        self.show_conv = False
        self.conv = {"files": [], "to": 0, "dxt": 0, "mips": True, "pow2": False, "out": ""}
        self.show_wallpic = False
        self.wallpic = {"file": "", "w": 200.0, "gap": 1.0, "roll": 0.0}
        self.tex_imp = {"all": False, "keep": False, "pow2": True}
        self.tex_rep = {"every": 256.0, "only_sel": False}
        self.show_autolight = False
        self.alight = {"texel": 1, "bright": 1.0, "shadows": True, "shadow": 0.45, "sun": True, "sun_map": True,
                       "elev": 50.0, "azim": 35.0, "lamps": True, "lamp": 0.8, "job": None}

    # ------------------------------------------------------------------------------ Scene Textures: more buttons
    def scene_tex_more(self) -> None:
        """Under the selected texture of the Scene Textures window: how often it repeats; all the textures out / in."""
        from .editor import pick_folder
        st = self.state
        sel = getattr(self, "tex_selected", None)
        if sel:
            mesh = st.mesh_of(st.selection) if self.tex_rep["only_sel"] else None
            try:
                cur = st.texture_repeat(sel, mesh)
            except Exception:
                cur = None
            if cur is not None:
                imgui.text(tr("Repeats every {0} cm").replace("{0}", f"{cur:.0f}"))
                for k, v in enumerate(REPEATS):
                    if k:
                        imgui.same_line()
                    if imgui.small_button(f"{v}##rep{v}"):
                        self._try(st.set_texture_repeat, sel, float(v), mesh)
                imgui.same_line()
                if imgui.small_button("x2##repx2"):
                    self._try(st.set_texture_repeat, sel, cur * 2.0, mesh)
                imgui.same_line()
                if imgui.small_button("/2##rep2"):
                    self._try(st.set_texture_repeat, sel, cur / 2.0, mesh)
                imgui.push_item_width(90)
                _, self.tex_rep["every"] = ui.drag_float("cm##repcm", self.tex_rep["every"], 1.0, 1.0, 100000.0)
                imgui.pop_item_width()
                imgui.same_line()
                if imgui.button("Set the repeat##repset"):
                    self._try(st.set_texture_repeat, sel, float(self.tex_rep["every"]), mesh)
                _, self.tex_rep["only_sel"] = ui.checkbox("only the selected mesh##reponly", self.tex_rep["only_sel"])
            else:
                imgui.text_disabled(tr("(a model's texture: it repeats as its model says)"))
        imgui.separator()
        if imgui.button("Export all the textures as PNG..."):
            d = pick_folder("Folder for the PNG files")
            if d:
                self._try(st.export_all_textures, d, "png")
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("Every texture of this map, one PNG each, named like the texture"))
        if imgui.button("Import pictures for the textures (same names)..."):
            d = pick_folder("Folder with the new pictures (PNG, JPG, DDS, TEX ...)")
            if d:
                r = self._try(st.import_textures_folder, d, self.tex_imp["all"], self.tex_imp["keep"], self.tex_imp["pow2"])
                if r:
                    self.gl.invalidate_textures(); self.gl.last_sort_pos = None
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("A picture named like a texture of the map replaces it (HD textures): it is converted to .tex"))
        _, self.tex_imp["all"] = ui.checkbox("for ALL maps (overwrite the originals, .bak kept)##timpall", self.tex_imp["all"])
        _, self.tex_imp["keep"] = ui.checkbox("keep the size of the old textures##timpkeep", self.tex_imp["keep"])
        if not self.tex_imp["keep"]:
            _, self.tex_imp["pow2"] = ui.checkbox("round the size to a power of two (256, 512 ...)##timppow",
                                                  self.tex_imp["pow2"])

    # ------------------------------------------------------------------------------ menu Textures
    def textures_menu(self) -> None:
        if not imgui.begin_menu("Textures"):
            return
        if imgui.menu_item("Convert pictures (tex / dds / png ...)...", "", self.show_conv)[0]:
            self.show_conv = not self.show_conv
        on = self.state.scene is not None
        if imgui.menu_item("Put a picture on a wall (graffiti, poster)...", "", self.show_wallpic, on)[0]:
            self.show_wallpic = not self.show_wallpic
        if imgui.menu_item("Automatic light (lightmaps: sun shadows, lamps)...", "", self.show_autolight, on)[0]:
            self.show_autolight = not self.show_autolight
        if imgui.menu_item("Export all the map's textures as PNG...", "", False, on)[0]:
            from .editor import pick_folder
            d = pick_folder("Folder for the PNG files")
            if d:
                self._try(self.state.export_all_textures, d, "png")
        imgui.end_menu()

    def win_convert(self) -> None:
        if not self.show_conv:
            return
        from .editor import pick_files, pick_folder
        from .state_plus7 import convert_image
        c = self.conv
        imgui.set_next_window_size(_V2(440, 360), imgui.Cond_.first_use_ever.value)
        opened, self.show_conv = imgui.begin("Convert pictures", self.show_conv)
        if opened:
            imgui.text_wrapped(tr("The game reads .tex (DXT1 / DXT5). Pictures (PNG, JPG, BMP, TGA, DDS) become .tex and .tex "
                                  "files become pictures."))
            if imgui.button("Choose files..."):
                c["files"] = pick_files("Pictures to convert", IMG_TYPES) or c["files"]
            imgui.same_line()
            imgui.text(tr("{0} files").replace("{0}", str(len(c["files"]))))
            for f in c["files"][:6]:
                imgui.text_disabled(os.path.basename(f))
            _, c["to"] = ui.combo("to##convto", c["to"], [x.upper() for x in CONV_TO])
            if CONV_TO[c["to"]] in ("tex", "dds"):
                _, c["dxt"] = ui.combo("compression##convdxt", c["dxt"],
                                       [tr("auto (DXT5 when it has transparency)"), "DXT1", "DXT5"])
                _, c["mips"] = ui.checkbox("mipmaps (smaller copies for the distance)##convmip", c["mips"])
            _, c["pow2"] = ui.checkbox("power-of-two size (256, 512 ...)##convpow", c["pow2"])
            imgui.text(tr("Output folder: {0}").replace("{0}", c["out"] or tr("next to each file")))
            imgui.same_line()
            if imgui.small_button("change##convout"):
                c["out"] = pick_folder("Output folder") or c["out"]
            if imgui.button("Convert") and c["files"]:
                ok, bad = 0, []
                for f in c["files"]:
                    try:
                        convert_image(f, c["out"] or os.path.dirname(f), CONV_TO[c["to"]], DXT_CHOICES[c["dxt"]],
                                      c["mips"], c["pow2"])
                        ok += 1
                    except Exception as e:
                        bad.append(f"{os.path.basename(f)}: {e}")
                self.log(tr("{0} converted").replace("{0}", str(ok)) + (("; " + "; ".join(bad[:3])) if bad else ""))
        imgui.end()

    def win_wall_picture(self) -> None:
        if not self.show_wallpic or self.state.scene is None:
            return
        from .editor import pick_file
        st, w = self.state, self.wallpic
        imgui.set_next_window_size(_V2(400, 300), imgui.Cond_.first_use_ever.value)
        opened, self.show_wallpic = imgui.begin("Picture on a wall", self.show_wallpic)
        if opened:
            imgui.text_wrapped(tr("A picture (PNG with transparency, JPG, DDS, .tex) as paint on a wall: graffiti, a poster, "
                                  "a sign. Look at the wall and place it."))
            if imgui.button("Choose the picture..."):
                w["file"] = pick_file("Picture", IMG_TYPES) or w["file"]
            imgui.same_line()
            imgui.text(os.path.basename(w["file"]) or tr("(none)"))
            _, w["w"] = ui.drag_float("width (cm)##wpw", w["w"], 1.0, 5.0, 20000.0)
            _, w["gap"] = ui.drag_float("off the wall (cm)##wpg", w["gap"], 0.1, 0.1, 50.0)
            _, w["roll"] = ui.drag_float("turn (degrees)##wpr", w["roll"], 1.0, -180.0, 180.0)
            if imgui.button("Place where the view looks##wpput") and w["file"]:
                cam = st.camera
                a = st.surface_at(np.asarray(cam.pos, np.float64), np.asarray(cam.front, np.float64))
                if a is None:
                    self.log("the view does not look at a surface of the map")
                else:
                    if self._try(st.add_image_on_wall, a["point"], a["normal"], w["file"], float(w["w"]), None,
                                 float(w["gap"]), float(w["roll"])):
                        self.gl.invalidate_textures(); self.gl.last_sort_pos = None
            imgui.text_disabled(tr("Move / scale / delete it like any mesh. Undo takes it away."))
        imgui.end()

    TEXELS = (32.0, 48.0, 64.0, 96.0)

    def autolight_settings(self):
        from ..autolight import LightSettings
        a = self.alight
        return LightSettings(texel=self.TEXELS[min(a["texel"], len(self.TEXELS) - 1)], brightness=float(a["bright"]),
                             shadows=bool(a["shadows"]), shadow_strength=float(a["shadow"]), sun=bool(a["sun"]),
                             sun_from_map=bool(a["sun_map"]), sun_elevation=float(a["elev"]),
                             sun_azimuth=float(a["azim"]), map_lights=bool(a["lamps"]), lamp_strength=float(a["lamp"]),
                             models=bool(a.get("models", True)))

    def start_autolight(self) -> None:
        import threading
        st = self.state
        s = self.autolight_settings()
        job = {"f": 0.0, "what": "", "bake": None, "err": "", "done": False}
        self.alight["job"] = job

        def work():
            try:
                job["bake"] = st.auto_light_bake(s, lambda f, w: job.update(f=f, what=w))
            except Exception as e:
                job["err"] = str(e)
            job["done"] = True
        threading.Thread(target=work, daemon=True).start()

    def win_autolight(self) -> None:
        if not self.show_autolight or self.state.opt is None:
            return
        from .. import autolight
        st, a = self.state, self.alight
        imgui.set_next_window_size(_V2(470, 520), imgui.Cond_.first_use_ever.value)
        opened, self.show_autolight = imgui.begin("Automatic light", self.show_autolight)
        if opened:
            imgui.text_wrapped(tr("Bakes light pages for this map: the shadows of the sun and the light of its lamps "
                                  "(with their shadows), on top of the light the game already gives it. Meshes with "
                                  "the game's own glow / gradient textures stay as they are."))
            labels = [f"{t:.0f} cm" for t in self.TEXELS]
            _, a["texel"] = ui.combo("detail (size of a light texel)##alt", a["texel"], labels)
            _, a["bright"] = ui.slider_float("brightness of the whole map##alb", a["bright"], 0.5, 1.6)
            _, a["shadows"] = ui.checkbox("shadows##als", a["shadows"])
            _, a["sun"] = ui.checkbox("sun shadows##alsun", a["sun"])
            _, a["models"] = ui.checkbox("the scene's .nfo objects cast shadows (trees, snowmen, cars...)##almod",
                                         a.get("models", True))
            if a["sun"]:
                imgui.indent()
                _, a["shadow"] = ui.slider_float("how dark the shadows are##alsh", a["shadow"], 0.0, 1.0)
                sun = autolight.map_sun(st.opt)
                _, a["sun_map"] = ui.checkbox("the sun where the map's light comes from##alsm", a["sun_map"])
                if a["sun_map"] and sun is None:
                    imgui.text_disabled(tr("(this map names no sun: the angles below)"))
                if not a["sun_map"] or sun is None:
                    _, a["elev"] = ui.slider_float("sun height (degrees)##ale", a["elev"], 5.0, 90.0)
                    _, a["azim"] = ui.slider_float("sun direction (degrees)##ala", a["azim"], 0.0, 360.0)
                imgui.unindent()
            n_lamps = sum(1 for l in st.opt.lights if int(l.type) in (0, 1))
            _, a["lamps"] = ui.checkbox(tr("the map's lamps ({0} lights)").replace("{0}", str(n_lamps)) + "##allamp", a["lamps"])
            if a["lamps"]:
                imgui.indent()
                _, a["lamp"] = ui.slider_float("lamp strength##alls", a["lamp"], 0.1, 2.0)
                imgui.unindent()
            job = a["job"]
            if job is not None and not job["done"]:
                imgui.progress_bar(float(job["f"]), _V2(420, 0), f"{float(job['f']) * 100:.0f}%  {tr(job['what'])}")
            else:
                if job is not None and job["done"]:
                    a["job"] = None
                    if job["err"]:
                        self.log("automatic light: " + job["err"])
                    elif job["bake"] is not None:
                        msg = self._try(st.auto_light_apply, job["bake"])
                        if msg:
                            self.log(msg)
                        self.gl.invalidate_textures()
                        self.rebake()
                if imgui.button("Bake the light##algo"):
                    self.start_autolight()
                n = st.lit_mesh_count()
                if n:
                    imgui.same_line()
                    if imgui.button("Take the light off##aloff"):
                        self.log(self._try(st.remove_light_pages) or "")
                        self.rebake()
                    imgui.text_disabled(tr("{0} meshes have light pages now (Ctrl+Z undoes a bake)").replace("{0}", str(n)))
            ch, v = ui.checkbox("show the light in the editor##alshow", bool(getattr(self.gl, "show_lightmaps", True)))
            if ch:
                self.gl.show_lightmaps = bool(v)
            imgui.text_wrapped(tr("Save the map after baking. The light pages (texs/<map>_lmN.tex) go in the map's zip."))
            imgui.separator()
            imgui.text(tr("Automatic artificial light (the map's lights)"))
            imgui.text_wrapped(tr("Makes the lights the game lights the map with, from its sky (day or night, where the sun "
                                  "or the moon is, their colours) and its lamps (glow decals, lamp / neon pieces): "
                                  "DIRECTIONAL lights (sun, fill, from above), an AMBIENT light, and a POINT light (or a "
                                  "SPOT light) at each lamp. The players' shadow follows the sun."))
            _, a["art_spots"] = ui.checkbox("lamps as SPOT lights pointing down (no map of the game uses them: test)##alsp",
                                            bool(a.get("art_spots", False)))
            _, a["art_keep"] = ui.checkbox("keep the map's own lamps (point lights)##alkeep", bool(a.get("art_keep", True)))
            if imgui.button("Make the lights##alart"):
                self.log(self._try(st.auto_artificial_light, bool(a.get("art_spots")), True, bool(a.get("art_keep", True))) or "")
                self.rebake()
            self.player_shadow_ui()
        imgui.end()

    def player_shadow_ui(self) -> None:
        """The players' shadow on the floor (the scene's shadow direction)."""
        st = self.state
        if st.scene is None:
            return
        state = st.player_shadow_state()
        v = getattr(st.scene, "shadow_light_direction", (0, 0, 0))
        imgui.text(tr("Players' shadow: {0}").replace("{0}", {"on": tr("yes"), "off": tr("no (off)"),
                                                            "weak": tr("no (the light does not come from above)")}[state]))
        imgui.same_line()
        imgui.text_disabled(f"({v[0]:.2f}, {v[1]:.2f}, {v[2]:.2f})")
        labels = [("map", "from the map's sun (its directional light)"), ("sky", "from the sun / moon of the sky"),
                  ("down", "straight down (noon)"), ("off", "no shadow")]
        for k, (how, label) in enumerate(labels):
            if k % 2:
                imgui.same_line()
            if imgui.small_button(tr(label) + f"##shd{how}"):
                self.log(self._try(st.set_player_shadow, how) or "")

    def texture_windows(self) -> None:
        self.win_convert()
        self.win_wall_picture()
        self.win_autolight()


class ScenePanels7:
    def map_filter_names(self) -> list:
        """The same mode buttons over the list of maps (.opt): a map belongs to the modes of the scenes that use it."""
        from .state_plus7 import FILTER_CODES
        st = self.state
        cur = getattr(self, "map_mode_filter", "")
        allnames = list(st.map_names())
        try:
            codes = st.map_mode_codes()
        except Exception:
            codes = {}
        for k, code in enumerate(("",) + FILTER_CODES):
            if k:
                imgui.same_line()
            n = len(allnames) if not code else sum(1 for x in allnames if code in codes.get(x, ()))
            on = cur == code
            if on:
                imgui.push_style_color(imgui.Col_.button.value, _V4(0.15, 0.45, 0.8, 1))
            if imgui.small_button((tr("All") if not code else code) + f" ({n})##mmf{code}"):
                self.map_mode_filter = code
            if on:
                imgui.pop_style_color()
        names = allnames if not cur else [x for x in allnames if cur in codes.get(x, ())]
        imgui.text_disabled(tr("{0} maps in total; {1} with the filter").replace("{0}", str(len(allnames)))
                            .replace("{1}", str(len(names))))
        return names

    def scene_filter_names(self) -> list:
        """Buttons All / DO / DM / DMT / B / CA / CONT over the scene list; how many maps in total and with the filter."""
        from .state_plus7 import FILTER_CODES
        st = self.state
        cur = getattr(self, "scene_mode_filter", "")
        allnames = list(st.scene_names())
        try:
            codes = st.scene_mode_codes()
        except Exception:
            codes = {}
        for k, code in enumerate(("",) + FILTER_CODES):
            if k:
                imgui.same_line()
            n = len(allnames) if not code else sum(1 for x in allnames if codes.get(x) == code)
            label = (tr("All") if not code else code) + f" ({n})##smf{code}"
            on = cur == code
            if on:
                imgui.push_style_color(imgui.Col_.button.value, _V4(0.15, 0.45, 0.8, 1))
            if imgui.small_button(label):
                self.scene_mode_filter = code
            if on:
                imgui.pop_style_color()
        names = allnames if not cur else [x for x in allnames if codes.get(x) == cur]
        imgui.text_disabled(tr("{0} maps in total; {1} with the filter").replace("{0}", str(len(allnames)))
                            .replace("{1}", str(len(names))))
        return names

    def scenes_txt_buttons(self, names) -> None:
        """Under the scene list: copy the selected scene's scenes.txt line; write a scenes.txt with the maps listed
        (all of them, or the ones the mode filter leaves)."""
        st = self.state
        sel = getattr(self, "sel_scene", "")
        if sel:
            try:
                line = st.scenes_txt_line(sel)
            except Exception:
                line = ""
            if line:
                imgui.text_disabled(line)
                imgui.same_line()
                if imgui.small_button("Copy the scenes.txt line##sctcopy"):
                    imgui.set_clipboard_text(line)
                    self.log(tr("copied: {0}").replace("{0}", line))
        n = len(names)
        flt = getattr(self, "scene_mode_filter", "")
        label = (tr("Make scenes.txt with these {0} maps ({1})").replace("{0}", str(n)).replace("{1}", flt)
                 if flt else tr("Make scenes.txt with all the {0} maps").replace("{0}", str(n)))
        if imgui.button(label + "##sctmake") and n:
            self.sct_pending = list(names)
            imgui.open_popup("scenes.txt##sctpop")
        if imgui.begin_popup("scenes.txt##sctpop"):
            todo = getattr(self, "sct_pending", []) or []
            imgui.text(tr("{0} maps").replace("{0}", str(len(todo))))
            if imgui.button("Replace the game's scenes.txt (the old one stays as scenes.txt.bak)##sctgame"):
                self.log(self._try(st.write_scenes_txt, todo) or "")
                imgui.close_current_popup()
            if imgui.button("Save as another file...##sctas"):
                from .editor_plus import save_file
                out = save_file("scenes.txt", "scenes.txt", [("Text", "*.txt")])
                if out:
                    self.log(self._try(st.write_scenes_txt, todo, out) or "")
                imgui.close_current_popup()
            imgui.end_popup()

    def sec_map_files(self) -> None:
        """Which .opt (geometry) and .hm (floor collision) this scene uses - change either; and the .opt / .hm nobody uses."""
        st = self.state
        if st.scene is None or not self._header("Map files of this scene (.opt / .hm)", False):
            return
        cur_opt = os.path.basename(str(st.scene.map_name).rstrip("\0").replace("\\", "/"))
        cur_hm = os.path.basename(str(st.scene.heightmap_name).rstrip("\0").replace("\\", "/"))
        imgui.text(tr("geometry: {0}").replace("{0}", cur_opt or "-"))
        imgui.text(tr("floor collision: {0}").replace("{0}", cur_hm or "-"))
        opts = sorted(st.map_names(), key=str.lower)
        hms = sorted(st.heightmap_names(), key=str.lower)
        i = next((k for k, n in enumerate(opts) if n.lower() == cur_opt.lower()), 0)
        ch, i = ui.combo(".opt##mfopt", i, opts or ["-"])
        if ch and opts and opts[i].lower() != cur_opt.lower():
            try:
                st.push_undo(True, "map file")
                st.load_map(opts[i])
                self.gl.set_geometry(st.geometry)
            except Exception as e:
                self.log(f"could not load map: {e!r}")
        j = next((k for k, n in enumerate(hms) if n.lower() == cur_hm.lower()), 0)
        ch, j = ui.combo(".hm##mfhm", j, hms or ["-"])
        if ch and hms and hms[j].lower() != cur_hm.lower():
            self._try(st.set_scene_heightmap, hms[j])
        imgui.text_disabled(tr("Saved with the scene. A .opt / .hm shared with other maps is copied when you save the map."))
        imgui.separator()
        if imgui.button("Look for .opt / .hm that no scene uses##unused"):
            self.unused_files = self._try(st.unused_map_files) or []
            self.unused_tick = {r: False for r, _s, _k in self.unused_files}
        res = getattr(self, "unused_files", None)
        if res is not None:
            if not res:
                imgui.text_colored(_V4(0.5, 1.0, 0.6, 1), tr("Every .opt and .hm is used by a scene."))
            else:
                total = sum(sz for _r, sz, _k in res)
                imgui.text(tr("{0} files no scene uses ({1} MB): they can be deleted").replace("{0}", str(len(res)))
                           .replace("{1}", f"{total / 1e6:.1f}"))
                imgui.begin_child("##unusedl", _V2(0, min(200.0, 24.0 * len(res) + 8)))
                for rel, sz, kind in res:
                    _, self.unused_tick[rel] = ui.checkbox(f"{rel}  ({sz / 1e6:.2f} MB)##u{rel}",
                                                           self.unused_tick.get(rel, False))
                imgui.end_child()
                if imgui.button("Select all##unusedall"):
                    self.unused_tick = {r: True for r, _s, _k in res}
                imgui.same_line()
                picked = [r for r, on in self.unused_tick.items() if on]
                if imgui.button(tr("Delete the {0} selected (to vtoy_deleted)").replace("{0}", str(len(picked)))
                                + "##unuseddel") and picked:
                    self._try(st.delete_unused_map_files, picked)
                    self.unused_files = None
                imgui.text_disabled(tr("The game's own files and the open scene's are never listed. Deleted files go to "
                                       "vtoy_deleted/ (not lost)."))

    def std_dlls_ui(self) -> None:
        """Game mode: the standard mode DLLs kept by the editor, and put back when something replaced one."""
        st = self.state
        if not imgui.tree_node(tr("Standard mode DLLs: save / restore") + "##stddll"):
            self._std_rows = None                     # (looked at again each time it is opened)
            return
        try:
            imgui.text_wrapped(tr("Save a copy of the game's mode DLLs while they are the original ones. If one is replaced by "
                                  "accident, it can be put back from here. mp_FreezeTag.dll needs no copy: the editor makes it."))
            where = {"game": tr("game"), "server": tr("server")}
            for k, title in where.items():
                imgui.text_disabled(f"{title}: " + (st.std_dlls_folder(k) or tr("(not chosen)")))
            key = (st.fs.root, st.std_dlls_folder("game"), st.std_dlls_folder("server"))
            again = imgui.button(tr("Look again") + "##stddll")
            if again or getattr(self, "_std_key", None) != key or getattr(self, "_std_rows", None) is None:
                self._std_key, self._std_rows = key, self._try(st.std_dlls_status) or []
            rows = self._std_rows
            imgui.same_line()
            if imgui.button(tr("Save copies") + "##stddll"):
                self._try(st.save_standard_dlls)
                self._std_rows = None
            bad = [r for r in rows if r["state"] == "changed"
                   or r["state"] == "missing" and r["name"].lower() != "mp_freezetag.dll"]
            if bad:
                imgui.same_line()
                if imgui.button(tr("Restore all ({0})").replace("{0}", str(len(bad))) + "##stddll"):
                    self._try(st.restore_standard_dlls)
                    self._std_rows = None
            words = {"ok": tr("the standard one"), "changed": tr("REPLACED by another"), "missing": tr("not in the folder"),
                     "newer": tr("of a newer editor"), "unsaved": tr("no copy saved yet"),
                     "bad": tr("not the standard one, and there is no copy")}
            for i, r in enumerate(rows):
                col = _V4(1.0, 0.5, 0.4, 1) if r["state"] in ("changed", "bad") else \
                    _V4(1.0, 0.8, 0.4, 1) if r["state"] in ("missing", "unsaved") else _V4(0.5, 0.9, 0.5, 1)
                imgui.text_colored(col, f"{r['name']} ({where[r['where']]}): {words[r['state']]}"
                                   + (f" ({tr(r['why'])})" if r["why"] else ""))
                if r["saved"] and r["state"] in ("changed", "missing", "newer"):
                    imgui.same_line()
                    if imgui.small_button(tr("Restore") + f"##stddll{i}"):
                        self._try(st.restore_standard_dlls, [r])
                        self._std_rows = None
            if any(r["state"] == "changed" and r["name"].lower() != "mp_freezetag.dll" and not r["why"] for r in rows):
                if imgui.button(tr("These are the good ones (after updating the game): save them again") + "##stddll"):
                    self._try(st.save_standard_dlls, True)
                    self._std_rows = None
            imgui.text_disabled(tr("Close the game before restoring. What was there is kept in vtoy_dlls/replaced."))
        finally:
            imgui.tree_pop()

    def settings_paths_menu(self) -> None:
        st = self.state
        if imgui.menu_item("Add installed maps to scenes.txt by themselves", "",
                           bool(_settings.get("auto_scenes_txt", True)))[0]:
            _settings.set("auto_scenes_txt", not bool(_settings.get("auto_scenes_txt", True)))
        srv = st.server_dll_dir()
        if imgui.menu_item("Server folder (for the maps' server DLLs)...", "", False, True)[0]:
            from .editor import pick_folder
            d = pick_folder("Server folder (it has comun/bin/release)")
            if d:
                self._try(st.set_server_dir, d)
        imgui.text_disabled(tr("server DLLs -> {0}").replace("{0}", srv or tr("(not chosen)")))
        if imgui.menu_item("Game DLL folder (comun/bin/release)...", "", False, True)[0]:
            from .editor import pick_folder
            d = pick_folder("The game's comun/bin/release folder")
            if d:
                r = st.release_dir_of(d)
                if r:
                    _settings.set("client_dll_dir", r)
                    self.log(tr("game DLLs -> {0}").replace("{0}", r))
                else:
                    self.log("that folder has no comun/bin/release")
        try:
            imgui.text_disabled(tr("game DLLs -> {0}").replace("{0}", st.client_dll_dir() or "?"))
        except Exception:
            pass


class ModelPanels7:
    def models7_init(self) -> None:
        self.show_season = False
        self.season = {"kind": 0, "module": 0, "solid": True, "variant": 0}
        self.show_mdl = False
        self.mdlc = {"file": "", "module": 0, "scale": 2.54, "solid": False}
        self.show_weapons = False
        self.weap = {"kind": 0, "ammo": -1}
        self.m2n = {"name": "", "module": 0, "replace": True}
        self.place_ask = None                     # model waiting for its module type (Models window)
        self.place_kind = 0

    def _kind_combo(self, label: str, idx: int):
        """Combo of the module kinds that show a model, each with what it does; returns (changed, index, kind)."""
        from .state_plus7 import KIND_HELP
        kinds = self.state.kinds_with_models()                 # every module that shows a model (weapons too)
        if "rendernfo" in kinds:                              # the plain decoration first
            kinds = ["rendernfo"] + [k for k in kinds if k != "rendernfo"]
        from ..modules import WEAPONS
        names = [f"{k} - {tr(KIND_HELP[k])}" if k in KIND_HELP else
                 (f"{k} - {tr('weapon on the floor')}: {tr(WEAPONS[k][2])}" if k in WEAPONS else k) for k in kinds]
        ch, i = ui.combo(label, min(idx, len(kinds) - 1), names)
        return ch, i, kinds[min(i, len(kinds) - 1)]

    def mesh_repeat_ui(self, mesh) -> None:
        """Each texture of a mesh of the map: how many cm one repetition covers, editable ("texture repeats every")."""
        st = self.state
        seen = []
        for mat in mesh.materials:
            t = str(mat.textures[0]).rstrip("\0") if mat.textures else ""
            if t and t.lower() not in [x.lower() for x in seen]:
                seen.append(t)
        cache = self.__dict__.setdefault("_rep_cache", {})
        for t in seen:
            key = (id(mesh), t.lower())
            if key not in cache:
                try:
                    cache[key] = st.texture_repeat(t, mesh)
                except Exception:
                    cache[key] = None
            cur = cache[key]
            if cur is None:
                continue
            imgui.push_id(str(id(mesh)) + t)
            ch, v = ui.drag_float(tr("texture repeats every") + f" ({os.path.splitext(t)[0][:22]})", float(cur), 4.0, 8.0, 4096.0)
            if ch:
                self._rep_pending = (mesh, t, max(8.0, float(v)))
                cache[key] = max(8.0, float(v))
            if imgui.is_item_deactivated_after_edit() and getattr(self, "_rep_pending", None):
                me, tx, every = self._rep_pending
                self._rep_pending = None
                if self._try(st.set_texture_repeat, tx, every, me):
                    cache.pop((id(me), tx.lower()), None)
                    self.rebake()
            imgui.pop_id()

    def mesh_element_fields(self, mesh, label: str) -> None:
        """Map parts > a mesh: its position (centre), rotation in degrees (when it is not shared by props) and the
        texture repeat of each of its textures."""
        from .state import Selection
        st = self.state
        sel = Selection("mesh", mesh, label)
        try:
            ch, v = ui.drag_float3("position xyz##mef", st.position_of(sel), 1.0)
            if ch:
                st.set_position(sel, v); self.rebake()
            if st.can_scale(sel):
                ch, v = ui.drag_float3("degrees xyz##mef", st.rotation_of(sel), 0.5)
                if ch:
                    st.set_rotation(sel, v); self.rebake()
            else:
                imgui.text_disabled(tr("rotation / scale: this mesh is shared by props (edit those)"))
        except Exception as e:
            imgui.text_disabled(str(e))
        self.mesh_repeat_ui(mesh)

    def save_problems_ui(self) -> None:
        """'Cannot save yet': each problem in red with what to do; repeated names listed (kind, place) with a click to
        select one, rename it, or rename them all."""
        st = self.state
        red = _V4(1.0, 0.35, 0.3, 1.0)
        dup = st.duplicate_names()
        for b in st.scene_problems():
            if b.startswith("Duplicate object names"):
                continue
            imgui.text_colored(red, tr(b))
        if dup:
            imgui.text_colored(red, tr("Two or more objects have the same name: the game looks objects up by their name and "
                                       "closes when the map loads. Each one needs a name of its own."))
            imgui.text_disabled(tr("Fix: 'Rename them all' gives a free name to every repeated one (the first keeps it), or "
                                   "rename one by one: select it and change 'object' in Selection."))
            if imgui.button(tr("Rename them all") + "##dupall"):
                done = self._try(st.fix_duplicate_names)
                if done:
                    self.log(", ".join(done[:10]) + (" ..." if len(done) > 10 else ""))
            imgui.begin_child("##dups", imgui.ImVec2(560, min(320, 24 + 22 * sum(len(v) for v in dup.values()))))
            for name, rs in sorted(dup.items()):
                imgui.text_colored(red, f"{name}  x{len(rs)}")
                for k, r in enumerate(rs):
                    imgui.push_id(f"{name}#{k}")
                    pos = getattr(r.parsed, "transform", None)
                    where = "" if pos is None else "  ({:.0f}, {:.0f}, {:.0f})".format(*np.asarray(pos)[3, :3])
                    imgui.text(f"   {r.clean_name}{where}" + ("   " + tr("(keeps the name)") if k == 0 else ""))
                    imgui.same_line()
                    if imgui.small_button(tr("Select")):
                        from .state import Selection
                        st.selection = Selection("module", r, r.object_name)
                    if k:
                        imgui.same_line()
                        if imgui.small_button(tr("Rename")):
                            done = self._try(st.fix_duplicate_names, [r])
                            if done:
                                self.log(", ".join(done))
                    imgui.pop_id()
            imgui.end_child()
        if not st.scene_problems():
            imgui.text_colored(_V4(0.4, 1.0, 0.5, 1.0), tr("All fixed: you can save now."))
            if imgui.button(tr("Save now")):
                imgui.close_current_popup()
                self.save_scene_checked()
                return
            imgui.same_line()
        if imgui.button("OK"):
            imgui.close_current_popup()

    def module_kind_ui(self, rec) -> None:
        """Selection: the kind of module that shows this object, changeable (RenderNFO -> mp_Door: solid, ...)."""
        st = self.state
        try:
            kinds = st.kinds_with_models()
        except Exception:
            return
        if "rendernfo" in kinds:
            kinds = ["rendernfo"] + [k for k in kinds if k != "rendernfo"]
        cur = rec.clean_name.lower()
        # one choice per object: the module list shows several objects open at once, and a single shared choice was
        # put back by the next one drawn in the same frame (the kind picked "came back" - only one could be changed)
        picks = self.__dict__.setdefault("_mk_pick", {})
        key = id(rec)
        if key not in picks or picks[key][0] != cur:
            picks[key] = (cur, kinds.index(cur) if cur in kinds else 0)
        imgui.push_id(str(key))
        _, idx, kind = self._kind_combo("module##mkind", picks[key][1])
        picks[key] = (cur, idx)
        if kind != cur:
            imgui.same_line()
            if imgui.button("Change##mkind"):
                msg = self._try(st.change_module_kind, rec, kind)
                if msg:
                    self.gl.invalidate_textures(); self.gl.last_sort_pos = None
                    picks.pop(key, None)
        imgui.pop_id()

    def objects_menu(self) -> None:
        if not imgui.begin_menu("Objects"):
            return
        on = self.state.scene is not None
        if imgui.menu_item("Seasonal decorations (Halloween, Christmas)...", "", self.show_season, on)[0]:
            self.show_season = not self.show_season
        if imgui.menu_item("Model from a Half-Life / CS 1.6 .mdl...", "", self.show_mdl, on)[0]:
            self.show_mdl = not self.show_mdl
        if imgui.menu_item("Weapons on the floor (mp_cetme...)...", "", self.show_weapons, on)[0]:
            self.show_weapons = not self.show_weapons
        if imgui.menu_item("Decorations from a map (.bsp: signs, graffiti, lights, garlands)...", "", getattr(self, "show_bspdeco", False), on)[0]:
            self.show_bspdeco = not getattr(self, "show_bspdeco", False)
        if imgui.begin_menu("Copy modules from another map", on):
            st = self.state
            for n in sorted(st.scene_names(), key=str.lower):
                if n.lower() == str(st.scene_name).lower():
                    continue
                if imgui.begin_menu(n + "##cpm"):
                    try:
                        kinds = st.scene_module_kinds(n)
                    except Exception as e:
                        kinds = {}
                        imgui.text_disabled(str(e))
                    for k, c in sorted(kinds.items(), key=lambda kv: kv[0].lower()):
                        if imgui.menu_item(f"{k}  ({c})##cpm{k}", "", False, True)[0]:
                            self._try(st.copy_modules_from_scene, n, [k])
                            self.rebake()
                    imgui.separator()
                    if imgui.menu_item(tr("All of them") + "##cpmall", "", False, True)[0]:
                        self._try(st.copy_modules_from_scene, n, None)
                        self.rebake()
                    imgui.end_menu()
            imgui.text_disabled(tr("Where they are in that map (the parked cars of mp_b_garaje into a map made from it)."))
            imgui.end_menu()
        if imgui.menu_item("Import ParedT.nfo (walls) from another map...", "", getattr(self, "show_walls", False), on)[0]:
            self.show_walls = not getattr(self, "show_walls", False)
        if imgui.begin_menu("Fine collision for models", on):
            st = self.state
            imgui.text_disabled(tr("Boxes that keep to each model's shape, not one box round it: shots go by beside a tree, players walk round it."))
            sel_model = ""
            if st.selection is not None and st.selection.kind == "module" and getattr(st.selection.ref, "parsed", None) is not None:
                sel_model = str(getattr(st.selection.ref.parsed, "model_name", "") or "").rstrip("\0")
            for label, scope in (("Selected models", "selected"), ("Every decoration (Objetos_vtoy)", "decorations"),
                                 ("Every copy of the selected model", "model"), ("Every placed model (RenderNFO, mp_Door, mp_Cosa)", "all")):
                n = len(st.fine_collision_targets(scope, sel_model)) if (scope != "model" or sel_model) else 0
                if imgui.menu_item(f"{tr(label)}  ({n})##fcm{scope}", "", False, n > 0)[0]:
                    msg = self._try(st.fine_collision_models, scope, sel_model)
                    if msg:
                        self._col_key = None
                        self.rebake()
            imgui.text_disabled(tr("The boxes already inside each model go (the plain box it got when placed). Ctrl+Z undoes it."))
            imgui.text_disabled(tr("Deleting a model with Del takes its collision with it."))
            imgui.end_menu()
        imgui.text_disabled(tr("A map mesh becomes a model: select it, DEBUG > Selection."))
        imgui.end_menu()

    def win_seasonal(self) -> None:
        if not self.show_season or self.state.scene is None:
            return
        from .. import seasonal
        st, s = self.state, self.season
        imgui.set_next_window_size(_V2(420, 330), imgui.Cond_.first_use_ever.value)
        opened, self.show_season = imgui.begin("Seasonal decorations", self.show_season)
        if opened:
            groups = list(dict.fromkeys(v[1] for v in seasonal.KINDS.values()))
            ch, s["group"] = ui.combo("section##skg", min(s.get("group", 0), len(groups)), [tr("(all)")] + [tr(g) for g in groups])
            if ch:
                s["kind"] = 0
            g = groups[s["group"] - 1] if s.get("group", 0) else None
            keys = [k for k, v in seasonal.KINDS.items() if g is None or v[1] == g]
            labels = [(f"{tr(seasonal.KINDS[k][1])}: " if g is None else "") + tr(seasonal.KINDS[k][0]) for k in keys]
            _, s["kind"] = ui.combo("decoration##sk", min(s["kind"], len(keys) - 1), labels)
            vs = seasonal.variants(keys[min(s["kind"], len(keys) - 1)])
            if vs:
                _, s["variant"] = ui.combo("wrapping paper##skv", min(s.get("variant", 0), len(vs) - 1), [tr(v) for v in vs])
            info = seasonal._PACK.get(keys[min(s["kind"], len(keys) - 1)])
            if info:
                w, h, d = info.get("size", [0, 0, 0])
                imgui.text_disabled(tr("{0} x {1} x {2} cm, {3} triangles").replace("{0}", f"{w:.0f}").replace("{1}", f"{h:.0f}")
                                    .replace("{2}", f"{d:.0f}").replace("{3}", str(info.get("triangles", 0))))
            _, s["prev"] = ui.checkbox("see it in front of the camera##skpv", s.get("prev", True))
            pkey = (keys[min(s["kind"], len(keys) - 1)], int(s.get("variant", 0)) if vs else 0)
            if s["prev"] and s.get("_pkey") != pkey:
                s["_pkey"] = pkey
                try:
                    rel = st.make_decoration(pkey[0], pkey[1])
                except Exception as e:
                    rel = None
                    self.log(f"preview failed: {e}")
                if rel:
                    self.model_sel = "nfos/" + rel
                    self.show_preview(self.model_sel, quiet=True)
            elif not s["prev"] and s.get("_pkey") is not None:
                s["_pkey"] = None
                self.clear_preview()
            if s["prev"]:
                if imgui.button("Re-place here##skrp"):
                    s["_pkey"] = None
                imgui.same_line()
                if imgui.button("Hide preview##skhp"):
                    s["prev"] = False
            _, s["module"], kind = self._kind_combo("shown by##skm", s["module"])
            _, s["solid"] = ui.checkbox("solid (a collision box round it)##sks", s["solid"])
            if imgui.button("Place in front of the camera##skp"):
                rec = self._try(st.place_decoration, keys[s["kind"]], kind, None, s["solid"],
                                int(s.get("variant", 0)) if vs else 0)
                if rec is not None:
                    self.gl.invalidate_textures(); self.gl.last_sort_pos = None
                    self.log(tr("{0} placed (nfos/Objetos_vtoy)").replace("{0}", tr(seasonal.KINDS[keys[s["kind"]]][0])))
            imgui.text_wrapped(tr("The model (.nfo) and its textures are made once in nfos/Objetos_vtoy and texs: they show "
                                  "in the Models window too, go in the map's zip, and can be placed again from there."))
        imgui.end()

    def win_weapons(self) -> None:
        if not self.show_weapons or self.state.scene is None:
            return
        from .. import modules as M
        st, w = self.state, self.weap
        imgui.set_next_window_size(_V2(430, 300), imgui.Cond_.first_use_ever.value)
        opened, self.show_weapons = imgui.begin("Weapons on the floor", self.show_weapons)
        if opened:
            keys = list(M.WEAPONS)
            have = {n.lower() for n in st.nfo_names()}
            labels = [f"{M.WEAPON_DLL.get(k, k)} - {tr(M.WEAPONS[k][2])}" + ("" if M.WEAPONS[k][0].lower() in have else tr(" (model missing)"))
                      for k in keys]
            ch, w["kind"] = ui.combo("weapon##wk", min(w["kind"], len(keys) - 1), labels)
            kind = keys[min(w["kind"], len(keys) - 1)]
            if kind in M.WEAPON_RISKY:
                imgui.text_colored(_V4(1.0, 0.45, 0.35, 1.0), tr("Careful: ") + tr(M.WEAPON_RISKY[kind]))
            if ch or w["ammo"] < 0:
                w["ammo"] = M.WEAPONS[kind][1]
            _, w["ammo"] = ui.input_int("ammo it gives##wa", int(w["ammo"]))
            w["ammo"] = max(0, min(9999, int(w["ammo"])))
            w.setdefault("resp", False); w.setdefault("rsec", 30.0); w.setdefault("rcop", 10)
            _, w["resp"] = ui.checkbox("comes back after it is taken (like the health packs)##wr", w["resp"])
            if w["resp"]:
                _, w["rsec"] = ui.drag_float("seconds until it comes back##wrs", w["rsec"], 1.0, 1.0, 3600.0)
                _, w["rcop"] = ui.input_int("copies stacked (it comes back one time less)##wrc", int(w["rcop"]))
                w["rcop"] = max(2, min(64, int(w["rcop"])))
            if imgui.button("Place in front of the camera##wp"):
                rec = self._try(st.place_weapon, kind, int(w["ammo"]), None,
                                float(w["rsec"]) if w["resp"] else 0.0, int(w["rcop"]))
                if rec is not None:
                    self.gl.invalidate_textures(); self.gl.last_sort_pos = None
                    self.log(tr("{0} placed").replace("{0}", rec.clean_name))
            sel = st.selection
            srec = sel.ref if sel is not None and sel.kind == "module" else None
            if srec is not None and srec.parsed is not None and srec.clean_name.lower() in M.WEAPONS:
                imgui.separator()
                secs, n = st.weapon_respawn_of(srec)
                if secs > 0:
                    imgui.text(tr("Selected: {0}, comes back {1} s after it is taken, {2} times a round")
                               .replace("{0}", srec.clean_name).replace("{1}", str(int(secs))).replace("{2}", str(max(0, n - 1))))
                else:
                    imgui.text(tr("Selected: {0}, taken once (it does not come back)").replace("{0}", srec.clean_name))
                if imgui.button("Make the selected one come back##wra"):
                    self._try(st.set_weapon_respawn, srec, float(w["rsec"]), int(w["rcop"]))
                    self.gl.last_sort_pos = None
                if secs > 0:
                    imgui.same_line()
                    if imgui.button("Plain weapon again##wrn"):
                        self._try(st.set_weapon_respawn, srec, 0.0)
                        self.gl.last_sort_pos = None
            imgui.text_wrapped(tr("Players pick the weapon up by walking over it (the server decides who gets it). The weapon "
                                  "DLLs (mp_Cetme.dll...) come with the game, in comun/bin/release."))
            imgui.text_wrapped(tr('Every weapon on the floor is named by a number (30001...): the game tells the other PCs which weapon was taken by that number, and with any other name they looked for a player instead and the game closed. Maps made before are fixed when you save them. Taking a weapon of a kind you already carry drops the old one, and the same weapon only adds ammo, as in the game.'))
            imgui.text_wrapped(tr("Coming back: the editor stacks copies of the weapon at the same place and uses a copy of its "
                                  "DLL (mp_Cetme@r30.dll...): the game shows one copy at a time, and the next one the seconds "
                                  "you set after the one before was taken. Each PC counts on its own clock. The weapons players "
                                  "drop when they die are not touched (they still go away after a few seconds). The DLL copy "
                                  "goes with the map's zip (and its server copy in serverdll/): every player needs it."))
            imgui.text_colored(_V4(1.0, 0.75, 0.35, 1.0), tr("New code in the weapon DLL: test it in game with two players "
                                                             "before you publish the map."))
        imgui.end()

    def win_bspdeco(self) -> None:
        if not getattr(self, "show_bspdeco", False) or self.state.scene is None:
            return
        from .editor import pick_file
        st = self.state
        d = self.__dict__.setdefault("bdc", {"file": "", "rows": [], "pick": 0, "how": 0, "glow": False, "reps": 3.0,
                                             "width": 0.0, "all": False, "module": 0})
        imgui.set_next_window_size(_V2(460, 420), imgui.Cond_.first_use_ever.value)
        opened, self.show_bspdeco = imgui.begin("Decorations from a map", self.show_bspdeco)
        if opened:
            imgui.text_wrapped(tr("A CS 1.6 map's signs, posters, graffiti, strings of lights and garlands (its see-through "
                                  "textures and the ones whose names say so) become models: a picture standing up, a strip "
                                  "(lights, garlands) or the map's own piece."))
            if imgui.button("Choose the map (.bsp)...##bdf"):
                got = pick_file("Counter-Strike 1.6 map", [("CS 1.6 map", "*.bsp")])
                if got:
                    d["file"] = got
                    d["rows"] = []
            imgui.same_line()
            imgui.text(os.path.basename(d["file"]) or tr("(none)"))
            ch, d["all"] = ui.checkbox("every texture of the map##bdall", d["all"])
            if d["file"] and (not d["rows"] or ch):
                try:
                    from ..bsp import BspMap
                    from .. import bspdeco
                    d["rows"] = bspdeco.candidates(BspMap.load(d["file"]), d["all"])
                except Exception as e:
                    self.log(str(e))
                    d["file"] = ""
            rows = d["rows"]
            if rows:
                labels = [f"{t}   ({n} faces, {why})" for t, n, a, why in rows]
                _, d["pick"] = ui.combo("texture##bdt", min(d["pick"], len(rows) - 1), labels)
                _, d["how"] = ui.combo("make##bdh", d["how"], [tr("a picture standing up"), tr("a strip (lights, garlands)"),
                                                              tr("the map's own piece")])
                _, d["glow"] = ui.checkbox("its black is see-through (lights drawn on black)##bdg", d["glow"])
                if d["how"] == 1:
                    _, d["reps"] = ui.drag_float("repeats along##bdr", d["reps"], 0.1, 1.0, 20.0)
                if d["how"] != 2:
                    _, d["width"] = ui.drag_float("width cm (0 = as in the map, at most 3 m)##bdw", d["width"], 1.0, 0.0, 3000.0)
                _, d["module"], kind = self._kind_combo("shown by##bdk", d["module"])
                if imgui.button("Make and place##bdgo"):
                    t = rows[min(d["pick"], len(rows) - 1)][0]
                    r = self._try(st.bsp_decoration, d["file"], t, ("card", "strip", "piece")[d["how"]], d["glow"],
                                  float(d["reps"]), float(d["width"]), kind)
                    if r:
                        self.gl.invalidate_textures(); self.gl.last_sort_pos = None
                        self.log(tr("{0} placed (nfos/Objetos_vtoy)").replace("{0}", r[1]))
        imgui.end()

    def weapon_ammo_ui(self, rec) -> None:
        """Ammo field of a selected weapon module (nothing for other modules)."""
        st = self.state
        n = st.weapon_ammo_of(rec)
        if n < 0:
            return
        ch, v = ui.input_int("ammo it gives##selammo", int(n))
        if ch and int(v) != n:
            self._try(st.set_weapon_ammo_of, rec, max(0, min(9999, int(v))))

    def win_mdl(self) -> None:
        if not self.show_mdl or self.state.scene is None:
            return
        from .editor import pick_file
        st, m = self.state, self.mdlc
        imgui.set_next_window_size(_V2(420, 280), imgui.Cond_.first_use_ever.value)
        opened, self.show_mdl = imgui.begin("Model from a .mdl", self.show_mdl)
        if opened:
            imgui.text_wrapped(tr("A Half-Life / Counter-Strike 1.6 model or a Counter-Strike: Source / Garry's Mod model "
                                  "(.mdl, its first pose; a Source model needs its .vvd / .vtx and its materials folder) "
                                  "becomes a model of the game (.nfo + textures), placed as the module you choose."))
            if imgui.button("Choose the .mdl...##mdlf"):
                m["file"] = pick_file("Half-Life / Source model", [("Models (GoldSrc, Source)", "*.mdl"), ("All files", "*.*")]) or m["file"]
            imgui.same_line()
            if imgui.button("Open a pack (.zip / .7z / .rar) or a map (.bsp)...##mdlpack"):
                got = pick_file("Pack of models or map", [("Packs and maps", "*.zip *.7z *.rar *.bsp"), ("All files", "*.*")])
                if got:
                    self.start_pack_open(got)
            job = m.get("job")
            if job is not None and not job["done"]:
                imgui.progress_bar(float(job["f"]), _V2(400, 0), f"{float(job['f']) * 100:.0f}%  {job['what'][-40:]}")
            elif job is not None:
                m["job"] = None
                if job["err"]:
                    self.log(tr("could not open {0}: {1}").replace("{0}", os.path.basename(job["path"])).replace("{1}", job["err"]))
                else:
                    m["found"] = job["models"]
                    m["pick"] = 0
                    self.log(tr("{0}: {1} models found").replace("{0}", os.path.basename(job["path"])).replace("{1}", str(len(job["models"]))))
                    if job.get("refs"):
                        self.log(tr("the map uses these models (they come next to the map, not inside it): {0}")
                                 .replace("{0}", ", ".join(job["refs"][:20])))
            found = m.get("found") or []
            if found:
                labels = [os.path.relpath(f, m.get("root", os.path.dirname(f))) for f in found]
                ch, m["pick"] = ui.combo("models found##mdlfound", min(m.get("pick", 0), len(found) - 1), labels)
                if ch or not m["file"] or m["file"] not in found:
                    m["file"] = found[min(m["pick"], len(found) - 1)]
            imgui.text(os.path.basename(m["file"]) or tr("(none)"))
            _, m["module"], kind = self._kind_combo("shown by##mdlk", m["module"])
            _, m["scale"] = ui.drag_float("scale (2.54 = CS inches to cm)##mdls", m["scale"], 0.01, 0.01, 100.0)
            _, m["solid"] = ui.checkbox("solid (a collision box round it)##mdlsol", m["solid"])
            if imgui.button("Convert and place##mdlgo") and m["file"]:
                r = self._try(st.mdl_to_model, m["file"], kind, float(m["scale"]), True, m["solid"])
                if r:
                    self.gl.invalidate_textures(); self.gl.last_sort_pos = None
                    self.log(tr("model {0} made and placed").replace("{0}", r[1]))
        imgui.end()

    def start_pack_open(self, path: str) -> None:
        """Unpack a model pack (.zip / .7z / .rar; packs inside it too) or the models a map (.bsp) carries, in a thread,
        into vtoy_packs/<name> next to the editor's settings, and list its models."""
        import threading
        from .. import packs, settings as _s
        m = self.mdlc
        stem = os.path.splitext(os.path.basename(path))[0]
        out = os.path.join(os.path.dirname(os.path.abspath(_s.path())), "vtoy_packs", stem)
        job = {"f": 0.0, "what": "", "done": False, "err": "", "models": [], "path": path, "refs": []}
        m["job"], m["root"] = job, out

        def work():
            try:
                if path.lower().endswith(".bsp"):
                    kind = packs.bsp_kind(path)
                    if kind == "source":
                        packs.extract_bsp(path, out)
                    job["refs"] = packs.bsp_model_refs(path) if kind == "goldsrc" else []
                    if kind == "goldsrc":                          # its models: in the game folder next to maps/
                        game = os.path.dirname(os.path.dirname(os.path.abspath(path)))
                        for r in job["refs"]:
                            p = os.path.join(game, *r.split("/"))
                            if os.path.isfile(p):
                                job["models"].append(p)
                        job["done"] = True
                        return
                else:
                    packs.extract_archive(path, out, lambda f, w: job.update(f=f, what=w))
                for p in [q for q in packs._walk(out) if q.lower().endswith(".bsp")]:
                    if packs.bsp_kind(p) == "source":       # Source maps in the pack: their own models too
                        packs.extract_bsp(p, os.path.dirname(os.path.dirname(p)))
                job["models"] = packs.find_models(out)
            except Exception as e:
                job["err"] = str(e)
            job["done"] = True
        threading.Thread(target=work, daemon=True).start()

    def mesh_to_model_ui(self, mesh) -> None:
        """DEBUG > Selection of a map mesh: make it a model (.nfo) shown by a module; its collision stays."""
        st, c = self.state, self.m2n
        if not imgui.tree_node("Convert to a model (.nfo)##m2n"):
            return
        if not c["name"]:
            c["name"] = (st.alias(mesh) or "pieza").replace(" ", "_")
        _, c["name"] = ui.input_text("name##m2nn", c["name"])
        _, c["module"], kind = self._kind_combo("shown by##m2nk", c["module"])
        _, c["replace"] = ui.checkbox("take the mesh out of the map (the module draws it)##m2nr", c["replace"])
        if imgui.button("Convert##m2ngo") and c["name"].strip():
            r = self._try(st.mesh_to_model, mesh, c["name"].strip(), kind, c["replace"])
            if r:
                self.log(tr("{0} made; its collision stays in the map").replace("{0}", r[1]))
                c["name"] = ""
        imgui.text_disabled(tr("The model goes to nfos/Objetos_vtoy and shows in the Models window."))
        imgui.tree_pop()

    def model_to_mesh_ui(self, rec) -> None:
        """Selection of a module with a model (a car, a decoration): make it part of the map, a static mesh."""
        st = self.state
        p = getattr(rec, "parsed", None)
        if p is None or not str(getattr(p, "model_name", "") or "").strip("\0") or not hasattr(p, "transform"):
            return
        if not imgui.tree_node("Make it part of the map (a static mesh)##n2m"):
            return
        if not hasattr(self, "_n2m"):
            self._n2m = {"coll": 0, "remove": True}
        c = self._n2m
        _, c["coll"] = ui.combo("collision##n2mc", c["coll"], ["its own boxes (cars have them), else fine", "fine collision",
                                                                "none"])
        _, c["remove"] = ui.checkbox("take the module out of the scene##n2mr", c["remove"])
        if imgui.button("Make it a mesh##n2mgo"):
            me = self._try(st.model_to_mesh, rec, c["remove"], ("model", "fine", "none")[c["coll"]])
            if me is not None:
                self.log(tr("now part of the map: a mesh with {0} collision boxes - save the map and the scene")
                         .replace("{0}", str(getattr(me, "vtoy_boxes", 0))))
                self.rebake()
        many = [x for x in st._selected() if x.kind == "module"] if hasattr(st, "_selected") else []
        if len(many) > 1:
            if imgui.button(tr("Make them meshes ({0} selected)").replace("{0}", str(len(many))) + "##n2mall"):
                self._try(st.models_to_meshes, None, c["remove"], ("model", "fine", "none")[c["coll"]])
                self.rebake()
        imgui.text_disabled("A parked car stays still for ever: as a mesh it costs nothing to the game (no module).")
        imgui.tree_pop()

    def place_ask_popup(self) -> None:
        """Models window > Place: which module shows the model."""
        st = self.state
        title = "Place the model as...##pask"
        if self.place_ask is not None and not imgui.is_popup_open(title):
            imgui.open_popup(title)
        if not imgui.begin_popup_modal(title, None, imgui.WindowFlags_.always_auto_resize.value)[0]:
            return
        imgui.text(str(self.place_ask or ""))
        _, self.place_kind, kind = self._kind_combo("module##paskk", self.place_kind)
        if imgui.button("Place##paskgo") and self.place_ask:
            rel = os.path.relpath(os.path.join(st.fs.root, self.place_ask), os.path.join(st.fs.root, "nfos"))
            self._try(st.place_model, rel, kind)
            self.clear_preview()
            self.place_ask = None
            imgui.close_current_popup()
        imgui.same_line()
        if imgui.button("Cancel##paskno"):
            self.place_ask = None
            imgui.close_current_popup()
        imgui.end_popup()

    def model_windows(self) -> None:
        self.win_seasonal()
        self.win_mdl()
        self.win_weapons()
        self.win_bspdeco()
        self.place_ask_popup()


class CapturePanels7:
    """Map preview: the objects that move with a .KEY (a train, a lift...) - shown as placed, posed at a moment of their
    animation, or left out of the picture.  Asked before the capture."""

    def capture_movers(self) -> list:
        st = self.state
        if st.scene is None:
            return []
        hidden = st.hidden_ids() if hasattr(st, "hidden_ids") else set()
        return [r for r in st.scene.modules if r.parsed is not None and getattr(r.parsed, "model_name", "")
                and getattr(r.parsed, "key_name", None) and id(r) not in hidden]

    def _mover_groups(self) -> dict:
        groups = {}
        for rec in self.capture_movers():
            groups.setdefault((str(rec.parsed.model_name), str(rec.parsed.key_name)), []).append(rec)
        return groups

    def request_capture(self, mode: str) -> None:
        if self.capture_movers() and getattr(self, "cap_ask", True):
            self.cap_pending = mode                    # movers_choice_ui asks first
        else:
            self.start_capture(mode)

    def movers_choice_ui(self) -> None:
        groups = self._mover_groups()
        if not groups:
            self.cap_pending = ""
            return
        mode = getattr(self, "cap_pending", "")
        if not mode:
            _, self.cap_ask = ui.checkbox("ask about moving objects (.KEY) before capturing", getattr(self, "cap_ask", True))
            return
        ch = self.__dict__.setdefault("cap_choice", {})
        imgui.separator()
        imgui.text_wrapped(tr("This map has objects that move with a .KEY animation. How should they look in the preview?"))
        labels = [tr("as placed"), tr("in motion (at the moment below)"), tr("hidden")]
        for (model, key), recs in groups.items():
            imgui.push_id(model + "|" + key)
            _, ch[model] = ui.combo(f"{os.path.basename(model)} x{len(recs)}  ({os.path.basename(key)})", ch.get(model, 0), labels)
            imgui.pop_id()
        if any(ch.get(m, 0) == 1 for m, _k in groups):
            _, self.cap_moment = ui.drag_float("moment of the animation (%)", getattr(self, "cap_moment", 0.0), 0.5, 0.0, 100.0)
        _, self.cap_ask = ui.checkbox("ask every time", getattr(self, "cap_ask", True))
        if imgui.button("Capture##movers"):
            self.cap_pending = ""
            self.start_capture(mode)
        imgui.same_line()
        if imgui.button("Cancel##movers"):
            self.cap_pending = ""

    def start_capture(self, mode: str) -> None:
        """Hide the movers that are not shown as placed (the next frame rebakes without them), remember the posed ones and
        capture on the next frame."""
        st = self.state
        ch = getattr(self, "cap_choice", {})
        hide, posed = set(), {}
        for (model, key), recs in self._mover_groups().items():
            c = ch.get(model, 0)
            if c == 0:
                continue
            if c == 1:
                k = st.fs.keys(key)
                if k is None or not k.frames:
                    continue
                fr = float(int(round(getattr(self, "cap_moment", 0.0) / 100.0 * (k.frames - 1))))
                for r in recs:
                    posed[id(r)] = (r, k, fr)
            hide.update(id(r) for r in recs)
        if hide:
            self._cap_old_skip = set(getattr(st, "skip_recs", set()) or set())
            st.skip_recs = self._cap_old_skip | hide
            st.needs_rebake = True
        self._cap_posed = posed
        self.want_capture = mode

    def capture_movers_after(self, cam):
        """-> a function drawing the posed movers into the capture (None when there are none)."""
        posed = getattr(self, "_cap_posed", None)
        if not posed:
            return None
        from ..opt import OptMap
        from ..scn import Scene
        from ..render.geometry import bake_scene
        st, o = self.state, self.opts
        sc = Scene()
        sc.modules.extend(r for r, _k, _f in posed.values())
        self.glp.set_geometry(bake_scene(st.fs, sc, OptMap(), anim={i: (k, f) for i, (_r, k, f) in posed.items()}))
        self._glp_piece = None

        def after():
            self.glp.render(cam, 1.0, st.scene, st.opt, cull=o["cull"], sort_mode="triangle", show_decals=False,
                            gamma=o["gamma"], use_scene_fog=o["scene_fog"], clear_buffers=False, show_sky=False)
        return after

    def capture_movers_done(self) -> None:
        st = self.state
        old = getattr(self, "_cap_old_skip", None)
        if old is not None:
            st.skip_recs = old
            st.needs_rebake = True
            self._cap_old_skip = None
        if getattr(self, "_cap_posed", None):
            self._cap_posed = {}
            if getattr(self, "anim_rec", None) is not None:
                self.anim_last = -1                     # the playing animation sets its own pose again
            elif getattr(self, "preview", None) is not None:
                self.glp.set_geometry(self.preview[0])
            self._glp_piece = None


class PiecePreview7:
    """Ramps, stairs, planks, walls... shown textured where they will be made, with their collision in cyan (boxes, or
    the floor faces one walks on), before they are created."""

    def piece_preview(self, key: str, make) -> None:
        """Called by a panel every frame it is shown; ``make()`` -> shape_preview / solid_preview, run only when ``key``
        changes."""
        pp = getattr(self, "_piece_prev", None)
        if pp is None or pp["key"] != key:
            try:
                r = make()
                pp = {"key": key, "geom": r.get("geometry"), "boxes": list(r.get("boxes") or []),
                      "floors": list(r.get("floors") or []), "dirty": True, "err": ""}
            except Exception as e:
                pp = {"key": key, "geom": None, "boxes": [], "floors": [], "dirty": True, "err": str(e)}
            self._piece_prev = pp
        pp["t"] = time.time()
        if pp["err"]:
            imgui.text_colored(_V4(1.0, 0.7, 0.3, 1), tr(pp["err"]))

    def draw_piece_preview(self) -> None:
        """In the 3D view, after the scene: only while the panel that asked for it is open."""
        pp = getattr(self, "_piece_prev", None)
        if not pp or time.time() - pp.get("t", 0.0) > 0.6:
            return
        st, o = self.state, self.opts
        busy = getattr(self, "preview", None) is not None or getattr(self, "anim_rec", None) is not None
        if pp["geom"] is not None and not busy:          # the model-preview renderer is free: it draws the piece
            if pp["dirty"] or getattr(self, "_glp_piece", None) is not pp["geom"]:
                self.glp.set_geometry(pp["geom"])
                self._glp_piece = pp["geom"]
                pp["dirty"] = False
            self.glp.render(st.camera, self.win_w / max(self.win_h, 1), st.scene, st.opt, cull=o["cull"],
                            sort_mode="triangle", show_decals=False, gamma=o["gamma"], use_scene_fog=False,
                            clear_buffers=False, show_sky=False)
        F = np.array([1.0, 1.0, -1.0])
        if pp["boxes"]:
            from .. import finebox
            self.gl.draw_lines(finebox.wires(pp["boxes"]) * F, (0.2, 1.0, 1.0, 1), False)
        if pp["floors"]:
            segs = []
            for poly in pp["floors"]:
                q = np.asarray(poly, np.float64)
                for i in range(len(q)):
                    segs.append((q[i] * F, q[(i + 1) % len(q)] * F))
            self.gl.draw_lines(segs, (0.2, 1.0, 1.0, 1), False)


class PlusPanels7(TexturePanels7, ScenePanels7, ModelPanels7, CapturePanels7, PiecePreview7):
    def plus7_init(self) -> None:
        self.tex7_init()
        self.models7_init()
        self.show_keys = False                    # menu Shortcuts > window
        self.kb_capture = None                    # the action waiting for its new key
        self.kb_msg = ""
        self.kb_text = ""
        self.kb_filter = ""
        self.show_alias_find = False
        self.alias_q = ""
        self.alias_edit = ("", None)              # (text being typed, object it is for)
        self.turn_step = 45.0
        self.want_shot_hq = False

    # ------------------------------------------------------------------------------ keys
    def _mods(self):
        import glfw
        return (bool(self.key(glfw.KEY_LEFT_CONTROL) or self.key(glfw.KEY_RIGHT_CONTROL)),
                bool(self.key(glfw.KEY_LEFT_SHIFT) or self.key(glfw.KEY_RIGHT_SHIFT)),
                bool(self.key(glfw.KEY_LEFT_ALT) or self.key(glfw.KEY_RIGHT_ALT)))

    def hotkey(self, action: str) -> bool:
        """True on the frame the key of ``action`` (menu Shortcuts) is pressed, with exactly its Ctrl / Shift / Alt.
        While typing in a field only the F keys work; while the Shortcuts window waits for a key nothing fires."""
        if self.kb_capture is not None:
            return False
        combo = keymap.cached_bindings(time.monotonic()).get(action) or ""
        if not combo:
            return False
        import glfw
        c, s, a, k = keymap.split(combo)
        code = getattr(glfw, "KEY_" + k, None)
        if code is None:
            return False
        if not self.key_edge(code):
            return False
        if (c, s, a) != self._mods():
            return False
        typing = (not getattr(self, "fly", False)) and ui.want_capture_keyboard()
        if typing and not (k.startswith("F") and k[1:].isdigit()):
            return False
        self.last_hotkey = (action, time.monotonic())        # Help > Self-test shows the last shortcut recognised
        return True

    def key_label(self, action: str) -> str:
        """The key of an action as menus show it."""
        return keymap.pretty(keymap.binding(action))

    def more_hotkeys(self) -> None:
        st = self.state
        if self.hotkey("save"):
            self.save_scene_checked()
        if self.hotkey("search"):
            self.open_search()
        if self.hotkey("prev_look"):
            self.log(st.copy_previous_look())
        if self.hotkey("hide_all"):
            self.log(st.hide_all())
        if self.hotkey("spawn_left"):
            self._try(st.turn_selection, self.turn_step, False)
        if self.hotkey("spawn_right"):
            self._try(st.turn_selection, self.turn_step, True)

    def shortcuts_menu(self) -> None:
        if imgui.begin_menu("Shortcuts"):
            if imgui.menu_item("All the shortcuts (change a key)...", "", self.show_keys)[0]:
                self.show_keys = not self.show_keys
            imgui.separator()
            for a, _k, label, _g in keymap.ACTIONS[:12]:
                imgui.menu_item(label, self.key_label(a), False, False)
            imgui.text_disabled(tr("... and more in the window"))
            imgui.end_menu()

    # ------------------------------------------------------------------------------------------ Help > Self-test
    def gl_info_for_selftest(self) -> str:
        try:
            from OpenGL import GL as gl
            ver = gl.glGetString(gl.GL_VERSION).decode("latin-1", "replace")
            gpu = gl.glGetString(gl.GL_RENDERER).decode("latin-1", "replace")
        except Exception:
            ver, gpu = "?", "?"
        try:
            an = f"{self.gl.max_anisotropy():.0f}"
        except Exception:
            an = "?"
        return (f"{gpu} | OpenGL {ver} | MSAA x{int(getattr(self, 'msaa_active', 0) or 0)} | anisotropic up to x{an} "
                f"(used x{float(getattr(self.gl, 'anisotropy', 1)):.0f})")

    def start_selftest(self) -> None:
        import threading
        from .. import selftest
        from .. import APP_REV
        st = self.state
        try:
            st._gl_info = self.gl_info_for_selftest()      # read here: OpenGL only answers on the window's thread
        except Exception:
            st._gl_info = ""
        job = {"f": 0.0, "what": "", "res": None, "txt": ""}
        self.selftest_job = job

        def work():
            try:
                job["res"] = selftest.run(st, lambda f, w: job.update(f=f, what=w))
                job["txt"] = selftest.report(job["res"], APP_REV)
            except Exception as e:                          # never leave the window waiting
                job["res"], job["txt"] = [], f"self-test stopped: {e}"
            job["f"] = 1.0
        threading.Thread(target=work, daemon=True).start()

    def win_selftest(self) -> None:
        if not getattr(self, "show_selftest", False):
            return
        from .. import selftest
        imgui.set_next_window_size(_V2(640, 520), imgui.Cond_.first_use_ever.value)
        opened, self.show_selftest = imgui.begin("Self-test", self.show_selftest)
        if opened:
            job = getattr(self, "selftest_job", None)
            running = job is not None and job["res"] is None
            imgui.text_wrapped(tr("Checks the game folder and reads, writes back and exports copies of what the editor "
                                  "uses (in a temporary folder: the game's files are not touched)."))
            if not running and imgui.button("Run the self-test##strun"):
                self.start_selftest()
                job, running = self.selftest_job, True
            if running:
                imgui.progress_bar(float(job["f"]), _V2(420, 0), f"{float(job['f']) * 100:.0f}%  {tr(job['what'])}")
            elif job is not None and job["res"] is not None:
                imgui.same_line()
                if imgui.button("Copy the report##stcopy"):
                    imgui.set_clipboard_text(job["txt"])
                imgui.same_line()
                if imgui.button("Save the report...##stsave"):
                    from .editor_plus import save_file
                    out = save_file("Self-test report", "vtoy_selftest.txt", [("Text", "*.txt")])
                    if out:
                        with open(out, "w", encoding="utf-8") as f:
                            f.write(job["txt"])
                        self.log(f"self-test report -> {out}")
                colors = {selftest.OK: (0.45, 0.85, 0.45, 1), selftest.WARN: (0.95, 0.8, 0.3, 1),
                          selftest.FAIL: (1.0, 0.4, 0.4, 1), selftest.SKIP: (0.6, 0.6, 0.6, 1)}
                marks = {selftest.OK: "OK", selftest.WARN: tr("look"), selftest.FAIL: tr("FAILED"), selftest.SKIP: "--"}
                n = {k: sum(c.status == k for c in job["res"]) for k in colors}
                imgui.text(tr("{0} ok, {1} to look at, {2} failed, {3} skipped").replace("{0}", str(n[selftest.OK]))
                           .replace("{1}", str(n[selftest.WARN])).replace("{2}", str(n[selftest.FAIL]))
                           .replace("{3}", str(n[selftest.SKIP])))
                imgui.separator()
                for c in job["res"]:
                    imgui.text_colored(_V4(*colors[c.status]), f"[{marks[c.status]}]")
                    imgui.same_line()
                    imgui.text(tr(c.name))
                    if c.detail:
                        imgui.indent(); imgui.text_wrapped(c.detail); imgui.unindent()
            imgui.separator()
            imgui.text(tr("Shortcut test: press any shortcut (menu Shortcuts)."))
            last = getattr(self, "last_hotkey", None)
            if last is not None and time.monotonic() - last[1] < 8.0:
                label = next((a[2] for a in keymap.ACTIONS if a[0] == last[0]), last[0])
                imgui.text_colored(_V4(0.45, 0.85, 0.45, 1), f"{self.key_label(last[0])}  ->  {tr(label)}")
            else:
                imgui.text_disabled(tr("(no shortcut pressed yet)"))
        imgui.end()

    def win_shortcuts(self) -> None:
        if not self.show_keys:
            if self.kb_capture is not None:
                self.kb_capture = None
            return
        imgui.set_next_window_size(_V2(620, 560), imgui.Cond_.first_use_ever.value)
        opened, self.show_keys = imgui.begin("Shortcuts", self.show_keys)
        if opened:
            self._shortcuts_body()
        imgui.end()

    def _capture_key(self) -> None:
        """While waiting for a key: the first key that goes down (with its Ctrl / Shift) is the new one; Esc cancels."""
        import glfw
        if self.key_edge(glfw.KEY_ESCAPE):
            self.kb_capture, self.kb_msg = None, tr("cancelled")
            return
        c, s, a = self._mods()
        for name in keymap.CAPTURE_KEYS:
            code = getattr(glfw, "KEY_" + name, None)
            if code is not None and self.key_edge(code):
                combo = "+".join([m for m, on in zip(keymap.MODS, (c, s, a)) if on] + [name])
                err = keymap.set_binding(self.kb_capture, combo)
                self.kb_msg = err or (tr("new key: {0}").replace("{0}", keymap.pretty(combo)))
                self.kb_capture = None
                return

    def _shortcuts_body(self) -> None:
        imgui.text_wrapped(tr("Click a key to change it, then press the new key (with Ctrl / Shift if you want them). "
                              "Esc cancels. The keys are saved in vtoy_editor.json ('keymap')."))
        if self.kb_capture is not None:
            imgui.text_colored(_V4(1.0, 0.85, 0.2, 1.0), tr("Press the new key for: {0}").replace(
                "{0}", tr(keymap.LABELS.get(self.kb_capture, self.kb_capture))))
            self._capture_key()
        if self.kb_msg:
            imgui.text_colored(_V4(0.5, 0.9, 1.0, 1.0), self.kb_msg)
        _, self.kb_filter = ui.input_text("search##kbf", self.kb_filter)
        f = self.kb_filter.lower().strip()
        b = keymap.bindings()
        imgui.begin_child("##kblist", _V2(0, 300))
        group = None
        for a, default, label, g in keymap.ACTIONS:
            text = tr(label)
            if f and f not in (text + " " + label + " " + keymap.pretty(b.get(a, ""))).lower():
                continue
            if g != group:
                group = g
                imgui.separator()
                imgui.text_colored(_V4(0.6, 0.8, 1.0, 1.0), tr(g))
            imgui.push_id(f"kb{a}")
            cur = b.get(a, "")
            waiting = self.kb_capture == a
            if imgui.button((tr("press a key...") if waiting else keymap.pretty(cur)) + "##k", _V2(130, 0)):
                self.kb_capture, self.kb_msg = a, ""
            imgui.same_line()
            if imgui.small_button(tr("none") + "##n"):
                self.kb_msg = keymap.set_binding(a, "") or tr("no key")
            imgui.same_line()
            if cur != default and imgui.small_button(tr("default") + "##d"):
                keymap.reset(a)
                self.kb_msg = tr("back to {0}").replace("{0}", keymap.pretty(default))
            if cur != default:
                imgui.same_line()
            imgui.text(text)
            imgui.pop_id()
        imgui.end_child()
        if imgui.button("All back to the default keys"):
            keymap.reset()
            self.kb_msg = tr("every key back to its default")

        clash = keymap.conflicts()
        for combo, acts in clash.items():
            imgui.text_colored(_V4(1.0, 0.5, 0.3, 1.0), tr("{0} is used twice: {1}").replace("{0}", keymap.pretty(combo))
                               .replace("{1}", ", ".join(tr(keymap.LABELS[x]) for x in acts)))
        if imgui.collapsing_header(tr("Fixed keys and mouse")):
            for keys, what in keymap.FIXED:
                imgui.text(f"{keys:<28}")
                imgui.same_line(220)
                imgui.text_disabled(tr(what))
        if imgui.collapsing_header(tr("Your shortcuts for commands of the search (Ctrl+P)")):
            try:
                self.sec_shortcuts()
            except Exception as e:
                imgui.text_disabled(str(e))

    # ------------------------------------------------------------------------------ image quality
    def quality_menu(self) -> None:
        if not imgui.begin_menu("Image quality"):
            return
        msaa = int(_settings.get("msaa", 0) or 0)
        imgui.text_disabled(tr("Antialiasing (smooth edges) - when the editor starts again:"))
        for n in MSAA_STEPS:
            if imgui.menu_item((tr("off") if n == 0 else f"x{n}") + "##msaa", "", msaa == n)[0]:
                _settings.set("msaa", n)
                self.log(tr("antialiasing {0}: open the editor again to use it").replace("{0}", tr("off") if n == 0 else f"x{n}"))
        act = int(getattr(self, "msaa_active", 0) or 0)
        imgui.text_disabled(tr("now: {0}").replace("{0}", f"x{act}" if act > 1 else tr("off")))
        imgui.separator()
        an = int(_settings.get("anisotropy", 1) or 1)
        imgui.text_disabled(tr("Anisotropic filter (sharp floors and walls at a slant):"))
        mx = int(self.gl.max_anisotropy()) if getattr(self, "gl", None) is not None else 16
        for n in ANISO_STEPS:
            if imgui.menu_item((tr("off") if n == 1 else f"x{n}") + "##aniso", "", an == n, n <= max(mx, 1))[0]:
                _settings.set("anisotropy", n)
                used = self.gl.set_anisotropy(n)
                self.log(tr("anisotropic filter x{0}").replace("{0}", f"{used:.0f}"))
        imgui.separator()
        hq = int(_settings.get("hq_shot_scale", 1) or 1)
        imgui.text_disabled(tr("High quality screenshot: drawn this many times bigger, then shrunk:"))
        for n in HQ_STEPS:
            if imgui.menu_item(f"x{n}##hq", "", hq == n)[0]:
                _settings.set("hq_shot_scale", n)
        imgui.end_menu()

    def take_screenshot_hq(self) -> str:
        """The view drawn again off-screen ``hq_shot_scale`` times bigger than the window and shrunk with a good filter
        (supersampling): smooth edges and sharp textures, whatever the GPU's antialiasing.  Only the map: no editor
        marks.  PNG in ``screenshots``."""
        from PIL import Image
        st, o = self.state, self.opts
        k = max(1, min(int(_settings.get("hq_shot_scale", 1) or 1), 4))
        w, h = int(self.win_w), int(self.win_h)
        lim = self.gl.max_render_size()
        while k > 1 and (w * k > lim or h * k > lim):
            k -= 1
        img = self.gl.capture_fbo_wh(st.camera, st.scene, st.opt, w * k, h * k, cull=o["cull"],
                                     sort_mode=("triangle", "texture")[o["mode"]], show_decals=o["decals"],
                                     gamma=o["gamma"], use_scene_fog=o["scene_fog"] and not getattr(st.camera, "ortho", None),
                                     show_sky=o["sky"] and not getattr(st.camera, "ortho", None))
        im = Image.fromarray(np.ascontiguousarray(img[..., :3]))
        if k > 1:
            im = im.resize((w, h), Image.LANCZOS)
        name = f"{st.map_stem()}_{time.strftime('%Y%m%d_%H%M%S')}_hq.png"
        path = os.path.join(self.screenshot_dir(), name)
        im.save(path)
        return path

    # ------------------------------------------------------------------------------ View menu: hide all, aliases, start points
    def view_menu_plus7(self) -> None:
        st = self.state
        if imgui.menu_item("Hide everything (meshes, props, modules)", self.key_label("hide_all"), False, True)[0]:
            self.log(st.hide_all())
        if imgui.menu_item("Find by alias...", "", self.show_alias_find)[0]:
            self.show_alias_find = not self.show_alias_find
        if imgui.menu_item("Straighten all start points (no diagonals)", "", False, True)[0]:
            self._try(st.straighten_start_points, 90.0)

    def hide_all_row(self, kind: str) -> None:
        """'Hide all / Show all' for one kind, next to its 'Lock all / Unlock all'."""
        st = self.state
        imgui.same_line()
        if imgui.button(f"Hide all##ha{kind}"):
            self.log(st.hide_all(kind))
        imgui.same_line()
        if imgui.button(f"Show all##sa{kind}"):
            self.log(st.show_all_of(kind))

    def alias_field(self, obj, kind: str) -> None:
        """Your own name for the object (only in the editor): shown in the lists and found with View > Find by alias."""
        st = self.state
        cur = st.alias(obj)
        text, who = self.alias_edit
        if who is not obj:
            text = cur
        ch, v = ui.input_text("alias##alias", text)
        if ch:
            self.alias_edit = (v, obj)
            st.set_alias(obj, kind, v)
        if imgui.is_item_hovered():
            imgui.set_tooltip(tr("Your own name for this object, only for the editor (the game files have no place for it): "
                                 "it shows in the lists and View > Find by alias finds it"))

    def _obj_place(self, kind: str, obj):
        """(lo, hi) around the object, engine coordinates."""
        from .. import crop as cropmod
        try:
            if kind == "mesh":
                return cropmod.mesh_bounds(obj)
            if kind == "prop":
                p = np.asarray(obj.transform, np.float64)[3, :3]
            elif kind == "module":
                p = np.asarray(getattr(obj.parsed, "position", None) if getattr(obj.parsed, "position", None) is not None
                               else np.asarray(obj.parsed.transform, np.float64)[3, :3], np.float64)
            else:
                p = np.asarray(obj.position, np.float64)
            return p - 100.0, p + 100.0
        except Exception:
            return None

    def win_alias_find(self) -> None:
        if not self.show_alias_find:
            return
        st = self.state
        imgui.set_next_window_size(_V2(360, 360), imgui.Cond_.first_use_ever.value)
        opened, self.show_alias_find = imgui.begin("Find by alias", self.show_alias_find)
        if opened:
            _, self.alias_q = ui.input_text("search##aliasq", self.alias_q)
            hits = st.find_alias(self.alias_q)
            imgui.text_disabled(tr("{0} objects with an alias").replace("{0}", str(len(hits))))
            from .state import Selection
            for k, (kind, obj, text) in enumerate(hits[:300]):
                if ui.selectable(f"{text}  ({tr(kind)})##al{k}", st.selection is not None and st.selection.ref is obj):
                    if not st.is_locked(obj, kind):
                        st.selection = Selection(kind, obj, text)
                    box = self._obj_place(kind, obj)
                    if box is not None:
                        lo, hi = box
                        self._go_to_box(lo, hi)
            imgui.text_disabled(tr("Give an alias in DEBUG > Selection (the alias field)."))
        imgui.end()

    def turn_buttons(self) -> None:
        """Turn left / right for a start point (and any object that turns), in steps."""
        st = self.state
        if imgui.button(tr("Turn left") + "##tl"):
            self._try(st.turn_selection, self.turn_step, False)
        if imgui.is_item_hovered():
            imgui.set_tooltip(self.key_label("spawn_left"))
        imgui.same_line()
        if imgui.button(tr("Turn right") + "##tr"):
            self._try(st.turn_selection, self.turn_step, True)
        if imgui.is_item_hovered():
            imgui.set_tooltip(self.key_label("spawn_right"))
        imgui.same_line()
        imgui.push_item_width(70)
        ch, i = ui.combo("step##ts", [15.0, 45.0, 90.0].index(self.turn_step) if self.turn_step in (15.0, 45.0, 90.0) else 1,
                         ["15", "45", "90"])
        imgui.pop_item_width()
        if ch:
            self.turn_step = [15.0, 45.0, 90.0][i]

    def win_walls(self) -> None:
        """Objects > Import ParedT.nfo (walls) from another map: from a map of the game folder or from a .scn file."""
        if not getattr(self, "show_walls", False):
            return
        import time
        st = self.state
        imgui.set_next_window_size(_V2(560, 470), imgui.Cond_.first_use_ever.value)
        opened, self.show_walls = imgui.begin("Import ParedT.nfo from another map", self.show_walls)
        if opened and st.scene is None:
            imgui.text_disabled(tr("open a map first"))
        elif opened:
            if not hasattr(self, "_iw"):
                self._iw = {"src": "", "q": "", "instead": False, "maps": {}, "at": 0.0, "now": None}
            t = self._iw
            if time.time() - t["at"] > 3.0:                  # (a map saved meanwhile)
                t["maps"], t["at"], t["now"] = st.maps_with_walls(), time.time(), None
            imgui.text_wrapped(tr("ParedT.nfo is the game's invisible wall. The ones of the map you choose come into the open map ({0}) where they stand there, with "
                                  "their size and turn. For maps with the same shape, such as the DM and the DMT of one place.").replace("{0}", str(st.scene_name)))
            _, t["q"] = ui.input_text("search##iwq", t["q"])
            imgui.begin_child("##iwlist", _V2(0, 190 * self.ui_scale()))
            shown = [n for n in sorted(t["maps"], key=str.lower) if t["q"].lower() in n.lower() and n.lower() != str(st.scene_name).lower()]
            for n in shown:
                if imgui.selectable(f"{n}   ({t['maps'][n]})##iw{n}", t["src"] == n)[0]:
                    t["src"], t["now"] = n, None
            if not shown:
                imgui.text_disabled(tr("no other map has any (one just made has to be saved first)"))
            imgui.end_child()
            if imgui.button(tr("From a .scn file...") + "##iwfile"):
                from .editor import pick_file
                p = pick_file("Scene to take the walls from", [("Scene", "*.scn")])
                if p:
                    t["src"], t["now"] = os.path.abspath(p), None
            key = (t["src"], id(st.scene), len(st.scene.modules))
            if t["src"] and (t["now"] is None or t["now"][0] != key):
                try:
                    t["now"] = (key, st.walls_of(t["src"]), "")
                except Exception as e:
                    t["now"] = (key, (0, 0, 0), str(e) or repr(e))
            if not t["src"]:
                imgui.text_disabled(tr("Choose a map of the list, or a file."))
            else:
                (n, there, mine), err = t["now"][1:]
                imgui.text_wrapped(f"{os.path.basename(t['src'])}: " + (err or (
                    tr("{0} ParedT.nfo, {1} of them are in the open map already").replace("{0}", str(n)).replace("{1}", str(there)) if n
                    else tr("it has no ParedT.nfo saved in it"))))
                if mine:
                    _, t["instead"] = ui.checkbox(tr("in place of the {0} this map has now").replace("{0}", str(mine)) + "##iwin", t["instead"])
                more = n if t["instead"] and mine else n - there
                if n and more and imgui.button(tr("Import {0} walls").replace("{0}", str(more)) + "##iwgo"):
                    self._try(st.import_walls, t["src"], bool(t["instead"] and mine))
                    self.opts["paredt"], st.hide_models = True, set()      # (to see them)
                    self.rebake()
                    t["now"], t["instead"] = None, False
                if n and not more:
                    imgui.text_disabled(tr("The open map has them all."))
            imgui.text_disabled(tr("Nothing is written until you save the scene. Ctrl+Z undoes it."))
        imgui.end()

    def win_expmany(self) -> None:
        """File > Export maps as .zip (without opening them): tick the maps, one zip each in the folder."""
        if not getattr(self, "show_expmany", False):
            return
        import threading
        st = self.state
        imgui.set_next_window_size(_V2(560, 560), imgui.Cond_.first_use_ever.value)
        opened, self.show_expmany = imgui.begin("Export maps as .zip", self.show_expmany)
        if opened:
            if not hasattr(self, "_em_pick"):
                self._em_pick, self._em_q, self._em_dir, self._em_job = {}, "", "", None
            job = self._em_job
            running = job is not None and job["t"].is_alive()
            imgui.text_wrapped(tr("Each ticked map in its own zip, as Export map makes it (the files saved on disk), "
                                  "without opening it: the map open now stays as it is."))
            try:
                scenes = sorted(st.scene_names(), key=str.lower)
            except Exception:
                scenes = []
            _, self._em_q = ui.input_text("search##emq", self._em_q)
            shown = [n for n in scenes if self._em_q.lower() in n.lower()]
            if imgui.button(tr("All") + "##emall"):
                for n in shown:
                    self._em_pick[n] = True
            imgui.same_line()
            if imgui.button(tr("None") + "##emnone"):
                for n in shown:
                    self._em_pick[n] = False
            imgui.same_line()
            if st.scene is not None and imgui.button(tr("The open map") + "##emcur"):
                self._em_pick[st.scene_name] = True
            picked = [n for n in scenes if self._em_pick.get(n)]
            imgui.same_line()
            imgui.text_disabled(tr("{0} ticked").replace("{0}", str(len(picked))))
            imgui.begin_child("##emlist", _V2(0, 230))
            for n in shown:
                ch, v = ui.checkbox(n + "##em" + n, bool(self._em_pick.get(n)))
                if ch:
                    self._em_pick[n] = v
            imgui.end_child()
            _, self._em_dir = ui.input_text("folder##emdir", self._em_dir)
            imgui.same_line()
            if imgui.button("...##emdir"):
                from .editor import pick_folder
                d = pick_folder("Folder for the zips")
                if d:
                    self._em_dir = d
            imgui.text_disabled(tr("Each map: {0}").replace(
                "{0}", os.path.join(self._em_dir.strip() or st.export_dir(), "<map>.zip")))
            if hasattr(self, "export_info_fields"):
                self.export_info_fields()
            if running:
                imgui.progress_bar(float(job["f"]), _V2(420, 0), f"{float(job['f']) * 100:.0f}%")
                imgui.text_disabled(str(job["what"])[-70:])
                if imgui.button(tr("Stop after this map") + "##emstop"):
                    job["stop"] = True
            elif imgui.button(tr("Export {0} maps").replace("{0}", str(len(picked))) + "##emgo") and picked:
                if st.scene is not None and (st.dirty_scene or st.dirty_map) and st.scene_name in picked:
                    self.log("note: unsaved edits are not in the zip (the files on disk are exported)")
                info_d = self.export_info() if hasattr(self, "export_info") else None
                out_dir = self._em_dir.strip()
                job = self._em_job = {"f": 0.0, "what": "", "res": None, "stop": False}

                def run():
                    try:
                        job["res"] = st.export_scene_zips(picked, out_dir, info_d,
                                                          lambda f, w: job.update(f=f, what=w),
                                                          lambda: job["stop"])
                    except Exception as e:
                        job["res"] = [{"scene": "", "zip": "", "files": [], "missing": [], "error": repr(e)}]
                job["t"] = threading.Thread(target=run, daemon=True)
                job["t"].start()
            if job is not None and not job["t"].is_alive() and job["res"] is not None:
                ok = [r for r in job["res"] if not r["error"]]
                imgui.text_colored(_V4(0.5, 1.0, 0.6, 1), tr("{0} of {1} maps exported").replace("{0}", str(len(ok)))
                                   .replace("{1}", str(len(job["res"]))))
                imgui.begin_child("##emres", _V2(0, 120))
                for r in job["res"]:
                    if r["error"]:
                        imgui.text_colored(_V4(1.0, 0.4, 0.3, 1), f"{r['scene']}: {r['error'][:90]}")
                    else:
                        imgui.text(f"{r['scene']} -> {os.path.basename(r['zip'])}  ({len(r['files'])})")
                        if r["missing"]:
                            imgui.same_line()
                            imgui.text_colored(_V4(1.0, 0.8, 0.3, 1),
                                               tr("{0} files not found").replace("{0}", str(len(r["missing"]))))
                            if imgui.is_item_hovered():
                                imgui.set_tooltip(", ".join(r["missing"][:20]))
                imgui.end_child()
                if ok and imgui.button(tr("Open the export folder") + "##emopen"):
                    self.open_folder(os.path.dirname(ok[0]["zip"]))
        imgui.end()

    def plus7_windows(self) -> None:
        self.win_shortcuts()
        self.win_selftest()
        self.win_expmany()
        self.win_tocont()
        self.win_wxmany()
        self.win_walls()
        self.win_bots()
        self.win_check()
        self.win_play_stop()
        self.win_alias_find()
        self.texture_windows()
        self.model_windows()
