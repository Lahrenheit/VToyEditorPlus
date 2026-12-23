"""The editor's keyboard shortcuts: one table, every key the user can change (menu Shortcuts), saved in
vtoy_editor.json under ``keymap`` ({action: "Ctrl+Shift+Z"}).  No glfw here (the editor resolves key names with it),
so the table can be checked without a window.

A combination is ``[Ctrl+][Shift+][Alt+]KEY``; the modifiers must match exactly (H and Shift+H are two shortcuts).
KEY is a glfw key name: A..Z, 0..9, F1..F12, DELETE, INSERT, HOME, END, PAGE_UP, PAGE_DOWN, LEFT, RIGHT, UP, DOWN,
BACKSPACE, TAB, ENTER, SPACE, LEFT_BRACKET, RIGHT_BRACKET, COMMA, PERIOD, MINUS, EQUAL, SEMICOLON, APOSTROPHE, SLASH,
BACKSLASH, GRAVE_ACCENT, KP_0..KP_9, KP_ADD, KP_SUBTRACT ...  Written the friendly way too: Del, Esc, PgUp, [, ], ",", "."
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

# (action, default key, what it does, group).  The order is the order of the Shortcuts window.
ACTIONS: List[Tuple[str, str, str, str]] = [
    ("undo", "Ctrl+Z", "Undo", "Edit"),
    ("redo", "Ctrl+Y", "Redo", "Edit"),
    ("redo2", "Ctrl+Shift+Z", "Redo (second key)", "Edit"),
    ("copy", "Q", "Copy the selection (the copy follows the pointer)", "Edit"),
    ("delete", "DELETE", "Delete the selection", "Edit"),
    ("search", "Ctrl+F", "Search everything (functions, models, textures, maps, objects)", "Edit"),
    ("palette", "Ctrl+P", "Find a tool (command search)", "Edit"),
    ("prev_look", "Ctrl+Shift+L", "Copy fog / sky / camera planes from the previous map", "Edit"),
    ("spawn_left", "Ctrl+LEFT", "Turn the selected start point (or object) 45 degrees left", "Edit"),
    ("spawn_right", "Ctrl+RIGHT", "Turn the selected start point (or object) 45 degrees right", "Edit"),
    ("save", "Ctrl+S", "Save scene (and edited map)", "File"),
    ("shot", "F12", "Screenshot (as on screen)", "File"),
    ("shot_hq", "Shift+F12", "Screenshot in high quality (supersampled, without the editor's marks)", "File"),
    ("hud", "F1", "Help on the screen on / off", "View"),
    ("fullscreen", "F11", "Full screen", "View"),
    ("hide", "H", "Hide the selection", "View"),
    ("show_all", "Shift+H", "Show all hidden objects", "View"),
    ("hide_all", "Ctrl+Shift+H", "Hide everything (meshes, props, modules)", "View"),
    ("isolate", "I", "Isolate the selection", "View"),
    ("cut", "K", "Height cut on / off", "View"),
    ("persp", "F5", "Perspective view", "View"),
    ("top", "F6", "Top view (orthographic)", "View"),
    ("front", "F7", "Front view (orthographic)", "View"),
    ("side", "F8", "Side view (orthographic)", "View"),
    ("tool_select", "1", "Tool: select", "Tools"),
    ("tool_move", "2", "Tool: move", "Tools"),
    ("tool_rotate", "3", "Tool: rotate / tilt", "Tools"),
    ("tool_scale", "4", "Tool: scale", "Tools"),
    ("tool_pen", "5", "Tool: pen (crop)", "Tools"),
    ("tool_fill", "6", "Tool: fill", "Tools"),
    ("tool_measure", "7", "Tool: measure", "Tools"),
    ("tool_collision", "8", "Tool: collision", "Tools"),
    ("tool_paint", "9", "Tool: paint faces", "Tools"),
    ("tool_shoot", "0", "Tool: test shot", "Tools"),
    ("pen_back", "BACKSPACE", "Pen: take back the last point", "Tools"),
]
DEFAULTS: Dict[str, str] = {a: k for a, k, _d, _g in ACTIONS}
LABELS: Dict[str, str] = {a: d for a, _k, d, _g in ACTIONS}

# keys the editor uses that are not in the table (shown in the Shortcuts window, not changeable)
FIXED: List[Tuple[str, str]] = [
    ("W A S D", "Walk / fly"),
    ("Shift (held)", "Move faster"),
    ("Right mouse button (held)", "Look around"),
    ("Alt", "Fly mode on / off (pointer captured)"),
    ("Space / E, C / Ctrl", "Fly mode: up, down"),
    ("Esc", "Leave fly mode / cancel a copy"),
    ("Enter / left click", "Drop the copy that follows the pointer"),
    ("G / R / T (held) + mouse", "Move / rotate / scale the selection"),
    ("X / Y / Z (held)", "Lock the move to one axis"),
    ("V (held)", "Snap a corner to another object's corner"),
    ("Mouse wheel", "Zoom in the top / front / side views"),
    ("Ctrl+1 ... Ctrl+9", "Go to a saved view"),
    ("Ctrl+Shift+1 ... 9", "Save this view"),
    ("Ctrl+click", "Add to the group"),
    ("Shift+drag", "Select with a rectangle"),
    ("Shift+click (Paint faces)", "Take the texture of a face"),
]
FIXED_COMBOS = {"ESCAPE", "W", "A", "S", "D", "E", "C", "SPACE", "G", "R", "T", "X", "Y", "Z", "V",
                "ENTER"} | {f"Ctrl+{n}" for n in range(1, 10)} | {f"Ctrl+Shift+{n}" for n in range(1, 10)}

ALIASES = {"DEL": "DELETE", "SUPR": "DELETE", "ESC": "ESCAPE", "INS": "INSERT", "PGUP": "PAGE_UP", "PGDN": "PAGE_DOWN",
           "PAGEUP": "PAGE_UP", "PAGEDOWN": "PAGE_DOWN", "RETURN": "ENTER", "BKSP": "BACKSPACE", "[": "LEFT_BRACKET",
           "]": "RIGHT_BRACKET", ",": "COMMA", ".": "PERIOD", "-": "MINUS", "=": "EQUAL", ";": "SEMICOLON",
           "'": "APOSTROPHE", "/": "SLASH", "\\": "BACKSLASH", "`": "GRAVE_ACCENT", "SPACEBAR": "SPACE",
           "ARRIBA": "UP", "ABAJO": "DOWN", "IZQUIERDA": "LEFT", "DERECHA": "RIGHT"}
MODS = ("Ctrl", "Shift", "Alt")
_MOD_ALIASES = {"CTRL": "Ctrl", "CONTROL": "Ctrl", "STRG": "Ctrl", "SHIFT": "Shift", "MAYUS": "Shift", "ALT": "Alt"}

# keys the Shortcuts window listens to while it waits for a new key
CAPTURE_KEYS = ([chr(c) for c in range(ord("A"), ord("Z") + 1)] + [str(n) for n in range(10)]
                + [f"F{n}" for n in range(1, 13)]
                + ["DELETE", "INSERT", "HOME", "END", "PAGE_UP", "PAGE_DOWN", "LEFT", "RIGHT", "UP", "DOWN", "BACKSPACE",
                   "TAB", "ENTER", "SPACE", "LEFT_BRACKET", "RIGHT_BRACKET", "COMMA", "PERIOD", "MINUS", "EQUAL",
                   "SEMICOLON", "APOSTROPHE", "SLASH", "BACKSLASH", "GRAVE_ACCENT"]
                + [f"KP_{n}" for n in range(10)] + ["KP_ADD", "KP_SUBTRACT", "KP_MULTIPLY", "KP_DIVIDE", "KP_ENTER"])
_KNOWN = set(CAPTURE_KEYS) | {"ESCAPE", "LEFT_ALT"}


def normalize(combo: str) -> Optional[str]:
    """'ctrl + shift + z' -> 'Ctrl+Shift+Z'; None when it is not a key combination this editor can read."""
    if not combo or not str(combo).strip():
        return None
    s = str(combo).strip()
    parts = [p.strip() for p in (s[:-1].split("+") + ["+"] if s.endswith("++") else s.split("+"))]
    parts = [p for p in parts if p]
    if not parts:
        return None
    mods, key = set(), None
    for k, p in enumerate(parts):
        m = _MOD_ALIASES.get(p.upper())
        if m and k < len(parts) - 1:
            mods.add(m)
            continue
        if k != len(parts) - 1:
            return None                                   # something that is not a modifier before the key
        u = p.upper().replace(" ", "_")
        u = ALIASES.get(u, ALIASES.get(p, u))
        key = u
    if key is None or key not in _KNOWN:
        return None
    return "+".join([m for m in MODS if m in mods] + [key])


def split(combo: str) -> Tuple[bool, bool, bool, str]:
    """'Ctrl+Shift+Z' -> (ctrl, shift, alt, 'Z')."""
    parts = combo.split("+")
    return "Ctrl" in parts[:-1], "Shift" in parts[:-1], "Alt" in parts[:-1], parts[-1]


def pretty(combo: str) -> str:
    """How a combination is written for people: Ctrl+Shift+Z, Del, PgUp, [ ..."""
    if not combo:
        return "-"
    rev = {"DELETE": "Del", "ESCAPE": "Esc", "PAGE_UP": "PgUp", "PAGE_DOWN": "PgDn", "BACKSPACE": "Backspace",
           "LEFT_BRACKET": "[", "RIGHT_BRACKET": "]", "COMMA": ",", "PERIOD": ".", "MINUS": "-", "EQUAL": "=",
           "SEMICOLON": ";", "APOSTROPHE": "'", "SLASH": "/", "BACKSLASH": "\\", "GRAVE_ACCENT": "`", "LEFT": "Left",
           "RIGHT": "Right", "UP": "Up", "DOWN": "Down", "INSERT": "Ins", "HOME": "Home", "END": "End", "TAB": "Tab",
           "ENTER": "Enter", "SPACE": "Space"}
    c, s, a, k = split(combo)
    return "+".join([m for m, on in zip(MODS, (c, s, a)) if on] + [rev.get(k, k.replace("KP_", "Num "))])


# ---------------------------------------------------------------------------------------------- the saved table
def _store():
    from .. import settings
    return settings


def user_map() -> Dict[str, str]:
    try:
        d = _store().get("keymap") or {}
    except Exception:
        d = {}
    return {a: (normalize(v) or "") if v else "" for a, v in d.items() if a in DEFAULTS}


def bindings() -> Dict[str, str]:
    """action -> combination ('' = no key), the user's choice over the default."""
    b = dict(DEFAULTS)
    b.update(user_map())
    return b


def binding(action: str) -> str:
    return bindings().get(action, "")


def palette_shortcuts() -> Dict[str, str]:
    """The keys given to commands of the search (Ctrl+P) - also shortcuts: no clash with them either."""
    try:
        sc = _store().get("shortcuts") or {}
    except Exception:
        sc = {}
    return {normalize(k): v for k, v in sc.items() if normalize(k)}


def who_uses(combo: str, but: str = "") -> Optional[str]:
    """Which action / command / fixed key already uses ``combo`` (None = free)."""
    n = normalize(combo)
    if not n:
        return None
    for a, c in bindings().items():
        if a != but and c == n:
            return LABELS[a]
    if n in FIXED_COMBOS:
        return "a fixed key of the editor"
    p = palette_shortcuts().get(n)
    if p:
        return "the command '" + p + "'"
    return None


def set_binding(action: str, combo: str) -> str:
    """Give ``action`` the key ``combo`` ('' = no key).  Returns '' when done, otherwise why not."""
    if action not in DEFAULTS:
        return f"unknown action {action}"
    if combo:
        n = normalize(combo)
        if not n:
            return f"unknown key: {combo}"
        if split(n)[2]:
            return "Alt switches the fly mode on / off: use Ctrl or Shift"
        used = who_uses(n, but=action)
        if used:
            return f"{pretty(n)} is already used by: {used}"
    else:
        n = ""
    d = dict(_store().get("keymap") or {})
    if n == DEFAULTS[action]:
        d.pop(action, None)
    else:
        d[action] = n
    _store().set("keymap", d)
    _cache.clear()
    return ""


def reset(action: Optional[str] = None) -> None:
    """Back to the default key (one action, or all of them)."""
    d = dict(_store().get("keymap") or {})
    if action is None:
        d = {}
    else:
        d.pop(action, None)
    _store().set("keymap", d)
    _cache.clear()


def conflicts() -> Dict[str, List[str]]:
    """{combination: [actions]} for keys given to two actions (only possible by editing vtoy_editor.json by hand)."""
    by: Dict[str, List[str]] = {}
    for a, c in bindings().items():
        if c:
            by.setdefault(c, []).append(a)
    return {c: a for c, a in by.items() if len(a) > 1}


_cache: Dict[str, object] = {}


def cached_bindings(now: float) -> Dict[str, str]:
    """bindings(), re-read at most twice a second (the editor asks every frame)."""
    if _cache.get("t") is None or now - float(_cache["t"]) > 0.5:
        _cache["b"] = bindings()
        _cache["t"] = now
    return _cache["b"]  # type: ignore[return-value]
