"""Light / dark / system look of the editor's windows (menu Theme). "system" follows the computer's own choice
(Windows: Settings > Personalization > Colors, "Choose your app mode"), looked at again every few seconds.

On the light look the coloured texts (yellow notices, green "done", red warnings) are drawn darker so they can be read
on a white background: imgui.text_colored and a pushed text colour go through ``readable``."""
from __future__ import annotations

import os
import subprocess
import sys
import time

from .. import settings as _settings

MODES = ("light", "dark", "system")
_state = {"applied": None, "light": False, "checked": 0.0, "system": None}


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
    light = wants_light()
    if not force and _state["applied"] == light:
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
    except Exception:
        try:
            (imgui.style_colors_light if light else imgui.style_colors_dark)()
        except Exception:
            return
    _state["applied"] = light
    _state["light"] = light


def set_mode(imgui, m: str) -> None:
    if m not in MODES:
        return
    _settings.set("theme", m)
    _state["checked"] = 0.0
    apply(imgui, force=True)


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
            return psc(idx, col, *a, **k)
        imgui.push_style_color = push_style_color
    imgui._vtoy_theme_installed = True
