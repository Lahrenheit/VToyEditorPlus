"""Help > Tutorial: a guided tour of the editor, shown when it starts until "Do not show it again" is ticked, and the list of
everything the program does with a button that opens it.

Texts are in English here; their translations are in vtoy/language/<code>.py, like every other text of the editor.  A new tool
needs one line in FUNCTIONS (tests/test_tutorial.py says which one is missing)."""
from __future__ import annotations

import os
import time

from imgui_bundle import imgui

from .. import language
from .. import settings as _settings
from ..language import tr
from . import theme as _theme
from . import ui

# what opens a function:  sec: a section of Map tools   dbg: a section of the DEBUG window   win: a window (its switch)
#                         zip: the export window        menu: nothing is opened from here, only told where it is
FUNCTIONS = [
    ("Maps", [
        ("Scene list", "dbg:Scene list", "Every map of the game and yours. Click one, then Load Scene."),
        ("New map from zero (floor and walls)", "sec:New map from zero (floor and walls)",
         "Floor and walls with collision, start points, health packs and what the game mode needs."),
        ("Create from .bsp / .rmf / .map (a whole new map from a CS 1.6 map)",
         "sec:Create from .bsp / .rmf / .map (a whole new map from a CS 1.6 map)",
         "A whole new map from a Counter-Strike one, with its textures, light and start points."),
        ("Import a Counter-Strike 1.6 map (.bsp / .rmf / .map)", "sec:Import a Counter-Strike 1.6 map (.bsp / .rmf / .map)",
         "Puts a Counter-Strike map, or a part of it, inside the map that is open."),
        ("Library: Torrente, el juego", "dbg:Library: Torrente, el juego",
         "Models, textures and whole scenes of the older game, to use them in Online."),
        ("Twin ships (capture the flag)", "dbg:Twin ships (capture the flag)",
         "Two equal ships face to face, with their gangplanks and flags."),
    ]),
    ("Build", [
        ("Shapes (box, cylinder, ramp, stairs ... or by points)", "sec:Shapes (box, cylinder, ramp, stairs ... or by points)",
         "Boxes, ramps, stairs, arches, rooms with a door, domes, hills... seen before they are made, with collision."),
        ("Create solid (with collision)", "sec:Create solid (with collision)",
         "Plank, block, wall, ramp or railing, at a point or between two measured points."),
        ("Holes in walls and floors (door, window, pothole, pit)", "sec:Holes in walls and floors (door, window, pothole, pit)",
         "Cuts doors, windows and pits; the collision is cut too."),
        ("Holes in the floor a player falls into", "sec:Holes in the floor a player falls into",
         "Opens the holes the floor collision still covers, with a deadly floor below."),
        ("Path of several points (railings, rows of objects)", "sec:Path of several points (railings, rows of objects)",
         "Railings, walls or rows of copies along the points you mark."),
        ("Replace everywhere (every copy of an object)", "sec:Replace everywhere (every copy of an object)",
         "Changes every copy of an object for another one, in its place."),
        ("Object brush (trees, bushes, rocks)", "sec:Object brush (trees, bushes, rocks)",
         "Scatters trees, bushes or rocks with each click."),
        ("Group / snap / copies", "sec:Group / snap / copies",
         "Groups, grid, snapping, mirror copies, rows and circles of copies."),
        ("Drop to the floor / align / distribute", "sec:Drop to the floor / align / distribute",
         "Stands things on the floor, lines them up or spaces them evenly."),
        ("Measure", "sec:Measure", "Distances, heights and area between the points you mark (tool 7)."),
        ("Import model (OBJ)", "sec:Import model (OBJ)", "Brings a model from Blender or another program, and exports to OBJ."),
        ("Pieces of other maps (mesh library)", "sec:Pieces of other maps (mesh library)", "Copies meshes from another map into this one."),
        ("Pieces (reusable groups)", "sec:Pieces (reusable groups)", "Keeps a group to put it in any map, or to share it."),
        ("Selection (click in the view)", "dbg:Selection (click in the view)",
         "All the data of what you clicked: position, turn, size, texture, sound..."),
        ("Map Mesh", "dbg:Map Mesh", "The list of the map's meshes: find, hide, move or delete them."),
    ]),
    ("Objects", [
        ("Seasonal decorations (Halloween, Christmas)...", "win:show_season", "Trees, lights, pumpkins, snowmen... ready to place."),
        ("Weapons on the floor (mp_cetme...)...", "win:show_weapons", "Puts weapons on the floor, with their ammunition."),
        ("Model from a Half-Life / CS 1.6 .mdl...", "win:show_mdl", "Turns a Half-Life or Counter-Strike model into one of the game."),
        ("Decorations from a map (.bsp: signs, graffiti, lights, garlands)...", "win:show_bspdeco",
         "Takes signs, graffiti and lights from a Counter-Strike map."),
        ("Import ParedT.nfo (walls) from another map...", "win:show_walls", "The invisible walls of another map, or of a .scn file, into the open one."),
        ("Copy modules from another map", "menu:Objects", "Start points, health packs, sounds... of another map, with their place."),
    ]),
    ("Collision", [
        ("Collision editing", "sec:Collision editing", "Boxes, floors, invisible walls and ramps (tool 8)."),
        ("Collision from meshes (.hm)", "sec:Collision from meshes (.hm)", "Makes the floor, ramps and walls from what you see."),
        ("Collision clean-up", "sec:Collision clean-up", "Finds repeated, lonely or useless boxes and deletes them."),
        ("Test shot (invisible walls)", "sec:Test shot (invisible walls)", "Shoots where you click and shows where the bullet stops."),
        ("Floor gaps and buried objects", "sec:Floor gaps and buried objects",
         "Slits where a player gets stuck or falls, and objects left under the floor."),
    ]),
    ("Look", [
        ("Paint faces (change texture per face)", "sec:Paint faces (change texture per face)",
         "Changes, moves or turns the texture of a face (tool 9)."),
        ("Textures: search / replace", "sec:Textures: search / replace", "Finds and replaces textures, and repairs black or blinking ones."),
        ("Convert pictures (tex / dds / png ...)...", "win:show_conv", "Between the game's .tex and png, jpg, tga, bmp or dds."),
        ("Put a picture on a wall (graffiti, poster)...", "win:show_wallpic", "A picture of yours on any wall."),
        ("Automatic light (lightmaps: sun shadows, lamps)...", "win:show_autolight",
         "Works out the shadows of the sun and the lamps for the whole map."),
        ("CS light (map made from a .bsp / .rmf / .map)", "dbg:CS light (map made from a .bsp / .rmf / .map)",
         "The light a Counter-Strike map had. Only in maps made from one."),
        ("Shading layer (like mp_b_garaje)", "sec:Shading layer (like mp_b_garaje)", "A layer of shadows over the map."),
        ("Lights", "dbg:Lights", "The map's lights: add, move, change their colour and reach."),
        ("Lights (lit view)", "sec:Lights (lit view)", "See the map as its lights light it."),
        ("Decals", "dbg:Decals", "Glows, stains and marks on the walls and the floor."),
        ("Weather: sky / moon", "sec:Weather: sky / moon", "Sky, moon, fog and ready-made looks."),
        ("Scene", "dbg:Scene", "Fog, how far the game draws, and the moon."),
        ("Weather: rain, storm, snow, sandstorm (this map)", "sec:Weather: rain, storm, snow, sandstorm (this map)", "Rain, storm, snow or a sandstorm for this map, with their sound and their picture, seen in the 3D view."),
        ("Sounds and particles", "sec:Sounds and particles", "How far each sound reaches, smoke, fire and other particles."),
        ("Animations (.key): speed and route", "sec:Animations (.key): speed and route", "Makes an animation faster or slower, or changes its way."),
        ("Saved views (Ctrl+1 ... 9)", "sec:Saved views (Ctrl+1 ... 9)", "Keeps places of the camera to go back to them."),
        ("View options", "dbg:View options", "Speed of the camera, field of view, brightness and what is drawn in the editor."),
    ]),
    ("Gameplay", [
        ("Game mode / sky / spawns / music", "dbg:Game mode / sky / spawns / music",
         "Chooses the mode, start points, health packs, sky, fog and music."),
        ("Standard mode DLLs: save / restore", "dbg:Game mode / sky / spawns / music",
         "Keeps a copy of the game's mode DLLs, to put them back if one is replaced."),
        ("Game mode layout (fair for both teams)", "sec:Game mode layout (fair for both teams)",
         "Mark both bases: it places start points, flags, target and health packs."),
        ("Destroy the target: bomb sites and the bomb", "sec:Destroy the target: bomb sites and the bomb",
         "Bomb sites A and B, the bomb and its time."),
        ("Congelados (Freeze Tag)", "sec:Congelados (Freeze Tag)", "The frozen players' mode: rules, the round's clock, its messages, the table of points, ice and sounds."),
        ("Carrera Armada (gun game)", "sec:Carrera Armada (gun game)", "The weapon of each level, how many kills it takes, the title of the table of points."),
        ("Radar (destroy the target)", "sec:Radar (destroy the target)", "Which bomb site the radar points at from each start point."),
        ("Minimap in the radar (DO)", "sec:Minimap in the radar (DO)", "The map seen from above inside the radar, as in CS:GO."),
        ("Start point check", "sec:Start point check", "Finds start points in a wall, in the air or in sight of the enemy."),
        ("Fall / trap finder", "sec:Fall / trap finder", "Edges one falls from, and places one cannot get out of."),
        ("Match simulation (every game mode)", "sec:Match simulation (every game mode)", "Where and when the players meet."),
        ("Walk test (real collision)", "sec:Walk test (real collision)", "Walk through the map as in the game, without opening it."),
        ("Team balance", "sec:Team balance", "Compares how far each team is from the objectives."),
        ("Lines of sight between start points (spawn killing)", "sec:Lines of sight between start points (spawn killing)",
         "Which start points can shoot at an enemy's one."),
    ]),
    ("Check", [
        ("Map check", "sec:Map check", "Errors and warnings of the map, with a button to go to each one. It also runs on every save."),
        ("Check every map", "sec:Check every map", "The same check over all the maps, without opening them."),
        ("Notes on the map (to do)", "sec:Notes on the map (to do)", "Notes stuck to a place, for what is left to do."),
        ("Load map (where the map is heavy)", "sec:Load map (where the map is heavy)", "Where there are too many triangles."),
        ("Weight of the map (pieces, triangles, textures)", "dbg:Weight of the map (pieces, triangles, textures)",
         "What the map is made of, and how to make it lighter."),
        ("Sectors (what the game draws from where)", "sec:Sectors (what the game draws from where)",
         "To repair things that disappear from some places."),
        ("Changes since a saved version", "sec:Changes since a saved version", "What was added, removed or moved."),
        ("Map plan (top view)", "sec:Map plan (top view)", "The map from above, with start points, flags and health packs."),
        ("Self-test (check the editor and the game folder)...", "win:show_selftest", "Checks the editor and the game's folder."),
    ]),
    ("Game & files", [
        ("Play in the game", "sec:Play in the game", "Saves, packs demo.vpk and opens the game, with one button."),
        ("Export this map as .zip...", "zip:", "The map with everything it needs, to share it."),
        ("Export maps as .zip (without opening them)...", "win:show_expmany", "Several maps at once."),
        ("Team deathmatch maps to Congelados...", "win:show_tocont", "Several maps at once, each with the same .opt and .hm as the first one."),
        ("Weather on several maps...", "win:show_wxmany", "The weather of the panel on the maps you tick, on copies of them or on themselves."),
        ("Ways for the bots (TOL Revival)...", "win:show_bots", "Works out where the bots can walk on a map, in the file that BOTS.DLL reads."),
        ("Update every Congelados copy (game and server)", "menu:File", "Brings the old mp_FreezeTag DLLs up to date, each with its own rules."),
        ("Check before playing...", "win:show_check", "Tells which maps lack a DLL, their bots' file, their picture or their line in scenes.txt."),
        ("Install / share maps", "sec:Install / share maps", "Installs the .zip of a map, or uninstalls it."),
        ("Maps in the game's menu (scenes.txt)", "sec:Maps in the game's menu (scenes.txt)", "The list of maps the game's menu shows."),
        ("Map preview 256x256...", "win:show_prev", "The picture of the map in the game's menu."),
        ("Repackage VPK", "menu:File", "Puts what you changed into demo.vpk, which is what the game reads. A .bak copy is kept."),
        ("Server DLLs of all the maps...", "menu:File", "The DLLs a dedicated server needs."),
        ("Video of the map (camera path)", "sec:Video of the map (camera path)", "A smooth flight over the map, as a GIF or MP4."),
        ("History (last 10 saves)", "sec:History (last 10 saves)", "Goes back to any of the last 10 saves."),
        ("Map files of this scene (.opt / .hm)", "dbg:Map files of this scene (.opt / .hm)",
         "Which files the map uses, and the ones no map uses any more."),
        ("Map file backups (.bak)", "dbg:Map file backups (.bak)", "Puts back a map file an older version changed."),
        ("Search everything...", "win:show_search",
         "One box for functions, options, models, textures, maps, sounds and the objects of the map."),
        ("Shortcuts and command search (Ctrl+P)", "sec:Shortcuts and command search (Ctrl+P)", "Your own keys, and a search for any tool."),
    ]),
]
BY_NAME = {n: (act, desc) for _c, rows in FUNCTIONS for n, act, desc in rows}

