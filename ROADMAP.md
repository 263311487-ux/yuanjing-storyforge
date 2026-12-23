# Storyforge Studio roadmap

## In this branch

- Three-episode local retake planner with declared handoffs, selective estimates and reversible draft export.

- Local timed review, optional reference art, cost evidence, caption flags and exportable notes.
- Input-aware revisions, interrupted submission recovery and current-download assembly.
- Explicit story facts, downstream edit review, camera moves and local sound tracks.
- A self-contained four-shot demo. Test with the original two-shot manifest as well.

## Next experiments

| Production lesson | Open-source implementation to try | Evidence required |
| --- | --- | --- |
| A scene rewrite can change later scenes | Test intentional state resets, flashbacks and gaps with independent creators | Flag a missing handoff and allow an intentional change |
| A director needs alternatives before paying | Play alternative cuts side by side with shared art and different timing | Export both plans and show the cost delta without a provider call |
| A change to one line can shift a whole scene | Compare planned captions with a supplied transcript | Flag omissions and timestamp drift on licensed fixtures |
| Retry costs can exceed the first quote | Reconcile receipts per attempt and release verified holds | Exercise missing, duplicate and partial provider records |
| Teams need to revisit a previous cut | Restore snapshots into a separate project | Keep media, reservations and approvals distinct |

## Release criteria

Run the three-OS CI matrix, install from a clean wheel, review desktop and narrow layouts, and verify an edit with a simulated interrupted submission. Keep offline workflows free of network calls and paid keys. Keep the current import path and skill invocation working. A production deployment, billing integration and hosted accounts are separate work.
