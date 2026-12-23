/* One cost and impact calculation shared by preview and JSON export. */
"use strict";
// A textarea normalizes Windows and legacy Mac line endings when read back.
function fieldValue(value, original, current = original) {
  for (const raw of [original, current]) {
    if (typeof raw === "string" && raw.replace(/\r\n?/g, "\n") === value) return raw;
  }
  return value;
}

function analyze(model, patches, selections = new Set()) {
  const tracks = new Map(),
    result = [];
  const summary = {
    redraw: 0,
    review: 0,
    captions: 0,
    keep: 0,
    selected: 0,
    estimate: 0,
    reserved: 0,
    full: 0,
  };
  for (const episode of model.episodes) {
    const id = episode.id,
      affected = new Set();
    if (!tracks.has("main")) tracks.set("main", new Map());
    for (const [k, v] of Object.entries(episode.initial)) {
      tracks.get("main").set(k, { v, source: id + " 开场" });
    }
    for (const s of episode.shots) {
      const key = JSON.stringify([id, s.id]),
        patch = patches.get(key) || {};
      const ref = id + " / " + s.id;
      if (!tracks.has(s.timeline)) tracks.set(s.timeline, new Map());
      const facts = tracks.get(s.timeline);
      const direct = Object.keys(patch).some((f) => f !== "subtitle");
      const reasons = [];
      if (s.continuity_from && affected.has(s.continuity_from))
        reasons.push("承接 " + id + " / " + s.continuity_from + " 的画面");
      for (const [name, expected] of Object.entries(s.requires)) {
        const found = facts.get(name);
        if (found?.v !== expected)
          reasons.push(
            name +
              " 应为「" +
              expected +
              "」，" +
              (found
                ? found.source + " 记录为「" + found.v + "」"
                : "前情未交代"),
          );
      }
      if (s.prompt_override && direct)
        reasons.push("存在自定义提示词，需人工同步后再生成");
      const kind = direct
        ? "redraw"
        : reasons.length
          ? "review"
          : Object.hasOwn(patch, "subtitle")
            ? "captions"
            : "keep";
      if (direct || reasons.length) affected.add(s.id);
      const selected = direct || (kind === "review" && selections.has(key));
      summary[kind]++;
      summary.full += s.price?.estimate || 0;
      if (selected) {
        summary.selected++;
        summary.estimate += s.price?.estimate || 0;
        summary.reserved += s.price?.reserved || 0;
      }
      result.push({
        key,
        episode: id,
        id: s.id,
        ref,
        kind,
        reasons,
        selected,
        shot: s,
        patch,
      });
      for (const [name, v] of Object.entries({ ...s.sets, ...patch.sets }))
        facts.set(name, { v, source: ref });
    }
  }
  if (!model.pricing) summary.estimate = summary.reserved = summary.full = null;
  return { result, summary };
}
if (typeof module !== "undefined") module.exports = { analyze, fieldValue };
