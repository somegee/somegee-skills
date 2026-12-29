"""세션 줄에 정보 더하기 — my-agents·my-spaces 공용 (0.22.0).

두 목록의 세션 줄이 더 많은 것을 답하게 한다.
- 줄 오른쪽에 터미널 주소(t7 — hc 가 쓰는 그 id, 기기 이름은 뗌)를 테두리 친 꼬리표로. 주소는 회색, 시간은 세션 상태 색.
- 하루 넘게 쉰 세션은 이름을 한 단계 흐리게(끄거나 재우지 않는다 — 글자 색만).
- my-agents: 똑같은 프로그램 아이콘 대신 그 세션이 속한 공간의 색 칩(프로그램이 섞여 있으면 원래 아이콘 그대로).
- my-agents: 상태가 바뀐 시각을 shared("agent.since") 로 내놓는다 → my-spaces 나무 줄의 '지난 시간'이 같은 값을 쓴다.
- my-agents: 칸 높이를 내용만큼만(layout.resize). 줄이 적으면 아래 칸이 줄고 위 Spaces 가 나머지를 쓴다.
  한도는 두 목록 높이 합의 절반 — 위 목록 높이는 my-spaces 가 shared("spaces.height") 로 내놓는다(없으면 고정 한도).
  정렬 메뉴의 「높이를 내용에 맞춤」으로 끈다(shared "agents.fit" = false, 끄면 weight 1 로 되돌림).

mod 끼리는 import 할 수 없어 같은 도우미(ROW_JS)를 두 mod 에 각각 넣는다 — 원천은 이 파일 하나.
my-spaces 쪽 줄 그리기는 install_spaces_tree.py 의 HELPERS·METHODS 안에 있다(그쪽은 우리가 통째로 넣는 코드).
"""
from __future__ import annotations

import sys

from patchlib import HERDR_IMPORT, apply_patches, ensure_imports

MARK = "[herdr-use row-info]"
NL = "\n"
CLONE = "my-agents"  # 레이아웃에서 자기 칸을 찾을 때 쓰는 이름(install_agents_name_only.CLONE 과 같다)

TAGS_JS = r'''
// 주소는 중립색으로 고정하고 상태는 옆의 시간 태그에만 표시한다.
const SESSION_TAG_WIDTH = 34;
// Native text frames: one cycle every two seconds, only while visible.
const WORKING_PERIOD = 2000;
const WORKING_STEPS = 39; // working과 한 칸을 합친 폭을 가는 공백으로 나눠 이동한다.
const WORKING_FRAMES = Array.from({length: WORKING_STEPS}, (_, i) => "\u200a".repeat(WORKING_STEPS-i) + "working\u2003working\u2003working");
function flowingWorking() {
  return div().relative().w(30).h(14).overflow_hidden().child(
    div().absolute().left(-49).top(0).w(210).h(14).flex().items_center()
      .whitespace_nowrap().frames(WORKING_FRAMES, Math.round(WORKING_PERIOD / WORKING_FRAMES.length)));
}
const DONE_GLOW = { from: 0.38, to: 1, period: 2000, easing: "ease-in-out" };
function sessionTag(label, color, outline, done = false) {
  return div().relative().flex_none().h(16).w(SESSION_TAG_WIDTH).rounded(4)
    .when(!done, el => el.border(1).border_color(outline + "66").bg(outline + "26"))
    .when(done, el => el.child(div().absolute().inset_0().rounded(4)
      .border(1).border_color(outline + "99").bg(outline + "38").loop("opacity", DONE_GLOW)))
    .flex().items_center().justify_center().text_size(10).text_color(color).child(label === "working" ? flowingWorking() : label);
}
function addressTag(t, address) {
  return sessionTag(shortAddress(address), t.muted, t.idle ?? t.dim);
}
function sessionTime(t, status, since, now) {
  const light = t.is_dark === false;
  if (status === "working") return { label: "working", color: light ? "#1655ac" : "#7eb2ff" };
  if (status === "blocked") return { label: "확인", color: light ? "#ad4800" : "#ff9b52" };
  const done = status === "done";
  const label = since > 0 ? elapsed(now - since) : (done ? "끝남" : "—");
  return { label, color: done ? (light ? "#14733f" : "#6bd697") : t.muted };
}
function elapsed(ms) {
  const m = Math.floor(ms / 60000);
  if (m < 1) return "<1m";
  if (m < 60) return `${m}m`;
  const h = Math.floor(m / 60);
  return h < 24 ? `${h}h` : `${Math.floor(h / 24)}d`;
}

function sessionTags(t, a, since, now) {
  const time = sessionTime(t, a.status, since, now);
  const outline = a.status === "idle" ? (t.idle ?? t.dim) : time.color;
  return h_flex().flex_none().gap(4).items_center()
    .child(addressTag(t, a.address))
    .child(sessionTag(time.label, time.color, outline, a.status === "done"));
}
'''

