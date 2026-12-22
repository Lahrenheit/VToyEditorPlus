"""Light / dark / black / system look of the editor's windows (menu Theme). "system" follows the computer's own choice
(Windows: Settings > Personalization > Colors, "Choose your app mode"), looked at again every few seconds.

On the light look the coloured texts (yellow notices, green "done", red warnings) are drawn darker so they can be read
on a white background: imgui.text_colored and a pushed text colour go through ``readable``.

The black look has the colours of "DLC Tool v2.0" (the user's other program): blackish greens and greys, warm white text, a
line around boxes and buttons, and red for what is chosen."""
from __future__ import annotations

import os
import subprocess
import sys
import time

from .. import settings as _settings

MODES = ("light", "dark", "black", "system")
_state = {"applied": None, "light": False, "checked": 0.0, "system": None}

ACCENT = "d9533a"
BLACK = {                                            # imgui's colour -> rrggbb, or (rrggbb, opacity)
    "text": "e9e6dd", "text_disabled": "a3aba9", "window_bg": "15191b", "child_bg": ("15191b", 0.0), "popup_bg": "1d2325",
    "border": "384246", "border_shadow": ("000000", 0.0), "frame_bg": "0f1315", "frame_bg_hovered": "1d2325",
    "frame_bg_active": "283033", "title_bg": "101315", "title_bg_active": "1d2325", "title_bg_collapsed": "101315",
    "menu_bar_bg": "1d2325", "scrollbar_bg": "101315", "scrollbar_grab": "384246", "scrollbar_grab_hovered": "4b585d",
    "scrollbar_grab_active": "a3aba9", "check_mark": ACCENT, "slider_grab": ACCENT, "slider_grab_active": "f07f6c",
    "button": "283033", "button_hovered": "35403f", "button_active": "44504f", "header": "283033", "header_hovered": "323c40",
    "header_active": "3d494e", "separator": "384246", "separator_hovered": ACCENT, "separator_active": ACCENT,
    "resize_grip": "384246", "resize_grip_hovered": ACCENT, "resize_grip_active": ACCENT, "input_text_cursor": "e9e6dd",
    "tab": "1d2325", "tab_hovered": "323c40", "tab_selected": "283033", "tab_selected_overline": ACCENT,
    "tab_dimmed": "15191b", "tab_dimmed_selected": "1d2325", "tab_dimmed_selected_overline": "384246",
    "docking_preview": (ACCENT, 0.6), "docking_empty_bg": "101315", "plot_lines": "a3aba9", "plot_lines_hovered": ACCENT,
    "plot_histogram": ACCENT, "plot_histogram_hovered": "f07f6c", "table_header_bg": "1d2325", "table_border_strong": "384246",
    "table_border_light": "2a3235", "table_row_bg": ("000000", 0.0), "table_row_bg_alt": ("ffffff", 0.03),
    "text_link": "6d9fdc", "text_selected_bg": (ACCENT, 0.45), "tree_lines": "384246", "drag_drop_target": ACCENT,
    "nav_cursor": ACCENT, "nav_highlight": ACCENT, "modal_window_dim_bg": ("000000", 0.6), "checkbox_selected_bg": "0f1315",
}
_BLACK_SIZES = {"frame_rounding": 4.0, "grab_rounding": 3.0, "popup_rounding": 5.0, "window_rounding": 6.0, "child_rounding": 5.0,
                "tab_rounding": 4.0, "scrollbar_rounding": 6.0, "frame_border_size": 1.0}
_CHOSEN = ((0.15, 0.45, 0.8), (0.85, 0.55, 0.1))     # the blue / orange the panels give to the button that is on

FONTS = ("segoe", "classic")                         # setting "font": Segoe UI (Windows' own, as DLC Tool) or imgui's
FONT_SIZE = 17.0
FONT_FILES = ("segoeui.ttf",)                        # in Windows' folder of fonts; elsewhere the first of these there is
FONT_ELSEWHERE = ("/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
                  "/usr/share/fonts/truetype/open-sans/OpenSans-Regular.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
_fonts = {}


def mode() -> str:
    m = str(_settings.get("theme", "dark") or "dark").lower()
    return m if m in MODES else "dark"


def system_is_light() -> bool:
    """The computer's app mode: light? (Windows registry, macOS AppleInterfaceStyle, GNOME color-scheme.) Dark when
    it cannot tell."""
    try:
        if sys.platform.startswith("win"):
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                return int(winreg.QueryValueEx(k, "AppsUseLightTheme")[0]) == 1
        if sys.platform == "darwin":
            r = subprocess.run(["defaults", "read", "-g", "AppleInterfaceStyle"], capture_output=True, text=True,
                               timeout=2)
            return "dark" not in (r.stdout or "").lower()
        env = os.environ.get("GTK_THEME", "")
        if env:
            return "dark" not in env.lower()
        r = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"], capture_output=True,
                           text=True, timeout=2)
        if r.returncode == 0 and r.stdout.strip():
            return "dark" not in r.stdout.lower()
    except Exception:
        pass
    return False


def wants_light(now: float = None) -> bool:
    m = mode()
    if m != "system":
        return m == "light"
    now = time.time() if now is None else now
    if _state["system"] is None or now - _state["checked"] > 3.0:
        _state["system"] = system_is_light()
        _state["checked"] = now
    return bool(_state["system"])


def _rgba(v) -> tuple:
    h, a = v if isinstance(v, tuple) else (v, 1.0)
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)) + (a,)


