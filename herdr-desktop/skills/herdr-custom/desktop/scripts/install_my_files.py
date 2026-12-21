"""herdr 앱 오른쪽 Files 패널을 my-files 로 바꾼다 — 경로 입력 이동 + 클릭으로 열기 + 원격 파일 받기·자동 따라가기 + 우클릭 메뉴.

기본 files mod 는 읽기 전용(앱 시작 때 원본 복구)이라 my-files 로 복제해 고치고, 내 레이아웃의
오른쪽 패널(stack 'panel-body')의 files 칸이 my-files 를 쓰게 바꾼다. 칸 id 는 files 그대로라 상단 Files 버튼이 그 칸을 연다.
  python install_my_files.py            # 낡음·없음이면 적용, 최신이면 '변경 없음'
  python install_my_files.py --status   # 상태 한 줄(--json) / --dry-run 미리보기
  python install_my_files.py --remove   # 칸을 기본 files 로 되돌림 (my-files 폴더·받은 기록은 남김)

설치할 때마다 원본 mods/files/main.js 에서 다시 고쳐 덮어쓴다(patchlib). 우리가 끼우는 코드는
assets/my-files/helpers.js(맨 위 함수들)·methods.js(클래스 메서드)이고, 원본 문장을 짚는 곳은 아래 PATCHES 뿐이다.
설치 기록 없이 이미 있는 mods/my-files(손으로 만든 시험판)는 '손으로 고친 흔적'으로 멈춘다 — 확인 뒤 --force.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_title_sync import LAYOUTS, SHIPPED, ensure_own_layout, find_block, layout_path, load, save, target_layout  # noqa: E402
from patchlib import apply_patches, desired_clone, ensure_imports, mod_js, rebuild, register  # noqa: E402
from featurelib import Check, Plan, PatchError, Want, run_cli  # noqa: E402
import addons  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "files"
CLONE = FEATURE = "my-files"
STACK = "panel-body"  # 기본 레이아웃의 오른쪽 패널(Files·Changes) stack
NL = "\n"
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", CLONE)
HEAD = ("// [herdr-custom my-files] 기본 Files 복제본 + 경로 입력 이동 + 클릭으로 열기 + 원격 파일 받기·따라가기 + 우클릭 메뉴."
        " 원본에서 다시 만든다(desktop/scripts/install_my_files.py) — 손으로 고치지 않는다." + NL)
GPUI_BASE_IMPORT = re.compile(r'import \{([^}]*)\} from "gpui-base";')
HERDR_NAMES = ("shared", "setShared", "notify")  # checking 은 앱 0.1.16 부터라 이름으로 안 들여온다(herdrApi.checking)
GPUI_NAMES = ("InputState", "Input")
NAMESPACE = 'import * as herdrApi from "herdr";'
PLACEHOLDER = "경로 입력 후 Enter (예: ~/Downloads, /Users/me/project)"


def asset(name: str) -> str:
    with open(os.path.join(ASSETS, name), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


INIT_JS = NL.join([
    "  init(_props, cx) {",
    "    // [herdr-custom my-files] 받는 중·우클릭 메뉴·경로 입력·따라가기",
    "    this.mfBusy = new Set(); this.mfWorking = new Set(); this.mfMenu = null;",
    "    if (!mfChecking()) cx.timer.every(MF_FOLLOW_MS, cx => cx.spawn(async cx => { await mfFollowTick(); cx.notify(); }));",
    '    this.mfInput = InputState.new({ placeholder: "%s" });' % PLACEHOLDER,
    '    this.mfInput.on("submit", (_e, cx) => this.goTo(this.mfInput.value().trim(), cx));',
    "    this.saved = new Map();",
])

# 원본 files 문장(앱 0.1.2x, 사용자 PC 시험판 diff 기준) → 바꿀 문장. 이름 참조 mods/files/ → mods/my-files/ 는 rename_self 가 한다.
TITLE_WIN = '.child((bare ? div().font_medium() : div().font_semibold()).child("Files"))'
TITLE_MAC = '.child(div().font_semibold().child("Files"))'
JUMP_HOME_JS = (NL
                + '        .when(Boolean(location().jumped), el => el.child(div().id("files-home").cursor_pointer().text_size(11).text_color(t.muted).hover(s => s.text_color(t.foreground))' + NL
                + '          .on_click((_e, cx) => { mfJumpTo(null); this.refresh(cx); cx.notify(); }).child("⟲ 탭 폴더")))')

PATCHES = [
    # 지금 탭의 위치를 baseLocation 으로 두고, 그 위에 경로 이동을 덮는 location() 을 helpers.js 가 새로 만든다
    ("function location() {", "function baseLocation() {"),
    ("const key = () => JSON.stringify(location());", "@@HELPERS@@const key = () => JSON.stringify(location());"),
    ("  init(_props, cx) {" + NL + "    this.saved = new Map();", INIT_JS),
    ("  toggle(path, cx) {", "@@METHODS@@  toggle(path, cx) {"),
    # 줄마다: 원격 전체 경로·받은 기록·받는 중
    # [mac] macOS 0.1.21 판엔 under() 가 없고 경로를 바로 잇는다
    [("mark = this.marks[under(this.root, path)];" + NL,
      "mark = this.marks[under(this.root, path)];" + NL
      + "      const full = under(this.root, path), mfk = mfKey(this.on, full);" + NL
      + "      const got = !entry.dir && this.on && mfDownloads()[mfk], busy = this.mfBusy.has(mfk);" + NL),
     ("mark = this.marks[`${this.root}/${path}`];" + NL,
      "mark = this.marks[`${this.root}/${path}`];" + NL
      + "      const full = `${this.root}/${path}`, mfk = mfKey(this.on, full);" + NL
      + "      const got = !entry.dir && this.on && mfDownloads()[mfk], busy = this.mfBusy.has(mfk);" + NL)],
    # 클릭 = 열기·받기(원본은 글자 미리보기 → 우클릭 메뉴로), 우클릭 = 메뉴
    ("        .on_click((_e, cx) => entry.dir ? this.toggle(path, cx) : this.show(path, cx))",
     "        .on_click((_e, cx) => { this.mfMenu = null; if (entry.dir) this.toggle(path, cx); else this.mfClick(path, full, cx); })" + NL
     + '        .on_mouse_down("right", (_e, cx) => { this.mfMenu = this.mfMenu === path ? null : path; cx.notify(); })'),
    # 받는 중… / 받아 둔 표시(따라가기 켬 ⟳, 끔 ✓)
    (".child(div().flex_1().min_w(0).truncate().child(entry.name))",
     ".child(div().flex_1().min_w(0).truncate().child(entry.name))" + NL
     + '        .when(busy, el => el.child(div().text_size(10.5).text_color(t.dim).child("받는 중…")))' + NL
     + '        .when(Boolean(got) && !busy, el => el.child(div().text_size(11).text_color(t.ansi2).child(got.follow === false ? "✓" : "⟳")))'),
    ("      if (entry.dir && open) this.rows(path, depth + 1, out, t);",
     "      if (this.mfMenu === path) out.push(entry.dir ? this.dirMenuRow(path, full, t) : this.menuRow(path, full, t));" + NL
     + "      if (entry.dir && open) this.rows(path, depth + 1, out, t);"),
    # 머리: 옮긴 상태면 ⟲ 탭 폴더, 그 아래 경로 입력 칸
    # [mac] macOS 0.1.21 판 제목은 bare 갈래 없이 font_semibold 한 꼴
    [(TITLE_WIN, TITLE_WIN + JUMP_HOME_JS), (TITLE_MAC, TITLE_MAC + JUMP_HOME_JS)],
    ('      .when(!this.file, el => el.child(v_flex().id("files-tree")',
     '      .when(!this.file, el => el.child(h_flex().id("files-path").h(30).flex_none().mx(8).mt(6).px(8).items_center().rounded(7).border_1().border_color(t.border).bg(t.input ?? t.background)' + NL
     + "        .child(Input.new(this.mfInput).flex_1().h_full().text_size(12).text_color(t.foreground))))" + NL
     + '      .when(!this.file, el => el.child(v_flex().id("files-tree")'),
]


def ensure_gpui_imports(src: str, needed) -> str:
    m = GPUI_BASE_IMPORT.search(src)
    if not m:
        raise PatchError('"gpui-base" import 줄을 못 찾음(기본 files mod 가 바뀐 듯)')
    names = [n.strip() for n in m.group(1).split(",") if n.strip()]
    missing = [n for n in needed if n not in names]
    if not missing:
        return src
    return src[:m.start(1)] + " " + ", ".join(names + missing) + " " + src[m.end(1):]


def build(src: str) -> str:
    src = apply_patches(src, PATCHES, BASE)
    src = src.replace("@@HELPERS@@", asset("helpers.js")).replace("@@METHODS@@", asset("methods.js"))
    src = ensure_gpui_imports(ensure_imports(src, HERDR_NAMES), GPUI_NAMES)
    m = re.search(r'import \{[^}]*\} from "herdr";\n', src)
    src = src[:m.end()] + NAMESPACE + NL + src[m.end():]
    return HEAD + src


register(BASE, CLONE, build)


# ---- 레이아웃: 오른쪽 패널의 files 칸 ----

def panel_slot(layout):
    """오른쪽 패널 stack 안의 Files 칸(content.mod 가 files 또는 my-files). (칸, 까닭) — 못 찾으면 칸은 None."""
    lst, i = find_block(layout, STACK)
    children = lst[i].get("children") if lst is not None else None
    if not isinstance(children, list):
        return None, "오른쪽 패널(stack '%s')이 없음 — 기본 레이아웃을 복제한 것이 아니면 손으로 칸을 넣어야 함" % STACK
    slots = [c for c in children if isinstance(c, dict) and (c.get("content") or {}).get("mod") in (BASE, CLONE)]
    if len(slots) != 1:
        return None, "오른쪽 패널(stack '%s')에 Files 칸이 %d개 — 하나여야 바꿀 수 있음" % (STACK, len(slots))
    return slots[0], ""


def layout_check(target: str) -> Check:
    if not os.path.exists(layout_path(target)):
        return Check("레이아웃 %s 없음" % target, False, "레이아웃 %s 만들고 오른쪽 패널 Files 칸 → my-files" % target)
    slot, why = panel_slot(load(target))
    if slot is None:
        return Check(why, False, "멈춤: " + why)
    return Check("레이아웃 %s 오른쪽 패널이 기본 files 를 씀" % target, slot["content"]["mod"] == CLONE,
                 "레이아웃 %s: 오른쪽 패널 Files 칸 files → my-files" % target)


def plan() -> Plan:
    pointed = layout_check(target_layout())
    return Plan(FEATURE, files=(Want(mod_js(CLONE), desired_clone(BASE, CLONE, build)),), checks=(pointed,),
                present=os.path.exists(mod_js(CLONE)) and pointed.ok, unrecorded_is_hand=True)


def install() -> None:
    target = ensure_own_layout()
    layout = load(target)
    slot, why = panel_slot(layout)
    if slot is None:  # 복제본을 만들기 전에 멈춘다
        sys.exit(why)
    changed = rebuild(BASE, CLONE, build)
    if slot["content"]["mod"] != CLONE:
        slot["content"]["mod"] = CLONE
        save(target, layout)
    note = addons.summary(CLONE)
    print("적용 완료: 레이아웃", target, "/ 오른쪽 패널 files → my-files", "(코드 고침)" if changed else "(코드 변경 없음)", *(["/", note] if note else []))


def remove() -> None:
    for fname in sorted(os.listdir(LAYOUTS)) if os.path.isdir(LAYOUTS) else []:
        name, ext = os.path.splitext(fname)
        if ext != ".json" or name in SHIPPED or name.endswith("-edited"):
            continue
        layout = load(name)
        slot, _why = panel_slot(layout)
        if slot is not None and slot["content"]["mod"] == CLONE:
            slot["content"]["mod"] = BASE
            save(name, layout)
            print("되돌림: 레이아웃 %s 오른쪽 패널 my-files → files" % name)
    print("mods/my-files 폴더와 받은 기록(shared my-files.downloads)은 남겨 둠")


if __name__ == "__main__":
    run_cli(FEATURE, plan, install, remove)
