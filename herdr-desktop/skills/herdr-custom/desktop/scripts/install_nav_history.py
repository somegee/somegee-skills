"""herdr 앱에 nav-history mod 를 설치한다 — 마우스 뒤로·앞으로 옆 버튼과 맨 위 띠 왼쪽 ← → 아이콘으로 방금 보던 세션으로 이동.

원본: dawidope/herdr-nav-history 0.2.0 (MIT) — assets/nav-history/ 는 UPSTREAM.json 에 적은 commit 의 원본 그대로다(고치지 않음).
mod 는 레이아웃 칸이 없고(place: none) 켜면 왼쪽 위에 2px 짜리 창으로 스스로 떠서 마우스 옆 버튼을 듣는다.
**키는 걸지 않는다**(사용자 결정 2026-12-09: Alt+Shift+←/→ 가 안 먹고 mod 가 안 켜졌을 때 '모르는 명령' 알림만 떴다). 예전 판(0.19.x)이 건 키는 설치·제거 때 걷어낸다.
← → 아이콘은 레이아웃 맨 위 띠(우리 mod top-bar, assets/top-bar)에 있다(0.21.0~ — 그 전엔 상단 탭 줄 안).
띠가 시스템 제목 표시줄을 끄고(titlebar none) 창 버튼도 그린다 → 탭 줄(my-tabs)의 창 버튼은 끈다(NAV_PATCHES).
레이아웃 손보기는 top_bar.py. 설치·제거 뒤 my-tabs 를 다시 맞춘다(refresh).

  python install_nav_history.py            # 낡음·없음이면 설치, 최신이면 '변경 없음'
  python install_nav_history.py --status   # 상태 한 줄(--json) / --dry-run 미리보기
  python install_nav_history.py --remove   # 켜 둔 창을 끄고 mod 폴더·맨 위 띠를 지운다 (기록 data/nav-history 는 남김)
앱 0.1.16 이상이 필요하다(mod 가 `checking` 을 쓴다).
설치만으로는 안 켜진다. 상단 ← → 아이콘을 처음 누르면 아이콘이 켜 준다(팔레트 'Nav history: start' 와 같은 길, 0.20.1~) —
그 뒤로는 앱을 켤 때마다 저절로 켜진다. 'Nav history: stop' 으로 끈 뒤에도 아이콘을 누르면 다시 켜진다.
`herdr-app do mod.open` 으로 켜지 않는다(claude-notes 에서 레이아웃 바깥에 칸이 생긴 적이 있음).
상태 줄 괄호에 켜짐·아직 안 켬·꺼 둠을 보인다(data/nav-history 의 history.json·off 로 가름).
"""
import functools
import io
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_title_sync import (  # noqa: E402
    APP_HOME, LAYOUTS, SHIPPED, app_exe, asset_wants, copy_assets, ensure_own_layout, layout_path, load, own_layout_check,
    save, target_layout,
)
import top_bar  # noqa: E402
import install_tabs_agent_name  # noqa: E402
from featurelib import KEYS, Check, Plan, read_bytes, run_cli, write_json_if_changed  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FEATURE = MOD = "nav-history"
FILES = ("main.js", "history.js", "mod.json", "LICENSE")
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", MOD)
MOD_DIR = os.path.join(APP_HOME, "mods", MOD)
BAR_FILES = ("main.js", "mod.json")
BAR_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", top_bar.MOD)
BAR_DIR = os.path.join(APP_HOME, "mods", top_bar.MOD)
BACKUP = KEYS + ".bak-navhistory"
MIN_APP = (0, 1, 16)  # mod 가 `checking` 을 이름으로 import 한다 — 없는 앱에선 mod 가 아예 안 뜬다
APP_CALL_TIMEOUT_SECONDS = 10
VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")
DATA_DIR = os.path.join(APP_HOME, "data", MOD)  # 원본이 기록(history.json)·끔 표시(off)를 두는 곳
NOT_STARTED = "아직 안 켬 — 상단 ← 아이콘을 한 번 누르면 켜짐"
STOPPED = "꺼 둠(Nav history: stop) — 상단 ← 아이콘을 누르면 다시 켜짐"


