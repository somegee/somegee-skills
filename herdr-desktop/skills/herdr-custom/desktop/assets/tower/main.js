// [herdr-custom tower] 우상단 Tower 팝업 — 한곳에서 지시하고, 칸반 현황판으로 모든 Claude 세션을 본다.
//
// 왼쪽: 칸반 현황판. 레인은 상태별(대기·작업 중·확인 필요·끝남) 또는 기기별. 카드 하나 = 세션 하나.
//   상태는 앱의 terminals() 로 바로 그리고(LLM 안 거침), 하는 일·마지막 답·notes 진행도·맡김·대기 지시는
//   python tower_cli.py board 가 4초마다 채운다.
// 오른쪽: 지휘 채팅. 숨긴 터미널에서 도는 지휘 세션(대화형 claude)에 python tower_cli.py say 로 보내고,
//   대화는 python tower_cli.py chat(대화 기록 파일 요약)으로 1.5초마다 읽는다.
// 판단(대상 고르기·대기열·끝남 감지)은 지휘 세션과 tower_cli.py 몫이고, 이 mod 는 그리기와 버튼만 맡는다.
import { View, div, svg } from "gpui-kit";
import { h_flex, v_flex, TextareaState, Textarea, ScrollHandle, TextView } from "gpui-base";
import { terminals, agents, spaces, shared, exec, home, run, props, closeOverlay, theme } from "herdr";
import * as herdrApi from "herdr";

const checking = typeof herdrApi.checking === "function" ? herdrApi.checking : () => false;

const BOARD_MS = 4000;
const CHAT_MS = 1500;
const CLOCK_MS = 30000;
const CLI_TIMEOUT_MS = 30000;
const SAY_TIMEOUT_MS = 90000;
const PENDING_TTL_MS = 30000;
const RESET_ARM_MS = 3000;
const MSG_MAX = 64;
const CTX_HIGH_PCT = 60; // 상태줄과 같은 기준: 60% 주황, 80% 빨강
const CTX_FULL_PCT = 80;
const LANE_MIN_W = 220;
const CHAT_W = 380;
const WHITE = "#ffffff";

export const STATUS_LANES = [
  { key: "idle", label: "대기", color: "idle", empty: "쉬는 세션이 없어요" },
  { key: "working", label: "작업 중", color: "working", empty: "일하는 세션이 없어요" },
  { key: "blocked", label: "확인 필요", color: "blocked", empty: "확인할 것이 없어요" },
  { key: "done", label: "끝남", color: "done", empty: "끝난 일이 없어요" },
];
const STATE_KO = { idle: "대기 중", working: "일하는 중", blocked: "권한 질문 대기", done: "대기 중" };

// somegee 채팅모드(SODA) 색을 sRGB 로 옮긴 값. 앱 테마가 밝으면 light.
export const SODA = {
  light: { bg: "#f6f7f9", panel: "#ffffff", panelDk: "#1c222b", ink: "#1b2129", ink2: "#4e5661", ink3: "#8d959d",
    rule: "#eef0f3", rule2: "#e2e5e8", blue: "#4777f0", blueSoft: "#e9f0ff", success: "#00ad71", warning: "#ef852e", danger: "#e5484d", onBlue: "#ffffff" },
  dark: { bg: "#06101c", panel: "#0d1927", panelDk: "#030a14", ink: "#e1e9ef", ink2: "#9ea9b4", ink3: "#707c87",
    rule: "#212f3d", rule2: "#334456", blue: "#4a9cf1", blueSoft: "#0f2743", success: "#60c473", warning: "#eab444", danger: "#f2555a", onBlue: "#ffffff" },
};

// ---- 순수 함수(시험 대상) ----

export function isLight(hex) {
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})/i.exec(String(hex ?? ""));
  if (!m) return false;
  const [r, g, b] = m.slice(1).map((x) => parseInt(x, 16));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 140;
}

// 상태 점 색: 답 기다림 주황·일하는 중 파랑·끝남 초록·쉼 회색 (somegee HerdrStatusDot 과 같음)
export function statusColor(p, status) {
  return status === "blocked" ? p.warning : status === "working" ? p.blue : status === "done" ? p.success : p.ink3;
}

// 이어진 「보낸 지시」 줄을 하나로 묶는다(somegee 의 ToolsLine 처럼 접어서 보이게).
export function groupRows(msgs) {
  const out = [];
  for (const m of msgs ?? []) {
    const last = out[out.length - 1];
    if (m.k === "send" && last?.k === "sends") last.items.push(m);
    else out.push(m.k === "send" ? { k: "sends", key: "s" + out.length, items: [m] } : m);
  }
  return out;
}

export function statusWord(t) {
  const s = typeof t?.status === "object" && t.status ? t.status.state : t?.status;
  return s === "working" || s === "blocked" || s === "done" ? s : "idle";
}

