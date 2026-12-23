# Review three episodes without a provider

From a source checkout run `python3 -m ai_comic_drama.studio retakes`, or install locally with `python3 -m pip install .` and use `storyforge retakes`. No account, video service or API key is required. The page is self-contained and its controls are in Chinese.

## Follow the key

1. Click **试一试 · 把钥匙留给林** to change the handoff in episode 1. Review the action, spoken line and explicit exit state. The planner never infers facts from prose.
2. Open EP02 / S02. The door requires the key to be with Ahe, but EP01 / S02 leaves it with Lin. EP02 / S03 depends on the previous shot. EP03 / S02 also expects Ahe to hold the key. Four other shots are unaffected by the declared facts.
3. Tick the checkbox to include EP02 / S02 in the budget. At the illustrative rate of CNY 0.588 per second and six-second minimum, the plan changes from 4.70 to 8.23. All eight shots together would be 32.93. This is a hypothetical comparison.
4. Select any shot and change only 独立字幕. Click 采用修改. The video estimate stays the same. Use 撤销 and 重做 to undo and redo. Export with 导出返修单 before leaving. Read a saved plan with 读入改稿. Opening a plan recalculates amounts at the current page's rate.
5. Write the example's edited manifests in a **new directory** with `storyforge retakes --apply retakes.json --out work/draft-02`. Only edited fields change. Review-only selections never trigger renders, create approvals or change files. Reopen the original page to start over.

## Use existing episodes

```sh
storyforge retakes ep1.json ep2.json --rate 0.588 --minimum 6 --reserve 0.10 --out review.html
storyforge retakes ep1.json ep2.json --apply retakes.json --out work/new-cut
```

Use distinct episode IDs. IDs may repeat across episodes. The source fingerprint covers the entire ordered array of original manifests. Do not store credentials in project files. The HTML and JSON can contain story text. Treat them as private until approved for sharing.

Timeline facts carry across episodes in the given order. Episode-level story_state explicitly resets the supplied main-timeline keys. Other keys carry over. Each named timeline is separate. The planner checks requires before applying sets. A local continuity_from link propagates review flags to connected shots within one episode. Unrelated shots do not inherit the flag. The standalone continuity checker operates on one episode, so a cross-episode requirement can be unknown when inspected in isolation.

An edit to action, dialogue or an exit fact conservatively budgets a new render. Review any custom prompt, shot purpose and end-state description manually. Leave 独立字幕 blank to follow the dialogue or select 隐藏本镜字幕 to suppress it. A separate subtitle override does not change the render input. Pending review is distinct from visual proof that footage is usable. The source files and video are never edited by the browser.

The estimate covers a single uniform rate per second of planned video, rounded per shot. Costs in exported JSON use hundredths of the specified currency. Actual editing, extensions, audio and provider-specific inputs may have different billing rules. No rate on a user project means unknown cost. Use the runner's separate budget and explicit provider opt-in before any submission.
