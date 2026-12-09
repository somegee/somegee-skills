// Nav history for Herdr · https://github.com/dawidope/herdr-nav-history
// SPDX-License-Identifier: MIT · Copyright (c) 2026 Dawid Wenderski
//
// Back/forward through the places you've been, like a browser: the mouse side
// buttons, keys, or a list. A place is a pane (so agents, terminals, tabs and
// spaces) plus the side panel shown beside it (Files, Changes or none).
//
// One mod, three roles, told apart by props().role:
// - none (started with `mod.open nav-history` or the palette): opens the tracker, then closes;
// - "tracker": a kept, frameless 2 px window. It records every change of place, hears the
//   side buttons anywhere in the window and answers this mod's commands. It reopens on the
//   next start. A layout switch closes it, so it opens itself again in the new layout
//   (close() → followLayout); "stop" leaves a marker file so no copy comes back until "start";
// - "list": the history as a dialog (`nav-history.list`).
//
// Commands: nav-history.back, .forward, .list are for keys.json (off with "keys": false);
// the palette uses .menu-back, .menu-forward, .menu-list, which always work; also .status,
// .settings, .clear, .stop (.jump is the list's).
//
// Settings: <Herdr home>/nav-history.json, read every few seconds (see history.js DEFAULTS):
//   { "mouse": true, "keys": true, "swap_buttons": false, "panels": true, "merge_ms": 1000, "max": 100 }

