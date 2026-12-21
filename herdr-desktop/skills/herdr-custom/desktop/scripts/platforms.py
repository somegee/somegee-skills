"""지금 어느 플랫폼에 까는지 — 기능·키·명령이 플랫폼마다 다를 때 여기서만 가른다.

시험할 땐 HERDR_CUSTOM_PLATFORM=darwin|win32|linux 로 바꿔 본다(맥이 없는 PC 에서 맥 키·파일을 미리 볼 때).
앱 mod(JS) 쪽은 `window()?.platform` 이 "windows"·"macos"·"linux" 를 준다 — 이름이 다르니 섞지 않는다.
"""
from __future__ import annotations

import os
import sys

WINDOWS, MACOS, LINUX = "windows", "macos", "linux"
LABEL = {WINDOWS: "Windows", MACOS: "macOS", LINUX: "Linux"}


def current() -> str:
    raw = os.environ.get("HERDR_CUSTOM_PLATFORM") or sys.platform
    if raw.startswith("win"):
        return WINDOWS
    if raw == "darwin" or raw == MACOS:
        return MACOS
    return LINUX


def is_windows() -> bool:
    return current() == WINDOWS


def is_mac() -> bool:
    return current() == MACOS
