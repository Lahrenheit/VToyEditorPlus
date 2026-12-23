"""Search (Ctrl+F): one box for everything - the editor's functions, the options inside them, menus and keys, the objects of the open
map, models, textures, maps, sounds and animations.  A click on a result opens it, selects it or shows it.

Every word typed must be there, in any order, without caring for capitals or accents; the English text of a label counts too.
The options come from vtoy/assets/search_index.json (tools/make_search_index.py)."""
from __future__ import annotations

import json
import os
import re
import unicodedata

from imgui_bundle import imgui

from .. import language
from ..language import tr
from . import keymap, ui
from .tutorial import BY_NAME, FUNCTIONS

GROUPS = ("Functions", "Options", "Menus and keys", "In this map", "Models", "Textures", "Maps", "Sounds", "Animations",
          "Torrente, el juego")
FEW, MANY = 6, 400                      # results of a group among all, and when it is the only one
# what a kind of object is called by people (its own name is found too)
KINDS = {
    "mp_salud": "health pack", "mp_botikin": "health pack", "mp_cstartpoint": "start point", "mp_flag": "flag", "mp_door": "door",
    "mp_soundsource": "sound", "mp_ccar": "car", "mp_coxe": "car", "mp_moto": "motorbike", "mp_bomba": "bomb", "mp_bombzone": "bomb zone",
    "mp_boton": "button", "mp_camerastartposition": "camera", "cparticlesystem": "particles (smoke, fire, water)", "cglass": "glass",
    "ventilador": "fan", "vagonmetro": "underground wagon", "rendernfo": "model", "animatedrendernfo": "animated model",
    "mp_generador": "generator", "mp_lightcontrol": "light switch", "mp_personaje": "character",
}


def kind_name(what: str) -> str:
    """'health pack' in the language of now (kept apart as 'kind/health pack': 'light' is also the name of a theme)."""
    t = tr("kind/" + what) if what else ""
    return t[5:] if t.startswith("kind/") else t


def plain(s: str) -> str:
    """Small letters without accents: how both sides are compared."""
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if not unicodedata.combining(c))


def options() -> dict:
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "search_index.json")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def snippet(text: str, words, width: int = 85) -> str:
    """A long text cut around the first word found."""
    if len(text) <= width:
        return text
    at = max(0, min((i for i in (plain(text).find(w) for w in words) if i >= 0), default=0) - 30)
    if at:
        at = text.find(" ", at) + 1
    cut = text[at:at + width]
    return ("... " if at else "") + (cut.rsplit(" ", 1)[0] + " ..." if at + width < len(text) else cut)


def inside(h, words) -> bool:
    """The words are only a piece of other words there ("plaza" in "Reemplazar")."""
    t = plain(f"{h.text} {h.note}")
    return all(w in t for w in words) and not all(re.search(r"(?<![a-z0-9])" + re.escape(w), t) for w in words)


class Hit:
    """A result: ``text`` (what is read), ``note`` (where it is, in grey), ``run`` (what a click does), ``tex`` (a picture to show)."""
    __slots__ = ("text", "note", "run", "tex")

    def __init__(self, text, note, run, tex=""):
        self.text, self.note, self.run, self.tex = text, note, run, tex


