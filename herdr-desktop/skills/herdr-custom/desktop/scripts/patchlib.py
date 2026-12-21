"""기본 mod 를 복제본(my-*)으로 고쳐 쓰는 공용 도구 (my-agents·my-tabs·my-spaces 가 같이 쓴다).

기본 mod(mods/<base>/main.js)는 앱을 켤 때마다 원본으로 되돌아간다. 그래서 설치할 때마다
**원본에서 처음부터 다시 고쳐** 복제본(mods/<clone>/main.js)을 덮어쓴다.
- 고친 판을 또 고치는 '덧대기'가 없어서, 패치 문장은 늘 원본 문장 기준이다.
- 복제본을 손으로 고친 내용은 다음 설치 때 사라진다 → 고칠 땐 설치 스크립트를 고친다.
- 플러그인 밖에서 각자 덧붙인 것은 .herdr-custom/addons/*.json 에 적어 두면 다시 만들 때마다 같이 들어간다(addons.py).
"""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import time
from typing import Callable, Optional, Sequence, Union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_title_sync import APP_HOME, app_exe  # noqa: E402
from featurelib import PatchError, write_if_changed  # noqa: E402
import addons  # noqa: E402

CLONE_WAIT_TRIES = 20  # mod.clone 뒤 복제 폴더가 생길 때까지 확인하는 횟수
CLONE_WAIT_SECONDS = 0.25  # 그 간격

Patch = tuple[str, str]
# 항목이 리스트면 대안들(앱 판마다 원본 문장이 다를 때) — 그중 정확히 1번 나오는 하나에만 적용한다
PatchEntry = Union[Patch, list[Patch]]


def mod_js(name: str) -> str:
    return os.path.join(APP_HOME, "mods", name, "main.js")


def flat(patches: Sequence[PatchEntry]) -> list:
    """대안까지 펼친 (old, new) 목록 — 시험에서 '새 문장에 무엇이 들어가나'를 볼 때."""
    return [p for entry in patches for p in (entry if isinstance(entry, list) else [entry])]


MISS_SHOWN = 80  # 못 찾은 문장마다 보여 줄 글자 수


def missing_patches(src: str, patches: Sequence[PatchEntry]) -> list:
    """걸리지 않는 패치 항목의 첫 대안 문장 목록 — 걸리는 것은 차례로 걸어 보며 끝까지 센다(첫 하나에서 멈추지 않음).
    앞 패치가 못 걸리면 그 결과에 기대는 뒤 패치도 못 걸린 것으로 셀 수 있다."""
    missed = []
    for entry in patches:
        alts = entry if isinstance(entry, list) else [entry]
        hits = [(old, new) for old, new in alts if src.count(old) == 1]
        if len(hits) != 1:
            missed.append(alts[0][0].strip()[:MISS_SHOWN] + (" (대안 %d개 중 %d개가 맞음)" % (len(alts), len(hits)) if len(hits) > 1 else ""))
            continue
        old, new = hits[0]
        src = src.replace(old, new)
    return missed


# 모아 세기: desired_clone 이 build 를 돌리는 동안 못 찾은 문장을 여기 모은다(None 이면 바로 멈춤).
# build 는 apply_patches 를 여러 번(단계마다) 부르므로, 첫 단계에서 멈추면 뒤 단계의 어긋남이 안 보였다.
_collected: Optional[list] = None


def miss_message(label: str, missed: Sequence[str]) -> str:
    return "고칠 문장을 못 찾음(기본 %s mod 가 바뀐 듯) %d곳: %s" % (label, len(missed), " / ".join(missed))


def apply_patches(src: str, patches: Sequence[PatchEntry], label: str) -> str:
    """원본 src 에 패치를 차례로 적용한다. 고칠 문장이 없거나 여러 번 나오면 멈춘다(엉뚱하게 고친 채 남지 않게).
    멈출 땐 첫 하나가 아니라 못 찾은 문장을 **모두** 적는다(앱 판이 바뀌면 여러 곳이 한꺼번에 어긋난다 — 0.35.0).
    모아 세는 중(collecting)이면 멈추지 않고 걸리는 것만 걸어 계속 간다 — 끝에서 한꺼번에 멈춘다."""
    missed = missing_patches(src, patches)
    if missed and _collected is None:
        raise PatchError(miss_message(label, missed))
    if missed:
        _collected.extend(missed)
    for entry in patches:
        alts = entry if isinstance(entry, list) else [entry]
        hit = [(o, n) for o, n in alts if src.count(o) == 1]
        if len(hit) == 1:
            src = src.replace(hit[0][0], hit[0][1])
    return src


