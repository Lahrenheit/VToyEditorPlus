"""Launcher: of the .exe (PyInstaller / auto-py-to-exe), of the portable version (runtime\\pythonw.exe) and with an
installed Python.  Same as `python -m vtoy.app`."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = bool(getattr(sys, "frozen", False))
PORTABLE = os.path.normcase(os.path.dirname(os.path.abspath(sys.executable))) == os.path.normcase(os.path.join(HERE, "runtime"))

if not FROZEN and HERE not in sys.path:      # (a Python set not to look in the program's folder)
    sys.path.insert(0, HERE)
if FROZEN or PORTABLE:                       # for users: PyOpenGL does not check every GL call (faster drawing)
    try:
        import OpenGL
        OpenGL.ERROR_CHECKING = False
    except Exception:
        pass


def tell(text: str) -> None:
    """An error that ends the program.  Without a console (pythonw) nobody would see it: a message box and a file."""
    print(text, file=sys.stderr)
    if FROZEN or sys.platform != "win32" or sys.__stderr__ is not None:
        return
    try:
        with open("vtoy_editor_error.txt", "w", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        pass
    try:
        import ctypes
        last = text.strip().splitlines()[-1]
        ctypes.windll.user32.MessageBoxW(None, last + "\n\nvtoy_editor_error.txt", "VToyEditor Plus+", 0x10)
    except Exception:
        pass


def start() -> None:
    from vtoy.app.__main__ import main
    main()


if __name__ == "__main__":
    if FROZEN:
        start()
    else:
        try:
            start()
        except Exception:
            import traceback
            tell(traceback.format_exc())
            sys.exit(1)
