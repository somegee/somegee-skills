"""herdr 앱(Windows)에 dictation(말로 쓰기) mod 를 설치한다 — 말한 것을 글로 바꿔 보고 있는 세션에 넣는다.

오른쪽 Ctrl 두 번(0.5초 안) 또는 Ctrl+Shift+M(이미 쓰는 키면 안 건다)·우상단 Voice 버튼으로 켜고 끈다.
받아쓰기(tinyasr)는 이 PC 안에서만 한다 — 밖에서 받는 것은 처음 한 번 모델(38MB)뿐이고 SHA-256 이 다르면 쓰지 않는다.
앱 mod 는 마이크를 못 쓰고 '두 번 누르기'도 못 걸어서 작은 프로그램 둘(dictation.exe·double-ctrl.exe)이 대신한다.
exe 는 플러그인에 같이 들어 있다(원본·빌드: desktop/native/dictation/).

  python install_dictation.py            # 낡음·없음이면 설치, 최신이면 '변경 없음'
  python install_dictation.py --status   # 상태 한 줄(--json) / --dry-run 미리보기
  python install_dictation.py --remove   # mod·레이아웃 칸·단축키·Voice 버튼을 뺀다(받은 모델은 남김)
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from typing import NamedTuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_title_sync import (  # noqa: E402
    APP_HOME, LAYOUTS, SHIPPED, asset_wants, block_check, copy_assets, ensure_one_block, ensure_own_layout,
    load, mod_blocks, save, target_layout,
)
from featurelib import KEYS, Check, Plan, read_bytes, run_cli, sha, write_json_if_changed  # noqa: E402
import install_tabs_agent_name  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FEATURE = MOD = install_tabs_agent_name.VOICE_MOD
FILES = ("taps.js", "keys.js", "session.js", "main.js", "mod.json", "mic.svg")
EXES = ("dictation.exe", "double-ctrl.exe")
ACTION = MOD + ".toggle"
DEFAULT_KEY = "ctrl-shift-m"
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", MOD)
MOD_DIR = os.path.join(APP_HOME, "mods", MOD)
MODEL_DIR = os.path.join(APP_HOME, "data", MOD)
TIMEOUT_S = 60
CHUNK = 1 << 18
# 엔진(vendor/tinyasr)과 같은 판의 모델. 판을 올릴 땐 엔진과 모델을 같이 올린다
SOURCES = (
    "https://huggingface.co/TelegramMessenger/TinyASR/resolve/e536ec4abc61625b162a37275b9bdb6b23c1cc5d/models/",
    "https://raw.githubusercontent.com/dkaraush/tinyasr/caecfc07cc1ebc5cc13337642ae7641c56455a6d/models/",
)


class Model(NamedTuple):
    name: str
    size: int  # 푼 크기
    gz_sha256: str


MODELS = (
    Model("ko.tzf", 42_241_406, "90628502ceb88b0d06f7d47a0d01f2a2c5be7ff5df940050c8a58837396a24f0"),
    Model("silero_vad.onnx", 2_204_103, "4f4fd094f7d05a852d037c5c190c91fd2c0b87047f4f788da63ad7322e7fbc13"),
)


# ---- 모델 ----

def model_path(model: Model) -> str:
    return os.path.join(MODEL_DIR, model.name)


def has_model(model: Model) -> bool:
    try:
        return os.path.getsize(model_path(model)) == model.size
    except OSError:
        return False


def fetch(url: str) -> bytes:
    parts = []
    with urllib.request.urlopen(url, timeout=TIMEOUT_S) as res:
        for part in iter(lambda: res.read(CHUNK), b""):
            parts.append(part)
    return b"".join(parts)


def download(model: Model) -> bytes:
    """차례로 받아 보고 지문이 맞는 것만 쓴다 — 회사망에서 한쪽이 막혀 있을 수 있다."""
    problems = []
    for base in SOURCES:
        url = base + model.name + ".gz"
        try:
            data = fetch(url)
        except (OSError, ValueError) as e:
            problems.append("%s: %s" % (url, e))
            continue
        if hashlib.sha256(data).hexdigest() == model.gz_sha256:
            return gzip.decompress(data)
        problems.append("%s: 지문(SHA-256)이 다름" % url)
    sys.exit("받아쓰기 모델(%s)을 받지 못함 — 적용 안 함\n  %s\n  다른 PC 의 %s 를 같은 자리에 복사해도 됩니다"
             % (model.name, "\n  ".join(problems), model_path(model)))


def ensure_models() -> None:
    os.makedirs(MODEL_DIR, exist_ok=True)
    for model in MODELS:
        if has_model(model):
            continue
        print("모델 받는 중:", model.name)
        tmp = model_path(model) + ".part"
        with open(tmp, "wb") as f:
            f.write(download(model))
        os.replace(tmp, model_path(model))


# ---- exe ----

def exe_state(name: str) -> bool:
    want, now = read_bytes(os.path.join(SRC, name)), read_bytes(os.path.join(MOD_DIR, name))
    return want is not None and now is not None and sha(want) == sha(now)


def put_exe(name: str) -> None:
    """double-ctrl.exe 는 늘 떠 있어 덮어쓸 수 없다 → 도는 exe 도 이름은 바꿀 수 있으니 치워 두고 새로 놓는다."""
    path = os.path.join(MOD_DIR, name)
    os.makedirs(MOD_DIR, exist_ok=True)
    if os.path.exists(path):
        os.replace(path, "%s.%d.old" % (path, time.time_ns()))
    shutil.copyfile(os.path.join(SRC, name), path)
    print("프로그램:", name)


def sweep_old_exes() -> None:
    for name in os.listdir(MOD_DIR):
        if name.endswith(".old"):
            try:
                os.remove(os.path.join(MOD_DIR, name))
            except OSError:
                pass  # 아직 도는 중 — 늦어도 9분 뒤 스스로 끝나고, 다음 설치 때 지운다


# ---- 단축키 ----

def read_keys() -> dict:
    with io.open(KEYS, encoding="utf-8") as f:
        return json.load(f)


def key_plan() -> tuple:
    """(바꿀 keys 또는 None, 상태 글). 사용자가 팝업에서 다른 키로 바꿨으면 그대로 두고, 기본 키를 이미 쓰면 안 건다."""
    try:
        keys = read_keys()
    except (OSError, ValueError):
        return None, "keys.json 을 못 읽음"
    if any(ACTION == v for group in keys.values() if isinstance(group, dict) for v in group.values()):
        return None, ""
    used = next((g[DEFAULT_KEY] for g in keys.values() if isinstance(g, dict) and DEFAULT_KEY in g), None)
    if used is not None:
        return None, "Ctrl+Shift+M 은 이미 쓰는 키(%s)라 안 걸었음 — 오른쪽 Ctrl 두 번·Voice 버튼으로 켬" % (used,)
    return {**keys, "global": {**keys.get("global", {}), DEFAULT_KEY: ACTION}}, ""


def set_key() -> None:
    keys, why = key_plan()
    if why:
        print("단축키:", why)
    if keys is None:
        return
    backup = KEYS + ".bak-dictation"
    if not os.path.exists(backup):
        shutil.copy2(KEYS, backup)
    write_json_if_changed(KEYS, keys)
    print("keys.json: Ctrl+Shift+M =", ACTION)


def drop_key() -> None:
    if not os.path.exists(KEYS):
        return
    keys = {name: {k: v for k, v in group.items() if v != ACTION} if isinstance(group, dict) else group
            for name, group in read_keys().items()}
    write_json_if_changed(KEYS, keys)


# ---- 상태·설치·제거 ----

def plan() -> Plan:
    keys, why = key_plan()
    checks = tuple(Check("%s 없음·다름" % n, exe_state(n), "%s 넣기" % n) for n in EXES)
    checks += tuple(Check("모델 %s 없음" % m.name, has_model(m), "모델 %s 받기(인터넷)" % m.name) for m in MODELS)
    checks += (block_check(target_layout(), MOD),
               Check("keys.json Ctrl+Shift+M 없음", keys is None, "keys.json global.%s = %s" % (DEFAULT_KEY, ACTION)))
    return Plan(FEATURE, files=asset_wants(SRC, MOD_DIR, FILES), checks=checks,
                present=os.path.exists(os.path.join(MOD_DIR, "main.js")), note=why)


def install() -> None:
    target = ensure_own_layout()
    ensure_models()
    for name in EXES:
        if not exe_state(name):
            put_exe(name)
    changed = copy_assets(SRC, MOD_DIR, FILES)
    print("mod 파일:", ", ".join(changed) + " 바꿈" if changed else "그대로")
    sweep_old_exes()
    ensure_one_block(target, MOD)  # 단축키보다 먼저 — 단축키가 mod 를 가리키는데 칸이 없으면 앱이 스스로 또 넣는다
    set_key()
    install_tabs_agent_name.refresh()  # my-tabs 가 있으면 Voice 버튼을 넣는다


def remove() -> None:
    drop_key()
    for fname in sorted(os.listdir(LAYOUTS)) if os.path.isdir(LAYOUTS) else ():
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
    if os.path.isdir(MOD_DIR):
        if os.name == "nt":  # 떠 있으면 폴더를 못 지운다
            subprocess.run(["taskkill", "/F", "/IM", "double-ctrl.exe"], capture_output=True)
            time.sleep(0.3)
        shutil.rmtree(MOD_DIR, ignore_errors=True)
        print("지움:" if not os.path.exists(MOD_DIR) else "!! 못 지움(듣는 중인 듯, 멈춘 뒤 손으로 지우세요):", MOD_DIR)
    install_tabs_agent_name.refresh()
    print("받은 모델은 남겨 둠:", MODEL_DIR)


if __name__ == "__main__":
    run_cli(FEATURE, plan, install, remove)
