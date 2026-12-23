"""Local shot revision planner. No providers or run-state mutations."""
import argparse
from copy import deepcopy
import hashlib
from importlib.resources import files
import json
from pathlib import Path
import webbrowser

from .costs import ledger, money
from .direction import track_story
from .revisions import plan


def _read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _identity(episodes):
    text = json.dumps(episodes, ensure_ascii=False, sort_keys=True, allow_nan=False)
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def view(episodes, *, rate=None, minimum=0, reserve="0.10", currency="CNY"):
    """Only expose necessary story data. Never embed raw input or provider settings."""
    result, ids = [], set()
    total_reserved = 0
    for ep in episodes:
        eid = ep["episode_id"]
        if not isinstance(eid, str) or not eid or eid in ids or not ep["shots"]:
            raise ValueError("Provide nonempty episodes with unique episode IDs")
        ids.add(eid)
        plan(ep, {"shots": {}}, "offline")
        story = track_story(ep)
        prices = ledger(ep, rate if rate is not None else 0, minimum, reserve)
        rows, seen = [], set()
        for shot, beat in zip(ep["shots"], story["beats"]):
            sid = shot["id"]
            if shot.get("continuity_from") and shot["continuity_from"] not in seen:
                raise ValueError(f"{eid}/{sid} must reference an earlier shot")
            seen.add(sid)
            row = {k: shot[k] for k in ("id", "purpose", "action", "duration", "camera",
                                       "continuity_from", "subtitle") if k in shot}
            if not isinstance(shot.get("action"), str) or not shot["action"].strip():
                raise ValueError(f"{eid}/{sid} needs an action")
            if any(not isinstance(shot.get(k, ""), str) for k in ("text", "dialogue", "subtitle")):
                raise ValueError(f"{eid}/{sid} requires string dialogue and subtitle fields")
            row.update(beat, dialogue_fallback=bool(shot.get("dialogue") and shot.get("text")),
                       dialogue=shot.get("dialogue") or shot.get("text", ""),
                       prompt_override=bool(shot.get("prompt")))
            if rate is not None:
                row["price"] = {field: int(money(prices["shots"][sid][field]) * 100)
                                for field in ("estimate", "reserved")}
                total_reserved += row["price"]["reserved"]
                if total_reserved >= 2**53:
                    raise ValueError("Amount too large to display in cents")
            rows.append(row)
        result.append(dict(id=eid, title=ep.get("title", eid),
                           initial=ep.get("story_state", {}), shots=rows))
    return dict(episodes=result, source=_identity(episodes), currency=currency,
                pricing=None if rate is None else dict(rate=str(rate), minimum=str(minimum),
                                                       reserve=str(reserve)))


def export_draft(episodes, document):
    """Apply only deliberate text/exit-state changes to a new copy."""
    if not isinstance(document, dict) or not isinstance(document.get("changes"), list):
        raise ValueError("Expected a revision document with a changes list")
    if document.get("format") != "storyforge-revision-1" or document.get("source") != _identity(episodes):
        raise ValueError("Revision does not match this source. Check episode order and version.")
    draft = deepcopy(episodes)
    shots = {(ep["episode_id"], s["id"]): s for ep in draft for s in ep["shots"]}
    seen = set()
    for change in document["changes"]:
        if not isinstance(change, dict) or not isinstance(change.get("patch"), dict):
            raise ValueError("Expected an edit patch")
        key = (change["episode"], change["id"])
        if key in seen or key not in shots:
            raise ValueError("Missing or duplicate revision target")
        seen.add(key)
        shot = shots[key]
        for field, value in change["patch"].items():
            if field == "sets":
                if not isinstance(value, dict) or not value.keys() <= shot.get("sets", {}).keys():
                    raise ValueError("Unknown fact")
                if any(not isinstance(v, str) or not v.strip() for v in value.values()):
                    raise ValueError("Expected nonempty fact values")
                shot.setdefault("sets", {}).update(value)
            elif field == "subtitle" and value is None:
                shot.pop("subtitle", None)
            elif field in ("action", "dialogue", "subtitle") and isinstance(value, str):
                if field == "action" and not value.strip():
                    raise ValueError("The action cannot be blank")
                if field == "dialogue" and "text" in shot and not shot.get("dialogue"):
                    shot["text"] = value
                elif field == "dialogue" and not value and shot.get("text"):
                    raise ValueError("Clear the legacy text fallback first")
                else:
                    shot[field] = value
            else:
                raise ValueError(f"Unexpected edit: {field}")
    return draft


def render(model):
    root = files("ai_comic_drama")
    page = root.joinpath("retakes.html").read_text(encoding="utf8")
    engine = root.joinpath("retakes.js").read_text(encoding="utf8")
    payload = json.dumps(model, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    return page.replace("%%ENGINE%%", engine).replace("%%DATA%%", payload)


def main(args):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("episodes", nargs="*", type=Path, help="Episode files in story order")
    p.add_argument("--rate")
    p.add_argument("--reserve", default="0.10")
    p.add_argument("--minimum")
    p.add_argument("--currency", default="CNY")
    p.add_argument("--out", type=Path)
    p.add_argument("--apply", type=Path, help="Materialize a reviewed edit plan into a new directory")
    p.add_argument("--no-open", action="store_true")
    a = p.parse_intermixed_args(args)
    try:
        episodes = ([_read(f) for f in a.episodes] if a.episodes else
                    _read(files("ai_comic_drama").joinpath("season.json")))
        model = view(episodes, rate=a.rate if a.rate is not None else (None if a.episodes else "0.588"),
                     minimum=a.minimum or ("0" if a.episodes else "6"),
                     reserve=a.reserve, currency=a.currency)
        model["demo"] = not a.episodes
        if a.apply:
            if not a.out:
                p.error("Use --out NEW_DIRECTORY with --apply")
            result = export_draft(episodes, _read(a.apply))
            a.out.mkdir(parents=True, exist_ok=False)
            for i, ep in enumerate(result, 1):
                file = a.out / f"episode-{i:02d}.json"
                with file.open("x", encoding="utf8") as f:
                    json.dump(ep, f, ensure_ascii=False, indent=2)
            print(a.out.resolve())
            return 0
        out = a.out or Path("work/retakes.html")
        if not a.out:
            suffix = 2
            while out.exists():
                out = Path(f"work/retakes-{suffix}.html")
                suffix += 1
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x", encoding="utf-8") as f:
            f.write(render(model))
        print(out.resolve())
        if not a.no_open:
            webbrowser.open(out.resolve().as_uri())
    except (ValueError, ArithmeticError, TypeError, KeyError, OSError) as exc:
        p.error(str(exc))
    return 0
