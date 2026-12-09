// Nav history for Herdr · https://github.com/dawidope/herdr-nav-history
// SPDX-License-Identifier: MIT · Copyright (c) 2026 Dawid Wenderski
//
// Browser-style back/forward over the places you've been. A place is a pane
// (with its tab and space) plus the side panel shown beside it: "files",
// "changes" or null. Pure: no Herdr calls, so it can be tested with plain node.

/** At most this many places each way, unless nav-history.json says otherwise. */
export const CAP = 50;
/** After our own jump, focus and the panel may settle elsewhere: that is not a visit. */
export const SETTLE_MS = 1000;
/** Quick changes inside one tab (arrow keys, clicks, a panel opening) count as one visit. */
export const MERGE_MS = 1000;

/** The settings nav-history.json can change, with their defaults. */
export const DEFAULTS = { mouse: true, keys: true, swap_buttons: false, panels: true, merge_ms: MERGE_MS, max: CAP };

/** Settings from the text of nav-history.json: defaults for what's missing or wrong.
 *  Returns { settings, error } (error: a message, or null). */
export function parseSettings(text) {
  const settings = { ...DEFAULTS };
  if (text == null || !text.trim()) return { settings, error: null };
  let raw;
  try {
    raw = JSON.parse(text);
  } catch (e) {
    return { settings, error: `nav-history.json isn't valid JSON: ${e.message}` };
  }
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return { settings, error: "nav-history.json should be an object" };
  const bad = [];
  for (const key of ["mouse", "keys", "swap_buttons", "panels"]) {
    if (key in raw) typeof raw[key] === "boolean" ? (settings[key] = raw[key]) : bad.push(key);
  }
  if ("merge_ms" in raw) Number.isFinite(raw.merge_ms) && raw.merge_ms >= 0 ? (settings.merge_ms = Math.min(raw.merge_ms, 60_000)) : bad.push("merge_ms");
  if ("max" in raw) Number.isInteger(raw.max) && raw.max >= 1 ? (settings.max = Math.min(raw.max, 1000)) : bad.push("max");
  return { settings, error: bad.length ? `nav-history.json: ignored ${bad.join(", ")} (wrong type or range)` : null };
}

export function createHistory(opts = {}) {
  return { back: [], forward: [], current: null, settleUntil: 0, max: opts.max ?? CAP, merge: opts.merge_ms ?? MERGE_MS };
}

/** Applies new settings to a history, dropping the oldest places past a smaller max. */
export function configure(h, opts) {
  h.max = opts.max ?? CAP;
  h.merge = opts.merge_ms ?? MERGE_MS;
  while (h.back.length > h.max) h.back.shift();
  while (h.forward.length > h.max) h.forward.shift();
}

/** Two places are the same when pane and panel are. */
export function same(a, b) {
  return !!a && !!b && a.pane === b.pane && (a.panel ?? null) === (b.panel ?? null);
}

function place(p, at) {
  return { pane: p.pane, tab: p.tab ?? null, space: p.space ?? null, panel: p.panel ?? null, at };
}

function push(h, stack, p) {
  if (same(stack.at(-1), p)) return;
  stack.push(p);
  if (stack.length > (h.max ?? CAP)) stack.shift();
}

/** Notes where you are now. Returns whether anything changed. */
export function observe(h, p, now) {
  if (!p?.pane) return false;
  const cur = h.current;
  if (same(cur, p)) return false;
  const next = place(p, now);
  if (now < h.settleUntil) {
    // Our own back/forward is still landing: correct where we are, no new visit.
    h.current = next;
    return true;
  }
  if (cur && cur.tab === next.tab && now - cur.at < (h.merge ?? MERGE_MS)) {
    // A quick change within the same tab: the visit moves, nothing is pushed.
    h.current = next;
    return true;
  }
  if (cur) push(h, h.back, cur);
  h.forward.length = 0;
  h.current = next;
  return true;
}

/** Goes `n` steps back (n < 0) or forward (n > 0), skipping places whose pane is
 *  gone. Returns the place to show, or null when there is nowhere to go. */
export function step(h, n, exists, now) {
  const back = n < 0;
  const from = back ? h.back : h.forward;
  const to = back ? h.forward : h.back;
  let left = Math.abs(n), target = null;
  while (left > 0 && from.length) {
    const p = from.pop();
    if (!exists(p.pane) || same(p, h.current)) continue;
    if (h.current) push(h, to, h.current);
    h.current = target = { ...p, at: now };
    left--;
  }
  if (target) h.settleUntil = now + SETTLE_MS;
  return target;
}

/** Oldest first: back, then where you are, then forward. `at` is the index of now. */
export function timeline(h) {
  const items = [...h.back, ...(h.current ? [h.current] : []), ...[...h.forward].reverse()];
  return { items, at: h.current ? h.back.length : -1 };
}

/** What to keep between starts. */
export function save(h) {
  return JSON.stringify({ back: h.back, forward: h.forward, current: h.current });
}

/** A saved history, without places whose pane is gone. */
export function load(text, exists, opts = {}) {
  const h = createHistory(opts);
  try {
    const s = JSON.parse(text);
    const ok = (p) => p && typeof p.pane === "string" && exists(p.pane);
    for (const p of (s.back ?? []).filter(ok)) push(h, h.back, place(p, 0));
    for (const p of (s.forward ?? []).filter(ok)) push(h, h.forward, place(p, 0));
    if (ok(s.current)) h.current = place(s.current, 0);
  } catch {
    // Nothing saved, or unreadable: start empty.
  }
  return h;
}
