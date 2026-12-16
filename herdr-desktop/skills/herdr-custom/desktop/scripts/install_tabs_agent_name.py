"""herdr 앱 상단 탭 바: 아무도 이름 안 붙인 에이전트 탭을 번호(1, 2…) 대신 프로그램 이름(「Claude Code」 등)으로 보인다.

탭 이름 자체는 바꾸지 않고(표시만), 이름 붙인 탭·일반 셸 탭은 그대로 둔다.
/rename 하면 title-sync 가 탭 이름을 바꾸므로 그때부터는 그 이름이 보인다.

기본 tabs mod 는 읽기 전용이라 my-tabs 로 복제해 고치고, 내 레이아웃이 my-tabs 를 쓰게 바꾼다.
  python install_tabs_agent_name.py            # 낡음·없음이면 적용, 최신이면 '변경 없음'
  python install_tabs_agent_name.py --status   # 상태 한 줄(--json) / --dry-run 미리보기
  python install_tabs_agent_name.py --remove   # 기본 tabs 로 되돌림 (my-tabs 폴더는 남김)
설치할 때마다 원본 mods/tabs/main.js 에서 다시 고쳐 덮어쓴다(patchlib).
resume-all(install_resume_all.py 가 깖)이 있으면 우상단 Files 왼쪽에 Resume 버튼을 넣는다 — 없는데 가리키면 버튼이 아무것도 안 하므로 있을 때만.
claude-notes·claude-branch 도 같은 식으로 Notes·Branch 버튼(그 mod 가 있을 때만).
nav-history 가 있으면 ← → 와 창 버튼은 맨 위 띠(top-bar)가 그리므로 탭 줄의 창 버튼을 끈다.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_title_sync import ensure_own_layout  # noqa: E402
from install_agents_name_only import clone_plan, point_layout  # noqa: E402
from patchlib import apply_patches, ensure_imports, mod_js, rebuild, register  # noqa: E402
import addons  # noqa: E402
from featurelib import HAND, Plan, evaluate, run_cli, safe_plan  # noqa: E402
import done_hold  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "tabs"
CLONE = FEATURE = "my-tabs"
NL = "\n"
PATCHES = [
    # 이름 없는 에이전트 탭은 번호 대신 프로그램 이름.
    # 앱 0.1.16 부터 원본 label() 이 이미 이름 없는 탭에 프로그램 이름(에이전트면 그 실시간 제목)을 보인다 → 그대로 둔다
    [('const name = /^tb\\d+$/.test(c.name) ? program?.name ?? "Terminal" : c.name;',
      'const name = /^tb\\d+$/.test(c.name) || (!c.named && program?.agent) ? program?.name ?? "Terminal" : c.name;'),
     ("const name = label(c, lead);", "const name = label(c, lead);")],
    # 드래그 중 끼워질 자리에 점선 — 누른 채 다른 탭 위에 올라가면 그 탭 기억
    ("      return h_flex().id(`tab-${c.id}`).h(29)",
     "      const tab = h_flex().id(`tab-${c.id}`).h(29)"),
    ("        .hover(s => s.bg(t.hover))" + NL + '        .on_mouse_down("left", (e, cx) => { cx.stop_propagation(); this.pressed = i;',
     "        .hover(s => s.bg(t.hover))" + NL
     + "        .on_hover((on, cx) => { if (this.pressed === null) return; if (on) this.over = i; else if (this.over === i) this.over = null; cx.notify(); })" + NL
     + '        .on_mouse_down("left", (e, cx) => { cx.stop_propagation(); this.pressed = i;'),
    ("          const from = this.pressed; this.pressed = null;",
     "          const from = this.pressed; this.pressed = null; this.over = null;"),
    # tab.move 는 오른쪽으로 끌면 대상 뒤, 왼쪽으로 끌면 대상 앞에 놓인다 → 그쪽에 점선
    (".child(svg(\"mods/pane/close.svg\").size(12))));" + NL + "    };",
     ".child(svg(\"mods/pane/close.svg\").size(12))));" + NL
     + "      const from = this.pressed, target = this.over === i && from !== null && from !== i;" + NL
     + "      const mark = () => div().w(0).h(24).flex_none().border_l(2).border_dashed().border_color(t.accent);" + NL
     + "      return h_flex().gap(3).items_center().flex_none()" + NL
     + "        .when(target && from > i, el => el.child(mark())).child(tab).when(target && from < i, el => el.child(mark()));" + NL
     + "    };"),
    ('.on_mouse_up("left", () => { this.pressed = null; })',
     '.on_mouse_up("left", (_e, cx) => { this.pressed = null; this.over = null; cx.notify(); })'),
    # 탭 x 는 두 번 눌러야 닫힌다: 첫 번째엔 빨간 바탕(준비), CLOSE_ARM_MS 안에 한 번 더 누르면 닫음, 지나면 원래대로
    ("export default class Tabs extends View {",
     "// [herdr-use close-confirm] 탭 x 두 번 눌러 닫기" + NL
     + "const CLOSE_ARM_MS = 3000;" + NL
     + "const CLOSE_TICK_MS = 250;" + NL
     + 'const CLOSE_ARMED_BG = "#e5484d";' + NL
     + 'const CLOSE_ARMED_FG = "#ffffff";' + NL + NL
     + "export default class Tabs extends View {"),
    ("  init() {" + NL + "    this.pressed = null;",
     "  init(_props, cx) {" + NL + "    this.pressed = null;" + NL
     + "    this.closeArm = null; this.closeArmAt = 0; // 빨갛게 준비된 x 의 탭 id" + NL
     + "    cx.timer.every(CLOSE_TICK_MS, (cx) => { if (this.closeArm !== null && Date.now() - this.closeArmAt > CLOSE_ARM_MS) { this.closeArm = null; cx.notify(); } });"),
    ('div().id(`close-${c.id}`).text_color(t.dim).on_mouse_down("left", stop).on_click((_e, cx) => { cx.stop_propagation(); run("tab.close", { id: c.id }); })',
     'div().id(`close-${c.id}`).p(2).rounded(4).text_color(this.closeArm === c.id ? CLOSE_ARMED_FG : t.dim)'
     '.when(this.closeArm === c.id, el => el.bg(CLOSE_ARMED_BG))'
     '.on_mouse_down("left", stop).on_click((_e, cx) => { cx.stop_propagation();'
     ' if (this.closeArm === c.id && Date.now() - this.closeArmAt <= CLOSE_ARM_MS) { this.closeArm = null; run("tab.close", { id: c.id }); }'
     ' else { this.closeArm = c.id; this.closeArmAt = Date.now(); } cx.notify(); })'),
]

RESUME_MOD = "resume-all"
# 우상단 Files/Changes 왼쪽 Resume 버튼 → resume-all 팝업. 후보 규칙은 assets/resume-all/main.js 의
# resumableTerminals() 와 같아야 한다(mod 끼리 import 못 함 — 한쪽만 고치면 버튼 숫자와 팝업 목록이 어긋남).
RESUME_JS = NL.join([
    "// [herdr-use resume-all] 재부팅 뒤 셸로만 남은 Claude 세션(세션 이름표 있음) 수. mods/resume-all 의 resumableTerminals() 와 같은 규칙.",
    "const RESUME_SESSION_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;",
    "const RESUME_PROJECT_RE = /^[A-Za-z0-9_-]{1,200}$/;",
    "function resumableCount() {",
    "  const shown = new Set(panes().filter((p) => p.terminal).map((p) => p.terminal));",
    '  return terminals().filter((t) => t.state === "live" && !String(t.address).includes("/") && !t.status && !t.program?.agent',
    '    && (RESUME_SESSION_RE.test(t.labels?.["codex.session"] ?? "") || (RESUME_SESSION_RE.test(t.labels?.["claude.session"] ?? "") && RESUME_PROJECT_RE.test(t.labels?.["claude.project"] ?? "")))',
    "    && shown.has(t.address)).length;",
    "}",
    "",
])
RESUME_RENDER = NL.join([
    "    // [herdr-use resume-all] Files/Changes 옆: 이어할 세션이 있으면 강조 + 개수, 누르면 일괄 이어하기 팝업",
    "    const resumeCount = resumableCount();",
    '    const resumeButton = () => h_flex().id("resume-all").h(26).px(8).gap(5).flex_none().items_center().rounded(6)',
    "      .text_size(12).bg(resumeCount ? t.selected : t.chrome).text_color(resumeCount ? t.accent : t.muted)",
    '      .hover(s => s.bg(t.hover)).on_mouse_down("left", stop)',
    '      .on_click(() => openOverlay({ mod: "%s", kind: "dialog", width: 600, height: Math.min(620, 200 + Math.max(1, resumeCount) * 56) }))' % RESUME_MOD,
    '      .child(svg("mods/%s/resume.svg").size(14)).child(resumeCount ? `Resume ${resumeCount}` : "Resume");' % RESUME_MOD,
    "",
])
FILES_BUTTON = '      .when(enabled.includes("files"), el => el.child(panelButton("files", "Files", "mods/files/file.svg")))'
# close-confirm 패치 뒤에 건다(같은 class 줄을 기준으로 그 상수 아래에 들어감)
RESUME_PATCHES = [
    ("export default class Tabs extends View {", RESUME_JS + "export default class Tabs extends View {"),
    ("    return h_flex().size_full().min_w(0).px(10)", RESUME_RENDER + "    return h_flex().size_full().min_w(0).px(10)"),
    (FILES_BUTTON, "      .child(resumeButton())" + NL + FILES_BUTTON),
]


NOTES_MOD = "claude-notes"
# 우상단 Files 왼쪽 Notes 버튼 → 오른쪽 패널의 claude-notes 칸을 펴고 접는다(Files·Changes 와 같은 panelButton).
# 원본은 오른쪽 패널을 공간마다 기억해 다른 공간으로 가면 그 공간 것(대개 닫힘)으로 바꾼다. Notes 는 보고 있는 세션을
# 따라가는 칸이라 공간과 상관없이 열린 채 두고, Notes 버튼으로만 접는다 — 열려 있으면 공간이 바뀌어도 되돌리지 않는다.
NOTES_SYNC = "    if (space.id !== this.space) {"
NOTES_PATCHES = [
    (FILES_BUTTON, '      .child(panelButton("%s", "Notes", "mods/%s/notes.svg"))' % (NOTES_MOD, NOTES_MOD) + NL + FILES_BUTTON),
    (NOTES_SYNC, '    if (space.id !== this.space && now === "%s") { this.space = space.id; this.pending = null; }' % NOTES_MOD
     + "  // [herdr-custom claude-notes] 공간이 바뀌어도 Notes 는 열린 채" + NL + NOTES_SYNC),
]


BRANCH_MOD = "claude-branch"
# 우상단 Files 왼쪽 Branch 버튼 → claude-branch 팝업(열리자마자 보고 있는 세션을 새 탭에 --fork-session 으로 띄우고 닫힘).
BRANCH_PATCHES = [
    (FILES_BUTTON, NL.join([
        '      // [herdr-custom claude-branch] 보고 있는 Claude 세션을 새 탭에 갈래로',
        '      .child(h_flex().id("claude-branch").h(26).px(8).gap(5).flex_none().items_center().rounded(6)',
        '        .text_size(12).bg(t.chrome).text_color(t.muted).hover(s => s.bg(t.hover)).on_mouse_down("left", stop)',
        '        .on_click(() => openOverlay({ mod: "%s", kind: "dialog", width: 460, height: 150 }))' % BRANCH_MOD,
        '        .child(svg("mods/%s/branch.svg").size(14)).child("Branch"))' % BRANCH_MOD,
        FILES_BUTTON])),
]


LIVE_MOD = "claude-live"
# 우상단 Live 버튼 → claude-live 팝업(live 세션이 있으면 그 창으로, 없으면 보고 있는 탭과 같은 폴더에 새로 켬).
# live 세션이 살아 있으면(이름표 claude.live=1 — live-screen 이 스스로 붙이고 끌 때 뗀다) 이름을 펴고 강조한다.
LIVE_JS = NL.join([
    "// [herdr-custom claude-live] live 세션(화면 보기·음성 지시)이 살아 있나. mods/claude-live 의 findLive() 와 같은 규칙.",
    "function liveRunning() {",
    '  return terminals().some((t) => t.state === "live" && !String(t.address ?? "").includes("/") && t.labels?.["claude.live"] === "1");',
    "}",
    "",
])
LIVE_PATCHES = [
    ("export default class Tabs extends View {", LIVE_JS + "export default class Tabs extends View {"),
]


NAV_MOD = "nav-history"
# nav-history 를 깔면 ← → 와 창 버튼은 레이아웃 맨 위 띠(mods/top-bar, install_nav_history.py 가 넣음)가 그린다.
# 띠가 시스템 제목 표시줄을 끄므로(titlebar none) 탭 줄도 창 버튼을 그리려 한다 → 두 벌이 안 되게 탭 줄 것은 끈다.
WIN_ANCHOR = '      .when(w?.buttons, el => el.child(button("minimize"'
NAV_PATCHES = [
    (WIN_ANCHOR, "      // [herdr-custom nav-history] 창 버튼은 맨 위 띠(mods/top-bar)가 그린다" + NL
     + '      .when(false && w?.buttons, el => el.child(button("minimize"'),
]


# 우상단 버튼(Resume·Branch·덧붙인 버튼·Notes·Files·Changes)을 한 묶음으로: 평소엔 아이콘만, 켜진 칸·마우스를 올린 칸만
# 이름이 펴진다. 켜진 패널 칸엔 바탕 알약이 미끄러져 간다. designbookmark 「Bottom Bar」 움직임을 앱 스프링으로 옮긴 것
# (응답 주기 2π/√k, 감쇠비 c/(2√k)). 앱 스프링은 width·left·opacity 만 되므로 아이콘 튀기(scale)는 뺐다.
# 덧붙이기(addons)의 tabs_button 은 BAR_ADDONS 자리에 항목으로 들어간다 — 그래서 이 패치는 늘 맨 마지막에 건다.
CHANGES_BUTTON = '      .when(enabled.includes("changes"), el => el.child(panelButton("changes", "Changes", "mods/changes/changes.svg")))'
NOTES_BUTTON = '      .child(panelButton("%s", "Notes", "mods/%s/notes.svg"))' % (NOTES_MOD, NOTES_MOD)
RESUME_BUTTON = "      .child(resumeButton())"
BRANCH_BUTTON = BRANCH_PATCHES[0][1][: -len(FILES_BUTTON)]  # Branch 패치가 Files 줄 앞에 넣은 줄들
BAR_ANCHOR = "      .child(buttonBar(["  # addons.TABS_BAR_ANCHOR 와 같아야 함(테스트)
BAR_ADDONS = "/*addons*/"  # addons.TABS_BAR_SLOT 과 같아야 함 — 덧붙인 버튼 항목이 이 앞에 차례로 들어간다
PANEL_BUTTON_OLD = r'''    const panelButton = (id, label, icon) => {
      const on = panel && !panel.hidden && body?.active === id;
      return h_flex().id(`panel-${id}`).h(26).px(8).gap(5).flex_none().items_center().rounded(6)
        .text_size(12).bg(on ? t.selected : t.chrome).text_color(on ? t.foreground : t.muted)
        .hover(s => s.bg(t.hover)).on_mouse_down("left", stop)
        .on_click(() => {
          if (on) run("layout.hide", { id: "panel" });
          else { run("layout.select", { stack: "panel-body", child: id }); run("layout.show", { id: "panel" }); }
        }).child(svg(icon).size(14)).child(label);
    };'''
BAR_JS = r'''// [herdr-custom button-bar] 우상단 버튼 묶음 — 켜진 칸·마우스 올린 칸만 이름이 펴지고, 켜진 패널 칸엔 알약이 따라간다
const BAR_H = 26;
const BAR_ICON = 14;
const BAR_PAD = 8; // 버튼 좌우 여백
const BAR_GAP = 2; // 버튼 사이
const BAR_LABEL_GAP = 5; // 아이콘과 이름 사이
const BAR_CHAR_W = 7; // 이름 너비를 재기 전 어림(글자당)
const BAR_OPEN = { response: 363, damping: 0.75 }; // 이름 펴기·접기 — Bottom Bar 이름 스프링(stiffness 300, damping 26)
const BAR_SLIDE = { response: 341, damping: 0.76 }; // 알약 따라가기 — Bottom Bar 알약 스프링(340, 28)

'''
BAR_RENDER = r'''    // [herdr-custom button-bar] items: { id, label, icon?, panel?(오른쪽 패널 칸 id), keep?(늘 이름), accent?, onClick? }
    const panelOn = (id) => Boolean(panel && !panel.hidden && body?.active === id);
    const buttonBar = (items) => {
      const live = items.filter(Boolean);
      const openW = (it) => this.barOpenW?.[it.label] ?? (it.icon ? BAR_LABEL_GAP : 0) + it.label.length * BAR_CHAR_W;
      const state = live.map((it) => {
        const on = Boolean(it.panel) && panelOn(it.panel);
        return { it, on, open: on || it.keep || !it.icon || this.barHover === it.id };
      });
      let x = 0, lit = null;
      for (const s of state) {
        const w = BAR_PAD * 2 + (s.it.icon ? BAR_ICON : 0) + (s.open ? openW(s.it) : 0);
        if (s.on) lit = { x, w };
        x += w + BAR_GAP;
      }
      if (lit) this.barPill = lit; // 꺼질 땐 마지막 자리에서 흐려진다
      const pill = this.barPill ?? { x: 0, w: 0 };
      const hover = (id) => (on, cx) => {
        const next = on ? id : this.barHover === id ? null : this.barHover;
        if (next !== this.barHover) { this.barHover = next; cx.notify(); }
      };
      return h_flex().id("button-bar").relative().flex_none().h(BAR_H).gap(BAR_GAP).items_center()
        .child(div().absolute().top(0).h(BAR_H).rounded(BAR_H / 2).bg(t.selected)
          .left(pill.x).w(pill.w).opacity(lit ? 1 : 0)
          .spring("left", BAR_SLIDE).spring("width", BAR_SLIDE).spring("opacity", BAR_OPEN))
        .children(state.map(({ it, on, open }) => {
          const hovered = this.barHover === it.id;
          return h_flex().id(`bar-${it.id}`).h(BAR_H).px(BAR_PAD).flex_none().items_center().rounded(BAR_H / 2)
            .text_size(12).text_color(it.accent ? t.accent : on || hovered ? t.foreground : t.muted)
            .when(hovered && !on, (el) => el.bg(t.hover))
            .on_hover(hover(it.id))
            .on_mouse_down("left", stop)
            .on_click(() => {
              if (!it.panel) return it.onClick?.();
              if (on) run("layout.hide", { id: "panel" });
              else { run("layout.select", { stack: "panel-body", child: it.panel }); run("layout.show", { id: "panel" }); }
            })
            .when(Boolean(it.icon), (el) => el.child(svg(it.icon).size(BAR_ICON).flex_none()))
            // 이름 칸: 접혀도 안의 글자는 제 너비 그대로(flex_none) 두고 잘라 보인다 — 그래야 접힌 채로도 너비를 잴 수 있다
            .child(h_flex().h(BAR_H).flex_none().items_center().overflow_hidden().w(open ? openW(it) : 0).opacity(open ? 1 : 0)
              .spring("width", BAR_OPEN).spring("opacity", BAR_OPEN)
              .child(h_flex().h(BAR_H).flex_none().items_center().pl(it.icon ? BAR_LABEL_GAP : 0).whitespace_nowrap()
                .on_size_change((size, cx) => {
                  // 큰 값만 받는다: 부모가 좁혀 잰 값(접힌 채 0 근처)으로 줄어 이름이 안 펴지던 문제
                  if (size.width <= (this.barOpenW?.[it.label] ?? 0) + 0.5) return;
                  this.barOpenW = { ...this.barOpenW, [it.label]: size.width };
                  cx.notify();
                })
                .child(it.label)));
        }));
    };'''


def button_bar_patches(resume: bool, notes: bool, branch: bool, live: bool = False) -> list:
    items = []
    if live:
        items.append('liveRunning() ? { id: "live", label: "Live ●", icon: "mods/%s/live.svg", keep: true, accent: true, '
                     'onClick: () => openOverlay({ mod: "%s", kind: "dialog", width: 460, height: 170 }) } : '
                     '{ id: "live", label: "Live", icon: "mods/%s/live.svg", onClick: () => openOverlay({ mod: "%s", kind: "dialog", width: 460, height: 170 }) }'
                     % (LIVE_MOD, LIVE_MOD, LIVE_MOD, LIVE_MOD))
    if resume:
        items.append('resumeCount ? { id: "resume", label: `Resume ${resumeCount}`, icon: "mods/%s/resume.svg", keep: true, accent: true, '
                     'onClick: () => openOverlay({ mod: "%s", kind: "dialog", width: 600, height: Math.min(620, 200 + resumeCount * 56) }) } : '
                     '{ id: "resume", label: "Resume", icon: "mods/%s/resume.svg", onClick: () => openOverlay({ mod: "%s", kind: "dialog", width: 600, height: 256 }) }'
                     % (RESUME_MOD, RESUME_MOD, RESUME_MOD, RESUME_MOD))
    if branch:
        items.append('{ id: "branch", label: "Branch", icon: "mods/%s/branch.svg", onClick: () => openOverlay({ mod: "%s", kind: "dialog", width: 460, height: 150 }) }'
                     % (BRANCH_MOD, BRANCH_MOD))
    items.append(BAR_ADDONS)
    if notes:
        items.append('{ id: "notes", label: "Notes", icon: "mods/%s/notes.svg", panel: "%s" }' % (NOTES_MOD, NOTES_MOD))
    items.append('enabled.includes("files") && { id: "files", label: "Files", icon: "mods/files/file.svg", panel: "files" }')
    items.append('enabled.includes("changes") && { id: "changes", label: "Changes", icon: "mods/changes/changes.svg", panel: "changes" }')
    bar = BAR_ANCHOR + NL + "".join("        %s,%s" % (i, NL) if i != BAR_ADDONS else "        %s%s" % (i, NL) for i in items) + "      ]))"
    out = [("export default class Tabs extends View {", BAR_JS + "export default class Tabs extends View {"),
           (PANEL_BUTTON_OLD, BAR_RENDER)]
    if resume:
        out.append((RESUME_BUTTON + NL, ""))
    if notes:
        out.append((NOTES_BUTTON + NL, ""))
    if branch:
        out.append((BRANCH_BUTTON, ""))
    out.append((FILES_BUTTON + NL + CHANGES_BUTTON, bar))
    return out

def has_nav() -> bool:
    return os.path.exists(mod_js(NAV_MOD))


def has_live() -> bool:
    return os.path.exists(mod_js(LIVE_MOD))


def has_branch() -> bool:
    return os.path.exists(mod_js(BRANCH_MOD))


def has_notes() -> bool:
    return os.path.exists(mod_js(NOTES_MOD))


def has_resume() -> bool:
    # rename_self 는 "mods/tabs/" 만 바꾸므로 "mods/resume-all/…" 경로는 그대로 남는다
    return os.path.exists(mod_js(RESUME_MOD))


def patches() -> list:
    return (PATCHES + (RESUME_PATCHES if has_resume() else [])
            + (NOTES_PATCHES if has_notes() else []) + (BRANCH_PATCHES if has_branch() else [])
            + (LIVE_PATCHES if has_live() else [])
            + (NAV_PATCHES if has_nav() else []) + button_bar_patches(has_resume(), has_notes(), has_branch(), has_live()))


def patched(src: str) -> str:
    src = apply_patches(src, patches(), BASE)
    if has_resume() or has_live():
        src = ensure_imports(src, ("terminals",))
    return done_hold.apply(src, BASE)


def wiring() -> str:
    extra = addons.summary(CLONE)
    return "Resume 버튼 %s / Notes 버튼 %s / Branch 버튼 %s / Live 버튼 %s / ← → 아이콘 %s%s" % (
        "있음" if has_resume() else "없음(resume-all 미설치)", "있음" if has_notes() else "없음(claude-notes 미설치)",
        "있음" if has_branch() else "없음(claude-branch 미설치)", "있음" if has_live() else "없음(claude-live 미설치)", "맨 위 띠로" if has_nav() else "없음(nav-history 미설치)", " / " + extra if extra else "")


register(BASE, CLONE, patched)


def build() -> bool:
    return rebuild(BASE, CLONE, patched)


def plan() -> Plan:
    return clone_plan(FEATURE, BASE, CLONE, patched)


def refresh() -> None:
    """resume-all·claude-notes·claude-branch·claude-live 를 만들거나 지운 뒤 부른다 — my-tabs 가 이미 있으면 버튼만 다시 맞춘다(레이아웃은 안 건드림)."""
    if not os.path.exists(mod_js(CLONE)):
        return
    st = evaluate(safe_plan(FEATURE, plan))
    if st.state == HAND:  # resume-all 적용이 손으로 고친 my-tabs 를 몰래 덮지 않게
        print("!! my-tabs 는 손으로 고친 흔적이 있어 Resume 버튼을 안 맞춤 — 확인 뒤 install_tabs_agent_name.py --force")
        return
    if build():
        print("my-tabs 다시 만듦:", wiring())


def install() -> None:
    target = ensure_own_layout()
    changed = build()
    n = point_layout(target, BASE, CLONE)
    print("적용 완료: 레이아웃", target, "/ tabs → my-tabs 연결", n, "곳", "(코드 고침)" if changed else "(코드 변경 없음)", "/", wiring())


def remove() -> None:
    target = ensure_own_layout()
    print("되돌림:", point_layout(target, CLONE, BASE), "곳 (레이아웃 " + target + ")")


if __name__ == "__main__":
    run_cli(FEATURE, plan, install, remove)
