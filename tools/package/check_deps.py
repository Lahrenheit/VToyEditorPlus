"""Used by run_editor.bat.  Without arguments: ends with 1 (and says which) if something the editor needs is not
installed.  With --pythonw: prints the pythonw.exe of this Python (nothing if it has none)."""
import os
import sys

NEEDS = ["numpy", "PIL", "glfw", "OpenGL", "imgui_bundle", "py7zr", "tkinter"]


def missing() -> list:
    out = []
    for name in NEEDS:
        try:
            __import__(name)
        except Exception as e:
            out.append(f"{name}: {e}")
    return out


if __name__ == "__main__":
    if "--pythonw" in sys.argv:
        p = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        if os.path.isfile(p):
            print(p)
    else:
        bad = missing()
        for b in bad:
            print("missing -", b)
        sys.exit(1 if bad else 0)
