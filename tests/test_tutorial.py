"""v1.0.62: Help > Tutorial (vtoy/app/tutorial.py): its list has every tool, opens things that exist, and is translated."""
import ast
import glob
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tests")]


def _tables():
    """FUNCTIONS and STEPS, read without imgui."""
    out = {}
    for n in ast.parse(open(os.path.join(HERE, "vtoy", "app", "tutorial.py"), encoding="utf-8").read()).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("FUNCTIONS", "STEPS"):
            out[n.targets[0].id] = ast.literal_eval(n.value)
    return out["FUNCTIONS"], out["STEPS"]


SRC = "\n".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(HERE, "vtoy", "app", "*.py")))


def test_every_tool_is_in_the_list():
    functions, steps = _tables()
    rows = [r for _c, rr in functions for r in rr]
    names = [n for n, _a, _d in rows]
    assert len(names) == len(set(names))
    headers = set(re.findall(r'_header\("([^"]*)"', SRC))
    shown = {a[4:] for _n, a, _d in rows if a[:4] in ("sec:", "dbg:")}
    assert shown <= headers, shown - headers
    # a new section goes in FUNCTIONS (vtoy/app/tutorial.py); these two: the .opt files, and one the menus no longer show
    assert headers - shown <= {"Maps list", "Weather and sky (presets)"}, headers - shown
    for _n, a, _d in rows:
        kind, _, arg = a.partition(":")
        assert kind in ("sec", "dbg", "win", "zip", "menu")
        if kind == "win":
            assert f"self.{arg} = " in SRC or f'getattr(self, "{arg}"' in SRC, arg
        if kind == "menu":
            assert f'begin_menu("{arg}")' in SRC
    for _t, items in steps:
        for it in items:
            assert it[0] in ("p", "keys", "fn", "all", "lang", "look", "folder")
            assert it[0] != "fn" or set(it[1]) <= set(names), set(it[1]) - set(names)


@pytest.mark.parametrize("code", ["es", "pt", "en"])
def test_it_is_translated(code):
    functions, steps = _tables()
    ns = {}
    exec(open(os.path.join(HERE, "vtoy", "language", code + ".py"), encoding="utf-8").read(), ns)
    texts = [c for c, _r in functions] + [x for _c, rr in functions for n, _a, d in rr for x in (n, d)] + [t for t, _i in steps]
    for _t, items in steps:
        for it in items:
            texts += [it[1]] if it[0] == "p" else [r[1] for r in it[1]] if it[0] == "keys" else []
    assert not [t for t in texts if t not in ns["TEXT"]]


def test_the_keys_it_names():
    from vtoy.app import keymap
    _f, steps = _tables()
    keys = [k for _t, items in steps for it in items if it[0] == "keys" for k, _x in it[1]]
    assert all(k[1:] in keymap.DEFAULTS for k in keys if k.startswith("@"))
    # the ones written inside a sentence
    assert [keymap.DEFAULTS[a] for a in ("front", "side", "persp", "palette", "undo")] == ["F7", "F8", "F5", "Ctrl+P", "Ctrl+Z"]


def test_the_search_index_is_up_to_date():
    """The options the search (Ctrl+F) knows: after changing a panel, python tools/make_search_index.py"""
    sys.path.insert(0, os.path.join(HERE, "tools"))
    import json
    import make_search_index as M
    with open(M.OUT, encoding="utf-8") as f:
        assert json.load(f) == json.loads(json.dumps(M.build()))