# 두 mod 가 같이 쓰는 도우미
ROW_JS = NL.join([
    "// " + MARK + " 세션 줄 정보(주소·지난 시간·오래 쉰 세션 흐리게). 설치 스크립트 row_info.py 가 넣는다.",
    "const STALE_MS = 24 * 60 * 60 * 1000; // 이만큼 넘게 쉰 세션은 이름을 흐리게 한다",
    'const SINCE_KEY = "agent.since"; // my-agents 가 내놓는 {주소: 상태가 바뀐 시각(ms)}',
    'const HEIGHT_KEY = "spaces.height"; // my-spaces 가 내놓는 자기 칸 높이(px)',
    '// 기기 이름을 뗀 터미널 주소: "server/t7" → "t7"',
    'const shortAddress = (address) => String(address ?? "").split("/").pop();',
    TAGS_JS,
    "// 하루 넘게 쉬는 중이고 지금 보고 있지 않은 세션",
    'const isStale = (a, since, now) => a.status === "idle" && !a.focused && since > 0 && now - since >= STALE_MS;',
])

AGENTS_JS = NL.join([
    "",
    ROW_JS,
    "// 공간 목록과 같은 색(색 이름 → 진한 색). spaces mod 의 MARK 와 같은 값이다.",
    'const CHIP_MARK = { ansi6: "#22a99a", ansi3: "#e3814f", ansi4: "#5b8def", ansi5: "#8b7cf6", ansi2: "#3fae6a", ansi1: "#d9649a" };',
    "const CHIP_SIZE = 16;",
    "// 그 세션이 속한 공간의 색 칩 — 같은 프로그램 아이콘만 줄줄이 있을 때 어느 공간 세션인지 보이게.",
    "function spaceChip(t, a) {",
    '  const color = (shared("space.colors") ?? {})[a.space] ?? "ansi6";',
    '  const fill = color.startsWith("#") ? color : (CHIP_MARK[color] ?? t[color]);',
    "  return h_flex().size(CHIP_SIZE).flex_none().rounded(5).bg(fill).items_center().justify_center()",
    '    .text_size(9.5).font_bold().text_color("#ffffff").child([...(a.space_name ?? "")][0]?.toUpperCase() ?? "?");',
    "}",
    "// 칸 높이를 내용만큼만",
    'const FIT_KEY = "agents.fit"; // shared: false 면 끔(정렬 메뉴에서 바꾼다)',
    "const FIT_TICK_MS = 400; // 높이를 다시 맞추는 간격",
    "const FIT_SHRINK_TICKS = 5; // 줄일 땐 이만큼(2초) 그대로일 때만 — 잠깐 바뀌었다 돌아올 때 칸이 출렁이지 않게",
    'const SPACES_MOD = "my-spaces"; // 위 목록 높이를 내놓는 mod — 레이아웃에 없으면 남아 있는 옛 값을 쓰지 않는다',
    "const FIT_MIN = 90; // 레이아웃 칸의 최소 높이",
    "const FIT_MAX_RATIO = 0.5; // 두 목록 높이 합의 이만큼까지만 쓴다",
    "const FIT_FALLBACK_MAX = 420; // 위 목록 높이를 모를 때의 한도",
    "const FIT_PAD = 10; // 마지막 줄 아래 여백",
    "// 지난 시간 기록 — render 가 안 돌 때(사이드바 스위치로 stack 의 안 보이는 칸)도 이 간격으로 상태 변화를 적어 내놓는다",
    "const SINCE_TICK_MS = 2500;",
    "// 줄 높이 — 아래 render 가 그리는 숫자와 같아야 한다",
    "const FIT_H = { head: 41, group: 30, row: 30, sub: 26, rail: 26, railFoot: 28, empty: 64 };",
    "function findMod(node, mod) {",
    "  if (node?.content?.mod === mod) return node;",
    "  for (const child of node?.children ?? []) {",
    "    const found = findMod(child, mod);",
    "    if (found) return found;",
    "  }",
    "  return null;",
    "}",
    "// 내용 높이 want 를 한도 안으로. total: 두 목록 높이 합(모르면 0).",
    "function fitHeight(want, total) {",
    "  const cap = total > 0 ? Math.floor(total * FIT_MAX_RATIO) : FIT_FALLBACK_MAX;",
    "  return Math.max(FIT_MIN, Math.min(Math.ceil(want), cap));",
    "}",
    "",
])