import { View, div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import * as fs from "fs/promises";
import {
  focused, panes, spaces, layout, run, props, theme, appHome, readTextFile,
  openOverlay, closeOverlay, nextCommand, notify, shared, checking,
} from "herdr";
import { createHistory, observe, step, timeline, save, load, configure, parseSettings, DEFAULTS } from "./history.js";

/** This build. Keep in step with CHANGELOG.md (a test checks). */
export const VERSION = "0.2.0";
const NAME = "nav-history";
// Herdr reads an overlay size of 1 or less as a share of the window: keep it above 1.
const SIZE = 2;
// The history lives in a file of its own (historyPath): localStorage is kept per props,
// and the tracker's props (its overlay id) change every time Herdr reopens it.
const STORE = "nav-history.v1"; // 0.1.0's localStorage key, read once to carry it over
// How long after focusing a pane we set its panel: the tabs mod restores each
// space's own panel when the space changes, and ours has to land after that.
const PANEL_DELAY_MS = 300;
const PANEL_NAMES = { files: "Files", changes: "Changes" };
const SETTINGS_FILE = "nav-history.json";
const SETTINGS_POLL_MS = 3000;

function home() {
  return appHome().replace(/[\\/]+$/, "");
}

function settingsPath() {
  return `${home()}/${SETTINGS_FILE}`;
}

function historyDir() {
  return `${home()}/data/${NAME}`;
}

function historyPath() {
  return `${historyDir()}/history.json`;
}

/** Present while the person has stopped Nav history: no tracker opens until "start". */
function offPath() {
  return `${historyDir()}/off`;
}

// A layout switch closes the tracker before the new layout is shown: close() waits for it,
// a few file reads at most (one is enough on Herdr 0.1.18).
const FOLLOW_TRIES = 10;

// The live tracker, for the list dialog (module scope is shared by a mod's copies).
let tracker = null;

function trackerWindow() {
  return {
    mod: NAME, kind: "window", key: `${NAME}-tracker`, keep: true, frame: "none",
    width: SIZE, height: SIZE, at: { x: 0, y: 0 }, props: { role: "tracker", size: SIZE },
  };
}

function find(node, id) {
  if (node?.id === id) return node;
  for (const child of node?.children ?? []) {
    const found = find(child, id);
    if (found) return found;
  }
  return null;
}

/** The side panel shown now ("files", "changes"), null when closed or the layout has none. */
function panelNow() {
  const root = layout(), panel = find(root, "panel"), body = find(root, "panel-body");
  if (!panel || !body) return null;
  return panel.hidden ? null : body.active ?? null;
}

function showPanel(want) {
  const root = layout();
  if (!find(root, "panel") || !find(root, "panel-body") || panelNow() === want) return;
  if (want) {
    run("layout.select", { stack: "panel-body", child: want });
    run("layout.show", { id: "panel" });
  } else {
    run("layout.hide", { id: "panel" });
  }
}

/** "space › tab › pane", for the list. */
function describe(p) {
  const space = spaces().find((s) => s.id === p.space);
  const tab = space?.tabs.find((t) => t.id === p.tab);
  const pane = panes().find((x) => x.pane === p.pane);
  const name = pane ? pane.name || pane.program?.name || pane.title || "pane" : "closed";
  return { where: [space?.name, tab?.name].filter(Boolean).join(" › "), name, gone: !pane };
}

export default class NavHistory extends View {
  init(_props, cx) {
    const p = props() ?? {};
    this.role = p.role ?? "start";
    if (this.role === "start") {
      cx.spawn(async () => {
        try {
          if (!checking() && await fs.exists(offPath())) await fs.unlink(offPath());
        } catch {}
        openOverlay(trackerWindow());
        if (p.overlay) closeOverlay(p.overlay);
        notify({ title: "Nav history on", body: "Mouse back/forward now walk through where you've been.", level: "success", timeout: 3000 });
      });
      return;
    }
    if (this.role === "list") {
      this.handle = cx.focus_handle();
      this.handle.focus();
      this.at = null;
      return;
    }
    if (p.size !== SIZE) {
      // Kept by an earlier version at another size: reopen at this one (replacing this copy,
      // which must not follow the layout when it closes).
      this.stopping = true;
      openOverlay(trackerWindow());
      return;
    }
    this.history = null; // loaded on the first render that sees panes and the saved file
    this.saved = undefined; // the saved history's text once read
    this.pendingSave = null;
    this.saving = false;
    this.saveError = null;
    this.settings = { ...DEFAULTS };
    this.settingsText = null;
    this.settingsError = null;
    this.layoutName = shared("layout");
    this.stopping = false;
    tracker = this;
    cx.spawn(async () => {
      // Stopped in another layout: this kept copy goes too, and stays closed.
      let off = false;
      try {
        off = await fs.exists(offPath());
      } catch {}
      if (off) this.stop(false);
    });
    cx.spawn(async (cx) => {
      for (;;) this.command(await nextCommand(), cx);
    });
    this.readSettings(cx);
    cx.spawn(async (cx) => {
      let text = null;
      try {
        text = await readTextFile(historyPath());
      } catch {
        text = null;
      }
      this.saved = text ?? localStorage.getItem(STORE) ?? "";
      cx.notify();
    });
    cx.timer.every(SETTINGS_POLL_MS, (cx) => this.readSettings(cx));
  }

  /** Reads nav-history.json; applies it when it changed. */
  readSettings(cx) {
    cx.spawn(async (cx) => {
      let text;
      try {
        text = await readTextFile(settingsPath());
      } catch {
        text = null;
      }
      if (text === this.settingsText) return;
      this.settingsText = text;
      const { settings, error } = parseSettings(text);
      this.settings = settings;
      if (this.history) configure(this.history, settings);
      if (error && error !== this.settingsError) notify({ title: "Nav history settings", body: error, level: "warning", timeout: 6000 });
      this.settingsError = error;
      cx.notify();
    });
  }

  /** Writes nav-history.json with the defaults when there is none, and says where it is. */
  async writeSettings() {
    const path = settingsPath();
    let made = false;
    try {
      if ((await readTextFile(path)) === null) {
        await fs.writeFile(path, JSON.stringify(DEFAULTS, null, 2) + "\n");
        made = true;
      }
      notify({ title: "Nav history settings", body: `${made ? "Created" : "Edit"} ${path}: mouse, keys, swap_buttons, panels, merge_ms, max. Saved changes apply within seconds.`, timeout: 8000 });
    } catch (e) {
      notify({ title: "Nav history settings", body: `Couldn't write ${path}: ${e?.message ?? e}`, level: "error", timeout: 8000 });
    }
  }

  async close() {
    if (tracker === this) tracker = null;
    if (this.role === "tracker" && !this.stopping) await this.followLayout();
  }

  /** Closed by a layout switch: open the tracker again in the new layout, unless one is
   *  already there (its kept copy) or the person stopped it. Closed for any other reason
   *  (quitting, a reload, replaced), the layout stays the same and nothing happens. */
  async followLayout() {
    for (let i = 0; i < FOLLOW_TRIES; i++) {
      try {
        await readTextFile(offPath());
      } catch {}
      if (shared("layout") !== this.layoutName) break;
    }
    if (shared("layout") === this.layoutName || tracker) return;
    try {
      if (await fs.exists(offPath())) return;
    } catch {}
    openOverlay(trackerWindow());
  }

  /** Closes this tracker; `forAll` also keeps every other layout's copy from coming back. */
  async stop(forAll) {
    this.stopping = true;
    if (tracker === this) tracker = null;
    if (forAll) {
      try {
        await fs.mkdir(historyDir(), { recursive: true });
        await fs.writeFile(offPath(), "Nav history is stopped. Start it from the palette: Nav history: start.\n");
      } catch {}
    }
    closeOverlay(props().overlay);
  }

  // ---- the tracker

  command(name, cx) {
    // Keys from keys.json can be turned off; the palette's menu-* always works.
    if (["back", "forward", "list"].includes(name) && !this.settings.keys) return;
    if (name.startsWith("menu-")) name = name.slice(5);
    if (name === "back") this.go(-1, cx);
    else if (name === "forward") this.go(1, cx);
    else if (name === "jump") {
      // From the list: it closes as it asks, so the tracker does the walking.
      const n = this.pendingJump ?? 0;
      this.pendingJump = 0;
      this.go(n, cx);
    }
    else if (name === "list") this.openList();
    else if (name === "status") {
      const h = this.history ?? createHistory();
      const now = h.current ? describe(h.current) : null;
      notify({
        title: `Nav history ${VERSION}`,
        body: `back: ${h.back.length} · forward: ${h.forward.length}` + (now ? ` · now: ${now.name}${h.current.panel ? ` + ${PANEL_NAMES[h.current.panel] ?? h.current.panel}` : ""}` : ""),
        timeout: 4000,
      });
    } else if (name === "clear") {
      this.history = createHistory();
      this.persist();
      notify({ title: "Nav history cleared", timeout: 2000 });
    } else if (name === "settings") {
      this.writeSettings();
    } else if (name === "stop") {
      this.stop(true);
      notify({ title: "Nav history off", body: "Off in every layout. Start it again from the palette: Nav history: start.", timeout: 3000 });
    }
  }

  openList() {
    openOverlay({ mod: NAME, kind: "dialog", width: 560, height: 440, props: { role: "list" } });
  }

  /** Saves the history to its file; one write at a time, the latest wins. */
  persist() {
    if (!this.history) return;
    this.pendingSave = save(this.history);
    if (!this.saving) this.flushSave();
  }

  async flushSave() {
    this.saving = true;
    try {
      while (this.pendingSave !== null) {
        const text = this.pendingSave;
        this.pendingSave = null;
        await fs.mkdir(historyDir(), { recursive: true });
        await fs.writeFile(historyPath(), text);
      }
      this.saveError = null;
    } catch (e) {
      const msg = `Couldn't save the history to ${historyPath()}: ${e?.message ?? e}`;
      if (msg !== this.saveError) notify({ title: "Nav history", body: msg, level: "warning", timeout: 6000 });
      this.saveError = msg;
    } finally {
      this.saving = false;
    }
  }

  /** n steps back (< 0) or forward (> 0). */
  go(n, cx) {
    if (!this.history || !n) return;
    const live = new Set(panes().map((p) => p.pane));
    const target = step(this.history, n, (id) => live.has(id), Date.now());
    if (!target) return;
    run("pane.focus", { pane: target.pane });
    this.persist();
    if (!this.settings.panels) return;
    cx.timer.after(PANEL_DELAY_MS, () => {
      const h = this.history;
      if (h?.current?.pane !== target.pane) return; // you moved on meanwhile
      showPanel(target.panel);
      h.current = { ...h.current, panel: target.panel };
      this.persist();
    });
  }

  trackerRender() {
    const all = panes();
    if (!this.history) {
      // Wait for the layout (no panes yet would drop every saved place) and the file.
      if (!all.length || this.saved === undefined) return div();
      const live = new Set(all.map((p) => p.pane));
      this.history = load(this.saved, (id) => live.has(id), this.settings);
    }
    const s = this.settings;
    const f = focused();
    // pane is null on layout terminal blocks and mod blocks: those aren't places here.
    const panel = s.panels ? panelNow() : null;
    if (f?.pane && observe(this.history, { pane: f.pane, tab: f.tab, space: f.space, panel }, Date.now())) {
      this.persist();
    }
    const root = div().id(NAME).size_full();
    if (!s.mouse) return root;
    const back = s.swap_buttons ? 1 : -1;
    return root
      .on_window_mouse_up("back", (_e, cx) => this.go(back, cx))
      .on_window_mouse_up("forward", (_e, cx) => this.go(-back, cx));
  }

  // ---- the list

  listRender() {
    const t = theme();
    const h = tracker?.history;
    const { items, at } = h ? timeline(h) : { items: [], at: -1 };
    if (this.at === null || this.at >= items.length) this.at = Math.max(0, at - 1);
    const shut = () => closeOverlay(props().overlay);
    const jump = (i) => {
      shut();
      if (!tracker || i === at) return;
      tracker.pendingJump = i - at;
      run(`${NAME}.jump`);
    };
    // Newest at the top, like a browser's history menu.
    const rows = items.map((p, i) => ({ p, i })).reverse();
    const row = ({ p, i }) => {
      const d = describe(p), here = i === at, sel = i === this.at;
      return h_flex().id(`nav-${i}`).h(32).flex_none().px(10).gap(10).items_center().rounded(7).cursor_pointer()
        .when(sel, (el) => el.bg(t.selected))
        .hover((s) => s.bg(t.hover))
        .on_click(() => jump(i))
        .child(div().w(18).text_size(11).text_color(here ? t.accent : t.dim).child(here ? "●" : i < at ? "←" : "→"))
        .child(div().flex_1().min_w(0).truncate()
          .text_color(d.gone ? t.dim : t.foreground).when(here, (el) => el.font_semibold())
          .child(d.name + (p.panel ? `  + ${PANEL_NAMES[p.panel] ?? p.panel}` : "")))
        .child(div().max_w(220).truncate().text_size(11).text_color(t.dim).child(d.where));
    };
    return v_flex().id("nav-history-list").track_focus(this.handle)
      .size_full().min_h(0).p(16).gap(10).bg(t.popover).text_size(13)
      .on_key_down((e, cx) => {
        const k = e.key;
        if (k === "escape") shut();
        else if (k === "enter") jump(this.at);
        else if (k === "up") this.at = Math.min(items.length - 1, this.at + 1);
        else if (k === "down") this.at = Math.max(0, this.at - 1);
        else return;
        cx.stop_propagation();
        cx.notify();
      })
      .child(h_flex().items_center()
        .child(div().flex_1().text_size(15).font_semibold().text_color(t.foreground).child("Where you've been"))
        .child(div().id("nav-esc").px(6).py(2).rounded(5).text_size(11).text_color(t.dim).cursor_pointer()
          .hover((s) => s.bg(t.hover).text_color(t.foreground)).on_click(shut).child("Esc")))
      .child(v_flex().id("nav-rows").flex_1().min_h(0).overflow_y_scroll().gap(2)
        .when(!tracker, (el) => el.child(div().p(8).text_color(t.dim).child("Nav history isn't running: start it with mod.open nav-history.")))
        .when(!!tracker && !items.length, (el) => el.child(div().p(8).text_color(t.dim).child("Nothing yet: move around and come back.")))
        .children(rows.map(row)))
      .child(div().text_size(11).text_color(t.dim).child("↑↓ move · Enter go · mouse back/forward step one"));
  }

  render(_cx) {
    if (this.role === "tracker") return this.trackerRender();
    if (this.role === "list") return this.listRender();
    return div();
  }
}
