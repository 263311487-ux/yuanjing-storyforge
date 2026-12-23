"""Resolve current shot revisions before encoding. No provider calls."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_comic_drama.revisions import plan

p = argparse.ArgumentParser()
p.add_argument("manifest")
p.add_argument("--video-dir", default="work/shots")
p.add_argument("--state", help="Check run state and use only current downloads")
p.add_argument("--out", required=True)
a = p.parse_args()
manifest = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
state = json.loads(Path(a.state).read_text(encoding="utf-8")) if a.state else None
if state is not None:
    changes = plan(manifest, state, state.get("adapter"))
clips, missing = [], []
for shot in manifest["shots"]:
    sid = shot["id"]
    path = Path(a.video_dir) / f"{sid}.mp4"
    valid = True
    if state is not None:
        entry = state["shots"].get(sid, {})
        artifact = entry.get("artifact", {})
        valid = (changes[sid]["action"] == "reuse" and
                 artifact.get("status") == "succeeded" and bool(artifact.get("path")))
        if valid:
            path = Path(artifact["path"])
    elif any(f.name.startswith(sid + ".v") for f in path.parent.glob("*.mp4")):
        valid = False  # Multiple revisions require an explicit state file.
    ready = valid and path.is_file() and path.stat().st_size > 0
    if not ready:
        missing.append(sid)
    clips.append(dict(shot_id=sid, path=str(path), duration=shot["duration"],
                      status="expected" if ready else "missing"))
result = dict(schema_version="0.1", status="blocked" if missing else "ready",
              video_dir=a.video_dir, clips=clips, missing=missing,
              note="Use --state for revisioned downloads. Plan only.")
dest = Path(a.out)
dest.parent.mkdir(parents=True, exist_ok=True)
dest.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(dest)
