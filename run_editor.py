"""Launcher used to build the .exe (PyInstaller / auto-py-to-exe). Same as `python -m vtoy.app`."""
import sys

if getattr(sys, "frozen", False):            # the .exe: PyOpenGL does not check every GL call (faster drawing)
    try:
        import OpenGL
        OpenGL.ERROR_CHECKING = False
    except Exception:
        pass

from vtoy.app.__main__ import main  # noqa: E402

if __name__ == "__main__":
    main()