export function isClaude(t) {
  return t?.agent === "claude-code" || t?.status?.app === "claude-code" || t?.program?.key === "claude";
}

export function machineOf(address) {
  const s = String(address ?? "");
  return s.includes("/") ? s.slice(0, s.indexOf("/")) : "PC";
}

export function whereParts(t) {
  const w = String(t?.labels?.where ?? t?.where ?? "");
  const i = w.indexOf(" / ");
  return i < 0 ? { space: "", tab: w } : { space: w.slice(0, i), tab: w.slice(i + 3) };
}

export function shorten(text, max) {
  const s = String(text ?? "").replace(/\s+/g, " ").trim();
  return s.length > max ? s.slice(0, max - 1).trimEnd() + "…" : s;
}

// 본문이 탭 이름과 같으면(원격 세션은 제목밖에 없음) 비운다.
export function dropSame(msg, name) {
  return msg && msg === String(name ?? "").trim() ? "" : msg;
}

// 좌하단 Agents 와 같은 상태: 앱의 agents()(끝남을 보면 쉼) + done_hold 가 붙잡은 세션(보고 있는 동안 끝남).
// 앱 agents() 에 없는 터미널(창 없는 숨긴 터미널 등)은 core 상태를 그대로 쓴다.
export function agentStatusMap(agentList, heldAddress) {
  const map = new Map();
  for (const a of agentList ?? []) {
    if (!a?.address) continue;
    map.set(a.address, a.address === heldAddress && a.status === "idle" ? "done" : a.status);
  }
  return map;
}

// 카드 목록: 에이전트 터미널 중 지휘 세션을 뺀 것. Claude 가 아닌 에이전트(Codex 등)는 흐리게 보이기만.
export function boardCards(terms, board, tower, statusMap) {
  const info = board?.sessions ?? {};
  return (terms ?? [])
    .filter((t) => t?.state === "live" && t.address !== tower && t.labels?.["tower.role"] !== "commander"
      && (isClaude(t) || t.agent || t.program?.agent))
    .map((t) => {
      const x = info[t.address] ?? {};
      const { space, tab } = whereParts(t);
      const status = statusMap?.get(t.address) ?? statusWord(t);
      return {
        address: t.address, name: tab || t.name || x.title || t.address, space, machine: machineOf(t.address), status,
        claude: isClaude(t), tabId: t.labels?.["herdr.tab"] ?? null,
        msg: dropSame(shorten(status === "working" ? x.msg || x.title || "" : x.last || x.title || "", MSG_MAX), tab || t.name),
        todo: x.todo ?? null, excluded: Boolean(x.excluded), assigned: Boolean(x.assigned),
        queued: x.queued ?? 0, reported: Boolean(x.reported), ctx: x.ctx ?? null,
      };
    });
}

// 컨텍스트 글: 전체 크기를 알면 "142k/200k", 모르면(상태줄 값 없음) 쓴 양만.
export function ctxLabel(ctx) {
  if (!ctx?.used) return "";
  const k = (n) => Math.floor(n / 1000) + "k";
  return ctx.size ? k(ctx.used) + "/" + k(ctx.size) : k(ctx.used);
}

export function ctxLevel(ctx) {
  if (!ctx?.used || !ctx.size) return "ok";
  const pct = (ctx.used * 100) / ctx.size;
  return pct >= CTX_FULL_PCT ? "full" : pct >= CTX_HIGH_PCT ? "high" : "ok";
}

export function ctxColor(p, ctx) {
  const lv = ctxLevel(ctx);
  return lv === "full" ? p.danger : lv === "high" ? p.warning : p.ink3;
}

// 지휘 세션이 send 를 실행했지만 아직 결과가 없는 지시 = 보내는 중(hc send 는 사람이 쓰던 글을 다 보낼 때까지 기다린다).
// 마지막 사람 말 뒤의 것만 본다 — 끊긴 옛 호출이 영영 「보내는 중」으로 남지 않게.
export function pendingSends(chat, towerWorking) {
  if (!towerWorking) return [];
  const rows = chat ?? [];
  let i = rows.length - 1;
  while (i >= 0 && rows[i].k !== "user" && rows[i].k !== "watch") i--;
  return rows.slice(i + 1).filter((m) => m.k === "send" && !m.result);
}

// 채팅 아래 진행 글: 지휘 세션에 전하는 중 → (대상 고르는 동안) 일하는 중 → 작업 세션에 보내는 중
export function workingText(saying, pending) {
  if (saying) return "Tower에 전하는 중…";
  if (pending?.length) return [...new Set(pending.map((s) => s.to))].join(", ") + "에 보내는 중…";
  return "지휘 세션이 일하는 중";
}

