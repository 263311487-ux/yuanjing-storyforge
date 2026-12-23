#!/usr/bin/env python3
"""Legacy entry point for the offline storyboard."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_comic_drama.studio import main

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--out" not in args and not any(arg.startswith("--out=") for arg in args):
        args.extend(["--out", "previz.html"])
    raise SystemExit(main(["studio", "--no-open", *args]))