METHODS_JS = NL.join([
    "  since(a) {",
    "    return this.changed[a.address]?.at ?? 0;",
    "  }",
    "",
    "  // " + MARK + " 상태가 바뀐 시각을 my-spaces 도 쓰게 내놓는다 — 같은 세션이 두 목록에서 같은 시간으로 보이게",
    "  shareSince(list) {",
    "    const json = JSON.stringify(Object.fromEntries(list.map((a) => [a.address, this.since(a)])));",
    "    if (json === this.sinceJson) return; // 바뀔 때만 쓴다(쓰면 모든 mod 가 다시 그린다)",
    "    this.sinceJson = json;",
    "    setShared(SINCE_KEY, JSON.parse(json));",
    "  }",
    "",
    "  // " + MARK + " render 밖에서도 기록한다 — 안 보이는 칸(stack 의 다른 칸·숨긴 칸)은 render 가 안 돌지만 타이머는 돈다(AGENTS.md).",
    "  // 이게 없으면 「공간」 화면만 보는 동안 my-spaces 가 멈춘 agent.since 를 쓴다(방금 일한 세션이 7d).",
    "  sinceTick() {",
    "    const list = agents();",
    "    this.track(list, Date.now());",
    "    this.shareSince(list);",
    "  }",
    "",
    "  // 줄 높이 합. collapsed: 좁힌 사이드바",
    "  contentHeight(groups, list, all, collapsed) {",
    "    if (collapsed) return list.length * FIT_H.rail + FIT_H.railFoot;",
    "    if (!list.length) return FIT_H.head + FIT_H.empty;",
    "    const rowH = (a) => {",
    "      const subs = this.folded.has(a.address) ? 0 : this.tree(all, a.address).length;",
    "      return FIT_H.row + subs * FIT_H.sub;",
    "    };",
    "    const groupH = (g) => FIT_H.group + (this.folded.has(g.id) ? 0 : g.members.reduce((n, a) => n + rowH(a), 0));",
    "    return FIT_H.head + groups.reduce((n, g) => n + groupH(g), 0);",
    "  }",
    "",
    "  // 칸 높이를 내용에 맞춘다. 두 목록 높이 합이 한 박자 그대로일 때만 움직인다",
    "  // (방금 바꾼 높이가 위 목록에 반영되기 전엔 합이 틀리다).",
    "  fitTick() {",
    '    const node = findMod(layout(), "%s");' % CLONE,
    "    if (!node?.id) return;",
    "    if (shared(FIT_KEY) === false) {",
    '      if (this.fitPx !== null) run("layout.resize", { id: node.id, weight: 1 });',
    "      this.fitPx = null;",
    "      return;",
    "    }",
    "    if (!this.fitWant) return;",
    "    const above = findMod(layout(), SPACES_MOD) ? Number(shared(HEIGHT_KEY)) || 0 : 0;",
    "    const total = above > 0 && this.ownH > 0 ? above + this.ownH : 0;",
    "    if (total !== this.fitTotal) {",
    "      this.fitTotal = total;",
    "      return;",
    "    }",
    "    const px = fitHeight(this.fitWant + FIT_PAD, total);",
    "    if (this.fitPx === null || px >= this.fitPx) this.shrinkTicks = 0;",
    "    if (px === this.fitPx) return;",
    "    if (this.fitPx !== null && px < this.fitPx && ++this.shrinkTicks < FIT_SHRINK_TICKS) return;",
    "    this.shrinkTicks = 0;",
    "    this.fitPx = px;",
    '    run("layout.resize", { id: node.id, px });',
    "  }",
    "",
])

