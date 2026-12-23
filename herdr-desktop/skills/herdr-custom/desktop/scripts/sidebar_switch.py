"""사이드바 세 칸 스위치(공간 · 상태 · 최근) — my-agents·my-spaces 패치 + 레이아웃 손보기 (0.23.0).

좌상단 Spaces·좌하단 Agents 두 칸을 한 칸으로 합친다:
  [sidebar-switch 칸(세 칸 스위치 + 기기·일하는 것만 거르기)]
  [stack sidebar-stack: my-spaces | my-agents — 스위치가 layout.select 로 하나만 보인다]
- 스위치 mod 는 assets/sidebar-switch(고른 칸·거르기를 shared sidebar.view/machine/busy 로 내놓음).
- 상태 칸 = my-agents Priority(묶음 이름 한글), 최근 칸 = 마지막으로 본 순서(보는 동안은 순서 고정, 다른 칸 갔다 오면 다시 정렬).
  본 시각·칸 고른 때는 늘 보이는 스위치 mod 가 shared sidebar.seenAt·sidebar.viewAt 으로 적는다(0.24.2).
- Alt+↑/↓(앱 agent.next/prev)는 지금 보이는 칸 순서를 따른다(0.31.0): 공간 칸 = my-spaces publishOrder, 상태·최근 칸 = my-agents.
- Alt+←/→(macOS Ctrl+Cmd+←/→) 는 스위치 mod 의 prev/next(keys.json 은 install_agents_name_only.SWITCH_KEYS_BY_PLATFORM, 0.32.0·0.35.0).
- 두 목록의 세션 줄에 마우스를 올리면 사이드바 오른쪽에 카드(HoverCard): 공간·기기·주소·에이전트·상태·notes 진행·컨텍스트.
  notes 는 ~/.claude/notes-data, 컨텍스트는 이 PC의 Claude 상태줄 기록 또는 Codex 세션 기록에서 읽는다.
- 스위치가 레이아웃에 없으면 패치한 코드는 예전과 똑같이 돈다(switchOn() 으로 가름). 그래서 패치는 늘 넣는다.
- 늘 켜지는 고침 두 가지: 프로그램이 섞여도(Claude + Codex) 공간 칩이 보이고(아이콘은 작게 옆에),
  다른 기기 세션은 기기 이름 글자 대신 서버 아이콘(이름은 툴팁).

패치 문장은 row_info·mark_done·done_hold 까지 들어간 my-agents / done_hold 까지 들어간 my-spaces 기준이다(빌드 맨 끝에 넣는다).
mod 끼리는 import 할 수 없어 같은 도우미(CARD_JS)를 두 mod 에 각각 넣는다 — 원천은 이 파일 하나.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import mark_done
from patchlib import apply_patches, ensure_imports

MOD = "sidebar-switch"
BLOCK_ID = "sidebar-switch"
STACK_ID = "sidebar-stack"
SWITCH_PX = 76  # 스위치 줄 + 거르기 줄
SPACES_MODS = ("my-spaces", "spaces")
AGENTS_MODS = ("my-agents", "agents")

DISPLAY_NAME_JS = r'''
function codexDisplayName(name, pane) {
  if ((pane?.app ?? pane?.program?.key) !== "codex" || !name || !pane.cwd) return name;
  const split = name.lastIndexOf(" | ");
  if (split <= 0) return name;
  const path = pane.cwd.replace(/\\/g, "/").replace(/\/+$/, "");
  const suffix = name.slice(split + 3).replace(/\\/g, "/");
  return suffix === path || suffix === path.split("/").pop() ? name.slice(0, split) : name;
}
'''

# 설치본은 플러그인 캐시가 바뀌어도 동작하도록 읽기 코드를 함께 넣는다.
_READER = Path(__file__).with_name("codex_context.py").read_text(encoding="utf-8")
SPACE_CLOSE_JS = r'''
const CARD_CLOSE_ARM_MS = 3000;
let pendingClose = null;
function samePane(a, b) {
  return Boolean(a?.address && a.pane && a.address === b?.address && a.pane === b?.pane);
}
function cancelClose(a, cx) {
  if (!samePane(a, pendingClose)) return;
  pendingClose = null;
  cx.notify();
}
function tryClosePane(a, cx) {
  if (!agents().some(current => samePane(a, current))) {
    cancelClose(a, cx);
    return;
  }
  const now = Date.now();
  if (samePane(a, pendingClose) && now < pendingClose.until) {
    cancelClose(a, cx);
    run("pane.close", { pane: a.pane });
    return;
  }
  const request = { address: a.address, pane: a.pane, until: now + CARD_CLOSE_ARM_MS };
  pendingClose = request;
  cx.timer.after(CARD_CLOSE_ARM_MS, next => {
    if (pendingClose === request) cancelClose(request, next);
  });
  cx.notify();
}
function closeButton(t, a) {
  const armed = samePane(a, pendingClose) && Date.now() < pendingClose.until;
  const red = t.is_dark === false ? "#b42331" : "#ff8585";
  return div().id("close-session-" + a.address).flex_none().w(78).h(22).rounded(5)
    .flex().items_center().justify_center().text_size(11).font_medium().cursor_pointer()
    .bg(armed ? "#b42331" : red + "14").text_color(armed ? "#ffffff" : red)
    .hover(s => s.bg(armed ? "#a31b29" : red + "30"))
    .on_hover((on, cx) => { if (!on) cancelClose(a, cx); })
    .on_mouse_down("left", (_e, cx) => cx.stop_propagation())
    .on_click((_e, cx) => { cx.stop_propagation(); tryClosePane(a, cx); })
    .child(armed ? "다시 눌러 닫기" : "세션 닫기");
}
'''

CARD_JS = DISPLAY_NAME_JS + (
    f"const CARD_PYTHON = {json.dumps(sys.executable)};\n"
    f"const CARD_READER = {json.dumps(_READER)};\n"
) + r'''
// [sidebar-switch] 사이드바 세 칸 스위치(mods/sidebar-switch)와 맞물리는 부분 + 세션 줄 툴팁(HoverCard)
// leadsOf 는 부르는 쪽 원본의 leadPanes — macOS agents 판엔 그 함수가 없어 여기서 이름으로 부르지 않는다(0.35.0)
function sessionPanels(all, leadsOf) {
  return { leads: leadsOf ? leadsOf(all) : new Map(), byAddress: new Map(all.map(p => [p.terminal, p])) };
}
const SWITCH_MOD = "sidebar-switch";
const switchOn = () => JSON.stringify(layout() ?? null).includes('"' + SWITCH_MOD + '"');
const swMachine = (address) => { const s = String(address ?? ""); return s.includes("/") ? s.split("/")[0] : null; };
const passMachine = (m) => { const want = shared("sidebar.machine") ?? "all"; return want === "all" || (want === "local" ? m === null : m === want); };
const busyOnly = () => shared("sidebar.busy") === true;
const STATUS_KO = { blocked: "확인 필요", working: "작업 중", done: "끝남", idle: "쉬는 중" };
const CARD_MARK = { ansi6: "#22a99a", ansi3: "#e3814f", ansi4: "#5b8def", ansi5: "#8b7cf6", ansi2: "#3fae6a", ansi1: "#d9649a" };
const CARD_W = 270; // 툴팁 너비
const CARD_GAP = 8; // 사이드바 오른쪽 끝과 툴팁 사이
const CARD_KEY_W = 58; // 툴팁 왼쪽 이름 칸
const CARD_BAR_W = 170; // 컨텍스트 막대 전체 길이
const CARD_TTL_MS = 10000; // notes·컨텍스트를 다시 읽기까지
const CARD_OPEN_MS = 450; // 줄 위에 이만큼 머물면 툴팁
const CARD_CLOSE_MS = 300;
const CARD_CACHE = new Map(); // 주소 → { id, codex, at, ctx, notes }
function cardAgo(ms) {
  const m = Math.floor(ms / 60000);
  if (m < 1) return "<1m";
  if (m < 60) return m + "m";
  const h = Math.floor(m / 60);
  return h < 24 ? h + "h" : Math.floor(h / 24) + "d";
}
async function cardJson(path) {
  try { const s = await readTextFile(path); return s ? JSON.parse(s) : null; } catch { return null; }
}
function cardSession(address) {
  if (swMachine(address)) return null;
  const terminal = terminals().find((x) => x.address === address);
  const labels = terminal?.labels;
  const app = terminal?.status?.app ?? terminal?.agent;
  const codex = app === "codex" || (app !== "claude-code" && !labels?.["claude.session"]);
  const id = labels?.[codex ? "codex.session" : "claude.session"];
  if (!/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(id ?? "")) return null;
  return { id, codex };
}
// Codex CLI 0.178.0 TokenUsage::percent_of_context_window_remaining
function codexPercent({ used, size }) {
  const baseline = 12000;
  if (size <= baseline) return 100;
  const available = size - baseline;
  const remaining = Math.max(0, available - Math.max(0, used - baseline));
  return 100 - Math.round((remaining / available) * 100);
}
async function codexContext(id) {
  try {
    const result = await exec(CARD_PYTHON, ["-I", "-c", CARD_READER, id], { timeout: 3000 });
    const usage = result.code === 0 ? JSON.parse(result.stdout) : null;
    return usage ? { pct: codexPercent(usage) } : null;
  } catch { return null; }
}
async function cardExtra(address) {
  const session = cardSession(address);
  if (!session) return CARD_CACHE.delete(address);
  const { id, codex } = session;
  const old = CARD_CACHE.get(address);
  const hit = old?.id === id && old.codex === codex ? old : null;
  if (hit && Date.now() - hit.at < CARD_TTL_MS) return false;
  const pending = { id, codex, at: Date.now(), ctx: hit?.ctx ?? null, notes: hit?.notes ?? null };
  CARD_CACHE.set(address, pending);
  if (codex) {
    const ctx = await codexContext(id);
    if (CARD_CACHE.get(address) !== pending) return false;
    CARD_CACHE.set(address, { ...pending, ctx });
    return true;
  }
  const base = home().replace(/[\\/]+$/, "") + "/.claude";
  const snap = await cardJson(base + "/herdr-data/ctx/" + id + ".json");
  const ctx = snap && snap.used > 0 && snap.size > 0 ? { used: snap.used, size: snap.size } : null;
  const live = await cardJson(base + "/notes-data/live/" + id + ".json");
  const own = typeof live?.file === "string" && /^(?:_all|sessions\/[A-Za-z0-9-]{1,80}|[A-Za-z0-9-]{1,200})\.json$/.test(live.file) ? [live.file] : [];
  let notes = null;
  for (const f of [...own, "sessions/" + id + ".json", "_all.json"]) {
    const book = await cardJson(base + "/notes-data/" + f);
    const tabs = (book?.tabs ?? []).filter((x) => x?.session?.id === id);
    if (!tabs.length) continue;
    const tab = tabs.reduce((m, x) => (String(x.updatedAt ?? "") > String(m.updatedAt ?? "") ? x : m));
    const items = (tab.items ?? []).filter((i) => i && typeof i === "object");
    if (items.length) notes = { done: items.filter((i) => i.isDone).length, total: items.length, next: String(items.find((i) => !i.isDone)?.text ?? "").slice(0, 80) };
    break;
  }
  if (CARD_CACHE.get(address) !== pending) return false;
  CARD_CACHE.set(address, { id, codex, at: Date.now(), ctx, notes });
  return true;
}
function loadCard(address, cx) {
  cx.spawn(async (cx) => { if (await cardExtra(address)) cx.notify(); });
}
const DONE_PENDING = new Set();
// 끝남 ↔ 쉬는 중: 끝남이면 「쉬는 중으로 표시」(5초 안 기다림), 쉬는 중이면 「끝남으로 표시」
function doneButton(t, a) {
  const toIdle = canMarkIdle(a);
  const label = toIdle ? "쉬는 중으로 표시" : "끝남으로 표시";
  const address = a.address;
  const busy = DONE_PENDING.has(address);
  const light = t.is_dark === false;
  const color = toIdle ? (light ? "#59616e" : "#a9b1bd") : (light ? "#14733f" : "#6bd697");
  return div().id(`mark-done-${address}`).flex_none().h(21).px(7).rounded(5).bg(color + "17")
    .flex().items_center().justify_center().text_color(color).text_size(10.5).font_medium()
    .when(!busy, el => el.cursor_pointer().hover(s => s.bg(color + "30"))
      .on_mouse_down("left", (_e, cx) => cx.stop_propagation())
      .on_click((_e, cx) => {
        cx.stop_propagation();
        if (DONE_PENDING.has(address)) return;
        DONE_PENDING.add(address);
        cx.notify();
        cx.spawn(async cx => {
          try {
            const error = await (toIdle ? markIdle : markDone)(address);
            if (error) notify({ title: label, body: error, level: "warning" });
          } catch {
            notify({ title: label, body: "세션 연결을 확인해 주세요.", level: "error" });
          } finally {
            DONE_PENDING.delete(address);
            cx.notify();
          }
        });
      }))
    .child(busy ? "표시하는 중…" : label);
}
function cardRow(t, k, v) {
  return h_flex().gap(8).items_start().child(div().w(CARD_KEY_W).flex_none().text_color(t.dim).child(k))
    .child(div().flex_1().min_w(0).text_color(t.foreground).child(v));
}
// 세션 줄 툴팁 내용. info: { name, since, now, close }
function rowCard(t, a, info) {
  const color = (shared("space.colors") ?? {})[a.space] ?? "ansi6";
  const fill = color.startsWith("#") ? color : (CARD_MARK[color] ?? t[color] ?? t.accent);
  const m = swMachine(a.address);
  const x = CARD_CACHE.get(a.address) ?? {};
  const pct = x.ctx?.pct ?? (x.ctx ? Math.round((x.ctx.used * 100) / x.ctx.size) : null);
  const ctxColor = pct >= 80 ? t.blocked : pct >= 60 ? (t.ansi3 ?? t.working) : (t.done ?? t.ansi2);
  return v_flex().ml(CARD_GAP).w(CARD_W).p(10).gap(4).rounded(10).bg(t.popover).border(1).border_color(t.border).text_size(12)
    .child(h_flex().pb(2).items_center().gap(6)
      .child(div().flex_1().min_w(0).font_semibold().text_color(t.foreground).child(info.name ?? a.address))
      .when(Boolean(info.close), el => el.child(info.close)))
    .child(cardRow(t, "공간", h_flex().child(div().px(5).rounded(4).bg(fill).text_size(11).text_color("#ffffff").child(a.space_name || "?"))))
    .child(cardRow(t, "기기", (m ?? "이 PC") + " · " + String(a.address).split("/").pop()))
    .child(cardRow(t, "에이전트", a.program?.name ?? "—"))
    .child(cardRow(t, "상태", h_flex().items_center().gap(4)
      .child(div().flex_1().min_w(0).truncate().child((STATUS_KO[a.status] ?? a.status) +
        (info.since > 0 ? " · " + cardAgo(info.now - info.since) : "")))
      .when(canMarkIdle(a) || canMarkDone(a), el => el.child(doneButton(t, a)))))
    .when(Boolean(x.notes), (el) => el.child(cardRow(t, "notes", x.notes.done + "/" + x.notes.total + (x.notes.next ? " · 다음: " + x.notes.next : ""))))
    .when(pct !== null, (el) => el.child(cardRow(t, "컨텍스트", v_flex().gap(3).child(div().text_color(ctxColor).child(pct + "%"))
      .child(div().h(4).w(CARD_BAR_W).rounded(2).bg(t.border).child(div().h(4).w(Math.max(2, (Math.min(100, pct) * CARD_BAR_W) / 100)).rounded(2).bg(ctxColor))))));
}
// 줄을 툴팁으로 감싼다(스위치가 있을 때만)
function withCard(id, rowEl, card) {
  return HoverCard.new(id).trigger(rowEl).content(card).anchor("left_center").open_delay(CARD_OPEN_MS).close_delay(CARD_CLOSE_MS);
}
'''

# Alt+↑/↓(앱 agent.next/prev)는 mod 가 setAgentOrder 로 내놓은 순서를 따른다(0.31.0).
# 공간 칸이면 my-spaces 가 기기 → 공간 → 탭 순서로, 상태·최근 칸이면 my-agents 가 화면 순서로 내놓는다.
# 숨은 칸은 render 가 안 돌지만, 혹시 돌아도 덮지 않게 둘 다 지금 칸을 보고 내놓는다.
AGENTS_ORDER_OLD = "    setAgentOrder(list.map((a) => a.address));\n    const mixed"
AGENTS_ORDER_NEW = (
    "    // [sidebar-switch] Alt+↑/↓(agent.next/prev) 순서 = 지금 보이는 칸. 공간 칸이면 my-spaces 가 내놓는다.\n"
    '    if (!sw || shared("sidebar.view") === "status" || shared("sidebar.view") === "recent") '
    "setAgentOrder(list.map((a) => a.address));\n    const mixed"
)
PUBLISH_ORDER_JS = r'''  // [sidebar-switch] 공간 칸을 보는 동안 Alt+↑/↓(agent.next/prev)가 이 목록 순서(기기 → 공간 → 탭)로 세션을 오가게 한다.
  // 접힌 공간의 세션도 넣는다(건너뛰면 그 공간으로 못 감). 상태·최근 칸에선 my-agents 가 내놓는다.
  publishOrder(rows, machineNames) {
    const view = shared("sidebar.view") ?? "spaces";
    if (!switchOn() || view !== "spaces") return;
    const order = machineNames.flatMap((m) => rows.filter((r) => (r.w.machine ?? null) === m))
      .flatMap((r) => this.sessionsOf(r.w).map((a) => a.address));
    // 칸을 다시 고르면 같은 순서라도 다시 내놓는다(그사이 my-agents 가 덮었음)
    const key = (shared("sidebar.viewAt") ?? 0) + ":" + order.join("|");
    if (key === this.lastOrder) return;
    this.lastOrder = key;
    setAgentOrder(order);
  }
'''

AGENTS_LABEL_MAC = 'return tab ? title(tab, lead(tab)) : a.title || a.program?.name || "";'
MAC_LABEL_MARK = "// [sidebar-switch] codex 이름(mac)"
SWITCH_FILTER_JS = r'''    const sw = switchOn();
    if (sw) list = list.filter((a) => passMachine(swMachine(a.address)) && !(busyOnly() && a.status === "idle" && !a.focused));
'''

AGENTS_PATCHES = [
    (AGENTS_ORDER_OLD, AGENTS_ORDER_NEW),
    ("const when = this.since(a);", "const when = Math.max(this.since(a), Number(a.since) || 0);"),
    ("t[g.status] ?? t.dim", "g.status ? sessionTime(t, g.status, 0, 0).color : t.dim"),
    # [mac] macOS 0.1.21 agents 판엔 leadPanes·labels 가 없고 lead(tab)·title(tab, l) 로 이름을 짓는다 →
    # 그 return 문장을 감싼다. 두 번째 항목의 mac 쪽은 첫 항목이 남긴 표시를 그대로 두는 것(이미 감쌌음)
    [("const leads = leadPanes(panes());", "const { leads, byAddress } = sessionPanels(panes(), leadPanes);"),
     (AGENTS_LABEL_MAC, "return codexDisplayName(" + AGENTS_LABEL_MAC[len("return "):-1] + ", panes().find((p) => p.terminal === a.address)); " + MAC_LABEL_MARK)],
    [("const label = (a) => labels.get(a.address);",
      "const label = (a) => codexDisplayName(labels.get(a.address), byAddress.get(a.address));"),
     (MAC_LABEL_MARK, MAC_LABEL_MARK)],
    (r'''import { v_flex, h_flex } from "gpui-base";''',
     r'''import { v_flex, h_flex, HoverCard } from "gpui-base";'''),
    (r'''function find(node, id) {''',
     SPACE_CLOSE_JS + CARD_JS + r'''
function find(node, id) {'''),
    (r'''const sortOf = () => SORTS.find((s) => s.id === shared("agents.sort")) ?? SORTS[0];''',
     r'''// [sidebar-switch] 스위치가 있으면 정렬은 스위치 칸이 정한다: 상태 = Priority, 최근 = 최근 본 순서
const RECENT_SORT = { id: "recent", label: "Recent", icon: "clock" };
const SECTION_KO = { 4: "확인 필요", 3: "끝남", 2: "작업 중", 1: "쉬는 중" };
const sortOf = () => (switchOn() ? (shared("sidebar.view") === "recent" ? RECENT_SORT : SORTS[0]) : SORTS.find((s) => s.id === shared("agents.sort")) ?? SORTS[0]);'''),
    # [mac] macOS 판엔 nested 로 거르는 줄이 없다 → this.hold(list); 바로 뒤(정렬 전)에 넣는다
    [(r'''    list = list.filter((a) => a.pinned || !nested.has(a.address));
''', r'''    list = list.filter((a) => a.pinned || !nested.has(a.address));
''' + SWITCH_FILTER_JS),
     ("this.hold(list);\n", "this.hold(list);\n" + SWITCH_FILTER_JS)],
    (r'''    if (byPriority) list = [...list].sort(''',
     r'''    // [sidebar-switch] 최근 칸: 들어올 때 한 번만 순서를 정하고, 보는 동안은 눌러도 순서가 안 바뀐다(새 세션만 맨 위).
    // 본 시각(sidebar.seenAt)과 칸을 고른 때(sidebar.viewAt)는 늘 보이는 스위치 mod 가 적는다 —
    // 공간 칸을 보는 동안 이 mod 는 숨어 render 가 안 돌아서, 여기서 적거나 lastSort 로 재면 놓친다.
    if (sort.id === "recent") {
      const viewAt = shared("sidebar.viewAt") ?? 0;
      if (this.lastSort !== "recent" || !this.recentOrder || this.recentAt !== viewAt) {
        this.recentAt = viewAt;
        const seen = shared("sidebar.seenAt") ?? {};
        this.recentOrder = [...list].sort((x, y) => (seen[y.address] ?? 0) - (seen[x.address] ?? 0) || this.since(y) - this.since(x)).map((a) => a.address);
      }
      const pos = new Map(this.recentOrder.map((addr, i) => [addr, i]));
      list = [...list].sort((x, y) => (pos.get(x.address) ?? -1) - (pos.get(y.address) ?? -1));
    }
    this.lastSort = sort.id;
    if (byPriority) list = [...list].sort('''),
    (r'''      const pic = mixed ? icon(a.program, 16, t.foreground) : spaceChip(t, a);''',
     r'''      // [sidebar-switch] 프로그램이 섞여도(Claude + Codex) 공간 칩은 늘 보이고, 프로그램 아이콘은 작게 옆에
      const prog = mixed ? icon(a.program, 13, t.muted) : null;
      const pic = prog ? h_flex().flex_none().gap(4).items_center().child(spaceChip(t, a)).child(prog) : spaceChip(t, a);'''),
    (r'''.when(Boolean(machine), el => el.child(div().text_size(10).text_color(t.dim).child(machine)))''',
     r'''.when(Boolean(machine), el => el.child(div().id(`ag-m-${a.address}`).flex_none().text_color(t.dim).tooltip(machine).child(svg("mods/workspace-chrome/server.svg").size(12))))'''),
    (r'''          if (on) this.hovered = a.address;''',
     r'''          if (on) this.hovered = a.address;
          if (on && sw) loadCard(a.address, cx);'''),
    (r'''      return h_flex()
        .id(`ag-${a.address}`)
        .px(8)''',
     r'''      const rowEl = h_flex()
        .id(`ag-${a.address}`)
        .px(8)'''),
    (r'''        .when(this.hovered !== a.address && Boolean(when), el => el.child(div().flex_none().text_size(11).text_color(t.dim).child(duration(now - when))))
        .child(this.status(t, a, byPriority && !isPinned));
    };''',
     r'''        .child(sessionTags(t, a, when, now));
      return sw ? withCard(`agc-${a.address}`, rowEl, rowCard(t, a, { name, since: when, now, close: a.pane ? closeButton(t, a) : null })) : rowEl;
    };'''),
    (r'''      const id = byPriority ? `sec-${r}` : `sp-${a.space}`;''',
     r'''      const id = sort.id === "recent" ? "recent" : byPriority ? `sec-${r}` : `sp-${a.space}`;'''),
    (r'''label: byPriority ? SECTION[r] : a.space_name || "", status: byPriority ? SECTION_STATUS[r] : null''',
     r'''label: sort.id === "recent" ? "최근 본 순서" : byPriority ? (sw ? SECTION_KO[r] : SECTION[r]) : a.space_name || "", status: sort.id === "recent" ? null : byPriority ? SECTION_STATUS[r] : null'''),
    (r'''      .when(!collapsed, (el) =>
        el.child(
          h_flex()
            .px(16)
            .h(41)''',
     r'''      .when(!collapsed && !sw, (el) =>
        el.child(
          h_flex()
            .px(16)
            .h(41)'''),
    (r'''      .border_t(1)
      .border_color(t.border)
      .text_size(13)''',
     r'''      .border_t(sw ? 0 : 1)
      .border_color(t.border)
      .text_size(13)'''),
    (r'''      .child(v_flex().id("ag-list").flex_1().min_h(0).px(collapsed ? 0 : 8)''',
     r'''      .child(v_flex().id("ag-list").flex_1().min_h(0).pt(sw ? 4 : 0).px(collapsed ? 0 : 8)'''),
    (r'''    const node = findMod(layout(), "my-agents");
    if (!node?.id) return;''',
     r'''    const node = findMod(layout(), "my-agents");
    if (!node?.id || switchOn()) return; // [sidebar-switch] stack 안에선 높이 맞춤이 뜻이 없다'''),
]

SPACES_PATCHES = [
    [(r'''import { v_flex, h_flex, ScrollHandle } from "gpui-base";''',
      r'''import { v_flex, h_flex, ScrollHandle, HoverCard } from "gpui-base";'''),
     (r'''import { v_flex, h_flex } from "gpui-base";''', r'''import { v_flex, h_flex, HoverCard } from "gpui-base";''')],  # [mac] ScrollHandle 없음
    (r'''function find(node, id) {''',
     mark_done.MARK_JS + SPACE_CLOSE_JS + CARD_JS + r'''
function find(node, id) {'''),
    (r'''    const rows = this.ordered();
    const draw = (r) =>''',
     r'''    const sw = switchOn();
    // [sidebar-switch] 기기 거르기 · 일하는 공간만(지금 보는 공간은 늘 남김)
    const rows = this.ordered().filter((r) => !sw || (passMachine(r.w.machine ?? null) && (!busyOnly() || r.w.active || this.sessionsOf(r.w).some((a) => a.status !== "idle"))));
    const draw = (r) =>'''),
    (r'''    const machineNames = [null, ...remote];''',
     r'''    const machineNames = [null, ...remote].filter((m) => !sw || passMachine(m));
    this.publishOrder(rows, machineNames);'''),
    [(r'''      if (loading(null) && !rows.length) return [loadingRow(null)];''',
      r'''      this.publishOrder(rows, [null]);
      if (loading(null) && !rows.length) return [loadingRow(null)];'''),
     # [mac] macOS 판은 한 줄 꼴: if (!remote.length) return loading(null) && !rows.length ? [loadingRow(null)] : rows.map(draw);
     (r'''if (!remote.length) return loading(null) && !rows.length ?''',
      r'''if (!remote.length) this.publishOrder(rows, [null]);
      if (!remote.length) return loading(null) && !rows.length ?''')],
    (r'''  keptRows(m, t, collapsed) {''',
     PUBLISH_ORDER_JS + r'''
  keptRows(m, t, collapsed) {
    if (switchOn() && busyOnly()) return []; // [sidebar-switch] 일하는 공간만: 빈 공간 줄도 숨김'''),
    (r'''    const now = Date.now();
    return list.map((a) => {''',
     r'''    const now = Date.now();
    const sw = switchOn();
    return list.map((a) => {'''),
    (r'''      return h_flex().id(`space-agent-${a.address}`)''',
     r'''      const panel = byAddress.get(a.address) ?? leads.get(a.tab);
      const nm = codexDisplayName(sessionName(tabs.get(a.tab), panel, a), panel);
      const rowEl = h_flex().id(`space-agent-${a.address}`)'''),
    (r'''.child(sessionName(tabs.get(a.tab), leads.get(a.tab), a)))''',
     r'''.child(nm))'''),
    (r'''        .child(sessionTags(t, a, since, now));
    });''',
     r'''        .child(sessionTags(t, a, since, now))
        .on_hover((on, cx) => { if (on && sw) loadCard(a.address, cx); });
      return sw ? withCard(`spc-${a.address}`, rowEl, rowCard(t, a, { name: nm, since, now, close: a.pane ? closeButton(t, a) : null })) : rowEl;
    });'''),
]


def apply_agents(src: str, label: str) -> str:
    return ensure_imports(apply_patches(src, AGENTS_PATCHES, label), ("readTextFile", "home", "exec", "notify"))


def apply_spaces(src: str, label: str) -> str:
    return ensure_imports(apply_patches(src, SPACES_PATCHES, label), ("terminals", "readTextFile", "home", "exec", "setAgentOrder"))


# ---- 레이아웃 (파일을 읽고 쓰지 않는 순수 함수) ----

def _mod(node) -> str:
    return ((node or {}).get("content") or {}).get("mod") if isinstance(node, dict) else None


def _walk(node):
    if isinstance(node, dict):
        yield node
        for c in node.get("children") or []:
            yield from _walk(c)


def layout_ok(layout: dict) -> bool:
    """스위치 칸이 딱 하나, 바로 뒤에 Spaces·Agents 를 담은 stack 이 있다."""
    switches = [n for n in _walk(layout) if _mod(n) == MOD]
    if len(switches) != 1:
        return False
    for parent in _walk(layout):
        kids = parent.get("children") or []
        for i, c in enumerate(kids[:-1]):
            if c is switches[0]:
                stack = kids[i + 1]
                mods = {_mod(k) for k in stack.get("children") or []}
                return (stack.get("type") == "stack" and stack.get("id") == STACK_ID
                        and bool(mods & set(SPACES_MODS)) and bool(mods & set(AGENTS_MODS)))
    return False


def _pair_parent(layout: dict):
    """Spaces 칸과 Agents 칸이 나란히 있는 부모와 두 자리. 없으면 (None, -1, -1)."""
    for parent in _walk(layout):
        kids = parent.get("children") or []
        sp = next((i for i, c in enumerate(kids) if _mod(c) in SPACES_MODS), -1)
        ag = next((i for i, c in enumerate(kids) if _mod(c) in AGENTS_MODS), -1)
        if sp >= 0 and ag >= 0:
            return parent, sp, ag
    return None, -1, -1


def placed(layout: dict) -> dict:
    """스위치 + stack 을 넣은 새 레이아웃(이미 맞으면 같은 내용). 넣을 자리가 없으면 그대로(원래 것은 안 바꾼다)."""
    if layout_ok(layout):
        return layout
    new = copy.deepcopy(removed(layout))
    parent, sp, ag = _pair_parent(new)
    if parent is None:
        return layout
    kids = parent["children"]
    spaces, agents = kids[sp], kids[ag]
    stack = {"id": STACK_ID, "type": "stack", "size": {"weight": 1}, "active": spaces.get("id"),
             "children": [{**spaces, "size": {"weight": 1}}, {**agents, "size": {"weight": 1}}]}
    switch = {"id": BLOCK_ID, "type": "block", "content": {"mod": MOD}, "size": {"px": SWITCH_PX}}
    first = min(sp, ag)
    rest = [c for i, c in enumerate(kids) if i not in (sp, ag)]
    parent["children"] = rest[:first] + [switch, stack] + rest[first:]
    return new


def removed(layout: dict) -> dict:
    """스위치 칸을 빼고 stack 을 풀어 Spaces·Agents 를 다시 위아래로(같은 무게). 없으면 그대로."""
    if not any(_mod(n) == MOD or (n.get("id") == STACK_ID and n.get("type") == "stack") for n in _walk(layout)):
        return layout
    new = copy.deepcopy(layout)
    for parent in _walk(new):
        out = []
        for c in parent.get("children") or []:
            if _mod(c) == MOD:
                continue
            if isinstance(c, dict) and c.get("type") == "stack" and c.get("id") == STACK_ID:
                out += [{**k, "size": {"weight": 1}} for k in c.get("children") or []]
                continue
            out.append(c)
        if "children" in parent:
            parent["children"] = out
    return new
