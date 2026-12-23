# Yuanjing Storyforge · 元境·漫界工坊

Plan the cut before spending money on video. Play a timed shot list, review captions, compare quotes and identify changed shots in a local browser.

[简体中文](README_CN.md) · [Studio guide](references/studio.md) · [Roadmap](ROADMAP.md) · [Latest stable release](https://github.com/263311487-ux/yuanjing-storyforge/releases/latest)

**An independent project by [@263311487-ux](https://github.com/263311487-ux).** The Skill and Studio share the same local shot files.

## What changes if the keeper keeps the key?

```sh
python3 -m ai_comic_drama.studio retakes
```

Click **试一试 · 把钥匙留给林** in the three-episode example. One shot changes, three need review and four stay intact. With the example rate, a single new shot costs an estimated CNY 4.70 versus 32.93 for a full redraw. Toggle an affected shot, undo the edit or export a plan and load it again. No model runs. [Walkthrough and limitations](references/retakes.md).

![Retake planner showing new dialogue, the keeper and affected shots](assets/retakes.png)

![Studio showing The Last Beacon, shot timing and the cost breakdown](assets/studio-preview.png)

## Check the cut after an edit

From an installed checkout try the offline examples.

```sh
storyforge captions examples/captions/current.srt examples/captions/revised.srt --out work/check.html
storyforge retakes examples/continuity/ep01.json examples/continuity/ep02.json
storyforge receipts examples/receipts/retakes.json examples/receipts/receipts.json
```

- [Compare two subtitle tracks](references/captions.md) and listen to an optional local audio file. Review repeated lines and timing differences before exporting a new SRT. No transcription service is used.
- [Check a character across two episodes](examples/continuity/README.md). Move a red ribbon from the right wrist to the left and check the present-day shots independently of the flashbacks.
- [Reconcile a retake plan](references/receipts.md) with manually supplied charges. One fictional shot here costs CNY 5.30 over two attempts. A second is pending and excluded from the settled comparison. No provider is contacted.

## Try the Studio preview

From a source checkout with Python 3.11 or newer, run the illustrated 24-second example. It uses four original SVG frames and a sample price. No sign-in, network calls or paid generation.

```sh
python3 -m ai_comic_drama.studio demo
```

Or install the development checkout locally and use the CLI.

```sh
python3 -m pip install .
storyforge studio examples/episode.json --rate 0.588 --minimum 6
storyforge report examples/episode.json --rate 0.588 --cap 10
```

Open `work/studio.html` in a modern browser. Use the timeline to review each shot. Export your notes before closing. The preview UI currently uses Chinese controls. Bring your own local frames with `--boards`, or use the text cards. `--no-open` writes the file without launching a browser.

**Development preview** · Studio is available in this checkout. The published 1.9.3 release predates it. The project was formerly `ai-comic-drama`. Python imports still use `ai_comic_drama`.

## Install as an agent skill

Use the canonical repository `263311487-ux/yuanjing-storyforge`; do not choose a similarly named AI comic-drama skill. Copy this repository into your agent skills directory as `yuanjing-storyforge`, or use your agent's skill installer with `https://github.com/263311487-ux/yuanjing-storyforge`. The invocation name is `$yuanjing-storyforge`, and the entry point is [`SKILL.md`](SKILL.md). Python 3.11+ and the standard library are enough for the offline workflow.

For Python integrations, install the compatibility package locally from a clone (not published to PyPI):

```sh
python3 -m pip install .
```

This installs `ai_comic_drama`; it does not install a provider CLI, ffmpeg, or paid-service credentials.

The shortest offline example is documented in [`examples/offline-output/README.md`](examples/offline-output/README.md). Citation metadata is available in [`CITATION.cff`](CITATION.cff).
For common setup and provider-boundary failures, see [`references/troubleshooting.md`](references/troubleshooting.md).

## First success in one minute

From the repository root, use Python 3.11 or newer:

```sh
python3 --version
python3 scripts/quickstart.py
python3 -m unittest discover -s tests -p 'test_*.py'
```

Open `work/quickstart/previz.html`, then inspect `quickstart.json` for the artifact index. A successful planning run reports `READY_FOR_PROVIDER_REVIEW`; the mock succeeds without creating any video. `assembly.json` is correctly `blocked` until real clips exist, and `qa_result.json` stays `PENDING_HUMAN_REVIEW`. These are expected safeguards, not a failed quickstart.

[See the committed synthetic example outputs](examples/offline-output/README.md): a two-shot, 11-second text storyboard, SRT, blocked assembly plan, and pending review report, captured from a real offline run. No generated character art or paid-provider result is represented.

| Local task | Requirements | Tested scope |
|---|---|---|
| Manifest, quickstart, mock and planning | Python 3.11+ standard library | Ubuntu CI; macOS local |
| Optional disposable MP4 and technical QA | `ffmpeg` and `ffprobe` on PATH, with libx264 and AAC encoders | macOS local; not required for first success |
| Windows use | Python 3.11+ (`py -3.11` may replace `python3`); optional encoder binaries on PATH | Included in the CI matrix |
| Actual video generation | Separately installed provider, approved budget and explicit execution | Not exercised by offline examples |

## What it does

- Offline shot-manifest checks.
- Timed HTML storyboard with optional local stills and exportable review notes.
- Cost estimates using user-supplied per-second rates.
- Content-review records with explicit `PASS`, `PENDING_HUMAN_REVIEW`, and `FAIL` states.
- Separate publish approval records bound to the reviewed report hash.

It does not claim automated story judgment, platform compliance approval, or unattended paid generation.

## Offline runner

### Review a manifest at a glance

```sh
python3 scripts/manifest_report.py work/my-episode.json
```

Use `--json` for CI or issue reports. It summarizes duration, dialogue coverage, assets, provider, and budget without contacting a provider.

### Check shot continuity

```sh
python3 scripts/continuity_check.py work/my-episode.json --json
```

This catches broken `continuity_from` links and unknown character or scene IDs before generation.

### Diagnose the local environment

```sh
python3 scripts/doctor.py
```

The doctor reports Python, optional `ffmpeg`/`ffprobe`, the optional Seedance CLI, and offline manifest readiness. It never submits a paid request.

### Start a new manifest

Create an editable episode contract without copying JSON by hand:

```sh
python3 scripts/init_manifest.py --out work/my-episode.json --title "My Episode"
```

Fill the marked shot and release fields, then run `scripts/validate_manifest.py` before quickstart.
For a production handoff, use `python3 scripts/validate_manifest.py work/my-episode.json --strict` to require release metadata and complete shot fields.

### One-command quickstart

Run the complete provider-neutral first-success workflow:

```sh
python3 scripts/quickstart.py
```

It validates the manifest, builds a local interactive storyboard, creates a pending human-review report, writes subtitles and an assembly plan, runs the offline resumable mock, and writes `work/quickstart/quickstart.json`. No paid API is called.

The mock provider exercises resumable state, shot-level attempts, and episode budgets without network access:

```sh
python3 scripts/run_mock.py examples/episode.json --state work/run_state.json
```

Before resuming a changed manifest, inspect `scripts/run_mock.py MANIFEST --state STATE --dry-run`. Use `--approve-revisions` only after reviewing the changed shots. Older state files without fingerprints require manual reconciliation. See the [revision guide](references/studio.md) for assembly and cost limits.

## Seedance plan (explicit opt-in)

The planning script constructs a command without submitting and rejects `--execute`. Actual submission is available only through `SeedanceCLI(execute=True)` after the caller has confirmed the provider budget and user authorization.

```sh
python3 scripts/seedance_plan.py examples/episode.json --shot S01
```

## Subtitles and assembly plan

Generate an SRT and an encoder-independent clip plan without media encoding:

```sh
python3 scripts/make_srt.py examples/episode.json --out work/episode.srt
python3 scripts/assemble_plan.py examples/episode.json --out work/assembly.json
```

The plan is blocked until every expected shot file exists. It does not claim that a video was assembled.

For local encoder testing, generate disposable fixtures with `python3 scripts/fixture_episode.py --manifest examples/episode.json --out work/fixture`; fixture media is intentionally not committed.

Run the full offline delivery gate with `python3 scripts/offline_delivery.py examples/episode.json --out work/delivery`. It creates disposable shots, an assembly plan, a master MP4, SRT, and technical QA. A PASS is technical evidence only; it is not a story or platform approval.

## Human content review and publish approval

Approval records bind the content-review report and the exact files supplied with `--file`. Bind the final video, manifest, subtitle, technical QA, compliance report, and cover files; the delivery gate rejects a missing or changed required file. Reviewer/publisher names remain self-reported strings, not authenticated identities or signatures. Before real distribution, separately verify reviewer identity and platform compliance.

Record an actual human review in `qa_result.json` (repeat `--shot` for each reviewed shot):

```sh
python3 scripts/record_content_review.py --out work/delivery/qa_result.json --status PASS --reviewer "Name" --basis "All shots reviewed" --shot S01 --shot S02
```

Use `PENDING_HUMAN_REVIEW` until review is complete, or `FAIL` when it fails. This records the review; it does not inspect video or grant publish approval. Only after content review PASS and independently verified compliance PASS may an authorized publisher create the separate, hash-bound approval:

```sh
python3 scripts/approve_publish.py --qa work/delivery/qa_result.json --approved-by "Publisher" --basis "Release approved" --file work/delivery/master.mp4 --file examples/episode.json --file "work/delivery/制作成果/subs/The Signal_EP01.srt" --file work/delivery/technical_qa.json --file work/delivery/compliance_result.json
```

Changing `qa_result.json` or any bound file after approval invalidates that approval. The delivery manifest also requires technical QA PASS, compliance PASS, release metadata, subtitles, content review PASS, and separate human publish approval. Add one `--file` for each final cover or other release asset that the reviewer approved.

## Current boundaries

The bundled Seedance adapter requires explicit execution opt-in and is not a complete production integration: provider submission, polling, and download have not been validated against a real paid run in this repository. The documented audio-mode issue in `references/workflow.md` remains unresolved; do not treat the legacy audio mode as verified. This repository does not claim automated story review or platform approval. Legacy narrative and compliance keyword gates are advisory and use a different manifest contract. Do not use them to certify release readiness.

## Offline quick start

```sh
python3 scripts/validate_manifest.py examples/episode.json
python3 scripts/previz.py examples/episode.json --out work/previz.html
python3 scripts/estimate_cost.py examples/episode.json --rate 0.35 --pass-rate 0.65 --versions 3
python3 scripts/qa_report.py --manifest examples/episode.json --out work/qa.json
python3 -m unittest discover -s tests
```

`--rate` means currency units per generated second. Estimates exclude image, audio, tax and provider-specific charges. Keyword scanning does not establish platform compliance.

## Installation

Copy the complete repository into your agent's skill directory. Entry point: `SKILL.md`. Python 3.11+; the offline commands use the standard library.

## License

Apache-2.0; see LICENSE. No third-party director skill or proprietary media is bundled.

Community policy: see [`CONTRIBUTING.md`](CONTRIBUTING.md), [`SECURITY.md`](SECURITY.md), and [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).

Delivery status is intentionally staged: technical PASS does not equal content approval or publish approval.

## Naming and compatibility

The canonical product and skill name is **Yuanjing Storyforge / 元境·漫界工坊**. The repository was previously named `ai-comic-drama`; that phrase remains in keywords and history so existing search results and references remain discoverable. The Python import package is still `ai_comic_drama` and is not renamed in this release.
