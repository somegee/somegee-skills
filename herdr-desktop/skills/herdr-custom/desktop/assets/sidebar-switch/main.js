// sidebar-switch — 사이드바 맨 위 세 칸 스위치(공간 · 상태 · 최근) + 기기·일하는 것만 거르기.
// 아래 stack(sidebar-stack)의 my-spaces / my-agents 중 하나를 보이고, 고른 칸은 shared 로 내놓는다.
//   sidebar.view    "spaces" | "status" | "recent"  — my-agents 가 상태/최근 정렬을 여기서 읽는다
//   sidebar.machine "all" | "local" | <기기 이름>    — my-spaces·my-agents 가 거른다
//   sidebar.busy    true 면 쉬는 세션·공간을 숨긴다
//   sidebar.seenAt  { 세션 주소: 마지막으로 본 시각 } — my-agents 최근 칸 정렬
//   sidebar.viewAt  칸을 고른 시각 — my-agents 가 바뀐 걸 보면 최근 칸 순서를 다시 정한다
// 두 값은 여기서 적는다: my-agents 는 공간 칸을 보는 동안 숨어 render 가 안 돌아 놓친다.
import { View, div, svg } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import * as herdrApi from "herdr";
import { agents, machines, layout, run, shared, setShared, theme, nextCommand, focused } from "herdr";

const checking = typeof herdrApi.checking === "function" ? herdrApi.checking : () => false;

const VIEWS = [
  { id: "spaces", label: "공간" },
  { id: "status", label: "상태" },
  { id: "recent", label: "최근" },
];
const VIEW_KEY = "sidebar.view";
const MACHINE_KEY = "sidebar.machine";
const BUSY_KEY = "sidebar.busy";
const SEEN_KEY = "sidebar.seenAt";
const VIEW_AT_KEY = "sidebar.viewAt";
const SEEN_STORE = "seenAt"; // localStorage 이름
const SEEN_POLL_MS = 1000; // 지금 보는 세션을 확인하는 간격
const SEEN_MAX = 300; // 기억할 세션 수(오래 안 본 것부터 버림)
const STACK_ID = "sidebar-stack";
const SPACES_MODS = ["my-spaces", "spaces"];
const AGENTS_MODS = ["my-agents", "agents"];
const SIDE_PAD = 10; // 칸 좌우 여백
const TRACK_PAD = 3; // 스위치 바탕과 알약 사이
const SEG_H = 28; // 알약 높이
const NARROW_W = 120; // 이보다 좁으면(접힌 사이드바) 한 글자 버튼 하나만
// 움직임: designbookmark 「Segmented control」 스프링(stiffness 300, damping 20)을 앱 스프링 값으로 옮긴 것.
// 응답 주기 = 2π/√300 ≈ 363ms, 감쇠비 = 20 / (2·√300) ≈ 0.58 (살짝 한 번 넘쳤다 자리 잡음)
const SLIDE = { response: 363, damping: 0.58 };
const PULSE = { from: 0.55, to: 1, period: 1400 }; // 확인 필요 숫자 깜빡임(앱이 그림 — 타이머 안 씀)

function find(node, id) {
  if (node?.id === id) return node;
  for (const child of node?.children ?? []) {
    const found = find(child, id);
    if (found) return found;
  }
  return null;
}

// stack 안에서 view 에 맞는 칸 id
function childFor(view) {
  const stack = find(layout(), STACK_ID);
  const want = view === "spaces" ? SPACES_MODS : AGENTS_MODS;
  return (stack?.children ?? []).find((c) => want.includes(c?.content?.mod))?.id ?? null;
}

function currentView() {
  const v = shared(VIEW_KEY);
  return VIEWS.some((x) => x.id === v) ? v : "spaces";
}

function select(view) {
  setShared(VIEW_KEY, view);
  setShared(VIEW_AT_KEY, Date.now());
  const child = childFor(view);
  const stack = find(layout(), STACK_ID);
  if (child && stack?.active !== child) run("layout.select", { stack: STACK_ID, child });
}

export default class SidebarSwitch extends View {
  init(_props, cx) {
    this.w = 0;
    if (checking()) return;
    select(currentView()); // 앱을 다시 켰을 때 stack 이 고른 칸과 다르면 맞춘다
    this.trackSeen(cx);
    cx.spawn(async () => {
      for (;;) {
        const c = await nextCommand();
        // next·prev = 오른쪽·왼쪽 칸(끝에서 돌아감) — Alt+→/← 가 여기로 온다(keys.json, 0.32.0)
        if (c === "next" || c === "prev") {
          const i = VIEWS.findIndex((x) => x.id === currentView());
          select(VIEWS[(i + (c === "next" ? 1 : VIEWS.length - 1)) % VIEWS.length].id);
        } else if (VIEWS.some((x) => x.id === c)) select(c);
      }
    });
  }

