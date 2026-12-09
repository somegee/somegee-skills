"""herdr 앱에 nav-history mod 를 설치한다 — 마우스 뒤로·앞으로 버튼(과 키)으로 방금 보던 세션으로 이동.

원본: dawidope/herdr-nav-history 0.2.0 (MIT) — assets/nav-history/ 는 UPSTREAM.json 에 적은 commit 의 원본 그대로다(고치지 않음).
mod 는 레이아웃 칸이 없고(place: none) 켜면 왼쪽 위에 2px 짜리 창으로 스스로 떠서 마우스 옆 버튼을 듣는다.
키는 keys.json 의 global 에 합친다: Windows·Linux 는 keys.json, macOS 는 keys.macos.json 의 묶음(Ctrl+Shift+H 대신 Cmd+Shift+H).

  python install_nav_history.py            # 낡음·없음이면 설치, 최신이면 '변경 없음'
  python install_nav_history.py --status   # 상태 한 줄(--json) / --dry-run 미리보기
  python install_nav_history.py --remove   # 켜 둔 창을 끄고 mod 폴더·우리가 건 키를 지운다 (기록 data/nav-history 는 남김)
이미 다른 동작에 걸린 키는 건드리지 않는다(마우스 버튼은 키와 상관없이 됨). 앱 0.1.16 이상이 필요하다(mod 가 `checking` 을 쓴다).
처음 한 번은 앱 명령 팔레트에서 'Nav history: start' 를 눌러야 켜진다 — 그 뒤로는 앱을 켤 때마다 저절로 켜진다.
`herdr-app do mod.open` 으로 켜지 않는다(claude-notes 에서 레이아웃 바깥에 칸이 생긴 적이 있어 팔레트로만).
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
from install_title_sync import APP_HOME, app_exe, asset_wants, copy_assets  # noqa: E402
from featurelib import KEYS, Check, Plan, read_bytes, run_cli, write_json_if_changed  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FEATURE = MOD = "nav-history"
FILES = ("main.js", "history.js", "mod.json", "LICENSE")
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", MOD)
MOD_DIR = os.path.join(APP_HOME, "mods", MOD)
BACKUP = KEYS + ".bak-navhistory"
MIN_APP = (0, 1, 16)  # mod 가 `checking` 을 이름으로 import 한다 — 없는 앱에선 mod 가 아예 안 뜬다
APP_CALL_TIMEOUT_SECONDS = 10
VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")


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


def key_checks() -> tuple:
    keys = load_keys()
    if keys is None:
        return (Check("keys.json 없음 — 앱을 한 번 켠 뒤 다시(키 없이 마우스만으로도 됨)", True),)
    out = []
    for group, key, action in wanted_keys():
        now = current(keys, group, key)
        if now == action:
            out.append(Check("%s = %s" % (key, action), True))
        elif now is None:
            out.append(Check("keys.json %s 없음" % key, False, "keys.json %s.%s = %s" % (group, key, action)))
        else:
            out.append(Check("%s 는 다른 동작(%s)에 걸려 있어 그대로 둠" % (key, now), True))
    return tuple(out)


def plan() -> Plan:
    version = app_version()
    if version is not None and version < MIN_APP:
        return Plan(FEATURE, error="앱 %s 이상이 필요함(지금 %s)" % (".".join(map(str, MIN_APP)), ".".join(map(str, version))))
    return Plan(FEATURE, files=asset_wants(SRC, MOD_DIR, FILES), checks=key_checks(),
                present=os.path.exists(os.path.join(MOD_DIR, "main.js")))


def set_keys(add: bool) -> None:
    """add 면 비어 있는 키에 걸고, 아니면 우리가 건 키(값이 같은 것)만 뺀다. 다른 동작에 걸린 키는 안 건드린다."""
    keys = load_keys()
    if keys is None:
        print("keys.json 없음 — 키는 건너뜀(앱을 한 번 켠 뒤 다시 실행하면 걸림, 마우스 버튼은 키 없이 됨)")
        return
    done, skipped = [], []
    for group, key, action in wanted_keys(every_platform=not add):
        table = group_of(keys, group)
        if table is None:
            skipped.append("%s(묶음 %s 가 표가 아님)" % (key, group))
            continue
        now = table.get(key)
        if add and now is None:
            keys.setdefault(group, table)[key] = action
            done.append(key)
        elif add and now != action:
            skipped.append("%s(%s)" % (key, now))
        elif not add and now == action:
            del table[key]
            done.append(key)
    if done:
        if not os.path.exists(BACKUP):
            shutil.copy2(KEYS, BACKUP)
        write_json_if_changed(KEYS, keys)
    print("keys.json %s: %s" % ("건 키" if add else "뺀 키", ", ".join(done) or "없음"))
    if skipped:
        print("이미 다른 동작이라 건너뜀:", ", ".join(skipped))


def install() -> None:
    first = not os.path.exists(os.path.join(MOD_DIR, "main.js"))
    changed = copy_assets(SRC, MOD_DIR, FILES)
    print("mod 파일:", ", ".join(changed) + " 바꿈" if changed else "그대로")
    set_keys(True)
    if first:
        print("처음 한 번: 앱 명령 팔레트 → 'Nav history: start' 를 누르면 켜집니다(그 뒤로는 앱을 켤 때마다 저절로 켜짐).")


def stop_tracker() -> None:
    """켜 둔 창을 끈다(안 끄고 폴더만 지우면 앱이 없는 mod 의 창을 붙들고 있다). 앱이 꺼져 있으면 건너뜀."""
    try:
        subprocess.run([app_exe(), "do", MOD + ".stop"], capture_output=True, timeout=APP_CALL_TIMEOUT_SECONDS)
    except (OSError, SystemExit, subprocess.SubprocessError):
        pass


def remove() -> None:
    if os.path.exists(MOD_DIR):
        stop_tracker()
        shutil.rmtree(MOD_DIR, ignore_errors=True)
        print("지움:" if not os.path.exists(MOD_DIR) else "!! 못 지움(앱이 잡고 있는 듯, 손으로 지우세요):", MOD_DIR)
    else:
        print("없음 —", MOD_DIR)
    set_keys(False)
    print("보던 기록(data/nav-history)은 남겨 둠")


if __name__ == "__main__":
    run_cli(FEATURE, plan, install, remove)