FIT_MENU_ROW = NL.join([
    "",
    "      .child(div().px(3).py(4).child(div().h(1).bg(t.border)))",
    "      .child(h_flex()",
    '        .id("fit-height")',
    "        .h(31)",
    "        .px(8)",
    "        .gap(9)",
    "        .rounded(7)",
    "        .items_center()",
    "        .text_color(t.foreground)",
    "        .hover((el) => el.bg(t.hover))",
    "        .on_click(() => {",
    "          setShared(FIT_KEY, shared(FIT_KEY) === false);",
    "          closeOverlay(props().overlay);",
    "        })",
    "        .child(div().w(14).flex_none())",
    '        .child(div().flex_1().child("높이를 내용에 맞춤"))',
    '        .when(shared(FIT_KEY) !== false, (el) => el.child(svg("mods/workspace-chrome/check.svg").size(14).flex_none().text_color(t.foreground))));',
])

SORT_END = '.when(s.id === on, (el) => el.child(svg("mods/workspace-chrome/check.svg").size(14).flex_none().text_color(t.foreground)))))'
SORT_OPEN = 'openOverlay({ mod: "agents", kind: "popup", width: 200, height: %d, props: { sortMenu: true } })'
SORT_MENU_H = (140, 185)  # 원래 높이 → 한 줄(구분선 + 31px) 더한 높이

# track(): 상태가 바뀐 시각은 앱이 주는 a.since 를 먼저 쓴다. 늦게 발견했다고 now 를 적으면
# 「상태」 화면으로 돌아온 순간 오래전에 바뀐 세션까지 <1m 로 보인다. 같은 턴의 완료 시각은 고정한다.
TRACK_OLD = ("      if (this.changed[a.address]?.s === s) continue;" + NL
             + "      this.changed[a.address] = { s, at: now };" + NL)
TRACK_NEW = NL.join([
    "      // " + MARK + " 앱 시각(a.since)이 있으면 그 시각으로 — 늦게 발견해도 '방금'으로 적지 않는다",
    "      const appAt = Number(a.since) || 0;",
    "      const known = appAt > 0 && appAt <= now;",
    "      const old = this.changed[a.address];",
    '      const turn = s === "idle" ? turns.get(a.address) : 0;',
    '      const completed = s === "idle" && (turn > 0 || a.status === "done" || old?.completed);',
    "      const sameCompletion = completed && old?.completed && (!turn || turn === old.turn);",
    "      if (sameCompletion && !(old.estimated && known)) continue;",
    "      if (!completed && old?.s === s && !(known && appAt > old.at)) continue;",
    "      const at = known ? appAt : now;",
    "      this.changed[a.address] = completed",
    "        ? { s, at, completed: true, turn: turn || old?.turn || 0, estimated: !known }",
    "        : { s, at };",
    "",
])

