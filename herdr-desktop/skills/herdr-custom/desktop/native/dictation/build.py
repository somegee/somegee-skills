"""듣기 프로그램(dictation.exe·double-ctrl.exe)을 빌드해 assets/dictation/ 에 넣는다. Windows + Rust(MSVC)에서만.

  python build.py          # 시험 → 빌드 → 개인 경로가 안 남았는지 확인 → 복사
플러그인을 까는 PC 에는 Rust 가 없어도 되게 만든 exe 를 저장소에 같이 둔다. src/ 를 고치면 꼭 다시 돌린다.
- crt-static: Visual C++ 재배포 패키지가 없는 PC 에서도 돌게.
- remap-path-prefix: exe 에 빌드한 PC 의 사용자 폴더 경로가 남지 않게(공개 저장소).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, "..", "..", "assets", "dictation"))
# 짧은 경로에서 빌드한다 — 저장소 밖이라 target/ 이 플러그인에 섞이지 않는다
TARGET = os.path.join(os.environ.get("LOCALAPPDATA", HERE), "herdr-dictation-build")
EXES = ("dictation.exe", "double-ctrl.exe")


def rust_flags() -> str:
    home = os.path.expanduser("~")
    places = ((HERE, "src"), (os.environ.get("CARGO_HOME", os.path.join(home, ".cargo")), "cargo"),
              (os.environ.get("RUSTUP_HOME", os.path.join(home, ".rustup")), "rustup"), (TARGET, "target"))
    flags = ["-Ctarget-feature=+crt-static"] + ["--remap-path-prefix=%s=%s" % p for p in places]
    return "\x1f".join(flags)  # 경로에 빈칸이 있어도 되는 구분 문자


def check_private(path: str) -> None:
    """사용자 폴더 이름이 exe 안에 있으면 멈춘다(utf-8·utf-16 둘 다)."""
    with open(path, "rb") as f:
        data = f.read().lower()
    home = os.path.expanduser("~")
    for word in (home, home.replace("\\", "/"), os.path.basename(home)):
        if any(word.lower().encode(code) in data for code in ("utf-8", "utf-16-le")):
            sys.exit("개인 경로가 남음: %s — 복사하지 않음" % os.path.basename(path))


def main() -> None:
    env = {**os.environ, "CARGO_ENCODED_RUSTFLAGS": rust_flags(), "CARGO_TARGET_DIR": TARGET}
    for args in (["test"], ["build"]):
        if subprocess.run(["cargo", *args, "--release", "--locked"], cwd=HERE, env=env).returncode:
            sys.exit("실패: cargo " + args[0])
    for exe in EXES:
        built = os.path.join(TARGET, "release", exe)
        check_private(built)
        shutil.copyfile(built, os.path.join(ASSETS, exe))
        print("넣음:", exe, os.path.getsize(built))


if __name__ == "__main__":
    main()
