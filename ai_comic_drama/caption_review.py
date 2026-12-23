"""Compare a current subtitle track with a separately timed draft, offline."""
import argparse
from collections import Counter, defaultdict
from importlib.resources import files
import json
from pathlib import Path
import re
import unicodedata
import webbrowser

from .captions import inspect_srt
from .soundtrack import local_track


def _words(text):
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def _read_cues(text):
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").strip()
    cues = inspect_srt(text)
    if not cues:
        raise ValueError("Provide nonempty UTF-8 SRT files")
    for cue, block in zip(cues, re.split(r"\n\s*\n", text)):
        cue["text"] = "\n".join(block.splitlines()[2:])
    return cues


def compare(current, reference, *, tolerance=0.6):
    """Index exact phrases in the current track and compare simultaneous dialogue.

    No attempt is made to interpret audio, infer translation or choose which version
    is correct. Every proposed reference cue is retained for the author to check.
    """
    if not 0 <= tolerance <= 60:
        raise ValueError("Tolerance must be between 0 and 60 seconds")
    old = _read_cues(current)
    draft = _read_cues(reference)
    index = defaultdict(list)
    for i, cue in enumerate(old):
        if key := _words(cue["text"]):
            index[key].append(i)
    counts = Counter(_words(c["text"]) for c in draft)
    rows, used = [], set()
    for cue in draft:
        needle = _words(cue["text"])
        overlap = [i for i, c in enumerate(old)
                   if min(c["end"], cue["end"]) > max(c["start"], cue["start"])]
        matches = index.get(needle, [])
        used.update(matches)
        near = sorted(matches, key=lambda i: abs(old[i]["start"] - cue["start"]))
        delta = round(cue["start"] - old[near[0]]["start"], 3) if len(near) == counts[needle] == 1 else None
        if not needle:
            status = "check"
        elif len(near) > 1 or (near and counts[needle] > 1):
            status = "repeated"
        elif near:
            other = old[near[0]]
            if (abs(delta) > tolerance or abs(round(cue["end"] - other["end"], 3)) > tolerance
                    or near[0] not in overlap):
                status = "moved"
            else:
                status = "matched"
        else:
            status = "check"
        rows.append(dict(cue=cue, overlap=overlap, matches=near, delta=delta, status=status))
    return dict(current=old, rows=rows, tolerance=tolerance,
                unpaired=[i for i in range(len(old)) if i not in used])


def render(model):
    page = files("ai_comic_drama").joinpath("caption_review.html").read_text(encoding="utf8")
    return page.replace("%%DATA%%", json.dumps(model, ensure_ascii=False, allow_nan=False)
                        .replace("<", r"\u003c"))


def main(args):
    p = argparse.ArgumentParser(prog="storyforge captions", description=__doc__)
    p.add_argument("current", type=Path, help="Current UTF-8 SRT")
    p.add_argument("reference", type=Path, help="Independently timed UTF-8 SRT or proposed revision")
    p.add_argument("--audio", type=Path, help="Embed an optional local WAV or MP3 up to 32 MiB")
    p.add_argument("--tolerance", type=float, default=0.6, help="Cue boundary tolerance in seconds")
    p.add_argument("--title", default="对白与字幕")
    p.add_argument("--json", action="store_true", help="Write comparison data only, excluding audio")
    p.add_argument("--no-open", action="store_true")
    p.add_argument("--out", type=Path, required=True, help="New output file")
    a = p.parse_args(args)
    try:
        if a.json and a.audio:
            p.error("Use --audio only for HTML")
        current, reference = (f.read_text(encoding="utf-8-sig") for f in (a.current, a.reference))
        model = compare(current, reference, tolerance=a.tolerance)
        model["title"] = a.title
        if a.audio:
            model["audio"] = local_track(a.audio)
        result = json.dumps(model, ensure_ascii=False, indent=2) if a.json else render(model)
        a.out.parent.mkdir(parents=True, exist_ok=True)
        with a.out.open("x", encoding="utf8") as output:
            output.write(result)
        print(a.out.resolve())
        if not a.no_open and not a.json:
            webbrowser.open(a.out.resolve().as_uri())
        return 0
    except (OSError, ValueError) as exc:
        p.error(str(exc))
