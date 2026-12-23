"""Build a portable storyboard and review desk, entirely offline."""
import argparse
import base64
from importlib.resources import files
import json
import sys
from pathlib import Path
import webbrowser

from .captions import inspect_srt
from .costs import ledger
from .direction import track_story, direction, edit_impact
from .soundtrack import beacon_score, local_track
from .subtitles import srt_for_manifest


def build(manifest, *, rate=None, minimum=0, reserve="0.10", cap=None,
          receipts=None, srt=None, currency="CNY"):
    shots = manifest["shots"]
    if any(not isinstance(s.get("duration"), (int, float)) or
           not isinstance(s.get("id"), str) or not s["id"] for s in shots):
        raise ValueError("Every shot needs a string ID and numeric duration")
    if not shots:
        raise ValueError("At least one shot required")
    budget = ledger(manifest, rate if rate is not None else 0, minimum, reserve, receipts, cap)
    if rate is None and (cap is not None or receipts is not None):
        raise ValueError("Set --rate to compare costs")
    fields = ("id", "duration", "purpose", "action", "camera", "end_state",
              "scene", "roles", "continuity_from")
    return dict(title=manifest.get("title", ""), ratio=manifest.get("ratio", ""),
                story=track_story(manifest),
                shots=[dict({k: s[k] for k in fields if k in s}, direction=direction(s))
                       for s in shots],
                cues=inspect_srt(srt_for_manifest(manifest) if srt is None else srt),
                source="planned" if srt is None else "SRT",
                currency=currency, budget=budget if rate is not None else None)


def add_boards(data, directory):
    """Embed local, explicitly supplied stills only. Never resolve manifest URLs."""
    folder = directory.resolve(strict=True)
    if not folder.is_dir():
        raise ValueError("Expected a directory of stills")
    total = 0
    for shot in data["shots"]:
        sid = shot["id"]
        if any(c in sid for c in ("/", "\\", ":")):
            raise ValueError("Expected a simple shot ID")
        for ext, mime in (("jpg", "jpeg"), ("jpeg", "jpeg"), ("png", "png"), ("webp", "webp")):
            path = (folder / f"{sid}.{ext}").resolve()
            if path.parent != folder:
                raise ValueError("Still must be inside the boards directory")
            if path.is_file():
                total += path.stat().st_size
                if total > 32 * 1024 * 1024:
                    raise ValueError("Boards exceed 32 MiB. Resize before embedding.")
                payload = base64.b64encode(path.read_bytes()).decode("ascii")
                shot["still"] = f"data:image/{mime};base64,{payload}"
                break


def render(data):
    template = files("ai_comic_drama").joinpath("desk.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    return template.replace("%%DATA%%", payload)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "retakes":
        from .retakes import main as retakes
        return retakes(argv[1:])
    if argv and argv[0] == "captions":
        from .caption_review import main as captions
        return captions(argv[1:])
    if argv and argv[0] == "receipts":
        from .receipts import main as receipts
        return receipts(argv[1:])
    p = argparse.ArgumentParser(description=__doc__, epilog=(
        "See also: storyforge retakes --help, storyforge captions --help, storyforge receipts --help"))
    p.add_argument("command", choices=["studio", "demo", "report"])
    p.add_argument("manifest", nargs="?", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--rate", help="Video price per second")
    p.add_argument("--minimum", default="0")
    p.add_argument("--reserve", default="0.10")
    p.add_argument("--currency", default="CNY")
    p.add_argument("--cap")
    p.add_argument("--receipts", type=Path, help="JSON object mapping shot IDs to amounts")
    p.add_argument("--srt", type=Path)
    p.add_argument("--boards", type=Path, help="Embed ID.jpg, ID.png or ID.webp in HTML")
    p.add_argument("--compare", type=Path, help="Earlier manifest for edit impact review")
    p.add_argument("--music", type=Path, help="Local WAV/MP3 score from the start")
    p.add_argument("--voice", type=Path, help="Local WAV/MP3 dialogue from the start")
    p.add_argument("--strict-story", action="store_true", help="Exit 3 on fact conflicts")
    p.add_argument("--no-open", action="store_true")
    a = p.parse_intermixed_args(argv)
    source = a.manifest or files("ai_comic_drama").joinpath("demo.json")
    manifest = json.loads(source.read_text(encoding="utf-8"))
    if not a.manifest and a.rate is None:
        a.rate = "0.588"
        a.minimum = "6"
    try:
        data = build(manifest, rate=a.rate, minimum=a.minimum, cap=a.cap,
                     currency=a.currency, reserve=a.reserve,
                     receipts=json.loads(a.receipts.read_text(encoding="utf-8")) if a.receipts else None,
                     srt=a.srt.read_text(encoding="utf-8-sig") if a.srt else None)
        if a.command == "report" and (a.voice or a.music):
            p.error("Audio tracks are for HTML only")
        if a.compare:
            previous = json.loads(a.compare.read_text(encoding="utf-8"))
            data["impact"] = edit_impact(previous, manifest)
        if a.command != "report":
            if a.voice:
                data["voice"] = local_track(a.voice)
            if a.music:
                data["music"] = local_track(a.music)
            elif not a.manifest:
                data["music"] = beacon_score()
        if a.boards:
            if a.command == "report":
                p.error("--boards is for HTML only")
            add_boards(data, a.boards)
    except (ValueError, KeyError, ArithmeticError, TypeError, OSError) as exc:
        p.error(str(exc))
    data["illustrated"] = not a.manifest
    report = a.command == "report"
    out = a.out or Path("work/review.json" if report else "work/studio.html")
    if any(src and src.resolve() == out.resolve()
           for src in (a.manifest, a.srt, a.receipts, a.music, a.voice, a.compare)):
        p.error("Choose an output different from the inputs")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) if report else render(data),
                   encoding="utf-8")
    print(out.resolve())
    if not report and not a.no_open:
        webbrowser.open(out.resolve().as_uri())
    if data["budget"] and data["budget"]["over_budget"]:
        return 2
    return 3 if a.strict_story and data["story"]["issues"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
