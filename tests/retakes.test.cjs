const assert = require("node:assert/strict");
const {analyze, fieldValue} = require("../ai_comic_drama/retakes.js");
const season = require("../ai_comic_drama/season.json");
const model={pricing:true,episodes:season.map(ep=>({
  id:ep.episode_id,initial:ep.story_state||{},shots:ep.shots.map(s=>({
    ...s,timeline:"main",price:{estimate:100,reserved:110}
  }))
}))};
assert.equal(fieldValue("A\nB", "A\r\nB"), "A\r\nB");
assert.equal(fieldValue("A\nB", "X", "A\rB"), "A\rB");
assert.equal(fieldValue("A\nC", "A\r\nB"), "A\nC");
const edits=new Map();
const baseline=analyze(model,edits);
assert.equal(baseline.summary.keep,8);
const keys=baseline.result.map(x=>x.key);
edits.set(keys[1],{sets:{"钥匙.持有人":"林"}});
const plan=analyze(model,edits);
assert.deepEqual(plan.result.map(r=>r.kind),["keep","redraw","keep","review","review","keep","review","keep"]);
assert.match(plan.result[3].reasons[0],/EP01 \/ S02/);
assert.equal(plan.summary.estimate,100);
assert.equal(analyze(model,edits,new Set([keys[6]])).summary.reserved,220);
edits.set(keys[0],{subtitle:"New line"});
assert.equal(analyze(model,edits).summary.estimate,100);
assert.equal(analyze(model,edits).summary.captions,1);
assert.equal(analyze({...model,pricing:null},edits).summary.estimate,null);
const reset=structuredClone(model);
reset.episodes[1].initial={"钥匙.持有人":"阿禾"};
assert.equal(analyze(reset,edits).summary.review,0);
edits.clear();
assert.deepEqual(analyze(model,edits),baseline);
console.log("Passed retake, handoff, subtitle, quote and reset cases.");