# a step: (title, [what it shows]);  ("p", text)  ("keys", [(key or "@action of the shortcuts", text)])  ("fn", [names of FUNCTIONS])
STEPS = [
    ("Welcome", [
        ("p", "VToyEditor Plus+ opens, changes and creates maps for Torrente Online. This tour shows what it does in a few minutes. "
              "You can close it at any time and open it again from Help > Tutorial."),
        ("lang",), ("look",), ("folder",),
        ("p", "Your work is safe: Ctrl+Z undoes your changes, the last 10 saves of each map are kept, installing a map never replaces "
              "the game's files, and a .bak copy of demo.vpk is made before packing."),
    ]),
    ("Move around the map", [
        ("keys", [("W A S D", "Walk. With Shift, faster."), ("Right click", "Hold it to look around."),
                  ("Alt", "Free flight: the mouse looks and you fly where you look. Alt again to come back."),
                  ("Space / Ctrl", "In free flight, up and down."),
                  ("@top", "Seen from above. F7 front, F8 side, F5 back to normal."),
                  ("@isolate", "Shows only what is selected. Press it again to see everything."),
                  ("@search", "Search: type any word and it finds functions, models, textures, maps or objects of the map."),
                  ("@hud", "Hides or shows the help in the corner.")]),
        ("fn", ["Scene list", "Saved views (Ctrl+1 ... 9)"]),
    ]),
    ("Select and change things", [
        ("p", "The Tools window on the left has the ten tools; each one has its key. Click an object with Select and its data appears in "
              "the DEBUG window."),
        ("keys", [("@tool_select", "Select. Ctrl + click adds to a group; Shift + drag selects with a rectangle."),
                  ("@tool_move", "Move: drag it over the floor or by its coloured arrows."), ("@tool_rotate", "Turn or tilt."),
                  ("@tool_scale", "Change its size."),
                  ("G / R / T", "Move, turn or scale the selection with the mouse, without changing tool."),
                  ("@copy", "Copy: the copy follows the mouse until you click."), ("@delete", "Delete, together with its collision."),
                  ("@undo", "Undo."), ("@save", "Save the map.")]),
        ("fn", ["Group / snap / copies", "Drop to the floor / align / distribute"]),
    ]),
    ("Create a map", [
        ("p", "There are three ways: from zero, from a Counter-Strike map, or from one of the game's maps with File > Save scene as..., "
              "which leaves the original as it was."),
        ("fn", ["New map from zero (floor and walls)", "Create from .bsp / .rmf / .map (a whole new map from a CS 1.6 map)",
                "Library: Torrente, el juego"]),
        ("p", "Name it like the game does, with the mode in front: mp_dm_ deathmatch, mp_dmt_ teams, mp_b_ flags, mp_do_ destroy the "
              "target, mp_cont_ Congelados."),
    ]),
    ("Build and decorate", [
        ("p", "Everything is in the Map tools window, in groups. The button next to each one opens it and lights it up."),
        ("fn", ["Shapes (box, cylinder, ramp, stairs ... or by points)", "Holes in walls and floors (door, window, pothole, pit)",
                "Replace everywhere (every copy of an object)", "Object brush (trees, bushes, rocks)", "Pieces (reusable groups)",
                "Import model (OBJ)", "Seasonal decorations (Halloween, Christmas)...", "Weapons on the floor (mp_cetme...)..."]),
    ]),
    ("Collision", [
        ("p", "Collision is what stops players and bullets, and it is not the same as what you see: a wall without collision can be "
              "walked through, and a box left over is an invisible wall."),
        ("fn", ["Collision from meshes (.hm)", "Collision editing", "Test shot (invisible walls)", "Floor gaps and buried objects",
                "Walk test (real collision)"]),
    ]),
    ("Textures, light and weather", [
        ("fn", ["Paint faces (change texture per face)", "Textures: search / replace", "Put a picture on a wall (graffiti, poster)...",
                "Lights", "Automatic light (lightmaps: sun shadows, lamps)...", "Weather: sky / moon",
                "Weather: rain, storm, snow, sandstorm (this map)", "Sounds and particles"]),
    ]),
    ("Game mode", [
        ("p", "Choose the mode first, then place what it needs. Before changing any DLL, save a copy of the game's standard ones: it takes "
              "one click."),
        ("fn", ["Game mode / sky / spawns / music", "Standard mode DLLs: save / restore", "Game mode layout (fair for both teams)",
                "Destroy the target: bomb sites and the bomb", "Congelados (Freeze Tag)", "Carrera Armada (gun game)", "Start point check"]),
    ]),
    ("Check, play and share", [
        ("p", "1. Save. The map is checked by itself."),
        ("p", "2. Play in the game: choose the game's .exe once; then one button saves, packs and opens the game."),
        ("p", "3. Export it as a .zip. Whoever receives it installs it from File > Install map from zip..., and then uses File > "
              "Repackage VPK."),
        ("fn", ["Map check", "Play in the game", "Export this map as .zip...", "Install / share maps",
                "Maps in the game's menu (scenes.txt)", "History (last 10 saves)"]),
    ]),
    ("All the functions", [("all",)]),
]


