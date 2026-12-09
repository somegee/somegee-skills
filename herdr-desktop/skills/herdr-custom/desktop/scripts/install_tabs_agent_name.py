"""herdr 앱 상단 탭 바: 아무도 이름 안 붙인 에이전트 탭을 번호(1, 2…) 대신 프로그램 이름(「Claude Code」 등)으로 보인다.

탭 이름 자체는 바꾸지 않고(표시만), 이름 붙인 탭·일반 셸 탭은 그대로 둔다.
/rename 하면 title-sync 가 탭 이름을 바꾸므로 그때부터는 그 이름이 보인다.

기본 tabs mod 는 읽기 전용이라 my-tabs 로 복제해 고치고, 내 레이아웃이 my-tabs 를 쓰게 바꾼다.
  python install_tabs_agent_name.py            # 낡음·없음이면 적용, 최신이면 '변경 없음'
  python install_tabs_agent_name.py --status   # 상태 한 줄(--json) / --dry-run 미리보기
  python install_tabs_agent_name.py --remove   # 기본 tabs 로 되돌림 (my-tabs 폴더는 남김)
설치할 때마다 원본 mods/tabs/main.js 에서 다시 고쳐 덮어쓴다(patchlib).
resume-all(install_resume_all.py 가 깖)이 있으면 우상단 Files 왼쪽에 Resume 버튼을 넣는다 — 없는데 가리키면 버튼이 아무것도 안 하므로 있을 때만.
claude-notes·claude-branch 도 같은 식으로 Notes·Branch 버튼(그 mod 가 있을 때만). nav-history 가 있으면 맨 왼쪽에 ← → 아이콘.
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
    '    && RESUME_SESSION_RE.test(t.labels?.["claude.session"] ?? "") && RESUME_PROJECT_RE.test(t.labels?.["claude.project"] ?? "")',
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


NAV_MOD = "nav-history"
# 상단 탭 바 맨 왼쪽 ← → 아이콘(슬랙처럼) → nav-history 의 menu-back / menu-forward(설정 'keys' 와 상관없이 늘 되는 명령).
# 그 명령은 mod 가 켜져 있어야 먹는다(꺼져 있으면 앱이 '모르는 명령' 알림) → 안 켜졌으면 아이콘이 먼저 켠다(0.20.1).
# 켜기 = 그 mod 를 역할(props.role) 없이 창으로 연다 — 팔레트 'Nav history: start' 와 같은 'start' 역할이라
# off 표시를 지우고 2px 추적 창을 띄운 뒤 스스로 닫히고 'Nav history on' 알림을 낸다. mod.open 은 안 쓴다(바깥 칸 전례).
# 켜졌는지는 그 mod 의 기록 파일로 가른다(mod 명령 목록은 commands() 에 안 나옴): history.json 이 있고 off 가 없으면 켜짐.
NAV_DATA = "data/" + NAV_MOD
NAV_START_SIZE = 2  # 원본 SIZE — 1 이하면 앱이 창 비율로 읽는다
NAV_JS = NL.join([
    "// [herdr-custom nav-history] ← → 아이콘: nav-history 가 안 켜졌으면(설치 직후·Nav history: stop 뒤) 먼저 켠다.",
    "const NAV_START_WAIT_MS = 5000; // 막 켠 뒤 기록 파일이 생기기 전에 또 누르면 다시 켜지 않는다",
    "let navStartedAt = 0;",
    "async function navFileExists(path) {",
    "  try { return (await readTextFile(path)) !== null; } catch { return false; }",
    "}",
    "function navClick(dir, cx) {",
    "  cx.spawn(async () => {",
    r'    const base = `${appHome().replace(/[\\/]+$/, "")}/%s`;' % NAV_DATA,
    '    if (await navFileExists(`${base}/history.json`) && !(await navFileExists(`${base}/off`))) { run(`%s.menu-${dir}`); return; }' % NAV_MOD,
    "    if (Date.now() - navStartedAt < NAV_START_WAIT_MS) return;",
    "    navStartedAt = Date.now();",
    '    openOverlay({ mod: "%s", kind: "window", frame: "none", width: %d, height: %d, at: { x: 0, y: 0 } });' % (NAV_MOD, NAV_START_SIZE, NAV_START_SIZE),
    "  });",
    "}",
    "",
])
NAV_ANCHOR = '      .child(h_flex().id("tab-scroll").flex_1().min_w(0)'
NAV_PATCHES = [
    ("export default class Tabs extends View {", NAV_JS + "export default class Tabs extends View {"),
    (NAV_ANCHOR, NL.join([
        '      // [herdr-custom nav-history] 슬랙처럼 ← → : 방금 보던 세션으로 뒤로·앞으로',
        '      .child(button("nav-back", "←", (_e, cx) => navClick("back", cx)))',
        '      .child(button("nav-forward", "→", (_e, cx) => navClick("forward", cx)))',
        NAV_ANCHOR])),
]
NAV_IMPORTS = ("openOverlay", "readTextFile", "appHome", "run")


TOWER_MOD = "tower"
# 우상단 Files 왼쪽 맨 앞 Tower 버튼 → tower 팝업(칸반 현황판 + 지휘 채팅). 확인 필요(권한 질문) 세션이 있으면 빨간 숫자.
TOWER_JS = NL.join([
    "// [herdr-custom tower] 권한 질문을 기다리는 에이전트 수 — Tower 버튼의 빨간 숫자.",
    "function towerBlockedCount() {",
    '  return terminals().filter((t) => t.state === "live" && (typeof t.status === "object" ? t.status?.state : t.status) === "blocked").length;',
    "}",
    "",
])
TOWER_BUTTON = NL.join([
    "      // [herdr-custom tower] 한곳에서 지시하고 현황판으로 보기",
    '      .child(h_flex().id("tower").h(26).px(8).gap(5).flex_none().items_center().rounded(6)',
    '        .text_size(12).bg(t.chrome).text_color(t.muted).hover(s => s.bg(t.hover)).on_mouse_down("left", stop)',
    '        .on_click(() => openOverlay({ mod: "%s", kind: "dialog", width: 0.92, height: 0.88, frame: "none" }))' % TOWER_MOD,
    '        .child(svg("mods/%s/tower.svg").size(14)).child("Tower")' % TOWER_MOD,
    '        .when(towerBlockedCount() > 0, el => el.child(div().px(5).h(16).rounded(8).bg(t.blocked).text_color("#ffffff")',
    "          .text_size(10.5).font_semibold().child(String(towerBlockedCount())))))",
])
TOWER_PATCHES = [
    ("export default class Tabs extends View {", TOWER_JS + "export default class Tabs extends View {"),
    (FILES_BUTTON, TOWER_BUTTON + NL + FILES_BUTTON),
]


def has_nav() -> bool:
    return os.path.exists(mod_js(NAV_MOD))


def has_tower() -> bool:
    return os.path.exists(mod_js(TOWER_MOD))


def has_branch() -> bool:
    return os.path.exists(mod_js(BRANCH_MOD))


def has_notes() -> bool:
    return os.path.exists(mod_js(NOTES_MOD))


def has_resume() -> bool:
    # rename_self 는 "mods/tabs/" 만 바꾸므로 "mods/resume-all/…" 경로는 그대로 남는다
    return os.path.exists(mod_js(RESUME_MOD))


def patches() -> list:
    return (PATCHES + (TOWER_PATCHES if has_tower() else []) + (RESUME_PATCHES if has_resume() else [])
            + (NOTES_PATCHES if has_notes() else []) + (BRANCH_PATCHES if has_branch() else [])
            + (NAV_PATCHES if has_nav() else []))


def patched(src: str) -> str:
    src = apply_patches(src, patches(), BASE)
    if has_resume() or has_tower():
        src = ensure_imports(src, ("terminals",))
    if has_nav():
        src = ensure_imports(src, NAV_IMPORTS)
    return done_hold.apply(src, BASE)


def wiring() -> str:
    extra = addons.summary(CLONE)
    return "Tower 버튼 %s / Resume 버튼 %s / Notes 버튼 %s / Branch 버튼 %s / ← → 아이콘 %s%s" % (
        "있음" if has_tower() else "없음(tower 미설치)", "있음" if has_resume() else "없음(resume-all 미설치)", "있음" if has_notes() else "없음(claude-notes 미설치)",
        "있음" if has_branch() else "없음(claude-branch 미설치)", "있음" if has_nav() else "없음(nav-history 미설치)", " / " + extra if extra else "")


register(BASE, CLONE, patched)


def build() -> bool:
    return rebuild(BASE, CLONE, patched)


def plan() -> Plan:
    return clone_plan(FEATURE, BASE, CLONE, patched)


def refresh() -> None:
    """tower·resume-all·claude-notes·claude-branch 를 만들거나 지운 뒤 부른다 — my-tabs 가 이미 있으면 버튼만 다시 맞춘다(레이아웃은 안 건드림)."""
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
