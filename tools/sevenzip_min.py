"""Kept for old scripts: the .7z reader is vtoy/sevenzip.py now."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from vtoy.sevenzip import *  # noqa: F401,F403
from vtoy.sevenzip import extract

if __name__ == "__main__":
    extract(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ".")
