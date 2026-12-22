"""터미널 붙여넣기 설치. Windows Ctrl+V / macOS Cmd+V, 공통 Ctrl+Shift+V.

Windows 로컬 Codex는 원본 그림을 유지하고 Alt+V를 전달한다.
다른 로컬 창은 PNG 경로를 쓰며 원격 창은 Herdr에 맡긴다.
--status, --dry-run, --remove 지원. 레이아웃에는 mod를 하나만 둔다.
"""
import io
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_title_sync import (  # noqa: E402  같은 폴더의 공용 함수
    APP_HOME, LAYOUTS, SHIPPED, asset_wants, block_check, copy_assets, ensure_one_block, ensure_own_layout,
    load, mod_blocks, save, target_layout,
)
from featurelib import KEYS, Check, Plan, keys_check, run_cli, write_json_if_changed  # noqa: E402
import platforms  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FEATURE = MOD = "image-paste"
WIN_FILES = ("main.js", "mod.json", "clipimg.cs", "has-image.cs")
MAC_FILES = ("main.js", "mod.json")
ACTION = MOD + ".paste"
HELPERS = ("clipimg", "has-image")
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", MOD)
MOD_DIR = os.path.join(APP_HOME, "mods", MOD)
CSC = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
PREVIOUS = os.path.join(MOD_DIR, "previous-keys.json")
PASTE_DIRS = {platforms.WINDOWS: r"C:\Users\Public\herdr-paste", platforms.MACOS: "/tmp/herdr-paste"}


def files() -> tuple:
    return WIN_FILES if platforms.is_windows() else MAC_FILES


def bindings():
    if platforms.is_windows():
        return {"ctrl-v": "terminal.paste_image", "ctrl-shift-v": "terminal.paste"}
    return {"cmd-v": "terminal.paste", "ctrl-shift-v": None}


def key_label() -> str:
    return ("Ctrl+V" if platforms.is_windows() else "Cmd+V") + " / Ctrl+Shift+V"


def build(name):
    if not os.path.exists(CSC):
        sys.exit("csc.exe 없음(.NET Framework 4) — " + CSC)
    result = subprocess.run([CSC, "/nologo", "/target:winexe", f"/out:{name}.exe", f"{name}.cs"],
                            cwd=MOD_DIR, capture_output=True, text=True)
    if result.returncode:
        sys.exit("빌드 실패:\n" + result.stdout + result.stderr)


def update_keys(removing=False):
    with io.open(KEYS, encoding="utf-8") as f:
        keys = json.load(f)
    term = dict(keys.get("terminal") or {})
    previous = bindings()
    if os.path.isfile(PREVIOUS):
        with io.open(PREVIOUS, encoding="utf-8") as f:
            previous = json.load(f)
    if not removing:
        backup = KEYS + ".bak-imagepaste"
        if not os.path.exists(backup):
            shutil.copy2(KEYS, backup)
        for key in bindings():
            if term.get(key) != ACTION:
                previous[key] = term.get(key)
        write_json_if_changed(PREVIOUS, previous)
        term.update(dict.fromkeys(bindings(), ACTION))
    else:
        for key in bindings():
            if term.get(key) != ACTION:
                continue
            if previous.get(key) is None:
                term.pop(key)
            else:
                term[key] = previous[key]
    if term != keys.get("terminal"):
        write_json_if_changed(KEYS, {**keys, "terminal": term})


def plan():
    target = target_layout()
    exe = tuple(Check(f"{n}.exe 없음", os.path.isfile(os.path.join(MOD_DIR, n + ".exe")),
                      f"{n}.exe 빌드(csc)") for n in HELPERS if platforms.is_windows())
    keys = tuple(keys_check("terminal", key, ACTION, key) for key in bindings())
    return Plan(FEATURE, files=asset_wants(SRC, MOD_DIR, files()),
                checks=exe + keys + (block_check(target, MOD),),
                present=os.path.exists(os.path.join(MOD_DIR, "main.js")))


def install():
    changed = copy_assets(SRC, MOD_DIR, files())
    print("mod 파일:", ", ".join(changed) + " 바꿈" if changed else "그대로")
    if platforms.is_windows():
        for name in HELPERS:
            path = os.path.join(MOD_DIR, name + ".exe")
            if name + ".cs" in changed or not os.path.isfile(path):
                if os.path.isfile(path):
                    os.remove(path)
                build(name)
    target = ensure_own_layout()
    update_keys()
    ensure_one_block(target, MOD, wait_for_app=True)
    print("레이아웃:", target, "/ %s =" % key_label(), ACTION)


def remove():
    if os.path.exists(KEYS):
        update_keys(removing=True)
    for fname in os.listdir(LAYOUTS):
        name, ext = os.path.splitext(fname)
        if ext != ".json" or name in SHIPPED:
            continue
        layout = load(name)
        blocks = mod_blocks(layout, MOD)
        for lst, child in blocks:
            lst.remove(child)
        if blocks:
            save(name, layout)
            print("레이아웃에서 뺌:", name)
    shutil.rmtree(MOD_DIR, ignore_errors=True)
    print("제거 완료 (그림 저장 폴더 %s 는 남겨 둠)" % PASTE_DIRS.get(platforms.current(), PASTE_DIRS[platforms.MACOS]))


if __name__ == "__main__":
    run_cli(FEATURE, plan, install, remove)