def look() -> str:
    """'light', 'dark' or 'black': what is to be drawn now."""
    return "light" if wants_light() else "black" if mode() == "black" else "dark"


def _sizes(style, black: bool) -> None:
    """The rounded corners and lines of the black look; the ones there were for the others."""
    was = _state.setdefault("sizes", {})
    for k, v in _BLACK_SIZES.items():
        if hasattr(style, k):
            was.setdefault(k, getattr(style, k))
            setattr(style, k, v if black else was[k])


def is_light() -> bool:
    return bool(_state["light"])


def readable(r: float, g: float, b: float):
    """A text colour made dark enough for the light look (same hue); as it is on the dark look."""
    if not _state["light"]:
        return r, g, b
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    if lum <= 0.42:
        return r, g, b
    k = 0.42 / lum
    return r * k, g * k, b * k


def apply(imgui, force: bool = False) -> None:
    """Set the look the setting asks for (only when it changes)."""
    want = look()
    light = want == "light"
    if not force and _state["applied"] == want:
        return
    try:
        style = imgui.get_style()
        if light:
            imgui.style_colors_light(style)
            c = imgui.Col_
            style.set_color_(c.window_bg.value, imgui.ImVec4(0.96, 0.96, 0.96, 1.0))
            style.set_color_(c.popup_bg.value, imgui.ImVec4(0.99, 0.99, 0.99, 0.98))
            style.set_color_(c.text_disabled.value, imgui.ImVec4(0.40, 0.40, 0.40, 1.0))
        else:
            imgui.style_colors_dark(style)
            if want == "black":
                for k, v in BLACK.items():
                    idx = getattr(imgui.Col_, k, None)       # (a colour this version of imgui does not have: left out)
                    if idx is not None:
                        style.set_color_(idx.value, imgui.ImVec4(*_rgba(v)))
        _sizes(style, want == "black")
    except Exception:
        try:
            (imgui.style_colors_light if light else imgui.style_colors_dark)()
        except Exception:
            return
    _state["applied"] = want
    _state["light"] = light


def set_mode(imgui, m: str) -> None:
    if m not in MODES:
        return
    _settings.set("theme", m)
    _state["checked"] = 0.0
    apply(imgui, force=True)


def font() -> str:
    f = str(_settings.get("font", "segoe") or "segoe").lower()
    return f if f in FONTS else "segoe"


def font_file() -> str:
    """The file of Segoe UI (or of a similar letter where there is no Windows); '' if there is none."""
    folder = os.path.join(os.environ.get("WINDIR") or os.environ.get("SystemRoot") or "C:\\Windows", "Fonts")
    for p in [os.path.join(folder, f) for f in FONT_FILES] + list(FONT_ELSEWHERE):
        if os.path.isfile(p):
            return p
    return ""


def load_fonts(imgui) -> None:
    """Both letters, before the renderer is made; the one the setting asks for is used.  Without the file: imgui's own."""
    _fonts.clear()
    try:
        atlas = imgui.get_io().fonts
        # (the plain add_font_default of the newer versions chooses by size and complains when the size changes)
        _fonts["classic"] = getattr(atlas, "add_font_default_bitmap", atlas.add_font_default)()
        p = font_file()
        if p:
            f = atlas.add_font_from_file_ttf(p, FONT_SIZE)
            if f is not None:
                _fonts["segoe"] = f
    except Exception as e:
        print("font:", e)
    use_font(imgui)


def use_font(imgui) -> None:
    f = _fonts.get(font()) or _fonts.get("classic")
    if f is not None:
        try:
            imgui.get_io().font_default = f
            style = imgui.get_style()                    # (imgui 1.92 and later keep one size for whatever the letter is)
            for k in ("font_size_base", "_next_frame_font_size_base"):
                if hasattr(style, k):
                    setattr(style, k, FONT_SIZE if f is _fonts.get("segoe") else 13.0)
        except Exception:
            pass


def set_font(imgui, f: str) -> None:
    if f in FONTS:
        _settings.set("font", f)
        use_font(imgui)


def install(imgui) -> None:
    """Coloured texts readable on the light look: text_colored and push_style_color(text, ...) darkened there."""
    if getattr(imgui, "_vtoy_theme_installed", False):
        return
    tc = getattr(imgui, "text_colored", None)
    if tc is not None:
        def text_colored(col, *a, **k):
            if _state["light"] and hasattr(col, "x"):
                r, g, b = readable(col.x, col.y, col.z)
                col = imgui.ImVec4(r, g, b, col.w)
            return tc(col, *a, **k)
        imgui.text_colored = text_colored
    psc = getattr(imgui, "push_style_color", None)
    if psc is not None:
        def push_style_color(idx, col, *a, **k):
            if _state["light"] and hasattr(col, "x"):
                try:
                    text = imgui.Col_.text.value
                    if int(getattr(idx, "value", idx)) == int(text):
                        r, g, b = readable(col.x, col.y, col.z)
                        col = imgui.ImVec4(r, g, b, col.w)
                except Exception:
                    pass
            elif _state["applied"] == "black" and hasattr(col, "x"):         # the button that is on: red, not blue
                try:
                    if int(getattr(idx, "value", idx)) == int(imgui.Col_.button.value) and \
                            any(max(abs(a - b) for a, b in zip((col.x, col.y, col.z), c)) < 0.01 for c in _CHOSEN):
                        col = imgui.ImVec4(*_rgba(ACCENT))
                except Exception:
                    pass
            return psc(idx, col, *a, **k)
        imgui.push_style_color = push_style_color
    imgui._vtoy_theme_installed = True