export function sendingTo(card, pending) {
  return (pending ?? []).find((s) => s.to === card.address || s.to === card.name) ?? null;
}

export function columns(cards, view, machines) {
  if (view === "machine") {
    const names = [...new Set(["PC", ...(machines ?? []), ...cards.map((c) => c.machine)])];
    return names.map((m) => ({ key: "m-" + m, label: m, color: null, empty: "세션이 없습니다", items: cards.filter((c) => c.machine === m) }));
  }
  return STATUS_LANES.map((l) => ({ ...l, items: cards.filter((c) => c.status === l.key) }));
}

export function ago(ms, nowMs) {
  if (!ms) return "";
  const m = Math.max(0, Math.floor((nowMs - ms) / 60000));
  if (m < 1) return "방금";
  if (m < 60) return m + "분";
  if (m < 1440) return Math.floor(m / 60) + "시간";
  return Math.floor(m / 1440) + "일";
}

// 경과 시간 글: 일하는 중이면 "12분째", 아니면 "5분 전".
export function elapsedLabel(status, tab, nowMs) {
  if (status === "working" && tab?.working_since) {
    const a = ago(tab.working_since, nowMs);
    return a === "방금" ? "방금 시작" : a + "째";
  }
  const a = ago(tab?.changed_at, nowMs);
  return !a ? "" : a === "방금" ? "방금" : a + " 전";
}

// 사람이 고른 대상이 있으면 지휘 세션이 그 세션에만 보내도록 맨 앞에 적는다(CLAUDE.md 3번).
export function composeSay(text, targets) {
  const body = String(text ?? "").trim();
  if (!targets?.length) return body;
  return "대상: " + targets.map((x) => x.name + "(" + x.address + ")").join(", ") + "\n" + body;
}