def is_mac() -> bool:
    """HERDR_CUSTOM_PLATFORM=darwin 은 맥 키를 미리 보거나 시험할 때만 쓴다."""
    return os.environ.get("HERDR_CUSTOM_PLATFORM", sys.platform) == "darwin"


def keys_source() -> str:
    return os.path.join(SRC, "keys.macos.json" if is_mac() else "keys.json")


def read_wanted(path: str) -> list:
    with io.open(path, encoding="utf-8") as f:
        data = json.load(f)
    return [(group, key, action) for group, keys in data.items() for key, action in keys.items()]


def wanted_keys(every_platform: bool = False) -> list:
    """원본이 권하는 키 — [(묶음, 키, 동작)]. 파일은 원본 그대로라 키를 바꾸고 싶으면 keys.json 에서 고친다.
    every_platform 은 제거용: 윈도우·맥 어느 쪽으로 깔았든 우리가 건 키를 다 찾는다."""
    if not every_platform:
        return read_wanted(keys_source())
    both = read_wanted(os.path.join(SRC, "keys.json")) + read_wanted(os.path.join(SRC, "keys.macos.json"))
    return list(dict.fromkeys(both))


def load_keys():
    """지금 keys.json. 앱이 아직 한 번도 안 켜져 파일이 없으면 None — 새로 만들면 앱 기본 키가 사라진다.
    파일은 있는데 읽을 수 없으면 멈춘다(없다고 보고 덮으면 사람이 쓴 키를 잃는다)."""
    try:
        with io.open(KEYS, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        sys.exit("keys.json 을 읽을 수 없음(%s) — 고친 뒤 다시 실행" % e)
    if not isinstance(data, dict):
        sys.exit("keys.json 이 JSON 객체가 아님 — 고친 뒤 다시 실행")
    return data


def group_of(keys, group: str):
    """묶음(global 등)의 키 표. 없으면 빈 표, 표가 아니면 None(손대지 않는다)."""
    value = (keys or {}).get(group, {})
    return value if isinstance(value, dict) else None


def current(keys, group: str, key: str):
    return (group_of(keys, group) or {}).get(key)


@functools.lru_cache(maxsize=1)
def app_version():
    """앱 버전 (major, minor, patch). 못 알아내면 None — 그때는 막지 않는다."""
    try:
        r = subprocess.run([app_exe(), "--version"], capture_output=True, timeout=APP_CALL_TIMEOUT_SECONDS)
    except (OSError, SystemExit, subprocess.SubprocessError):
        return None
    m = VERSION_RE.search((r.stdout + r.stderr).decode("utf-8", "replace"))  # 앱 판마다 어느 쪽으로 찍는지 다를 수 있다
    return tuple(int(n) for n in m.groups()) if m else None


def leftover_keys() -> list:
    """예전 판이 건 키 — 값이 우리 동작과 같은 것만([(묶음, 키)]). 사람이 다른 동작에 건 키는 아니다."""
    keys = load_keys()
    return [(g, k) for g, k, action in wanted_keys(every_platform=True) if current(keys, g, k) == action]


def key_checks() -> tuple:
    left = leftover_keys()
    if not left:
        return (Check("키 없음", True),)
    names = ", ".join(k for _g, k in left)
    return (Check("예전에 건 키가 남음(%s)" % names, False, "keys.json 에서 걷어냄: " + names),)


def run_state() -> str:
    """켜짐·아직 안 켬·꺼 둠 — 원본은 켜면 기록 파일을 쓰고, stop 하면 off 를 남긴다(start 가 지움).
    기록 파일로만 가르므로 앱이 지금 켜져 있는지는 모른다(앱을 다시 켜면 추적 창도 저절로 다시 뜬다)."""
    if os.path.exists(os.path.join(DATA_DIR, "off")):
        return STOPPED
    if not os.path.exists(os.path.join(DATA_DIR, "history.json")):
        return NOT_STARTED
    return "켜짐"


def bar_check(target: str) -> Check:
    if not os.path.exists(layout_path(target)):
        return Check("레이아웃 %s 없음" % target, False, "레이아웃 %s 만들고 맨 위 띠 넣기" % target)
    return Check("레이아웃 %s 에 맨 위 띠 없음(또는 중복·시스템 제목 표시줄 켜짐)" % target, top_bar.layout_ok(load(target)),
                 "레이아웃 %s: 맨 위에 ← → 띠(%dpx) + 시스템 제목 표시줄 끔" % (target, top_bar.BAR_PX))


def plan() -> Plan:
    version = app_version()
    if version is not None and version < MIN_APP:
        return Plan(FEATURE, error="앱 %s 이상이 필요함(지금 %s)" % (".".join(map(str, MIN_APP)), ".".join(map(str, version))))
    return Plan(FEATURE, files=asset_wants(SRC, MOD_DIR, FILES) + asset_wants(BAR_SRC, BAR_DIR, BAR_FILES),
                checks=key_checks() + (own_layout_check(), bar_check(target_layout())),
                present=os.path.exists(os.path.join(MOD_DIR, "main.js")), note=run_state())


def drop_our_keys() -> None:
    """예전 판이 건 키(값이 우리 동작과 같은 것)만 뺀다. 다른 동작에 걸린 키는 안 건드린다."""
    left = leftover_keys()
    if not left:
        return
    keys = load_keys()
    for group, key in left:
        del keys[group][key]
    if not os.path.exists(BACKUP):
        shutil.copy2(KEYS, BACKUP)
    write_json_if_changed(KEYS, keys)
    print("keys.json 에서 예전에 건 키를 뺌:", ", ".join(k for _g, k in left))


def place_bar() -> None:
    target = ensure_own_layout()
    layout = load(target)
    new = top_bar.placed(layout)
    if new != layout:
        save(target, new)
        print("레이아웃 %s: 맨 위에 ← → 띠 넣음(시스템 제목 표시줄 끔)" % target)


def drop_bar() -> None:
    for fname in sorted(os.listdir(LAYOUTS)) if os.path.isdir(LAYOUTS) else []:
        name, ext = os.path.splitext(fname)
        if ext != ".json" or name in SHIPPED:
            continue
        layout = load(name)
        new = top_bar.removed(layout)
        if new != layout:
            save(name, new)
            print("레이아웃 %s: 맨 위 띠 뺌(제목 표시줄 설정 되돌림)" % name)


def install() -> None:
    changed = copy_assets(SRC, MOD_DIR, FILES) + copy_assets(BAR_SRC, BAR_DIR, BAR_FILES)
    print("mod 파일:", ", ".join(changed) + " 바꿈" if changed else "그대로")
    drop_our_keys()
    place_bar()
    install_tabs_agent_name.refresh()  # my-tabs 가 있으면 탭 줄 창 버튼을 끈다(없으면 my-tabs 설치 때)
    state = run_state()
    if state != "켜짐":
        print("nav-history:", state, "(또는 명령 팔레트 → 'Nav history: start'). 켜진 뒤부터 마우스 옆 버튼도 먹습니다.")


def stop_tracker() -> None:
    """켜 둔 창을 끈다(안 끄고 폴더만 지우면 앱이 없는 mod 의 창을 붙들고 있다). 앱이 꺼져 있으면 건너뜀."""
    try:
        subprocess.run([app_exe(), "do", MOD + ".stop"], capture_output=True, timeout=APP_CALL_TIMEOUT_SECONDS)
    except (OSError, SystemExit, subprocess.SubprocessError):
        pass


def remove() -> None:
    if os.path.exists(MOD_DIR):
        stop_tracker()
    drop_bar()  # 칸을 먼저 빼야 앱이 없는 mod 칸을 붙들지 않는다
    for d in (MOD_DIR, BAR_DIR):
        if os.path.exists(d):
            shutil.rmtree(d, ignore_errors=True)
            print("지움:" if not os.path.exists(d) else "!! 못 지움(앱이 잡고 있는 듯, 손으로 지우세요):", d)
        else:
            print("없음 —", d)
    drop_our_keys()
    install_tabs_agent_name.refresh()  # 탭 줄 창 버튼을 다시 켠다
    print("보던 기록(data/nav-history)은 남겨 둠")


if __name__ == "__main__":
    run_cli(FEATURE, plan, install, remove)
