"""herdr 앱(Windows)에 claude-branch mod 를 설치한다 — 보고 있는 Claude 세션을 새 탭에 갈래(branch)로 띄운다.

claude 안 /branch 는 지금 창이 새 갈래로 넘어가 원래 세션을 계속 쓰려면 다른 터미널에서 --resume 해야 했다.
이 mod(팝업)는 지금 탭은 그대로 두고 바로 오른쪽 새 탭에서 `claude --resume <id> --fork-session [권한·모델 옵션]` 을 실행한다.
팝업을 여는 우상단 `Branch` 버튼은 my-tabs 안에 있다 → 설치·제거 뒤 my-tabs 를 다시 맞춘다(refresh).

  python install_claude_branch.py            # 낡음·없음이면 설치, 최신이면 '변경 없음'
  python install_claude_branch.py --status   # 상태 한 줄(--json) / --dry-run 미리보기
  python install_claude_branch.py --remove   # mod 폴더를 지우고 my-tabs 에서 Branch 버튼을 뺀다
팝업 mod(place: none)라 레이아웃 칸은 없다. 같은 내용이면 mod 파일을 다시 쓰지 않는다.
"""
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_title_sync import APP_HOME, asset_wants, copy_assets  # noqa: E402
from featurelib import Plan, run_cli  # noqa: E402
import install_tabs_agent_name  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FEATURE = MOD = install_tabs_agent_name.BRANCH_MOD
FILES = ("main.js", "mod.json", "branch.svg")
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", MOD)
MOD_DIR = os.path.join(APP_HOME, "mods", MOD)


def plan() -> Plan:
    return Plan(FEATURE, files=asset_wants(SRC, MOD_DIR, FILES),
                present=os.path.exists(os.path.join(MOD_DIR, "main.js")))


def install() -> None:
    changed = copy_assets(SRC, MOD_DIR, FILES)
    print("mod 파일:", ", ".join(changed) + " 바꿈" if changed else "그대로")
    install_tabs_agent_name.refresh()  # my-tabs 가 있으면 Branch 버튼을 넣는다(없으면 my-tabs 설치 때 들어감)


def remove() -> None:
    if os.path.exists(MOD_DIR):
        shutil.rmtree(MOD_DIR, ignore_errors=True)
        print("지움:" if not os.path.exists(MOD_DIR) else "!! 못 지움(앱이 잡고 있는 듯, 손으로 지우세요):", MOD_DIR)
    else:
        print("없음 —", MOD_DIR)
    install_tabs_agent_name.refresh()  # 없는 mod 를 여는 버튼이 남지 않게


if __name__ == "__main__":
    run_cli(FEATURE, plan, install, remove)
