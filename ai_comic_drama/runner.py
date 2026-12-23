"""Resumable, budget-aware shot runner. Use one writer per state file."""
import json
import os
from pathlib import Path
from uuid import uuid4

from .costs import ledger, amount
from .providers import Provider, json_job
from .revisions import plan


class BudgetExceeded(RuntimeError):
    pass


def _save(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, path)


def _resume(provider, state, sid, entry):
    job_id = entry.get("job", {}).get("job_id")
    if not job_id:
        return
    if entry["status"] in ("submitted", "running") and hasattr(provider, "poll"):
        job = provider.poll(job_id)
        entry.update(status=job.status, job=json_job(job))
        state["events"].append(dict(event="shot_polled", shot_id=sid, job=json_job(job)))
        if job.status == "succeeded" and hasattr(provider, "download"):
            entry["status"] = "download_pending"
    if entry["status"] == "download_pending" and hasattr(provider, "download"):
        revision = entry["revision"]
        filename = f"{sid}.mp4" if revision == 1 else f"{sid}.v{revision}.mp4"
        out = Path(state.get("output_dir", "work/shots")) / filename
        entry["artifact"] = provider.download(job_id, out)
        if entry["artifact"].get("status") == "succeeded":
            entry["status"] = "succeeded"


def run_manifest(manifest, provider: Provider, state_path, *, dry_run=False,
                 approve_revisions=False):
    path = Path(state_path)
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
        "status": "pending", "attempts": 0, "shots": {}, "events": []}
    budget = manifest.get("budget", {})
    max_attempts = int(budget.get("max_attempts", 0))
    per_shot = int(budget.get("max_shot_attempts", 1))
    changes = plan(manifest, state, provider.name)
    pricing = budget.get("video_pricing")
    quote = None
    if pricing is not None or "max_reserved" in budget:
        if not pricing or "max_reserved" not in budget or not amount(pricing.get("rate", 0)):
            raise BudgetExceeded("set positive video_pricing.rate and max_reserved together")
        amount(budget["max_reserved"])
        quote = ledger(manifest, pricing["rate"], pricing.get("minimum", 0),
                       pricing.get("reserve", "0.10"))
    if dry_run:
        return dict(status="dry-run", estimate=provider.estimate(manifest),
                    state=state, plan=changes, quote=quote)
    blocked = {"verify-legacy", "resolve-job"}
    if not approve_revisions:
        blocked.add("revise")
    if any(item["action"] in blocked for item in changes.values()):
        return dict(state, status="needs-review", plan=changes)

    if pricing and set(pricing) - {"rate", "minimum", "reserve"}:
        raise ValueError("Unknown video pricing fields")
    if state.get("pricing") != pricing and state["attempts"]:
        raise BudgetExceeded("pricing changed; reconcile charges before starting a new budget")
    if pricing:
        state["pricing"] = {k: pricing[k] for k in ("rate", "minimum", "reserve") if k in pricing}
    state["adapter"] = provider.name
    state["status"] = "running"
    for shot in manifest["shots"]:
        sid = shot["id"]
        existing = state["shots"].get(sid)
        revision = existing.get("revision", 1) if existing else 1
        if changes[sid]["action"] == "revise":
            revision += 1
            attempts = 0
        else:
            if existing:
                if existing["status"] in ("succeeded", "unknown", "blocked"):
                    continue
                _resume(provider, state, sid, existing)
                _save(path, state)
                if existing["status"] != "failed":
                    continue
            attempts = existing["attempts"] if existing else 0
        if attempts >= per_shot:
            if existing:
                existing.update(status="blocked", reason="shot retry budget exhausted")
                continue
            raise BudgetExceeded("shot retry budget exhausted")
        if max_attempts and state["attempts"] >= max_attempts:
            raise BudgetExceeded("episode attempt budget exhausted")
        if quote:
            line = quote["shots"][sid]
            held = amount(state.get("reserved_total", 0)) + amount(line["reserved"])
            if held > amount(budget["max_reserved"]):
                raise BudgetExceeded("video reservation cap exceeded")
            state["reserved_total"] = str(held)
            state.setdefault("reservations", []).append(
                dict(shot_id=sid, revision=revision, attempt=attempts+1, **line))
        if changes[sid]["action"] == "revise":
            state.setdefault("history", {}).setdefault(sid, []).append(existing)
        run_id = f"run-{uuid4().hex}-{sid}"
        # Persist intent first. A crash after remote acceptance must not cause a second charge.
        state["attempts"] += 1
        entry = dict(status="unknown", run_id=run_id, revision=revision,
                     fingerprint=changes[sid]["fingerprint"], attempts=attempts + 1)
        state["shots"][sid] = entry
        _save(path, state)
        job = provider.submit_shot(shot, run_id)
        entry.update(status=job.status, job=json_job(job))
        state["events"].append(dict(event="shot_submitted", run_id=run_id,
                                    shot_id=sid, job=json_job(job)))
        _save(path, state)
    statuses = {state["shots"][sid]["status"] for sid in changes}
    if statuses == {"succeeded"}:
        state["status"] = "succeeded"
    elif statuses & {"submitted", "running", "download_pending"}:
        state["status"] = "running"
    else:
        state["status"] = "needs-review"
    _save(path, state)
    return state
