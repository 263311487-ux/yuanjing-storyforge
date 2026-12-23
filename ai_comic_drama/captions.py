"""Inspect SRT cues in seconds, including externally aligned captions."""
import re


def _seconds(t):
    h, m, s, ms = map(int, re.split("[:,.]", t))
    if m >= 60 or s >= 60:
        raise ValueError("Invalid subtitle clock")
    return h * 3600 + m * 60 + s + ms / 1000


def inspect_srt(srt, *, max_cps=17, shortest=0.8, longest=7):
    cues = []
    prior = 0
    clock = r"(\d{2,}:\d\d:\d\d[,.]\d{3})"
    for block in re.split(r"\n\s*\n", srt.replace("\r", "").strip()):
        if not block:
            continue
        lines = block.lstrip("\ufeff").splitlines()
        match = re.fullmatch(clock + r"\s*-->\s*" + clock, lines[1]) if len(lines) > 2 else None
        if not match:
            raise ValueError(f"Malformed SRT cue {len(cues)+1}")
        start, end = map(_seconds, match.groups())
        duration = round(end - start, 3)
        text = " ".join(lines[2:])
        cps = len("".join(text.split())) / duration if duration > 0 else 0
        flags = [label for label, issue in (
            ("overlap", start < prior), ("invalid", duration <= 0),
            ("short", 0 < duration < shortest), ("long", duration > longest),
            ("fast", cps > max_cps), ("empty", not text.strip())) if issue]
        cues.append(dict(start=start, end=end, text=text, cps=round(cps, 2), flags=flags))
        prior = max(end, prior)
    return cues