def _v2(x, y):
    return imgui.ImVec2(x, y)


def _v4(r, g, b, a=1.0):
    return imgui.ImVec4(r, g, b, a)


class TutorialPanel:
    def tutorial_init(self) -> None:
        self.show_tutorial = bool(_settings.get("show_tutorial", True))
        self.tut_step = 0
        self.tut_find = ""
        self.tut_msg = ""
        self._tut_wait = None                       # (section asked for, frames since): one this map does not have is told
        self._tut_top = False                       # a new step: from its beginning
        self._tut_front = 4                         # frames it is brought in front of the others (at the start they all open)

    def open_tutorial(self, step: int = 0) -> None:
        if not self.show_tutorial:
            self._tut_front = 2
        self.show_tutorial, self.tut_step, self.tut_msg, self._tut_top = True, step, "", True

    def tutorial_go(self, name: str) -> None:
        """Open what a function is in: its section (lit for a moment) or its window."""
        kind, _, arg = BY_NAME[name][0].partition(":")
        self.tut_msg = ""
        if kind in ("sec", "dbg"):
            window = "Map tools" if kind == "sec" else "DEBUG"
            if kind == "sec":
                self._open(arg)
            else:
                self._open_section = arg
            self._tut_wait = [arg, 0]
            try:                                    # (it may be folded, or behind another one)
                imgui.set_window_collapsed(tr(window), False)
                imgui.set_window_focus(tr(window))
            except Exception:
                pass
        elif kind == "win":
            setattr(self, arg, True)
            if arg == "show_search":
                self.open_search()
        elif kind == "zip":
            if self.state.scene is not None:
                self.export_path = os.path.join(self.state.export_dir(), self.state.map_stem() + ".zip")
                self.pending_popup = "export"

    # ---------------------------------------------------------------------------------------------- the window
    def win_tutorial(self) -> None:
        if not getattr(self, "show_tutorial", False):
            return
        w = getattr(self, "_tut_wait", None)
        if w is not None:                           # the section was asked for: did any window draw it?
            w[1] += 1
            if getattr(self, "_open_section", None) != w[0]:
                self._tut_wait = None
            elif w[1] > 4:
                self._tut_wait = self._open_section = None
                self.tut_msg = tr("This map does not have it: it appears with the maps or modes that use it.")
        k = self.ui_scale()
        width, height = 690 * k, 610 * k
        x = max(10.0, min(620.0, self.win_w - width - 10))
        imgui.set_next_window_pos(_v2(x, 90), imgui.Cond_.first_use_ever.value)
        imgui.set_next_window_size(_v2(width, min(height, max(300.0, self.win_h - 100))), imgui.Cond_.first_use_ever.value)
        if self._tut_front > 0:
            self._tut_front -= 1
            imgui.set_next_window_focus()
        shown, self.show_tutorial = ui.begin("Tutorial##tour", True)
        if shown:
            try:
                self._tutorial_body(k)
            except Exception as e:
                imgui.text_disabled(f"tutorial: {e}")
        imgui.end()

    def _tutorial_body(self, k: float) -> None:
        foot = imgui.get_frame_height_with_spacing() + 14 * k
        imgui.begin_child("##tutlist", _v2(190 * k, -foot))
        for i, (title, _items) in enumerate(STEPS):
            if i == len(STEPS) - 1:
                imgui.separator()
            label = tr(title) if i == len(STEPS) - 1 else f"{i + 1}. {tr(title)}"
            if ui.selectable(label + f"##tut{i}", i == self.tut_step):
                self.open_tutorial(i)
        imgui.end_child()
        imgui.same_line()
        imgui.begin_child("##tutpage", _v2(0, -foot))
        if self._tut_top:
            self._tut_top = False
            imgui.set_scroll_y(0.0)
        title, items = STEPS[self.tut_step]
        imgui.text_colored(_v4(1.0, 0.75, 0.3), tr(title))
        imgui.separator()
        for n, it in enumerate(items):
            getattr(self, "_tut_" + it[0])(*it[1:])
            if n < len(items) - 1:
                imgui.spacing()
        imgui.end_child()
        # the foot: do not show again / back / next
        imgui.separator()
        again = bool(_settings.get("show_tutorial", True))
        ch, v = ui.checkbox("Do not show it again##tut", not again)
        if ch:
            _settings.set("show_tutorial", not v)
        last = self.tut_step == len(STEPS) - 1
        imgui.same_line()
        imgui.text_disabled(tr("Step {0} of {1}").replace("{0}", str(self.tut_step + 1)).replace("{1}", str(len(STEPS))))
        imgui.same_line()
        if self.tut_step and imgui.button("< Back##tut"):
            self.open_tutorial(self.tut_step - 1)
        imgui.same_line()
        if imgui.button("Finish##tut" if last else "Next >##tut"):
            if last:
                self.show_tutorial = False
            else:
                self.open_tutorial(self.tut_step + 1)
        if self.tut_msg:
            imgui.same_line()
            imgui.text_colored(_v4(1.0, 0.8, 0.4), self.tut_msg)

    # ------------------------------------------------------------------------------------------- what a step shows
    def _tut_p(self, text: str) -> None:
        imgui.text_wrapped(tr(text))

    def _tut_keys(self, rows) -> None:
        if not imgui.begin_table("##tutkeys", 2):
            return
        imgui.table_setup_column("k", imgui.TableColumnFlags_.width_fixed.value, 105 * self.ui_scale())
        imgui.table_setup_column("t", imgui.TableColumnFlags_.width_stretch.value)
        for key, text in rows:
            imgui.table_next_row()
            imgui.table_next_column()
            imgui.text_colored(_v4(0.45, 0.8, 1.0), self.key_label(key[1:]) if key.startswith("@") else tr(key))
            imgui.table_next_column()
            imgui.text_wrapped(tr(text))
        imgui.end_table()

    def _tut_row(self, name: str) -> None:
        act, desc = BY_NAME[name]
        kind, _, arg = act.partition(":")
        if kind == "menu":
            imgui.text_disabled(tr("menu {0}").replace("{0}", tr(arg)))
        elif self.state.scene is None:
            imgui.text_disabled("-")
        elif imgui.small_button(f"{tr('Open')}##tut{name}"):
            self.tutorial_go(name)
        imgui.table_next_column()
        imgui.text_colored(_v4(0.95, 0.85, 0.6), tr(name).rstrip(". "))
        imgui.text_wrapped(tr(desc))

    def _tut_fn(self, names) -> None:
        if not imgui.begin_table("##tutfn" + names[0], 2):
            return
        imgui.table_setup_column("b", imgui.TableColumnFlags_.width_fixed.value, 88 * self.ui_scale())
        imgui.table_setup_column("t", imgui.TableColumnFlags_.width_stretch.value)
        for n in names:
            imgui.table_next_row()
            imgui.table_next_column()
            self._tut_row(n)
        imgui.end_table()

    def _tut_all(self) -> None:
        imgui.text_wrapped(tr("Everything the program does. Type a word to find it. To look for models, textures or objects too, use Search (Ctrl+F)."))
        ch, v = ui.input_text("search##tutfind", self.tut_find)
        if ch:
            self.tut_find = v
        words = self.tut_find.lower().split()
        found = 0
        for cat, rows in FUNCTIONS:
            names = [n for n, _a, d in rows if all(w in f"{n} {tr(n)} {d} {tr(d)}".lower() for w in words)]
            if names:
                found += len(names)
                imgui.spacing()
                imgui.text_colored(_v4(1.0, 0.75, 0.3), tr(cat))
                self._tut_fn(names)
        if not found:
            imgui.text_disabled(tr("Nothing with those words."))

    def _tut_lang(self) -> None:
        imgui.text_disabled("Language")
        for i, code in enumerate(language.codes()):
            if i:
                imgui.same_line()
            if imgui.radio_button(language.name(code) + "##tutlang", code == language.current()):
                language.set_language(code)
                _settings.set("language", code)

    def _tut_look(self) -> None:
        imgui.text_disabled("Theme")
        for i, (m, label) in enumerate((("light", "Light"), ("dark", "Dark"), ("black", "Black"), ("system", "System (as the computer)"))):
            if i:
                imgui.same_line()
            if imgui.radio_button(label + "##tutlook", _theme.mode() == m):
                _theme.set_mode(imgui, m)

    def _tut_folder(self) -> None:
        imgui.text_disabled(tr("Game folder: {0}").replace("{0}", str(getattr(self.state, "game_dir", "") or self.root)))


def light_up(ed, label: str) -> bool:
    """The section the tutorial just opened, for a few seconds: its title is drawn in orange.  -> a colour was pushed."""
    f = getattr(ed, "_lit_section", None)
    if not f or f[0] != label:
        return False
    if time.time() > f[1]:
        ed._lit_section = None
        return False
    imgui.push_style_color(imgui.Col_.header.value, _v4(0.80, 0.42, 0.10))
    return True
