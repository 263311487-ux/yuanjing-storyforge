# Studio field guide

Use one state file per episode, one writer at a time and a separate output directory for each production. Keep originals before replacing any output.

## Review desk

```sh
storyforge demo --no-open --out work/beacon.html
storyforge studio examples/episode.json --boards work/boards --srt work/aligned.srt
storyforge report examples/episode.json --rate 0.588 --minimum 6 --reserve 0.10 --currency CNY --receipts work/receipts.json --cap 10
```

Only the demo requires no inputs. The second command expects user-provided images and SRT. The third reads a JSON object such as `{"S01":"3.50"}`. Omit optional inputs if unavailable. Use Python module `ai_comic_drama.studio` without installation from the checkout.

The offline HTML embeds selected shot fields, dialogue, local JPG/PNG/WebP boards (32 MiB total maximum) and supplied prices. Review before sharing. Use filenames matching shot IDs. Press 播放 to play, choose a shot to write notes and click 导出审片笔记 to save JSON before leaving. Notes stay in memory until exported. They do not grant approval.

The timing inspector flags non-positive, overlapping, short (<0.8s), long (>7s) and fast (>17 non-space characters per second) captions. Defaults are heuristics. Use external SRT for measured timing. A subtitle override updates the text layer only. Edit dialogue for spoken lines.

## Direction, audio and continuity

The illustrated demo includes an original synthesized score. Use the motion toggle to disable moves. For custom projects supply local boards and set optional shot fields as illustrated below.

```json
{
  "direction": {
    "framing": "Medium",
    "move": "push",
    "blocking": "Cross from the door to the lantern",
    "performance": "Listen before answering",
    "sound": "Distant bell"
  },
  "requires": {"lamp": "off"},
  "sets": {"lamp": "on"}
}
```

Moves are hold, push, pull, left, right and rise. Text-only shots stay still. Use optional `--voice` and `--music` with local, episode-length WAV or MP3 files (up to 32 MiB each, from time zero). Tracks are embedded in HTML. They never replace source audio. Do not distribute pages containing private or unlicensed material.

Initialize the main timeline with a manifest-level `story_state` object. Facts use nonempty string keys and values. A named shot `timeline` starts with no facts and isolates a flashback. In manifest order the checker first compares requirements and then records declared changes, even after a conflict. It cannot infer facts from dialogue or images. The report includes final state by timeline.

Run `storyforge report work/new.json --compare work/old.json --strict-story`. Compare two manifests for the same episode. The impact list distinguishes changed render inputs, removed shots, caption overrides, order changes and shots to review through earlier continuity links or fact conflicts. It does not authorize resubmission. Strict story mode returns code 3 on a fact conflict after writing the report. A cost cap failure takes precedence. The standalone continuity checker also verifies asset IDs and link order.

## Cost controls

For four shots of 23, 23, 22 and 22 seconds at 0.588 per second, the estimate is 52.92. With a 10% cushion, the sum of per-shot reservations is 58.20. Each calculation rounds half up to cents. A receipt of zero is different from a missing receipt. Report totals include only supplied receipts in the reported column. No currency conversion, provider reconciliation, taxes, storage, images or voice fees are included.

The report writes its output and returns code 2 when the reservation exceeds the supplied cap. To enforce a cumulative limit in the runner add these fields inside the manifest's budget object.

```json
{
  "max_attempts": 12,
  "max_shot_attempts": 2,
  "video_pricing": {"rate": "0.588", "minimum": 6, "reserve": "0.10"},
  "max_reserved": "60.00"
}
```

Every new attempt reserves funds before submission, including retries. Reservations never release automatically. A limit can stop the episode partway through. Inspect outstanding jobs and charges before raising the cap. Pricing terms cannot change mid-run. Without pricing fields the original attempt limits apply. A report quote covers one pass, while runner state accumulates all attempts.

## Editing an existing episode

1. Save the original manifest and state. Use `python scripts/run_mock.py MANIFEST --state STATE --dry-run` for mock projects. For a real adapter use `run_manifest(manifest, provider, state_path, dry_run=True)` with the same provider.
2. Inspect the plan. Reuse unchanged successes, resume jobs with matching inputs and inspect every revision. The runner compares shot fields except subtitle and review_notes, declared cast and scene records, shared assets and production settings. Update asset metadata when replacing file contents. Check dependent shots manually for changes to visual continuity.
3. A changed job still in flight requires resolution with the original manifest. A missing fingerprint or unknown submission requires manual reconciliation with the provider. Never start a fresh paid state to bypass an unresolved job.
4. After review, use `--approve-revisions` for mocks or `approve_revisions=True` for the runner. Separate paid-provider authorization still applies. History tracks previous entries. The original download is S01.mp4 and the next is S01.v2.mp4.
5. Run `python scripts/assemble_plan.py MANIFEST --state STATE --out work/assembly.json` after changes. Missing, stale or unsuccessful downloads block the plan. Never use an old plan after an edit. Perform technical QA and human review again.
