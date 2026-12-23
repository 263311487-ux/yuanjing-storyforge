"""Explicit story facts in edit order, with independent tracks for flashbacks."""
MOVES = ("hold", "push", "pull", "left", "right", "rise")


def _facts(value):
    if not isinstance(value, dict) or any(
        not isinstance(k, str) or not k.strip() or not isinstance(v, str)
        or not v.strip() for k, v in value.items()
    ):
        raise ValueError("Story facts must map non-empty names to non-empty strings")
    return value


def track_story(manifest):
    initial = _facts(manifest.get("story_state", {}))
    tracks = {"main": initial.copy()}
    sources = {"main": {}}
    issues, beats = [], []
    for shot in manifest["shots"]:
        sid = shot["id"]
        timeline = shot.get("timeline", "main")
        if not isinstance(timeline, str) or not timeline.strip():
            raise ValueError("Expected a named timeline")
        state = tracks.setdefault(timeline, {})
        origin = sources.setdefault(timeline, {})
        expected = _facts(shot.get("requires", {}))
        changes = _facts(shot.get("sets", {}))
        for key, value in expected.items():
            if state.get(key) != value:
                issues.append(dict(shot=sid, timeline=timeline, key=key,
                                   expected=value, actual=state.get(key),
                                   source=origin.get(key),
                                   type="mismatch" if key in state else "unestablished"))
        beats.append(dict(shot=sid, timeline=timeline, requires=expected, sets=changes))
        state.update(changes)
        origin.update(dict.fromkeys(changes, sid))
    return {"issues": issues, "beats": beats, "final": tracks}


def edit_impact(previous, current):
    """Identify changed sources and downstream dependencies without rewriting shots."""
    from .revisions import fingerprint

    def index(manifest):
        shots = {s["id"]: s for s in manifest["shots"]}
        if len(shots) != len(manifest["shots"]):
            raise ValueError("Duplicate shot ID")
        return shots

    old, new = index(previous), index(current)
    if previous.get("episode_id") != current.get("episode_id"):
        raise ValueError("Compare versions of the same episode")
    changed = [sid for sid, shot in new.items() if sid not in old or
               fingerprint(previous, old[sid], "compare") != fingerprint(current, shot, "compare")]
    removed = [sid for sid in old if sid not in new]
    affected = set(changed + removed)
    reasons = {}
    for shot in current["shots"]:
        sid = shot["id"]
        source = shot.get("continuity_from")
        if source in affected and sid not in affected:
            reasons.setdefault(sid, []).append(source)
            affected.add(sid)
    for issue in track_story(current)["issues"]:
        sid = issue["shot"]
        if sid not in changed:
            reasons.setdefault(sid, []).append(issue["key"])
    captions = [sid for sid in new if sid in old and
                new[sid].get("subtitle") != old[sid].get("subtitle")]
    return dict(changed=changed, removed=removed, review=reasons, caption_edits=captions,
                reordered=[k for k in old if k in new] != [k for k in new if k in old])


def direction(shot):
    info = shot.get("direction", {})
    if not isinstance(info, dict):
        raise ValueError("Expected a direction object")
    fields = {k: info.get(k, "") for k in ("framing", "blocking", "performance", "sound")}
    if not all(isinstance(v, str) for v in fields.values()):
        raise ValueError("Direction notes must be strings")
    move = info.get("move", "hold")
    if move not in MOVES:
        raise ValueError(f"Unsupported camera move: {move}")
    return dict(fields, move=move)