def build_all_misses(build: Callable[[str], str], src: str, label: str) -> str:
    """build 를 끝까지 돌려 보고, 어느 단계에서든 못 찾은 문장이 있으면 그 전부로 멈춘다."""
    global _collected
    outer, _collected = _collected, []
    failed = None
    try:
        out = build(src)
    except SystemExit as e:  # PatchError 포함 — 앞에서 못 건 패치 때문에 뒤 단계가 따로 멈췄을 수 있다
        failed = e
    finally:
        missed, _collected = list(_collected), outer
    if missed:
        raise PatchError(miss_message(label, missed))
    if failed is not None:
        raise failed
    return out


HERDR_IMPORT = re.compile(r'import \{([^}]*)\} from "herdr";')


def ensure_imports(src: str, needed: Sequence[str]) -> str:
    """herdr 에서 needed 이름들을 들여오게 한다. 원본이 이미 들여온 이름은 다시 넣지 않는다(두 번이면 앱이 거절)."""
    m = HERDR_IMPORT.search(src)
    if not m:
        raise PatchError('"herdr" import 줄을 못 찾음(기본 mod 가 바뀐 듯)')
    names = [n.strip() for n in m.group(1).split(",") if n.strip()]
    missing = [n for n in needed if n not in names]
    if not missing:
        return src
    return src[:m.start(1)] + " " + ", ".join(names + missing) + " " + src[m.end(1):]


def ensure_clone(base: str, clone: str) -> None:
    """복제 폴더가 없으면 앱에 mod.clone 을 시킨다(아이콘·타입 파일까지 같이 복사됨)."""
    if os.path.exists(mod_js(clone)):
        return
    subprocess.run([app_exe(), "do", "mod.clone", json.dumps({"name": base, "as": clone})], check=True)
    for _ in range(CLONE_WAIT_TRIES):
        if os.path.exists(mod_js(clone)):
            return
        time.sleep(CLONE_WAIT_SECONDS)
    sys.exit("mod.clone 뒤에도 " + mod_js(clone) + " 가 안 생김 — 앱이 켜져 있는지 확인")


def rename_self(src: str, base: str, clone: str) -> str:
    """mod.clone 이 하던 대로 자기 이름 참조를 복제본 이름으로 바꾼다.
    (예: tabs 의 아이콘 경로 "mods/tabs/win-min.svg", agents 의 팝업 openOverlay({ mod: "agents" }))
    안 바꾸면 복제본이 원본 mod 의 파일·창을 가리킨다."""
    return src.replace("mods/%s/" % base, "mods/%s/" % clone).replace('mod: "%s"' % base, 'mod: "%s"' % clone)


def desired_clone(base: str, clone: str, build: Callable[[str], str]) -> bytes:
    """원본 base 를 build 로 고친 복제본 내용(파일은 안 씀). 줄바꿈은 원본(앱은 CRLF)을 따른다."""
    try:
        with io.open(mod_js(base), encoding="utf-8", newline="") as f:
            raw = f.read()
    except OSError:
        sys.exit("기본 mod 가 없음: " + mod_js(base))
    crlf = "\r\n" in raw
    built, _report = addons.apply(build_all_misses(build, raw.replace("\r\n", "\n"), base), clone)
    new = rename_self(built, base, clone)
    if crlf:
        new = new.replace("\n", "\r\n")
    return new.encode("utf-8")


# 복제본 이름 → (원본, build) — addons.summary 가 '실제로 만들어 보고' 어떤 덧붙이기가 걸렸는지 보려고. 각 설치 스크립트가 등록한다
BUILDERS: dict = {}


def register(base: str, clone: str, build: Callable[[str], str]) -> None:
    BUILDERS[clone] = (base, build)


def desired_clone_report(clone: str) -> list:
    """이 복제본에 덧붙이기가 어떻게 걸리는지 [(이름, 문제 또는 "")] — 파일은 안 씀. 원본이 없으면 []."""
    if clone not in BUILDERS:
        return []
    base, build = BUILDERS[clone]
    try:
        with io.open(mod_js(base), encoding="utf-8", newline="") as f:
            raw = f.read().replace("\r\n", "\n")
        return addons.apply(build(raw), clone)[1]
    except (OSError, PatchError):
        return []


def rebuild(base: str, clone: str, build: Callable[[str], str]) -> bool:
    """원본 base 를 build 로 고쳐 clone 에 쓴다. 내용이 같으면 안 쓴다. 바뀌었으면 True."""
    new = desired_clone(base, clone, build)  # 고칠 문장이 없으면 복제(mod.clone)도 하기 전에 멈춘다
    ensure_clone(base, clone)
    return write_if_changed(mod_js(clone), new)