  // 지금 보는 세션이 바뀌면 그 시각을 적는다(어느 칸을 보든)
  trackSeen(cx) {
    let seen = {};
    try { seen = JSON.parse(localStorage.getItem(SEEN_STORE) ?? "{}") ?? {}; } catch { seen = {}; }
    setShared(SEEN_KEY, seen);
    let last = null;
    const tick = () => {
      const shown = focused()?.agent;
      if (!shown || shown === last) return;
      last = shown;
      const kept = Object.entries({ ...(shared(SEEN_KEY) ?? {}), [shown]: Date.now() })
        .sort((a, b) => b[1] - a[1]).slice(0, SEEN_MAX);
      const next = Object.fromEntries(kept);
      setShared(SEEN_KEY, next);
      localStorage.setItem(SEEN_STORE, JSON.stringify(next));
    };
    tick();
    cx.timer.every(SEEN_POLL_MS, () => tick());
  }

  pill(t, id, label, on, onClick) {
    return div().id(id).flex_none().h(20).px(8).rounded(10).border(1).border_color(on ? t.raised : t.border)
      .bg(on ? t.raised : t.chrome).text_size(11).text_color(on ? t.foreground : t.dim)
      .flex().items_center().cursor_pointer().hover((s) => s.text_color(t.foreground))
      .on_click(onClick).child(label);
  }

  segment(t, view, blocked) {
    const idx = VIEWS.findIndex((x) => x.id === view);
    const segW = Math.max(0, (this.w - SIDE_PAD * 2 - TRACK_PAD * 2) / VIEWS.length);
    return div().relative().mx(SIDE_PAD).h(SEG_H + TRACK_PAD * 2).flex_none().rounded(9).bg(t.raised)
      .when(segW > 0, (el) => el.child(div().absolute().top(TRACK_PAD).left(TRACK_PAD + idx * segW).w(segW).h(SEG_H)
        .rounded(7).bg(t.foreground).spring("left", SLIDE)))
      .child(h_flex().absolute().top(TRACK_PAD).left(TRACK_PAD).right(TRACK_PAD).h(SEG_H).children(VIEWS.map((v) => {
        const on = v.id === view;
        return h_flex().id("seg-" + v.id).flex_1().h_full().gap(5).items_center().justify_center().cursor_pointer()
          .text_size(12.5).font_medium().text_color(on ? t.chrome : t.muted)
          .when(!on, (el) => el.hover((s) => s.text_color(t.foreground)))
          .on_click(() => select(v.id))
          .child(v.label)
          .when(v.id === "status" && blocked > 0, (el) => el.child(div().h(15).min_w(15).px(4).rounded(8).bg(t.blocked)
            .text_size(10).font_bold().text_color("#ffffff").flex().items_center().justify_center()
            .loop("opacity", PULSE).child(String(blocked))));
      })));
  }

  filters(t) {
    const want = shared(MACHINE_KEY) ?? "all";
    const remote = machines().map((m) => m.name).filter(Boolean);
    const busy = shared(BUSY_KEY) === true;
    const opts = remote.length ? [["all", "전체"], ["local", "이 PC"], ...remote.map((m) => [m, m])] : [];
    return h_flex().px(SIDE_PAD).gap(5).items_center().flex_none().h(22)
      .children(opts.map(([id, label]) => this.pill(t, "m-" + id, label, want === id, () => setShared(MACHINE_KEY, id))))
      .child(div().flex_1())
      .child(this.pill(t, "busy", "일하는 것만", busy, () => setShared(BUSY_KEY, !busy)));
  }

  render() {
    const t = theme();
    const view = currentView();
    const blocked = agents().filter((a) => a.status === "blocked").length;
    const root = v_flex().id("root").size_full().bg(t.chrome).on_size_change((size, cx) => {
      if (Math.abs(size.width - this.w) >= 1) { this.w = size.width; cx.notify(); }
    });
    if (this.w > 0 && this.w < NARROW_W) {
      const i = VIEWS.findIndex((x) => x.id === view);
      return root.items_center().pt(8).child(div().id("seg-cycle").size(28).rounded(7).bg(t.raised).flex().items_center().justify_center()
        .text_size(12).font_semibold().text_color(blocked > 0 ? t.blocked : t.foreground).cursor_pointer()
        .tooltip("사이드바 보기: " + VIEWS[i].label + " (눌러서 바꾸기)")
        .on_click(() => select(VIEWS[(i + 1) % VIEWS.length].id)).child(VIEWS[i].label[0]));
    }
    return root.pt(8).gap(7).child(this.segment(t, view, blocked)).child(this.filters(t));
  }
}
