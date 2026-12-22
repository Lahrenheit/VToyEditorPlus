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
    ("rounds", "how the match goes, after each round", "{1} = rounds of the red team, {2} = of the yellow one"),
)
TABLE = (("title", "title"), ("team_red", "line of the red team"), ("team_yellow", "line of the yellow team"),
         ("points", "heading of the points"), ("deaths", "heading of the deaths"))
HEARD = ("when somebody is frozen", "when the ice breaks", "the ice of a frozen mate")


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

    def _ft_load(self, rules: dict) -> None:
        from .. import freezetag
        self._ft = dict(rules, sounds=list(rules["sounds"]), texts={**freezetag.MESSAGES, **freezetag.BOARD, **rules["texts"]})

    def _ft_rules_now(self) -> dict:
        from .. import freezetag
        r = freezetag.full(self._ft)
        return dict(r, sounds=list(r["sounds"]))

    def _ft_rules(self, f: dict) -> None:
        _, f["clock"] = ui.drag_float(tr("minutes of a round (0 = no clock)") + "##ft7", float(f["clock"]), 0.1, 0.0, 60.0)
        imgui.text_wrapped(tr("At 00:00 the team with more players out of the ice wins the round; as many: nobody."))
        _, v = ui.input_int(tr("rounds to win the map (0 = the server's MAX_POINTS)") + "##ft6", int(f["rounds"]))
        f["rounds"] = max(0, min(99, int(v)))
        _, f["always"] = ui.checkbox(tr("those rounds always, whatever number the game's menu has") + "##ft10", bool(f["always"]))
        imgui.text_wrapped(tr("In the game's menu it is with the team deathmatch maps. The 99 points it puts by itself there are these rounds; another number chosen there is that many rounds."))
        _, f["win"] = ui.drag_float(tr("seconds between a round and the next one") + "##ft8", float(f["win"]), 0.1, 2.0, 30.0)
        _, f["thaw"] = ui.drag_float(tr("seconds next to him to thaw him") + "##ft1", float(f["thaw"]), 0.1, 0.5, 30.0)
        _, f["together"] = ui.checkbox(tr("two team mates free him in half the time") + "##ft9", bool(f["together"]))
        _, f["auto"] = ui.drag_float(tr("seconds to get out alone (0 = only a team mate frees him)") + "##ft2", float(f["auto"]), 1.0, 0.0, 600.0)
        _, r = ui.drag_float(tr("how near (m)") + "##ft3", f["radius"] / 100.0, 0.05, 0.5, 10.0)
        f["radius"] = int(round(r * 100))
        _, f["no_death"] = ui.checkbox(tr("without dying: held in the ice with 1 of life, all of it back when freed") + "##ftnd",
                                       bool(f["no_death"]))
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