AGENTS_PATCHES = [
    # 공간 색 칩: 프로그램이 하나뿐이면(보통 전부 Claude) 아이콘 자리에 공간 칩
    ("    setAgentOrder(list.map((a) => a.address));" + NL,
     "    setAgentOrder(list.map((a) => a.address));" + NL
     + '    const mixed = new Set(list.map((a) => a.program?.key ?? a.app ?? "")).size > 1;' + NL),
    ("      const pic = icon(a.program, 16, t.foreground);" + NL + "      const more = detail.get(a.address);",
     "      const pic = mixed ? icon(a.program, 16, t.foreground) : spaceChip(t, a);" + NL
     + "      const more = detail.get(a.address);"),
    # 지난 시간 나눠 쓰기 + 높이 맞춤
    ("    this.migratingPins = new Set();" + NL,
     "    this.migratingPins = new Set();" + NL
     + "    this.sinceJson = null; // 마지막으로 내놓은 지난 시간 표" + NL
     + "    this.fitPx = null; // 지금 맞춰 둔 칸 높이(px). null: 안 맞춤" + NL
     + "    this.fitWant = 0; // 내용 높이" + NL
     + "    this.ownH = 0; // 이 칸의 실제 높이" + NL
     + "    this.fitTotal = -1; // 지난 박자에 본 두 목록 높이 합" + NL
     + "    this.shrinkTicks = 0; // 줄어든 높이가 이어진 박자 수" + NL
     + "    cx.timer.every(FIT_TICK_MS, () => this.fitTick());" + NL
     + "    cx.timer.every(SINCE_TICK_MS, () => this.sinceTick());" + NL),
    ("    this.track(list, now);" + NL, "    this.track(list, now, all);" + NL + "    this.shareSince(list);" + NL),
    ("  since(a) {" + NL + "    return this.changed[a.address]?.at ?? 0;" + NL + "  }" + NL, METHODS_JS),
    ("  track(list, now) {" + NL,
     "  track(list, now, all = terminals()) {" + NL
     + "    const turns = new Map(all.map(t => [t.address, Number(t.turn)]));" + NL),
    (TRACK_OLD, TRACK_NEW),
    ("    const rows = collapsed" + NL + "      ? list.flatMap(withKids)" + NL
     + "      : groups.flatMap((g) => [header(g), ...(this.folded.has(g.id) ? [] : g.members.flatMap(withKids))]);" + NL,
     "    const rows = collapsed" + NL + "      ? list.flatMap(withKids)" + NL
     + "      : groups.flatMap((g) => [header(g), ...(this.folded.has(g.id) ? [] : g.members.flatMap(withKids))]);" + NL
     + "    this.fitWant = this.contentHeight(groups, list, all, collapsed);" + NL),
    ("    return v_flex()" + NL + "      .size_full()" + NL + "      .min_h(0)" + NL + "      .bg(t.chrome)" + NL + "      .border_t(1)",
     "    return v_flex()" + NL + '      .id("ag-root")' + NL
     + "      .on_size_change((size) => { this.ownH = Math.round(size.height / (Number(settings()?.zoom) || 1)); })" + NL
     + "      .size_full()" + NL + "      .min_h(0)" + NL + "      .bg(t.chrome)" + NL + "      .border_t(1)"),
    # 정렬 메뉴에 「높이를 내용에 맞춤」 한 줄
    (SORT_END + ";", SORT_END + FIT_MENU_ROW),
    (SORT_OPEN % SORT_MENU_H[0], SORT_OPEN % SORT_MENU_H[1]),
]

NEEDED = ("agents", "terminals", "shared", "setShared", "run", "layout", "settings", "closeOverlay", "props")


def apply_agents(src: str, label: str) -> str:
    """agents mod 코드에 색 칩·주소·지난 시간 나눠 쓰기·높이 맞춤을 넣는다."""
    if MARK in src:
        sys.exit("%s mod 에 row-info 가 이미 들어 있음 — 원본에서 다시 고쳐야 함" % label)
    src = ensure_imports(apply_patches(src, AGENTS_PATCHES, label), NEEDED)
    m = HERDR_IMPORT.search(src)
    return src[:m.end()] + NL + AGENTS_JS + src[m.end():]
