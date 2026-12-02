"""herdr 앱(Windows)에 Tower 를 설치한다 — 우상단 Tower 버튼(지휘 팝업) + 상주 감시 mod + 지휘 세션 도구.

  python install_tower.py            # 낡음·없음이면 설치, 최신이면 '변경 없음'
  python install_tower.py --status   # 상태 한 줄(--json) / --dry-run 미리보기
  python install_tower.py --remove   # mod 둘을 지우고 레이아웃 칸·우상단 버튼을 뺀다(대화·설정 폴더는 남김)

설치하는 것:
  mods/tower/        팝업(place none, dialog). 우상단 Tower 버튼은 my-tabs 안에 있어 설치·제거 뒤 my-tabs 를 다시 맞춘다.
  mods/tower-watch/  화면 없는 상주 mod(레이아웃 맨 아래 높이 0 칸, title-sync 와 같은 자리). 팝업이 닫혀 있어도
                     대기 지시를 보내고 맡긴 일이 끝나면 지휘 세션에 알린다.
  ~/.claude/tower-data/ (TOWER_DATA 로 바꿀 수 있음)
                     tower_cli.py·CLAUDE.md(지휘 규칙)·settings.json(권한 허용 목록)은 플러그인판으로 맞추고,
                     personal.md(개인 규칙)는 없을 때만 빈 틀을 만든다(있으면 안 건드림).
"""
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_title_sync import (  # noqa: E402
    APP_HOME, LAYOUTS, SHIPPED, asset_wants, block_check, copy_assets, ensure_one_block, ensure_own_layout, load,
    mod_blocks, own_layout_check, save, target_layout,
)
from featurelib import Plan, run_cli, write_if_changed  # noqa: E402
import install_tabs_agent_name  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FEATURE = MOD = install_tabs_agent_name.TOWER_MOD
WATCH = "tower-watch"
MOD_FILES = ("main.js", "mod.json", "tower.svg")
WATCH_FILES = ("main.js", "mod.json")
DATA_FILES = ("tower_cli.py", "CLAUDE.md", "settings.json")
PERSONAL = "personal.md"
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
SRC = os.path.join(ASSETS, MOD)
WATCH_SRC = os.path.join(ASSETS, WATCH)
MOD_DIR = os.path.join(APP_HOME, "mods", MOD)
WATCH_DIR = os.path.join(APP_HOME, "mods", WATCH)


def data_dir() -> str:
    return os.environ.get("TOWER_DATA") or os.path.join(os.path.expanduser("~"), ".claude", "tower-data")


def plan() -> Plan:
    files = (asset_wants(SRC, MOD_DIR, MOD_FILES) + asset_wants(WATCH_SRC, WATCH_DIR, WATCH_FILES)
             + asset_wants(SRC, data_dir(), DATA_FILES))
    target = target_layout()
    return Plan(FEATURE, files=files, checks=(own_layout_check(), block_check(target, WATCH)),
                present=os.path.exists(os.path.join(MOD_DIR, "main.js")))


def install() -> None:
    changed = copy_assets(SRC, MOD_DIR, MOD_FILES) + ["tower-watch/" + n for n in copy_assets(WATCH_SRC, WATCH_DIR, WATCH_FILES)]
    data = data_dir()
    changed += ["tower-data/" + n for n in copy_assets(SRC, data, DATA_FILES)]
    personal = os.path.join(data, PERSONAL)
    if not os.path.exists(personal):
        with open(os.path.join(SRC, PERSONAL), "rb") as f:
            write_if_changed(personal, f.read())
        changed.append("tower-data/" + PERSONAL + "(빈 틀)")
    print("파일:", ", ".join(changed) + " 바꿈" if changed else "그대로")
    target = ensure_own_layout()
    ensure_one_block(target, WATCH)
    print("레이아웃:", target, "/ 지휘 세션 폴더:", data)
    install_tabs_agent_name.refresh()  # my-tabs 가 있으면 Tower 버튼을 넣는다(없으면 my-tabs 설치 때 들어감)


def remove() -> None:
    for fname in sorted(os.listdir(LAYOUTS)) if os.path.isdir(LAYOUTS) else []:
        name, ext = os.path.splitext(fname)
        if ext != ".json" or name in SHIPPED or name.endswith("-edited"):
            continue
        layout = load(name)
        blocks = mod_blocks(layout, WATCH)
        for lst, child in blocks:
            lst.remove(child)
        if blocks:
            save(name, layout)
            print("레이아웃에서 뺌:", name)
    for d in (MOD_DIR, WATCH_DIR):
        if os.path.exists(d):
            shutil.rmtree(d, ignore_errors=True)
            print("지움:" if not os.path.exists(d) else "!! 못 지움(앱이 잡고 있는 듯, 손으로 지우세요):", d)
    print("남김:", data_dir(), "(지휘 대화·개인 규칙. 필요 없으면 손으로 지우세요)")
    install_tabs_agent_name.refresh()  # 없는 mod 를 여는 버튼이 남지 않게


if __name__ == "__main__":
    run_cli(FEATURE, plan, install, remove)
