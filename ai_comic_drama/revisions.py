"""Compare rendering inputs without storing prompts or credentials in run state."""
import hashlib
import json


def fingerprint(manifest, shot, provider):
    assets = manifest.get("assets", {})
    selected = dict(assets)
    if shot.get("roles"):
        selected["characters"] = [a for a in assets.get("characters", [])
                                  if a["id"] in shot["roles"]]
    if shot.get("scene"):
        selected["scenes"] = [s for s in assets.get("scenes", [])
                              if s["id"] == shot["scene"]]
    inputs = {k: manifest.get(k) for k in (
        "episode_id", "delivery", "ratio", "language", "provider", "style", "render_settings")}
    inputs.update(assets=selected, adapter=provider,
                  shot={k: v for k, v in shot.items() if k not in ("subtitle", "review_notes")})
    return hashlib.sha256(json.dumps(inputs, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def plan(manifest, state, adapter):
    result = {}
    for shot in manifest["shots"]:
        sid = shot["id"]
        if (not isinstance(sid, str) or not sid or sid in result or
                any(c in sid for c in ("/", "\\", ":")) or sid in (".", "..")):
            raise ValueError("Missing or duplicate shot ID")
        prior = state["shots"].get(sid)
        key = fingerprint(manifest, shot, adapter)
        if not prior:
            action = "new"
        elif not prior.get("fingerprint"):
            action = "verify-legacy"
        elif prior["status"] == "unknown":
            action = "resolve-job"
        elif prior["fingerprint"] == key:
            action = "reuse" if prior["status"] == "succeeded" else "resume"
        elif prior["status"] in ("submitted", "running", "unknown", "download_pending"):
            action = "resolve-job"
        else:
            action = "revise"
        result[sid] = {"action": action, "fingerprint": key}
    return result