export function cleanLine(line) {
  return String(line ?? "").replace(/\*\*|__|\x60/g, "").replace(/^#{1,6}\s+/, "").replace(/^\s*[-*]\s+/, "• ");
}

export function watchTone(text) {
  const s = String(text ?? "");
  if (/^(확인 필요|대기 지시를 못|사라짐)/.test(s)) return "blocked";
  if (/^끝남/.test(s)) return "done";
  return "info";
}

export function alpha(color, a) {
  return /^#[0-9a-fA-F]{6}$/.test(String(color)) ? color + a : color;
}

export function summary(cards, machineCount) {
  const live = cards.filter((c) => c.claude && !c.excluded);
  const n = (s) => live.filter((c) => c.status === s).length;
  return "기기 " + machineCount + "대, Claude 세션 " + live.length + "개. 작업 중 " + n("working") + ", 확인 필요 " + n("blocked");
}

export function cliPath(homeDir) {
  return String(homeDir ?? "").replace(/[\\/]+$/, "") + "/.claude/tower-data/tower_cli.py";
}

// ---- 화면 ----

export default class Tower extends View {
  init(_props, cx) {
    this.view = localStorage.getItem("view") === "machine" ? "machine" : "status";
    try { this.collapsed = new Set(JSON.parse(localStorage.getItem("collapsed") ?? "[]")); } catch { this.collapsed = new Set(); }
    this.board = { sessions: {}, tower: null, towerStatus: null };
    this.chat = [];
    this.targets = [];
    this.pending = null;
    this.error = null;
    this.hover = null;
    this.openSends = new Set();
    this.resetArmAt = 0;
    this.sending = false;
    this.inputFocused = false;
    this.handle = cx.focus_handle();
    this.scroll = ScrollHandle.new();
    this.input = TextareaState.new({ placeholder: "Tower에게 지시하기" });
    this.input.set_auto_grow(1, 6);
    this.input.on("submit", (_e, cx) => this.send(cx));
    this.input.on("focus", (_e, cx) => { this.inputFocused = true; cx.notify(); });
    this.input.on("blur", (_e, cx) => { this.inputFocused = false; cx.notify(); });
    if (checking()) return;
    this.refreshBoard(cx);
    this.refreshChat(cx);
    cx.timer.every(BOARD_MS, (tcx) => this.refreshBoard(tcx));
    cx.timer.every(CHAT_MS, (tcx) => this.refreshChat(tcx));
    cx.timer.every(CLOCK_MS, (tcx) => tcx.notify());
    cx.timer.after(300, () => this.input.focus());
  }

  palette() {
    return isLight(theme().background) ? SODA.light : SODA.dark;
  }

  cli(args, timeout) {
    const path = cliPath(home());
    return exec("python", [path, ...args], { cwd: path.replace(/\/tower_cli\.py$/, ""), timeout: timeout ?? CLI_TIMEOUT_MS });
  }

  refreshBoard(cx) {
    if (this.boardBusy) return;
    this.boardBusy = true;
    cx.spawn(async (cx) => {
      try {
        const r = await this.cli(["board"]);
        if (r.code !== 0) throw new Error((r.stderr || r.stdout).trim());
        this.board = JSON.parse(r.stdout);
        if (this.error?.startsWith("현황")) this.error = null;
      } catch (e) {
        this.error = "현황을 못 읽었어요: " + shorten(e?.message ?? e, 140);
      }
      this.boardBusy = false;
      cx.notify();
    });
  }

  refreshChat(cx) {
    if (this.chatBusy) return;
    this.chatBusy = true;
    cx.spawn(async (cx) => {
      try {
        const r = await this.cli(["chat"]);
        if (r.code === 0) {
          const msgs = JSON.parse(r.stdout)?.messages ?? [];
          const grew = msgs.length !== this.chat.length;
          this.chat = msgs;
          if (this.pending && (Date.now() - this.pending.at > PENDING_TTL_MS
            || msgs.some((m) => m.k === "user" && m.text.includes(this.pending.text.slice(0, 40))))) this.pending = null;
          if (grew) this.scrollToEnd();
        }
      } catch { /* 다음 차례에 다시 */ }
      this.chatBusy = false;
      cx.notify();
    });
  }

  scrollToEnd() {
    const n = groupRows(this.chat).length + (this.pending ? 1 : 0) + 1;
    this.scroll.scroll_to_item(n - 1);
  }

  send(cx) {
    const text = this.input.value().trim();
    if (!text || this.sending) return;
    const say = composeSay(text, this.targets);
    this.pending = { text: say, at: Date.now() };
    this.input.set_value("");
    this.targets = [];
    this.sending = true;
    this.error = null;
    this.scrollToEnd();
    cx.notify();
    cx.spawn(async (cx) => {
      try {
        const r = await this.cli(["say", say], SAY_TIMEOUT_MS);
        if (r.code === 3) this.error = "지휘 세션이 답을 기다리고 있어요. 「터미널」에서 답해 주세요.";
        else if (r.code !== 0) this.error = "못 보냈어요: " + shorten(r.stderr || r.stdout, 140);
      } catch (e) {
        this.error = "못 보냈어요: " + shorten(e?.message ?? e, 140);
      }
      this.sending = false;
      if (this.error) this.pending = null;
      cx.notify();
      this.refreshChat(cx);
      this.refreshBoard(cx);
    });
  }

  setView(v, cx) { this.view = v; localStorage.setItem("view", v); cx.notify(); }

  toggleLane(key, cx) {
    if (this.collapsed.has(key)) this.collapsed.delete(key); else this.collapsed.add(key);
    localStorage.setItem("collapsed", JSON.stringify([...this.collapsed]));
    cx.notify();
  }

  addTarget(c, cx) {
    if (!this.targets.some((x) => x.address === c.address)) this.targets = [...this.targets, { address: c.address, name: c.name }];
    this.input.focus();
    cx.notify();
  }

  toggleExclude(c, cx) {
    cx.spawn(async (cx) => {
      await this.cli(c.excluded ? ["exclude", c.address, "--off"] : ["exclude", c.address]).catch(() => null);
      this.refreshBoard(cx);
    });
  }

  goTo(address) { closeOverlay(props().overlay); run("pane.focus", { terminal: address }); }

  peekTower(cx) {
    if (!this.board.tower) { this.error = "지휘 세션이 아직 꺼져 있어요. 말을 보내면 켜져요."; cx.notify(); return; }
    closeOverlay(props().overlay);
    run("terminal.peek", { terminal: this.board.tower });
  }

  stopTower(cx) {
    if (this.stopping) return;
    this.stopping = true;
    cx.notify();
    cx.spawn(async (cx) => {
      try {
        const r = await this.cli(["stop"]);
        if (r.code !== 0) throw new Error((r.stderr || r.stdout).trim());
      } catch (e) {
        this.error = "Tower를 못 껐어요: " + shorten(e?.message ?? e, 140);
      }
      this.stopping = false;
      cx.notify();
      this.refreshBoard(cx);
    });
  }

  resetChat(cx) {
    const now = Date.now();
    if (now - this.resetArmAt > RESET_ARM_MS) {
      this.resetArmAt = now;
      cx.timer.after(RESET_ARM_MS + 50, (tcx) => tcx.notify());
      cx.notify();
      return;
    }
    this.resetArmAt = 0;
    cx.spawn(async (cx) => { await this.cli(["reset"]).catch(() => null); this.chat = []; this.pending = null; cx.notify(); });
  }

  tabsById() {
    const map = new Map();
    for (const s of spaces()) for (const tab of s.tabs) map.set(tab.id, tab);
    return map;
  }

  // ---- 조각 (somegee 채팅모드 모양) ----

  // 작은 알약 버튼: somegee 의 OAuth·닫기 칩(bg rule, 굵은 11px, ink-3)
  chip(id, label, onClick, tone) {
    const p = this.palette();
    const warn = tone === "warn";
    return h_flex().id(id).h(24).px(10).flex_none().items_center().rounded_full().text_size(11).font_bold()
      .bg(warn ? alpha(p.warning, "26") : p.rule).text_color(warn ? p.warning : p.ink3).cursor_pointer()
      .hover((s) => s.text_color(warn ? p.warning : p.ink2))
      .on_mouse_down("left", (_e, cx) => cx.stop_propagation())
      .on_click((e, cx) => { cx.stop_propagation(); onClick(e, cx); }).child(label);
  }

  dot(color, size) {
    return div().flex_none().w(size ?? 10).h(size ?? 10).rounded_full().bg(color);
  }

  tag(text, strong) {
    const p = this.palette();
    return div().flex_none().px(8).h(20).rounded_full().text_size(11).font_bold().whitespace_nowrap()
      .bg(strong ? p.blueSoft : p.rule).text_color(strong ? p.blue : p.ink3).child(text);
  }

  ctxTag(ctx) {
    const p = this.palette();
    const lv = ctxLevel(ctx);
    const color = ctxColor(p, ctx);
    return div().flex_none().px(8).h(20).rounded_full().text_size(11).font_bold().whitespace_nowrap()
      .bg(lv === "ok" ? p.rule : alpha(color, "26")).text_color(color).child(ctxLabel(ctx));
  }

  header(cards) {
    const p = this.palette();
    const seg = (v, label) => h_flex().id("seg-" + v).h(28).px(14).items_center().rounded_full().text_size(12.5).font_bold()
      .text_color(this.view === v ? p.ink : p.ink3).when(this.view === v, (el) => el.bg(p.panel).shadow_sm())
      .cursor_pointer().on_click((_e, cx) => this.setView(v, cx)).child(label);
    const machines = new Set(cards.map((c) => c.machine).concat(["PC"]));
    return h_flex().h(60).flex_none().pl(20).pr(14).gap(12).items_center().border_b_1().border_color(p.rule)
      .child(svg("mods/tower/tower.svg").size(20).text_color(p.blue))
      .child(v_flex().min_w(0).flex_1()
        .child(div().text_size(15).font_bold().text_color(p.ink).child("Tower"))
        .child(div().min_w(0).truncate().text_size(11.5).text_color(p.ink3).child(summary(cards, machines.size))))
      .child(h_flex().p(3).gap(2).rounded_full().bg(p.rule).child(seg("status", "상태별")).child(seg("machine", "기기별")))
      .child(h_flex().id("tw-close").w(36).h(36).items_center().justify_center().rounded(12).text_size(16).text_color(p.ink2)
        .cursor_pointer().hover((s) => s.bg(p.rule)).on_click(() => closeOverlay(props().overlay)).child("✕"));
  }

  lane(col, tabs, now) {
    const p = this.palette();
    const color = col.color ? statusColor(p, col.color) : p.ink3;
    if (this.collapsed.has(col.key)) {
      return v_flex().id("lane-" + col.key).w(44).h_full().flex_none().items_center().pt(14).gap(8).rounded(16)
        .bg(p.panel).shadow_sm().cursor_pointer().hover((s) => s.bg(p.rule))
        .on_click((_e, cx) => this.toggleLane(col.key, cx))
        .child(this.dot(color, 8))
        .child(div().text_size(11.5).font_bold().text_color(p.ink3).child(String(col.items.length)))
        .children([...col.label].filter((ch) => ch.trim()).map((ch) => div().text_size(13).font_bold().text_color(p.ink2).child(ch)));
    }
    return v_flex().id("lane-" + col.key).flex_1().min_w(LANE_MIN_W).h_full().min_h(0)
      .child(h_flex().h(36).flex_none().px(4).gap(8).items_center()
        .child(this.dot(color, 8))
        .child(div().text_size(13.5).font_bold().text_color(p.ink).child(col.label))
        .child(div().text_size(12).font_bold().text_color(p.ink3).child(String(col.items.length)))
        .child(div().flex_1())
        .child(h_flex().id("fold-" + col.key).px(6).h(22).items_center().rounded(8).text_size(11).text_color(p.ink3)
          .cursor_pointer().hover((s) => s.bg(p.rule)).on_click((_e, cx) => this.toggleLane(col.key, cx)).child("접기")))
      .child(v_flex().id("lane-body-" + col.key).flex_1().min_h(0).pt(2).pb(12).gap(10).overflow_y_scrollbar()
        .when(col.items.length === 0, (el) => el.child(div().py(28).text_size(12).text_color(p.ink3).text_center().child(col.empty)))
        .children(col.items.map((c) => this.card(c, tabs, now))));
  }

  card(c, tabs, now) {
    const p = this.palette();
    const hovered = this.hover === c.address;
    const tab = c.tabId ? tabs.get(c.machine === "PC" ? c.tabId : c.machine + "/" + c.tabId) : null;
    const elapsed = elapsedLabel(c.status, tab, now);
    const asking = c.status === "blocked";
    const sending = sendingTo(c, this.sendingNow);
    const line = (text, color) => div().pt(8).text_size(12).text_color(color).child(text);
    return v_flex().id("card-" + c.address).flex_none().p(14).rounded(16).bg(p.panel).shadow_sm()
      .when(asking, (el) => el.border_1().border_color(alpha(p.warning, "73")))
      .when(Boolean(sending) && !asking, (el) => el.border_1().border_color(alpha(p.blue, "8c")))
      .when(hovered && !asking && !sending, (el) => el.border_1().border_color(p.rule2))
      .opacity(c.excluded || !c.claude ? 0.5 : 1).cursor_pointer()
      .on_hover((h, cx) => { this.hover = h ? c.address : this.hover === c.address ? null : this.hover; cx.notify(); })
      .on_click(() => this.goTo(c.address))
      .child(h_flex().gap(8).items_center().min_h(22)
        .child(this.dot(statusColor(p, c.status), 10))
        .child(div().flex_1().min_w(0).truncate().text_size(14).font_bold().text_color(p.ink).child(c.name))
        .child(hovered && c.claude
          ? h_flex().gap(4).flex_none()
            .child(this.chip("at-" + c.address, "@ 대상", (_e, cx) => this.addTarget(c, cx)))
            .child(this.chip("ex-" + c.address, c.excluded ? "다시 넣기" : "빼기", (_e, cx) => this.toggleExclude(c, cx)))
          : div().flex_none().text_size(11.5).text_color(p.ink3).child(elapsed)))
      .when(Boolean(c.msg), (el) => el.child(div().pt(6).text_size(12.5).text_color(p.ink2).child(c.msg)))
      .when(Boolean(c.todo?.total), (el) => el.child(h_flex().pt(10).gap(8).items_center().min_w(0)
        .child(div().flex_none().w(44).h(4).rounded_full().bg(p.rule)
          .child(div().h(4).rounded_full().bg(c.todo.done === c.todo.total ? p.success : p.blue).w(Math.max(4, Math.round(44 * c.todo.done / c.todo.total)))))
        .child(div().flex_none().text_size(11.5).font_bold().text_color(p.ink2).child(c.todo.done + "/" + c.todo.total))
        .child(div().flex_1().min_w(0).truncate().text_size(11.5).text_color(p.ink3).child(c.todo.next || "모두 완료"))))
      .when(asking, (el) => el.child(v_flex().pt(10).gap(8)
        .child(div().text_size(12.5).font_bold().text_color(p.warning).child("답을 기다리고 있어요"))
        .child(div().text_size(11.5).text_color(p.ink3).child("Tower는 대신 승인하지 않아요. 탭에서 직접 답해 주세요."))
        .child(h_flex().id("go-" + c.address).h(34).items_center().justify_center().rounded(12).bg(p.warning).text_color(p.panelDk)
          .text_size(12.5).font_bold().cursor_pointer().hover((s) => s.opacity(0.9))
          .on_mouse_down("left", (_e, cx) => cx.stop_propagation())
          .on_click((_e, cx) => { cx.stop_propagation(); this.goTo(c.address); }).child("탭으로 가서 답하기"))))
      .when(c.status === "done" && c.reported, (el) => el.child(line("✓ Tower가 보고했어요", p.success)))
      .when(c.status === "done" && c.assigned, (el) => el.child(line("Tower가 결과를 읽는 중", p.ink3)))
      .when(Boolean(sending), (el) => el.child(v_flex().pt(8).gap(2)
        .child(div().text_size(12).font_bold().text_color(p.blue).child("Tower가 지시를 보내는 중…"))
        .child(div().text_size(11.5).text_color(p.ink3).child("입력창에 쓰던 글이 있으면 다 보낼 때까지 기다려요"))))
      .when(c.queued > 0, (el) => el.child(line("보낼 지시 " + c.queued + "개 대기 중 (턴이 끝나면 보내요)", p.blue)))
      .when(c.excluded, (el) => el.child(line("지휘에서 뺐어요", p.ink3)))
      .when(!c.claude, (el) => el.child(line("Claude 세션이 아니라 지휘하지 않아요", p.ink3)))
      .child(h_flex().pt(12).gap(6).flex_wrap()
        .when(this.view === "status", (el) => el.child(this.tag(c.machine)))
        .when(Boolean(c.space), (el) => el.child(this.tag(c.space)))
        .when(Boolean(c.ctx?.model), (el) => el.child(this.tag(c.ctx.model)))
        .when(Boolean(ctxLabel(c.ctx)), (el) => el.child(this.ctxTag(c.ctx)))
        .when(c.assigned || c.reported, (el) => el.child(this.tag("Tower가 맡김", true))));
  }

  // ---- 채팅 (somegee chat-thread 와 같은 모양) ----

  meBubble(id, text, pending) {
    const p = this.palette();
    return h_flex().id(id).flex_none().justify_end()
      .child(div().max_w(296).px(14).py(10).rounded(18).rounded_br(6).bg(p.blue).text_color(p.onBlue)
        .text_size(14).opacity(pending ? 0.6 : 1)
        .children(String(text).split(/\r?\n/).map((l) => div().child(l || " "))));
  }

  sendsLine(g) {
    const p = this.palette();
    const open = this.openSends.has(g.key);
    const last = g.items[g.items.length - 1];
    const toggle = (_e, cx) => { if (open) this.openSends.delete(g.key); else this.openSends.add(g.key); cx.notify(); };
    return v_flex().id("sends-" + g.key).flex_none().max_w_full().rounded(12).bg(p.panel).shadow_sm()
      .child(h_flex().id("sends-h-" + g.key).px(10).py(7).gap(6).items_center().min_w(0).cursor_pointer().on_click(toggle)
        .child(div().flex_none().text_size(12).text_color(p.ink3).child("↗"))
        .child(div().flex_none().text_size(11.5).font_bold().text_color(p.ink).child(last.to))
        .child(div().flex_1().min_w(0).truncate().text_size(12).text_color(p.ink2).child(last.text))
        .when(g.items.length > 1, (el) => el.child(div().flex_none().text_size(12).text_color(p.ink3).child("외 " + (g.items.length - 1))))
        .child(div().flex_none().text_size(10).text_color(p.ink3).child(open ? "▲" : "▼")))
      .when(open, (el) => el.child(v_flex().pl(28).pr(10).pb(8).gap(4).children(g.items.map((m, i) => v_flex().id("send-" + g.key + i)
        .child(div().text_size(12).text_color(p.ink3).child(m.to + " · " + m.text))
        .when(Boolean(m.result), (row) => row.child(div().text_size(11.5).text_color(p.ink3).opacity(0.85).child("→ " + m.result)))
        .when(!m.result && (this.sendingNow ?? []).includes(m), (row) => row.child(div().text_size(11.5).text_color(p.blue).child("→ 보내는 중…")))))));
  }

  note(id, text) {
    const p = this.palette();
    const tone = watchTone(text);
    const warn = tone === "blocked";
    return h_flex().id(id).flex_none().max_w_full().gap(8).px(12).py(9).rounded(12).items_start()
      .bg(warn ? alpha(p.warning, "1f") : p.blueSoft)
      .child(div().flex_none().text_size(12.5).font_bold().text_color(warn ? p.warning : tone === "done" ? p.success : p.blue)
        .child(warn ? "!" : tone === "done" ? "✓" : "i"))
      .child(div().flex_1().min_w(0).text_size(12.5).text_color(p.ink2).child(text));
  }

  answer(id, text) {
    const p = this.palette();
    return div().id(id).flex_none().w_full().min_w(0).px(4).text_size(14).text_color(p.ink)
      .child(TextView.markdown(id + "-md", text).selectable(true).w_full().text_size(14).text_color(p.ink));
  }

  row(m, i) {
    if (m.k === "user") return this.meBubble("m" + i, m.text, m.pending);
    if (m.k === "sends") return this.sendsLine(m);
    if (m.k === "watch") return this.note("m" + i, m.text);
    return this.answer("m" + i, m.text);
  }

  chatPanel() {
    const p = this.palette();
    const st = this.board.tower ? STATE_KO[this.board.towerStatus] ?? "대기 중" : "꺼져 있어요. 말을 보내면 켜져요";
    const working = this.board.towerStatus === "working" || this.sending;
    const armed = Date.now() - this.resetArmAt <= RESET_ARM_MS;
    const rows = groupRows(this.chat);
    if (this.pending) rows.push({ k: "user", text: this.pending.text, pending: true });
    const target = (x) => h_flex().id("chip-" + x.address).flex_none().h(26).pl(10).pr(4).gap(4).items_center().rounded_full()
      .bg(p.blueSoft).text_size(12).font_bold().text_color(p.blue).child("@" + x.name)
      .child(div().id("unchip-" + x.address).px(5).cursor_pointer()
        .on_click((_e, cx) => { this.targets = this.targets.filter((y) => y.address !== x.address); cx.notify(); }).child("✕"));
    return v_flex().w(CHAT_W).flex_none().h_full().min_h(0).border_l_1().border_color(p.rule)
      .child(h_flex().h(56).flex_none().pl(16).pr(12).gap(8).items_center().border_b_1().border_color(p.rule)
        .child(this.dot(statusColor(p, this.board.tower ? this.board.towerStatus ?? "idle" : "idle"), 10))
        .child(v_flex().flex_1().min_w(0)
          .child(div().text_size(14).font_bold().text_color(p.ink).child("지휘 세션"))
          .child(h_flex().min_w(0).gap(4).text_size(11.5).text_color(p.ink3).overflow_hidden()
            .child(div().flex_none().when(this.board.towerStatus === "blocked", (el) => el.text_color(p.warning))
              .child(this.sending ? "보내는 중" : st))
            .when(Boolean(this.board.towerCtx?.model), (el) => el.child(div().flex_none().child("· " + this.board.towerCtx.model)))
            .when(Boolean(ctxLabel(this.board.towerCtx)), (el) => el.child(div().min_w(0).truncate()
              .text_color(ctxColor(p, this.board.towerCtx)).child("· " + ctxLabel(this.board.towerCtx))))))
        .child(this.chip("tw-peek", "터미널", (_e, cx) => this.peekTower(cx)))
        .when(Boolean(this.board.tower), (el) => el.child(this.chip("tw-stop", this.stopping ? "끄는 중" : "끄기", (_e, cx) => this.stopTower(cx))))
        .child(this.chip("tw-reset", armed ? "한 번 더: 새 대화" : "새 대화", (_e, cx) => this.resetChat(cx), armed ? "warn" : null)))
      .when(Boolean(this.error), (el) => el.child(div().flex_none().mx(12).mt(10).px(12).py(8).rounded(12)
        .bg(alpha(p.warning, "1f")).text_size(12).text_color(p.warning).child(this.error)))
      .child(v_flex().id("tw-thread").track_scroll(this.scroll).flex_1().min_h(0).px(12).py(12).gap(12).overflow_y_scrollbar()
        .when(rows.length === 0, (el) => el.child(v_flex().py(40).gap(6).items_center()
          .child(div().text_size(12).text_color(p.ink3).child("아직 주고받은 말이 없어요"))
          .child(div().text_size(11.5).text_color(p.ink3).child("할 일만 적으면 Tower가 맞는 세션을 골라 보내요"))
          .child(div().text_size(11.5).text_color(p.ink3).child("대상을 직접 정하려면 카드의 「@ 대상」을 누르세요"))))
        .children(rows.map((m, i) => this.row(m, i)))
        .child(h_flex().id("tw-working").flex_none().h(18).px(4).gap(8).items_center()
          .when(working, (el) => el.child(div().text_size(12).text_color(p.blue).child("• • •"))
            .child(div().text_size(12).text_color(p.ink3).child(workingText(this.sending, this.sendingNow))))))
      .child(v_flex().flex_none().px(10).pt(8).pb(12).gap(8).border_t_1().border_color(p.rule)
        .when(this.targets.length > 0, (el) => el.child(h_flex().gap(6).flex_wrap().children(this.targets.map(target))))
        .child(h_flex().gap(8).items_end()
          .child(div().flex_1().min_w(0).px(14).py(11).rounded(14).bg(p.panel).shadow_sm()
            .when(this.inputFocused, (el) => el.border_1().border_color(alpha(p.blue, "80")))
            .child(Textarea.new(this.input).w_full().text_size(14).text_color(p.ink)))
          .child(h_flex().id("tw-send").w(44).h(44).flex_none().items_center().justify_center().rounded(14).bg(p.blue)
            .text_color(p.onBlue).text_size(18).font_bold().opacity(this.sending ? 0.5 : 1).cursor_pointer()
            .hover((s) => s.opacity(0.9)).on_click((_e, cx) => this.send(cx)).child("↑"))));
  }

  render() {
    const p = this.palette();
    const now = Date.now();
    const terms = terminals();
    this.sendingNow = pendingSends(this.chat, this.board.towerStatus === "working");
    const cards = boardCards(terms, this.board, this.board.tower, agentStatusMap(agents(), shared("doneHold.held") ?? null));
    const machines = [...new Set(terms.map((x) => machineOf(x.address)))].filter((m) => m !== "PC");
    const cols = columns(cards, this.view, machines);
    const tabs = this.tabsById();
    return v_flex().id("tower").track_focus(this.handle)
      .on_key_down((e, cx) => { if (e.key === "escape") { closeOverlay(props().overlay); cx.stop_propagation(); } })
      .size_full().min_h(0).rounded(16).bg(p.bg).text_color(p.ink).text_size(13)
      .child(this.header(cards))
      .child(h_flex().flex_1().min_h(0)
        .child(h_flex().id("tw-board").flex_1().min_w(0).h_full().px(16).pt(14).gap(14).overflow_x_scroll()
          .children(cols.map((col) => this.lane(col, tabs, now))))
        .child(this.chatPanel()));
  }
}
