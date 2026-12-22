"""vtoy/assets/search_index.json: the texts inside every section, window and menu of the editor, for its search (Ctrl+F).

    python tools/make_search_index.py            writes it          python tools/make_search_index.py --check   is it up to date?

Read from the source: the labels and texts a section draws (in the methods it calls too, unless they are a section of their own),
each with what opens it, as in FUNCTIONS of vtoy/app/tutorial.py.  tests/test_search.py asks to run it again after a change."""
from __future__ import annotations

import ast
import glob
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "vtoy", "assets", "search_index.json")
LABELS = {"button", "small_button", "checkbox", "radio_button", "drag_float", "drag_float3", "drag_int", "slider_float", "slider_int",
          "combo", "input_text", "input_int", "input_float", "color_edit3", "color_edit4", "tree_node", "menu_item", "begin_menu", "tr",
          "selectable", "begin_combo", "separator_text"}
TEXTS = {"text_wrapped", "text", "text_disabled", "text_colored", "set_tooltip", "wrapped", "bullet_text"}
WINDOWS = {"win_textures": "wnd:Scene Textures", "win_models": "wnd:Models (.nfo)"}      # always there: brought to the front
MENUS = ("main_menu", "textures_menu", "objects_menu", "shortcuts_menu")


def _name(c: ast.Call) -> str:
    return getattr(c.func, "attr", getattr(c.func, "id", ""))


def _consts(node) -> list:
    """The texts of an argument (a list of choices too); of one with values in it, nothing."""
    if isinstance(node, ast.Constant):
        return [node.value] if isinstance(node.value, str) else []
    if isinstance(node, (ast.List, ast.Tuple)):
        return [x for e in node.elts for x in _consts(e)]
    if isinstance(node, ast.IfExp):
        return _consts(node.body) + _consts(node.orelse)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _consts(node.left)
    if isinstance(node, ast.Call) and _name(node) == "tr" and node.args:
        return _consts(node.args[0])
    return []


def _keep(s: str) -> str:
    s = s.split("##")[0].strip()
    return s if len(s) >= 3 and sum(c.isalpha() for c in s) >= 3 and "{" not in s and not s.startswith(("*.", "mp_%", "%")) else ""


def build() -> dict:
    sys.path.insert(0, ROOT)
    tut = ast.parse(open(os.path.join(ROOT, "vtoy", "app", "tutorial.py"), encoding="utf-8").read())
    functions = next(ast.literal_eval(n.value) for n in tut.body
                     if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "FUNCTIONS")
    opens = {a.split(":", 1)[1]: a for _c, rows in functions for _n, a, _d in rows if a[:3] in ("sec", "dbg", "win")}
    methods = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "vtoy", "app", "*.py"))):
        if os.path.basename(f) in ("tutorial.py", "search.py"):
            continue
        for c in ast.parse(open(f, encoding="utf-8").read()).body:
            if isinstance(c, ast.ClassDef):
                for m in c.body:
                    if isinstance(m, ast.FunctionDef):
                        methods.setdefault(m.name, m)

    def headers(fn) -> list:
        return [n.args[0].value for n in ast.walk(fn) if isinstance(n, ast.Call) and _name(n) == "_header" and n.args
                and isinstance(n.args[0], ast.Constant)]

    def collect(fn, out: list, seen: set) -> None:
        seen.add(fn.name)
        for n in ast.walk(fn):
            if not isinstance(n, ast.Call):
                continue
            k = _name(n)
            if k in LABELS or k in TEXTS:
                args = n.args[:3:2] if k == "combo" else n.args[1:2] if k == "text_colored" else n.args[:1]
                for a in args:
                    for s in _consts(a):
                        s = _keep(s)
                        if s and s not in out:
                            out.append(s)
            m = methods.get(k)
            if m is not None and isinstance(n.func, ast.Attribute) and getattr(n.func.value, "id", "") == "self" \
                    and k not in seen and not headers(m) and not k.startswith(("load", "run", "log", "rebake", "win_", "_open")):
                collect(m, out, seen)

    found = {}
    for name, fn in methods.items():
        hs = headers(fn)
        act = opens.get(hs[0]) if len(hs) == 1 else None
        if act is None and name.startswith("win_"):              # a window with its switch
            sw = {n.attr for n in ast.walk(fn) if isinstance(n, ast.Attribute) and n.attr.startswith("show_")} | \
                 {n.value for n in ast.walk(fn) if isinstance(n, ast.Constant) and str(n.value).startswith("show_")}
            act = next((opens[s] for s in sorted(sw) if s in opens), None)
        act = act or WINDOWS.get(name)
        if act:
            out = found.setdefault(act, [])
            collect(fn, out, set())

    def menu(node, where: str) -> None:
        """The entries of a menu bar's method, each with the menu it is in."""
        for n in ast.iter_child_nodes(node):
            if isinstance(n, ast.If):
                b = next((c for c in ast.walk(n.test) if isinstance(c, ast.Call) and _name(c) == "begin_menu"), None)
                if b is not None and b.args and isinstance(b.args[0], ast.Constant) and not isinstance(n.test, ast.UnaryOp):
                    title = _keep(b.args[0].value)
                    if where and title:
                        found.setdefault("menu:" + where, []).append(title)
                    for x in n.body:
                        menu(ast.Module([x], []), where or title)
                    continue
            if isinstance(n, ast.Call) and _name(n) == "menu_item" and n.args and where:
                for s in _consts(n.args[0]):
                    if _keep(s):
                        found.setdefault("menu:" + where, []).append(_keep(s))
            if isinstance(n, ast.For):                              # for key, label in ((..., "Sky"), ...): menu_item(label)
                if any(isinstance(c, ast.Call) and _name(c) == "menu_item" for c in ast.walk(n)) and isinstance(n.iter, ast.Tuple):
                    for e in n.iter.elts:
                        t = _consts(e)
                        if t and _keep(t[-1]) and where:
                            found.setdefault("menu:" + where, []).append(_keep(t[-1]))
            if isinstance(n, ast.Call) and getattr(getattr(n.func, "value", None), "id", "") == "self" and _name(n) in methods \
                    and _name(n).endswith(("_menu", "_menu_more", "_menu_plus7", "_settings")) and where:
                menu(methods[_name(n)], where)
            menu(n, where)

    menu(methods["main_menu"], "")
    for m in MENUS[1:]:
        title = min(((n.lineno, n.args[0].value) for n in ast.walk(methods[m]) if isinstance(n, ast.Call) and _name(n) == "begin_menu"
                     and isinstance(n.args[0], ast.Constant)))[1]
        menu(methods[m], title)
    return {k: list(dict.fromkeys(v)) for k, v in sorted(found.items())}


def main() -> int:
    text = json.dumps(build(), ensure_ascii=False, indent=0, sort_keys=True) + "\n"
    if "--check" in sys.argv:
        ok = os.path.isfile(OUT) and open(OUT, encoding="utf-8").read() == text
        print("up to date" if ok else "run tools/make_search_index.py")
        return 0 if ok else 1
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    d = json.loads(text)
    print(f"{OUT}: {len(d)} places, {sum(map(len, d.values()))} texts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
