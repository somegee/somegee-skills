import { test } from "node:test";
import assert from "node:assert/strict";
import { createHistory, observe, step, timeline, save, load, configure, parseSettings, DEFAULTS, CAP, MERGE_MS, SETTLE_MS } from "../assets/nav-history/history.js";

const all = () => true;
const P = (pane, tab = pane, panel = null) => ({ pane, tab, space: "s", panel });
const panes = (stack) => stack.map((p) => p.pane + (p.panel ? `+${p.panel}` : ""));

// Visits far apart in time, each in its own tab unless given.
function visits(...places) {
  const h = createHistory();
  let t = 0;
  for (const p of places) {
    t += 10_000;
    observe(h, typeof p === "string" ? P(p) : p, t);
  }
  return [h, t];
}

test("back and forward walk the visits like a browser", () => {
  let [h, t] = visits("a", "b", "c");
  assert.equal(step(h, -1, all, (t += 10)).pane, "b");
  assert.equal(step(h, -1, all, (t += 10)).pane, "a");
  assert.equal(step(h, -1, all, (t += 10)), null);
  assert.equal(step(h, 1, all, (t += 10)).pane, "b");
  assert.equal(step(h, 1, all, (t += 10)).pane, "c");
  assert.equal(step(h, 1, all, (t += 10)), null);
});

test("several steps at once, as the list jumps", () => {
  const [h, t] = visits("a", "b", "c", "d");
  assert.equal(step(h, -3, all, t).pane, "a");
  assert.deepEqual(panes(h.forward), ["d", "c", "b"]);
  assert.equal(step(h, 2, all, t + 5000).pane, "c");
});

test("landing after our own jump is not a new visit", () => {
  const [h, t] = visits("a", "b", "c");
  step(h, -1, all, t);
  observe(h, P("b"), t + 50);
  assert.equal(step(h, 1, all, t + 100).pane, "c");
});

test("focus or the panel settling elsewhere right after a jump keeps forward", () => {
  const [h, t] = visits("a", "b", "c");
  step(h, -1, all, t);
  observe(h, P("b2", "b"), t + 100);
  observe(h, P("b2", "b", "changes"), t + 300);
  assert.equal(h.forward.length, 1);
  assert.equal(step(h, 1, all, t + SETTLE_MS + 500).pane, "c");
});

test("a new visit clears forward", () => {
  const [h, t] = visits("a", "b", "c");
  step(h, -1, all, t);
  observe(h, P("d"), t + 10_000);
  assert.equal(step(h, 1, all, t + 10_010), null);
  assert.equal(step(h, -1, all, t + 10_020).pane, "b");
});

test("opening Files or Changes is a place of its own", () => {
  const [h, t] = visits("a", P("a", "a", "files"), P("a", "a", "changes"), P("a", "a", null));
  assert.deepEqual(panes(h.back), ["a", "a+files", "a+changes"]);
  assert.equal(step(h, -1, all, t).panel, "changes");
  assert.equal(step(h, -1, all, t + 5000).panel, "files");
});

test("quick changes in one tab merge, slow ones and other tabs don't", () => {
  const h = createHistory();
  observe(h, P("x", "T0"), 0);
  observe(h, P("p1", "T"), 10_000);
  observe(h, P("p2", "T"), 10_000 + MERGE_MS + 1);
  observe(h, P("p3", "T"), 10_000 + MERGE_MS + 200);
  observe(h, P("p3", "T", "files"), 10_000 + MERGE_MS + 400);
  assert.deepEqual(panes(h.back), ["x", "p1"]);
  assert.equal(h.current.pane, "p3");
  assert.equal(h.current.panel, "files");
});

test("closed panes are skipped both ways", () => {
  const [h, t] = visits("a", "b", "c");
  assert.equal(step(h, -1, (id) => id !== "b", t).pane, "a");
  assert.equal(step(h, 1, (id) => id !== "b", t + 5000).pane, "c");
});

test("repeats aren't stacked and history is capped", () => {
  const [h] = visits("a", "b", "a", "b", "b");
  assert.deepEqual(panes(h.back), ["a", "b", "a"]);
  const big = createHistory();
  for (let i = 0; i < CAP + 50; i++) observe(big, P(`p${i}`), i * 10_000);
  assert.equal(big.back.length, CAP);
});

test("no focus or the same place changes nothing", () => {
  const h = createHistory();
  assert.equal(observe(h, null, 0), false);
  observe(h, P("a"), 1);
  assert.equal(observe(h, P("a"), 99_999), false);
});

test("timeline is oldest first with now in the middle", () => {
  const [h, t] = visits("a", "b", "c", "d");
  step(h, -1, all, t);
  const { items, at } = timeline(h);
  assert.deepEqual(panes(items), ["a", "b", "c", "d"]);
  assert.equal(at, 2);
});

test("saved history comes back without closed panes", () => {
  const [h, t] = visits("a", "b", P("c", "c", "files"), "d");
  step(h, -1, all, t);
  const back = load(save(h), (id) => id !== "b");
  assert.deepEqual(panes(back.back), ["a"]);
  assert.equal(back.current.panel, "files");
  assert.deepEqual(panes(back.forward), ["d"]);
  assert.deepEqual(load("not json", all), createHistory());
});

test("settings: defaults when missing, values when right, warnings when wrong", () => {
  assert.deepEqual(parseSettings(null), { settings: DEFAULTS, error: null });
  assert.deepEqual(parseSettings("  "), { settings: DEFAULTS, error: null });
  const ok = parseSettings('{"mouse": false, "keys": false, "swap_buttons": true, "panels": false, "merge_ms": 0, "max": 20}');
  assert.deepEqual(ok, { settings: { mouse: false, keys: false, swap_buttons: true, panels: false, merge_ms: 0, max: 20 }, error: null });
  const bad = parseSettings('{"mouse": "no", "max": 0, "merge_ms": 500}');
  assert.equal(bad.settings.mouse, true);
  assert.equal(bad.settings.max, CAP);
  assert.equal(bad.settings.merge_ms, 500);
  assert.match(bad.error, /mouse, max/);
  assert.match(parseSettings("{oops").error, /valid JSON/);
  assert.match(parseSettings("[1]").error, /object/);
  assert.equal(parseSettings('{"max": 99999}').settings.max, 1000);
});

test("settings: merge_ms 0 makes every pane change a step", () => {
  const h = createHistory({ merge_ms: 0 });
  observe(h, P("p1", "T"), 0);
  observe(h, P("p2", "T"), 10);
  observe(h, P("p3", "T"), 20);
  assert.deepEqual(panes(h.back), ["p1", "p2"]);
});

test("settings: a smaller max drops the oldest places", () => {
  const [h] = visits("a", "b", "c", "d", "e");
  configure(h, { max: 2, merge_ms: MERGE_MS });
  assert.deepEqual(panes(h.back), ["c", "d"]);
  observe(h, P("f"), 999_999);
  assert.deepEqual(panes(h.back), ["d", "e"]);
});
