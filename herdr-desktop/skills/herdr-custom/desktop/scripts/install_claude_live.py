"""herdr 앱(Windows)에 claude-live 를 설치한다 — 우상단 Live 버튼 + live-screen(화면 보기·음성 지시) 실행 환경.

Live 버튼(my-tabs)을 누르면 live 세션이 있으면 그 창으로, 없으면 보고 있는 탭과 같은 폴더에 새로 켠다(assets/claude-live).
live 세션 = claude 에 live-screen MCP(channel)를 붙여 켠 세션:
  - 화면을 계속 캡처해 두고 최신 화면·변화 대기·변화 알림(channel)을 준다(클릭·입력은 cua-driver 몫)
  - Ctrl+F12 를 누르고 말하면 받아써서 그 세션에 직접 친 것처럼 넣고(hc send), 「멈춰…」로 시작하면 멈춘다(hc interrupt)

  python install_claude_live.py            # 낡음·없음이면 설치(처음엔 파이썬 패키지·받아쓰기 모델을 받느라 몇 분)
  python install_claude_live.py --status   # 상태 한 줄(--json) / --dry-run 미리보기
  python install_claude_live.py --remove   # mod 폴더를 지우고 my-tabs 에서 Live 버튼을 뺀다(실행 환경 폴더는 남김)
실행 환경은 버전과 무관한 ~/.claude/live-screen/ 에 둔다(플러그인 캐시는 버전마다 바뀜). 준비물은 README 「Live」.
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install_title_sync import APP_HOME, asset_wants, copy_assets  # noqa: E402
from featurelib import Check, Plan, Want, read_bytes, run_cli, write_if_changed  # noqa: E402
import install_tabs_agent_name  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FEATURE = MOD = install_tabs_agent_name.LIVE_MOD
FILES = ("main.js", "mod.json", "live.svg")
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "assets", MOD)
MOD_DIR = os.path.join(APP_HOME, "mods", MOD)
PY_SRC = os.path.join(HERE, "..", "..", "live-screen")
PY_FILES = ("server.py", "capture.py", "hud.py", "voice.py", "hotkey.py", "requirements.txt", "voice.example.json")
RUNTIME = os.environ.get("CLAUDE_LIVE_HOME") or os.path.join(os.path.expanduser("~"), ".claude", "live-screen")
VENV_PY = os.path.join(RUNTIME, ".venv", "Scripts", "python.exe")
REQ_MARK = os.path.join(RUNTIME, ".venv", "requirements.sha256")
MODEL_NAME = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
MODEL_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/%s.tar.bz2" % MODEL_NAME
MODEL_DIR = os.path.join(RUNTIME, "models", MODEL_NAME)
MCP_JSON = os.path.join(RUNTIME, "live-screen.mcp.json")
VOICE_JSON = os.path.join(RUNTIME, "voice.json")
MIN_PY = (3, 11)
SKIP_RUNTIME = os.environ.get("CLAUDE_LIVE_SKIP_RUNTIME") == "1"  # 시험용: venv·pip·모델 받기를 건너뜀


def mcp_config() -> bytes:
    cfg = {"mcpServers": {"live-screen": {"command": VENV_PY, "args": [os.path.join(RUNTIME, "server.py")]}}}
    return (json.dumps(cfg, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def req_hash() -> str:
    return hashlib.sha256(read_bytes(os.path.join(PY_SRC, "requirements.txt")) or b"").hexdigest()


def runtime_checks() -> tuple:
    if SKIP_RUNTIME:
        return ()
    return (
        Check("파이썬 실행 환경 없음(.venv)", os.path.exists(VENV_PY), "py -3 로 .venv 만들기"),
        Check("파이썬 패키지 낡음", (read_bytes(REQ_MARK) or b"").decode() == req_hash(), "pip install -r requirements.txt"),
        Check("받아쓰기 모델 없음(SenseVoice)", os.path.exists(os.path.join(MODEL_DIR, "model.int8.onnx")), "모델 받기(약 160MB)"),
    )


def plan() -> Plan:
    files = asset_wants(SRC, MOD_DIR, FILES) + asset_wants(PY_SRC, RUNTIME, PY_FILES) + (Want(MCP_JSON, mcp_config()),)
    return Plan(FEATURE, files=files, checks=runtime_checks(),
                present=os.path.exists(os.path.join(MOD_DIR, "main.js")))


def find_python() -> list:
    """3.11 이상 파이썬 — py 런처 먼저, 없으면 이 스크립트를 돌린 파이썬."""
    for cmd in (["py", "-3"], [sys.executable]):
        try:
            r = subprocess.run(cmd + ["-c", "import sys; print(sys.version_info[:2] >= %r)" % (MIN_PY,)],
                               capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode == 0 and r.stdout.strip() == "True":
            return cmd
    sys.exit("파이썬 %d.%d 이상이 필요합니다 — python.org 에서 깔고(py 런처 포함) 다시 돌리세요." % MIN_PY)


def ensure_venv() -> None:
    if not os.path.exists(VENV_PY):
        print("파이썬 실행 환경 만드는 중:", os.path.dirname(os.path.dirname(VENV_PY)))
        subprocess.run(find_python() + ["-m", "venv", os.path.join(RUNTIME, ".venv")], check=True)
    if (read_bytes(REQ_MARK) or b"").decode() != req_hash():
        print("파이썬 패키지 받는 중(처음엔 몇 분)…")
        subprocess.run([VENV_PY, "-m", "pip", "install", "-q", "-r", os.path.join(RUNTIME, "requirements.txt")], check=True)
        with open(REQ_MARK, "w", encoding="utf-8") as f:
            f.write(req_hash())


def ensure_model() -> None:
    if os.path.exists(os.path.join(MODEL_DIR, "model.int8.onnx")):
        return
    models = os.path.dirname(MODEL_DIR)
    os.makedirs(models, exist_ok=True)
    tmp = os.path.join(models, MODEL_NAME + ".tar.bz2")
    print("받아쓰기 모델 받는 중(약 160MB):", MODEL_URL)
    urllib.request.urlretrieve(MODEL_URL, tmp)
    keep = {MODEL_NAME + "/" + n for n in ("model.int8.onnx", "tokens.txt", "LICENSE", "README.md")}
    with tarfile.open(tmp, "r:bz2") as tar:
        members = [m for m in tar.getmembers() if m.name in keep and m.isfile()]
        try:
            tar.extractall(models, members=members, filter="data")
        except TypeError:  # 파이썬 3.11.3 이하 — 고른 파일만 풀므로 경로 밖으로 나갈 일은 없다
            tar.extractall(models, members=members)
    os.remove(tmp)


def install() -> None:
    changed = copy_assets(SRC, MOD_DIR, FILES)
    print("mod 파일:", ", ".join(changed) + " 바꿈" if changed else "그대로")
    changed = copy_assets(PY_SRC, RUNTIME, PY_FILES)
    print("live-screen:", ", ".join(changed) + " 바꿈" if changed else "그대로", "→", RUNTIME)
    write_if_changed(MCP_JSON, mcp_config())
    if not os.path.exists(VOICE_JSON):  # 사용자 설정(마이크·단어) — 있으면 안 건드림
        shutil.copyfile(os.path.join(RUNTIME, "voice.example.json"), VOICE_JSON)
        print("음성 설정 만듦:", VOICE_JSON, "(mic 를 비우면 Windows 기본 마이크)")
    if not SKIP_RUNTIME:
        ensure_venv()
        ensure_model()
    install_tabs_agent_name.refresh()  # my-tabs 가 있으면 Live 버튼을 넣는다


def remove() -> None:
    if os.path.exists(MOD_DIR):
        shutil.rmtree(MOD_DIR, ignore_errors=True)
        print("지움:" if not os.path.exists(MOD_DIR) else "!! 못 지움(앱이 잡고 있는 듯, 손으로 지우세요):", MOD_DIR)
    else:
        print("없음 —", MOD_DIR)
    install_tabs_agent_name.refresh()
    print("실행 환경은 남김(모델·설정 포함):", RUNTIME, "— 필요 없으면 live 세션을 모두 끈 뒤 손으로 지우세요.")


if __name__ == "__main__":
    run_cli(FEATURE, plan, install, remove)
