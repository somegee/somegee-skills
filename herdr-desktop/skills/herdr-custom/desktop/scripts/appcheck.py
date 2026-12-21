"""설치본이 앱에서 실제로 뜨는지 — 파일 비교(featurelib)로는 못 잡는 것 두 가지를 기능별로 본다(0.35.0).

1. 앱이 낸 오류: `herdr-app status` 의 errors 중 "mod <이름>: …" 을 그 mod 를 가진 기능에 붙인다.
   (예: macOS 에서 nav-history 가 'Could not find export checking' 으로 안 떴는데 상태표는 '최신'이었다.)
2. 앱이 안 내보내는 import: 설치될(또는 설치된) mod JS 의 `import { a, b } from "herdr"|"gpui-base"|…` 를
   이 PC 앱이 만든 선언 파일(APP_HOME/herdr.d.ts·gpui-kit.d.ts)과 맞춰 본다. 앱 판·플랫폼마다 이름이 다르다
   (macOS 0.1.21: herdr.checking·gpui-base.ScrollHandle 없음). 선언 파일이 없으면 이 검사는 건너뛴다.
정의 안 된 이름(예: 패치가 원본에 없는 변수를 씀)은 여기서 못 잡는다 → tests/test_platform_mods.py(tsc) 가 잡는다.
"""
from __future__ import annotations

import functools
import io
import json
import os
import re
import subprocess
from typing import Optional

from apphome import APP_HOME

APP_STATUS_TIMEOUT_SECONDS = 10
CHECKED_MODULES = ("herdr", "gpui-kit", "gpui-base", "gpui-component", "gpui-shell")
NAMED_IMPORT = re.compile(r'import\s*\{([^}]*)\}\s*from\s*"([^"]+)"')
DECL = re.compile(r"^\s*export\s+(?:declare\s+)?(?:async\s+|abstract\s+)?(?:function|const|let|var|class|interface|type|enum|namespace)\s+([A-Za-z_$][\w$]*)", re.M)
DECL_LIST = re.compile(r"^\s*export\s*\{([^}]*)\}", re.M)
MODULE_BLOCK = re.compile(r'^declare module "([^"]+)"\s*\{', re.M)
MOD_ERROR = re.compile(r"^\s*mod\s+([a-z0-9][a-z0-9-]*)\s*:", re.I)


def _read(path: str) -> Optional[str]:
    try:
        with io.open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def _names(text: str) -> set:
    found = set(DECL.findall(text))
    for group in DECL_LIST.findall(text):
        found |= {n.strip().split(" as ")[-1].strip() for n in group.split(",") if n.strip()}
    return found


def exports_from(herdr_dts: Optional[str], gpui_dts: Optional[str]) -> dict:
    """{모듈: 내보내는 이름 집합}. herdr.d.ts 는 파일 자체가 "herdr" 모듈, gpui-kit.d.ts 는 declare module 묶음."""
    out = {}
    if herdr_dts:
        out["herdr"] = _names(herdr_dts)
    if gpui_dts:
        starts = list(MODULE_BLOCK.finditer(gpui_dts))
        for i, m in enumerate(starts):
            end = starts[i + 1].start() if i + 1 < len(starts) else len(gpui_dts)
            if m.group(1) in CHECKED_MODULES:
                out[m.group(1)] = _names(gpui_dts[m.end():end])
    return out


# 선언 파일 자리 — 뒤에 있는 것이 이긴다. mod 폴더의 gpui-kit.d.ts 는 앱이 실행할 때마다 새로 쓰고 "herdr" 모듈까지 담는다
# (macOS 사용자 PC 에선 이것만 있었다). 기본 tabs mod 는 늘 있으므로 그 폴더 것을 마지막으로 본다.
DTS_SOURCES = (("herdr.d.ts", "gpui-kit.d.ts"), (None, os.path.join("mods", "tabs", "gpui-kit.d.ts")))


@functools.lru_cache(maxsize=1)
def app_exports() -> dict:
    out = {}
    for herdr_name, gpui_name in DTS_SOURCES:
        out.update(exports_from(_read(os.path.join(APP_HOME, herdr_name)) if herdr_name else None,
                                _read(os.path.join(APP_HOME, gpui_name))))
    return out


def missing_imports(js: str, exports: dict) -> list:
    """["herdr.checking", …] — 선언 파일을 아는 모듈만 본다(./history.js·fs/promises 등은 안 봄)."""
    bad = []
    for m in NAMED_IMPORT.finditer(js):
        module = m.group(2)
        if module not in exports:
            continue
        for raw in m.group(1).split(","):
            name = raw.strip().split(" as ")[0].strip()
            if name and name not in exports[module]:
                bad.append("%s.%s" % (module, name))
    return bad


def run_app_status(exe: str) -> tuple:
    """(status dict 또는 None, 못 읽었을 때의 까닭 또는 "")."""
    try:
        r = subprocess.run([exe, "status"], capture_output=True, timeout=APP_STATUS_TIMEOUT_SECONDS)
    except (OSError, subprocess.SubprocessError) as e:
        return None, "응답 없음 (%s)" % e
    if r.returncode != 0:
        err = (r.stdout + r.stderr).decode("utf-8", "replace").strip()
        hint = " → 트레이까지 완전히 끄고 다시 켜기" if "10061" in err else ""
        return None, "명령을 못 받음%s (%s)" % (hint, err[:120])
    try:
        return json.loads(r.stdout.decode("utf-8", "replace")), ""
    except ValueError:
        return None, "status 응답을 못 읽음"


def mods_of(paths) -> set:
    """기능 파일 경로들 → 그 기능이 가진 mod 폴더 이름들."""
    mods = set()
    for p in paths:
        parts = os.path.normpath(p).replace("\\", "/").split("/")
        if "mods" in parts and parts.index("mods") + 1 < len(parts):
            mods.add(parts[parts.index("mods") + 1])
    return mods


def errors_for(mods: set, errors) -> list:
    out = []
    for e in errors or []:
        text = e if isinstance(e, str) else json.dumps(e, ensure_ascii=False)
        m = MOD_ERROR.match(text)
        if m and m.group(1) in mods:
            out.append("앱 오류: " + text.strip()[:200])
    return out


def problems(plan, errors, exports: Optional[dict] = None) -> tuple:
    """이 기능의 '앱에서 안 뜰 것' 목록 — 앱 오류 + 앱이 안 내보내는 import. 없으면 ()."""
    exports = app_exports() if exports is None else exports
    found = errors_for(mods_of(w.path for w in plan.files), errors)
    for w in plan.files:
        if w.path.endswith(".js") and exports:
            bad = missing_imports(w.content.decode("utf-8", "replace"), exports)
            if bad:
                found.append("앱에 없는 import(%s): %s" % (os.path.basename(os.path.dirname(w.path)), ", ".join(bad)))
    return tuple(found)