class SearchPanel:
    def search_init(self) -> None:
        self.show_search = False
        self.srch_q = ""
        self.srch_group = 0                          # 0 = all of them, else GROUPS[n - 1]
        self._srch_focus = False
        self._srch_key = None
        self._srch_hits = {}
        self._srch_fixed = None                      # (language, rows that do not change with the map)

    def open_search(self) -> None:
        self.show_search, self._srch_focus = True, True

    # ----------------------------------------------------------------------------------------------- what is searched
    def _search_go(self, act: str) -> None:
        """Open a place of the index: sec: / dbg: / win: as in the tutorial, wnd: a window that is always there."""
        kind, _, arg = act.partition(":")
        if kind == "wnd":
            try:
                imgui.set_window_collapsed(tr(arg), False)
                imgui.set_window_focus(tr(arg))
            except Exception:
                pass
        elif kind != "menu":
            name = next((n for n, (a, _d) in BY_NAME.items() if a == act), None)
            if name:
                self.tutorial_go(name)

    def _search_fixed(self) -> dict:
        """Functions, options, menus and keys, in the language of now: {group: [(what is compared, Hit)]}."""
        lang = language.current()
        if self._srch_fixed is not None and self._srch_fixed[0] == lang:
            return self._srch_fixed[1]
        out = {g: [] for g in GROUPS[:3]}
        for cat, rows in FUNCTIONS:
            for n, act, d in rows:
                note = tr("menu {0}").replace("{0}", tr(act[5:])) + " - " + tr(d) if act.startswith("menu:") else tr(d)
                out["Functions"].append((plain(f"{n} {tr(n)} {d} {tr(d)} {tr(cat)}"),
                                         Hit(tr(n).rstrip(". "), note, None if act.startswith("menu:") else lambda n=n: self.tutorial_go(n))))
        first = {}
        for n, (act, _d) in BY_NAME.items():
            first.setdefault(act, n)
        for act, texts in options().items():
            kind, _, arg = act.partition(":")
            for t in texts:
                if kind == "menu":
                    if t not in BY_NAME:
                        out["Menus and keys"].append((plain(f"{t} {tr(t)}"),
                                                      Hit(tr(t).rstrip(". "), tr("menu {0}").replace("{0}", tr(arg)), None)))
                    continue
                where = tr(first.get(act, arg)).rstrip(". ")
                out["Options"].append((plain(f"{t} {tr(t)}"), Hit(tr(t), where, lambda a=act: self._search_go(a))))
        for a, _k, label, _g in keymap.ACTIONS:
            out["Menus and keys"].append((plain(f"{label} {tr(label)}"), Hit(tr(label), "@" + a, None)))
        for k, label in keymap.FIXED:
            out["Menus and keys"].append((plain(f"{label} {tr(label)}"), Hit(tr(label), tr(k), None)))
        self._srch_fixed = (lang, out)
        return out

    def _search_pick(self, kind: str, obj, label: str) -> None:
        """Select an object of the map and take the camera to it."""
        from .state import Selection
        st = self.state
        if kind in ("light", "decal"):
            st.select_opt(kind, obj)
        elif not st.is_locked(obj, kind):
            st.selection = Selection(kind, obj, label)
        box = self._obj_place(kind, obj)
        if box is not None:
            self._go_to_box(*box)

    def _search_map(self) -> list:
        """The objects of the open map: modules, meshes, props, lights and decals, by name, kind, alias, model, sound, texture."""
        st = self.state
        sc, op = st.scene, st.opt
        out = []

        def alias(o) -> str:
            try:
                return st.alias(o) or ""
            except Exception:
                return ""

        def add(kind, obj, text, more, note, label):
            a = alias(obj)
            out.append((plain(f"{a} {text} {more}"),
                        Hit(f"[{a}] {text}" if a else text, note, lambda: self._search_pick(kind, obj, label))))
        for r in sc.modules:
            name, cls = str(r.object_name).rstrip("\0"), str(r.clean_name)
            what = KINDS.get(cls.lower(), "")
            said = kind_name(what)
            files = [str(v).rstrip("\0") for v in getattr(r.parsed, "__dict__", {}).values() if isinstance(v, str) and len(v) > 2]
            files = list(dict.fromkeys(files))
            add("module", r, f"{name or cls}" + (f"  ({said})" if said else ""), f"{cls} {what} {' '.join(files)}",
                "  ".join([cls] + files), name or cls)
        if op is not None:
            words = {"mesh": tr("mesh"), "prop": tr("prop"), "light": kind_name("light"), "decal": tr("decal")}
            tex_of = []
            for i, m in enumerate(op.meshes):
                t = list(dict.fromkeys(str(x) for mat in m.materials for x in mat.textures if str(x)))
                tex_of.append(t)
                add("mesh", m, f"{words['mesh']} {i}", "mesh " + " ".join(t), ", ".join(t[:4]) + (" ..." if len(t) > 4 else ""), f"mesh {i}")
            for i, p in enumerate(op.props):
                k = int(p.mesh_index)
                t = tex_of[k] if 0 <= k < len(tex_of) else []
                add("prop", p, f"{words['prop']} {i}", "prop " + " ".join(t), ", ".join(t[:4]), f"prop {i}")
            for i, li in enumerate(op.lights):
                add("light", li, f"{words['light']} {i}", f"light {li.type.name}", li.type.name.lower(), f"light {i}")
            for i, d in enumerate(op.decals):
                add("decal", d, f"{words['decal']} {i}", f"decal {d.name}", str(d.name), f"decal {i}")
        return out

    def _search_model(self, name: str) -> None:
        self.models_kind, self.models_filter = 0, name.replace("\\", "/").split("/")[-1]      # (alone in the list, with its buttons)
        self.model_sel = name
        self.show_preview(name)
        self._search_go("wnd:Models (.nfo)")

    def _search_texture(self, name: str) -> None:
        self.tex_selected = name
        self._search_go("wnd:Scene Textures")

    def _search_scene(self, name: str) -> None:
        st = self.state
        if name == st.scene_name:
            return
        if st.dirty_scene or st.dirty_map:           # (asks what to do with the changes)
            self._recent_pending, self.pending_popup = name, "recentload"
        else:
            self.load(name)

    def _search_key(self, name: str) -> None:
        self.key_sel = name
        self._search_go("sec:Animations (.key): speed and route")

    def _search_library(self, name: str) -> None:
        self.show_library_preview(name)

    def search(self, query: str) -> dict:
        """{group: [Hit]} of the groups with something."""
        words = plain(query).split()
        if not words or sum(map(len, words)) < 2:
            return {}
        st = self.state
        out = {}

        def match(text: str) -> bool:
            return all(w in text for w in words)

        def first_the_name(h: Hit):                  # what has the words in its name before what has them in its note
            t = plain(h.text)
            whole = all(re.search(r"(?<![a-z0-9])" + re.escape(w), t) for w in words)
            return 0 if whole else 1 if all(w in t for w in words) else 2

        for g, rows in self._search_fixed().items():
            hits = [h for t, h in rows if match(t)]
            hits.sort(key=lambda h: (first_the_name(h), len(h.text) > 110))
            seen, keep = set(), []
            for h in hits:                           # (the same label twice in the same place: once)
                if (h.text, h.note) not in seen:
                    seen.add((h.text, h.note))
                    keep.append(h)
            out[g] = keep
        if st.scene is not None:
            out["In this map"] = [h for t, h in self._search_map() if match(t)]
        out["Models"] = [Hit(n[5:] if n.lower().startswith("nfos/") else n, "", lambda n=n: self._search_model(n))
                         for n in st.nfo_names() if match(plain(n))]
        used = {plain(os.path.splitext(t)[0]) for t in st.scene_textures()} if st.scene is not None else set()
        tex = [p[5:] for p in st.fs.list("texs", ".tex") if match(plain(p[5:]))]
        tex.sort(key=lambda n: (plain(os.path.splitext(n)[0]) not in used, n))
        here = tr("used in this map")
        out["Textures"] = [Hit(n, here if plain(os.path.splitext(n)[0]) in used else "", lambda n=n: self._search_texture(n), n)
                           for n in tex]
        out["Maps"] = [Hit(n, tr("open now") if n == st.scene_name else "", lambda n=n: self._search_scene(n))
                       for n in st.scene_names() if match(plain(n))]
        try:
            snd = st.sound_names()
        except Exception:
            snd = []
        out["Sounds"] = [Hit(n, tr("click: listen"), lambda n=n: self.play_sound(n)) for n in snd if match(plain(n))]
        out["Animations"] = [Hit(n, "", lambda n=n: self._search_key(n)) for n in st.fs.list("keys", ".key") if match(plain(n))]
        if st.library is not None:
            try:
                out["Torrente, el juego"] = [Hit(n, "", lambda n=n: self._search_library(n)) for n in st.library.models()
                                             if match(plain(n))]
            except Exception:
                pass
        out = {g: h for g, h in out.items() if h}
        return dict(sorted(out.items(), key=lambda gh: all(inside(h, words) for h in gh[1])))      # (those groups, at the end)

    # ---------------------------------------------------------------------------------------------------- the window
    def win_search(self) -> None:
        if not getattr(self, "show_search", False):
            return
        k = self.ui_scale()
        width = 560 * k
        imgui.set_next_window_pos(_v2(max(10.0, min(620.0, self.win_w - width - 10)), 70), imgui.Cond_.first_use_ever.value)
        imgui.set_next_window_size(_v2(width, min(600 * k, max(300.0, self.win_h - 100))), imgui.Cond_.first_use_ever.value)
        focus = self._srch_focus
        if focus:
            imgui.set_next_window_focus()
        shown, self.show_search = ui.begin("Search##everything", True)
        if shown:
            try:
                self._search_body(focus)
            except Exception as e:
                imgui.text_disabled(f"search: {e}")
        imgui.end()

    def _search_body(self, focus: bool) -> None:
        import glfw
        if focus:
            imgui.set_keyboard_focus_here()
            self._srch_focus = False
        imgui.push_item_width(-1)
        ch, v = ui.input_text("##srchq", self.srch_q)
        imgui.pop_item_width()
        if ch:
            self.srch_q = v
        if len(self.srch_q.strip()) < 2:
            imgui.text_wrapped(tr("Type any word: a function, an option, a model, a texture, a map, a sound, an object of this map..."))
            return
        st = self.state
        sc = st.scene
        key = (self.srch_q, st.scene_name if sc is not None else "", id(sc), len(sc.modules) if sc is not None else 0, id(st.geometry),
               len(st.fs.index), language.current())
        if ch or key != self._srch_key:              # (not every frame: only when what is typed, or the map, changes)
            self._srch_key = key
            self._srch_hits = self.search(self.srch_q)
        hits = self._srch_hits
        total = sum(map(len, hits.values()))
        names = list(hits)
        cur = GROUPS[self.srch_group - 1] if self.srch_group else ""
        if cur and cur not in hits:                  # the group chosen has nothing with this word: all of them
            cur = ""
        for i, g in enumerate([""] + names):
            if i:
                imgui.same_line()
                if imgui.get_content_region_avail().x < 130 * self.ui_scale():
                    imgui.new_line()
            lit = g == cur
            if lit:
                imgui.push_style_color(imgui.Col_.button.value, _v4(0.85, 0.55, 0.1))
            if imgui.small_button(f"{tr(g) if g else tr('All')} ({len(hits[g]) if g else total})##srchg{i}"):
                self.srch_group = GROUPS.index(g) + 1 if g else 0
            if lit:
                imgui.pop_style_color()
        imgui.separator()
        if not total:
            imgui.text_disabled(tr("Nothing with those words."))
            return
        words = plain(self.srch_q).split()
        run = None
        if self.key_edge(glfw.KEY_ENTER):            # Enter: the first one that can be opened
            run = next((h.run for g in names if not cur or g == cur for h in hits[g] if h.run), None)
        imgui.begin_child("##srchlist", _v2(0, 0))
        for g in names:
            if cur and g != cur:
                continue
            rows = hits[g]
            imgui.text_colored(_v4(1.0, 0.75, 0.3), f"{tr(g)} ({len(rows)})")
            for i, h in enumerate(rows[:MANY if cur else FEW]):
                run = self._search_row(h, words, f"{g}{i}") or run
            if len(rows) > (MANY if cur else FEW):
                if cur:
                    imgui.text_disabled(tr("... and {0} more: type another word").replace("{0}", str(len(rows) - MANY)))
                elif imgui.small_button(tr("See all {0}").replace("{0}", str(len(rows))) + f"##srcha{g}"):
                    self.srch_group = GROUPS.index(g) + 1
            imgui.spacing()
        imgui.end_child()
        if run is not None:
            self._try(run)

    def _search_row(self, h: Hit, words, uid: str):
        """One result.  -> what to do when it was clicked."""
        note = self.key_label(h.note[1:]) if h.note.startswith("@") else h.note
        text = snippet(h.text, words)
        out = None
        if h.run is None:
            imgui.bullet_text(text)
        elif ui.selectable(f"{text}##srch{uid}", False):
            out = h.run
        if h.tex and imgui.is_item_hovered():
            self._search_picture(h.tex)
        if note:
            imgui.same_line()
            if imgui.get_content_region_avail().x < imgui.calc_text_size(snippet(note, words, 70)).x:
                imgui.new_line()
                imgui.indent()
                imgui.text_disabled(snippet(note, words, 90))
                imgui.unindent()
            else:
                imgui.text_disabled(snippet(note, words, 70))
        return out

    def _search_picture(self, name: str) -> None:
        from .editor import image
        imgui.begin_tooltip()
        try:
            image(self.gl.texture(name), 160.0)
            t = self.state.fs.texture(name)
            if t:
                imgui.text(f"{t.width} x {t.height}")
        finally:
            imgui.end_tooltip()


def _v2(x, y):
    return imgui.ImVec2(x, y)


def _v4(r, g, b, a=1.0):
    return imgui.ImVec4(r, g, b, a)
