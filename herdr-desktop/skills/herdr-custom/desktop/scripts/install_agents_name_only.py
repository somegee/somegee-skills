"""herdr 앱 왼쪽 Agents 목록을 고친다.
- '공간이름 · 세션명' 대신 세션명만 보이게 한다.
- 상세 카드의 상태 줄에서 「끝남으로 표시」(읽지 않음으로 되돌리기, mark_done.py).
- 줄마다 공간 색 칩·터미널 주소, 하루 넘게 쉰 세션은 흐리게, 칸 높이는 내용만큼만(row_info.py).
- 사이드바 세 칸 스위치(공간·상태·최근): Spaces·Agents 를 한 칸(stack)으로 합치고 위에 스위치 mod(sidebar_switch.py, 0.23.0).
  --remove 하면 스위치 칸을 빼고 Spaces·Agents 를 다시 위아래 두 칸으로.

기본 agents mod 는 읽기 전용(앱 시작 때 원본 복구)이라 my-agents 로 복제해 고치고,
내 레이아웃이 my-agents 를 쓰게 바꾼다.
  python install_agents_name_only.py            # 낡음·없음이면 적용, 최신이면 '변경 없음'
  python install_agents_name_only.py --status   # 상태 한 줄(--json) / --dry-run 미리보기
  python install_agents_name_only.py --remove   # 기본 agents 로 되돌림 (my-agents 폴더는 남김)

설치할 때마다 원본 mods/agents/main.js 에서 다시 고쳐 덮어쓴다(patchlib). 기본 mod 가 업데이트돼
고칠 문장을 못 찾으면 멈춘다 → 원본을 보고 PATCHES 를 맞춘다.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_title_sync import APP_HOME, app_exe, asset_wants, children_lists, copy_assets, ensure_own_layout, layout_path, load, save, target_layout  # noqa: E402
import shutil  # noqa: E402
import done_hold  # noqa: E402
import mark_done  # noqa: E402
import row_info  # noqa: E402
import sidebar_switch  # noqa: E402
from patchlib import apply_patches, desired_clone, mod_js, rebuild, register  # noqa: E402
import addons  # noqa: E402
from featurelib import KEYS, Check, Plan, Want, run_cli, write_json_if_changed  # noqa: E402
import platforms  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "agents"
CLONE = FEATURE = "my-agents"
NL = "\n"

PATCHES = [
    # 정렬이 Priority 이거나 고정(pin)한 줄은 공간이름을 앞에 붙인다 → 늘 세션명만
    ("const name = full ? a.space_name || label(a) : more ??", "const name = more ??"),
    # 그 뒤에 붙던 "· 세션명" 꼬리는 끈다
    (".when(full && Boolean(more), el =>", ".when(false, el =>"),
    ("      const full = byPriority || isPinned;" + NL,
     "      const full = byPriority || isPinned;" + NL
     + "      const stale = isStale(a, when, now); // 하루 넘게 쉰 세션(row_info.py)" + NL),
    (".child(div().min_w(0).max_w(full && more ? 120 : 200).truncate().text_color(idle ? t.muted : t.foreground).child(name))",
     ".child(v_flex().flex_1().min_w(0).child(div().min_w(0).truncate().text_color(stale ? t.dim : idle ? t.muted : t.foreground).child(name)))"),
]


def point_layout(name: str, frm: str, to: str) -> int:
    layout = load(name)
    n = 0
    for lst in children_lists(layout):
        for child in lst:
            content = child.get("content") if isinstance(child, dict) else None
            if isinstance(content, dict) and content.get("mod") == frm:
                content["mod"] = to
                n += 1
    if n:
        save(name, layout)
    return n


def count_mods(name: str, mod: str) -> int:
    return sum(1 for lst in children_lists(load(name)) for c in lst
               if isinstance(c, dict) and (c.get("content") or {}).get("mod") == mod)


def points_check(target: str, base: str, clone: str) -> Check:
    """내 레이아웃이 기본 mod 대신 복제본을 쓰는지."""
    if not os.path.exists(layout_path(target)):
        return Check("레이아웃 %s 없음" % target, False, "레이아웃 %s 만들고 %s → %s" % (target, base, clone))
    n_base, n_clone = count_mods(target, base), count_mods(target, clone)
    return Check("레이아웃 %s 이 %s 를 씀" % (target, base), n_base == 0 and n_clone > 0,
                 "레이아웃 %s: %s 칸 → %s" % (target, base, clone))


def clone_plan(feature: str, base: str, clone: str, build) -> Plan:
    """my-agents·my-tabs·my-spaces 공용: 복제본 내용 + 레이아웃 연결. 레이아웃이 원본을 쓰면 '없음'."""
    pointed = points_check(target_layout(), base, clone)
    return Plan(feature, files=(Want(mod_js(clone), desired_clone(base, clone, build)),), checks=(pointed,),
                present=os.path.exists(mod_js(clone)) and pointed.ok)


SWITCH_FILES = ("main.js", "mod.json")
SWITCH_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", sidebar_switch.MOD)
SWITCH_DIR = os.path.join(APP_HOME, "mods", sidebar_switch.MOD)


def switch_check(target: str) -> Check:
    if not os.path.exists(layout_path(target)):
        return Check("레이아웃 %s 없음" % target, False, "레이아웃 %s 만들고 세 칸 스위치 넣기" % target)
    return Check("레이아웃 %s 에 세 칸 스위치 없음" % target, sidebar_switch.layout_ok(load(target)),
                 "레이아웃 %s: Spaces·Agents 를 한 칸(stack)으로 + 위에 세 칸 스위치(%dpx)" % (target, sidebar_switch.SWITCH_PX))


# 세 칸 스위치·세션 이동 키 — 플랫폼마다 다르다(0.35.0). 다른 동작에 손으로 걸어 둔 키는 건드리지 않는다.
# (키, 우리 동작, 앱 기본 — None 이면 '키가 없는 것'이 기본이라 되돌릴 때 지운다)
# - Windows: Alt+←/→ = 칸 왼쪽·오른쪽(0.32.0). 앱 기본은 pane.go:left/right(패널 이동은 Alt+H/L 로 남음).
#   세션 이동 Alt+↑/↓ 는 앱 기본(agent.prev/next)이라 걸 것 없음.
# - macOS(사용자 결정 2026-12-21): Ctrl+Cmd+←/→ = 칸, Ctrl+Cmd+↑/↓ = 세션 이동. Alt(⌥)+← / → 는 macOS 앱 기본 keys.json 의
#   terminal 묶음(단어 이동 send)이 global 보다 먼저 먹고, 한글 자판에선 Option 이 Alt 로 안 잡힐 수 있어 거의 안 먹었다.
SWITCH_PREV, SWITCH_NEXT = sidebar_switch.MOD + ".prev", sidebar_switch.MOD + ".next"
SWITCH_KEYS_BY_PLATFORM = {
    platforms.WINDOWS: (("alt-left", SWITCH_PREV, "pane.go:left"), ("alt-right", SWITCH_NEXT, "pane.go:right")),
    platforms.MACOS: (("ctrl-cmd-left", SWITCH_PREV, None), ("ctrl-cmd-right", SWITCH_NEXT, None),
                      ("ctrl-cmd-up", "agent.prev", None), ("ctrl-cmd-down", "agent.next", None)),
}
# 이 플랫폼에선 걸면 안 되는 예전 키 — 값이 우리 동작일 때만 지운다(0.34.0 이 macOS 에도 Alt+←/→ 를 걸었다)
LEGACY_KEYS_BY_PLATFORM = {
    platforms.WINDOWS: (),
    platforms.MACOS: (("alt-left", SWITCH_PREV), ("alt-right", SWITCH_NEXT)),
}
KEYS_BACKUP = KEYS + ".bak-sidebarkeys"


def switch_keys() -> tuple:
    return SWITCH_KEYS_BY_PLATFORM.get(platforms.current(), SWITCH_KEYS_BY_PLATFORM[platforms.MACOS])


def keys_label() -> str:
    return "Alt+←/→" if platforms.is_windows() else "Ctrl+Cmd+←/→·↑/↓"


def read_keys() -> dict:
    try:
        with open(KEYS, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def keyed(keys: dict, on: bool) -> dict:
    """이 플랫폼 키를 우리 동작으로(on) 또는 앱 기본으로 되돌린 새 keys. 우리 값·앱 기본·비어 있음만 바꾼다.
    예전 판이 이 플랫폼에 잘못 건 키(LEGACY)는 켜든 끄든 걷어낸다."""
    glob = dict(keys.get("global") or {})
    for key, ours, default in switch_keys():
        if glob.get(key) not in (None, ours, default):
            continue
        value = ours if on else default
        if value is None:
            glob.pop(key, None)
        else:
            glob[key] = value
    for key, ours in LEGACY_KEYS_BY_PLATFORM.get(platforms.current(), ()):
        if glob.get(key) == ours:
            del glob[key]
    return {**keys, "global": glob}


def keys_ok(keys: dict) -> bool:
    return keyed(keys, True) == keys


def keys_check() -> Check:
    keys = read_keys()
    return Check("keys.json %s 가 세 칸 스위치·세션 이동이 아님" % keys_label(), keys_ok(keys),
                 "keys.json %s = 공간·상태·최근 칸 왼쪽·오른쪽(sidebar-switch.prev/next)%s"
                 % (keys_label(), "" if platforms.is_windows() else " · 세션 위·아래(agent.prev/next), 예전 Alt+←/→ 걷어냄"))


def set_keys(on: bool) -> None:
    keys = read_keys()
    new = keyed(keys, on)
    if not keys or new == keys:
        return
    if not os.path.exists(KEYS_BACKUP):
        shutil.copy2(KEYS, KEYS_BACKUP)
    write_json_if_changed(KEYS, new)
    print("keys.json: %s =" % keys_label(), "세 칸 스위치·세션 이동" if on else "앱 기본으로 되돌림")


def plan() -> Plan:
    base = clone_plan(FEATURE, BASE, CLONE, build)
    if base.error:
        return base
    return Plan(FEATURE, files=base.files + asset_wants(SWITCH_SRC, SWITCH_DIR, SWITCH_FILES),
                checks=base.checks + (switch_check(target_layout()), keys_check()), present=base.present)


def place_switch(target: str) -> None:
    layout = load(target)
    new = sidebar_switch.placed(layout)
    if new == layout and not sidebar_switch.layout_ok(layout):
        print("  ※ 레이아웃 %s 에서 Spaces·Agents 칸을 나란히 못 찾아 세 칸 스위치를 못 넣음" % target)
    elif new != layout:
        save(target, new)
        print("레이아웃 %s: Spaces·Agents → 세 칸 스위치 + 한 칸" % target)


def build(src: str) -> str:
    src = row_info.apply_agents(apply_patches(src, PATCHES, BASE), BASE)
    src = done_hold.apply(mark_done.apply(src, BASE), BASE)
    return sidebar_switch.apply_agents(src, BASE)


register(BASE, CLONE, build)


def install() -> None:
    target = ensure_own_layout()
    changed = rebuild(BASE, CLONE, build)
    n = point_layout(target, BASE, CLONE)
    copy_assets(SWITCH_SRC, SWITCH_DIR, SWITCH_FILES)
    place_switch(target)
    set_keys(True)
    note = addons.summary(CLONE)
    extra = ["/", note] if note else []
    print("적용 완료: 레이아웃", target, "/ agents → my-agents 연결", n, "곳", "(코드 고침)" if changed else "(코드 변경 없음)", *extra)


RESIZE_TIMEOUT = 10  # 앱에 칸 크기 명령을 보내고 기다리는 시간(초)


def clone_blocks(name: str, mod: str) -> list:
    """레이아웃에서 이 mod 를 담은 칸 id 들."""
    return [c["id"] for lst in children_lists(load(name)) for c in lst
            if isinstance(c, dict) and (c.get("content") or {}).get("mod") == mod and c.get("id")]


def unfit(blocks: list) -> bool:
    """높이 맞춤(row_info)이 남긴 칸 높이(px)를 푼다 — 기본 agents 는 높이를 안 맞춰서 그대로 두면 굳은 채 남는다."""
    ok = True
    for block in blocks:
        try:
            r = subprocess.run([app_exe(), "do", "layout.resize", json.dumps({"id": block, "weight": 1})],
                               capture_output=True, timeout=RESIZE_TIMEOUT)
            ok = ok and r.returncode == 0
        except (OSError, subprocess.SubprocessError, SystemExit):  # app_exe 는 못 찾으면 SystemExit
            ok = False
    return ok


def remove() -> None:
    target = ensure_own_layout()
    layout = load(target)
    unswitched = sidebar_switch.removed(layout)
    if unswitched != layout:
        save(target, unswitched)
        print("레이아웃 %s: 세 칸 스위치 뺌(Spaces·Agents 다시 두 칸)" % target)
    if os.path.exists(SWITCH_DIR):
        shutil.rmtree(SWITCH_DIR, ignore_errors=True)
    set_keys(False)
    blocks = clone_blocks(target, CLONE)
    print("되돌림:", point_layout(target, CLONE, BASE), "곳 (레이아웃 " + target + ")")
    # my-agents 가 내려간 뒤에 푼다(먼저 풀면 아직 도는 mod 가 다시 맞춘다)
    if blocks and not unfit(blocks):
        print("  ※ Agents 칸 높이를 못 풀었습니다(앱이 꺼져 있거나 그 레이아웃이 지금 화면이 아님) — 앱에서 Spaces·Agents 사이 선을 끌어 맞추세요.")


if __name__ == "__main__":
    run_cli(FEATURE, plan, install, remove)
