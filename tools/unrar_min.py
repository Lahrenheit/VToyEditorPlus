"""Kept for old scripts: the RAR reader is vtoy/unrar.py now."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from vtoy.unrar import *  # noqa: F401,F403
from vtoy.unrar import extract

if __name__ == "__main__":
    for p in extract(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "."):
        print(p)
