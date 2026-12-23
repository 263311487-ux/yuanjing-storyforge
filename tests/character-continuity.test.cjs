const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const path = require("node:path");
const test = require("node:test");
const { analyze } = require("../ai_comic_drama/retakes.js");

// Use the same Python projection as the offline page, including its timeline defaults.
const project = `
import json, sys
from pathlib import Path
from ai_comic_drama.retakes import view

episodes = [json.loads(Path(p).read_text(encoding="utf-8")) for p in sys.argv[1:]]
print(json.dumps(view(episodes)))
`;
const files = ["examples/continuity/ep01.json", "examples/continuity/ep02.json"];
const python = process.env.PYTHON || (process.platform === "win32" ? "python" : "python3");
const model = JSON.parse(execFileSync(python, ["-B", "-c", project, ...files], {
  cwd: path.resolve(__dirname, ".."),
  encoding: "utf8",
}));

function revise(shot, patch) {
  const key = JSON.stringify(["EP01", shot]);
  return analyze(model, new Map([[key, patch]]));
}

test("both timelines need the previous episode and accept its original facts", () => {
  const alone = analyze({ ...model, episodes: model.episodes.slice(1) }, new Map());
  assert.deepEqual(alone.result.map(r => r.reasons.length), [2, 1, 2]);
  for (const i of [0, 2]) {
    for (const reason of alone.result[i].reasons) assert.match(reason, /前情未交代/);
  }
  const original = analyze(model, new Map());
  assert.equal(original.summary.keep, 6);
  assert.equal(new Set(original.result.map(r => r.key)).size, 6);
});

test("the present-day wrist change flags the next entrance and its local follow shot", () => {
  const { result, summary } = revise("S02", { sets: { "陆岚.红绸": "左腕" } });
  assert.deepEqual(result.map(r => [r.ref, r.kind]), [
    ["EP01 / S01", "keep"],
    ["EP01 / S02", "redraw"],
    ["EP01 / S03", "keep"],
    ["EP02 / S01", "review"],
    ["EP02 / S02", "review"],
    ["EP02 / S03", "keep"],
  ]);
  assert.equal(result[3].reasons.length, 1);
  assert.match(result[3].reasons[0], /陆岚\.红绸.*右腕.*EP01 \/ S02.*左腕/);
  assert.match(result[4].reasons[0], /EP02 \/ S01/);
  assert.equal(summary.selected, 1);
});

test("a flashback haircut affects only the matching flashback in episode two", () => {
  const { result } = revise("S03", { sets: { "陆岚.发型": "齐耳短发" } });
  assert.deepEqual(result.map(r => r.kind), ["keep", "keep", "redraw", "keep", "keep", "review"]);
  assert.equal(result[5].reasons.length, 1);
  assert.match(result[5].reasons[0], /陆岚\.发型.*长发.*EP01 \/ S03.*齐耳短发/);
});

test("a prose edit does not change facts or link identical shot IDs across episodes", () => {
  const { result } = revise("S01", { action: "长发的陆岚走到头鼓前。" });
  assert.deepEqual(result.map(r => r.kind), ["redraw", "keep", "keep", "keep", "keep", "keep"]);
});
