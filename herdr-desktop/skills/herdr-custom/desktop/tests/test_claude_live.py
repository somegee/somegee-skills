"""claude-live — 설치·제거, my-tabs Live 버튼 패치, mod 의 순수 함수(live 세션 찾기·argv 만들기), live-screen 멈춤말.

  python -m pytest herdr-desktop/skills/herdr-custom/desktop/tests/test_claude_live.py
실행 환경(venv·pip·모델)은 CLAUDE_LIVE_SKIP_RUNTIME=1 로 건너뛴다(test_feature_status.run 이 넣음).
"""
import json
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
DESKTOP = os.path.dirname(HERE)
SCRIPTS = os.path.join(DESKTOP, "scripts")
MAIN_JS = os.path.join(DESKTOP, "assets", "claude-live", "main.js")
LIVE_SCREEN = os.path.join(os.path.dirname(DESKTOP), "live-screen")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, HERE)
import featurelib as fl  # noqa: E402
import install_tabs_agent_name as tabs  # noqa: E402
from patchlib import apply_patches  # noqa: E402
from test_feature_status import home, run, tree  # noqa: E402,F401

NODE = shutil.which("node")


def test_install_twice_then_remove(home):
    assert run(home, "install_claude_live.py", "--status")[0] == fl.EXIT_CODES[fl.MISSING]
    code, out = run(home, "install_claude_live.py")
    assert code == 0 and "바뀜 → 최신" in out, out
    assert sorted(os.listdir(home / "mods" / "claude-live")) == ["live.svg", "main.js", "mod.json"]
    rt = home / "live-screen"
    assert (rt / "server.py").exists() and (rt / "voice.json").exists()
    cfg = json.loads((rt / "live-screen.mcp.json").read_text(encoding="utf-8"))["mcpServers"]["live-screen"]
    assert cfg["args"] == [str(rt / "server.py")] and cfg["command"].endswith("python.exe")

    before = tree(home)
    code, out = run(home, "install_claude_live.py")
    assert code == 0 and "변경 없음" in out, out
    assert tree(home) == before

    (rt / "voice.json").write_text('{"mic": "내 마이크"}', encoding="utf-8")
    run(home, "install_claude_live.py", "--force")
    assert "내 마이크" in (rt / "voice.json").read_text(encoding="utf-8")  # 사용자 설정은 안 덮음

    code, out = run(home, "install_claude_live.py", "--remove")
    assert code == 0, out
    assert not (home / "mods" / "claude-live").exists() and (rt / "server.py").exists()  # 실행 환경은 남김


def test_setup_lists_claude_live_before_my_tabs(home):
    _code, out = run(home, "setup.py")
    names = [ln.split()[0] for ln in out.splitlines() if ln.strip()]
    assert names.index("claude-live") < names.index("my-tabs")


def test_live_patch_only_when_mod_exists(tmp_path, monkeypatch):
    monkeypatch.setattr(tabs, "mod_js", lambda name: str(tmp_path / name / "main.js"))
    assert not any(p in tabs.patches() for p in tabs.LIVE_PATCHES)
    assert not any("claude-live" in new for _old, new in tabs.patches())
    (tmp_path / "claude-live").mkdir()
    (tmp_path / "claude-live" / "main.js").write_text("//", encoding="utf-8")
    assert all(p in tabs.patches() for p in tabs.LIVE_PATCHES)
    assert any('mod: "claude-live"' in new for _old, new in tabs.patches())


def test_live_item_goes_first_in_button_bar():
    bar = [new for old, new in tabs.button_bar_patches(True, True, True, True) if old.startswith(tabs.FILES_BUTTON)][0]
    assert bar.index('id: "live"') < bar.index('id: "resume"') < bar.index('id: "branch"')


def test_live_rule_matches_popup():
    # my-tabs liveRunning() 과 claude-live findLive() 는 같은 조건이어야 버튼 불빛과 팝업이 맞는다
    js = open(MAIN_JS, encoding="utf-8").read()
    for piece in ('t.state === "live"', '.includes("/")', '=== "1"'):
        assert piece in tabs.LIVE_JS and piece in js


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_main_js_pure_functions(tmp_path):
    src = open(MAIN_JS, encoding="utf-8").read()
    body = src[src.index("// ---- 순수 함수"):src.index("// ---- 앱·PC 읽기")]
    head = "const LIVE_LABEL='claude.live';const CLAUDE_EXE_RE=/(^|[\\\\/])claude(\\.exe)?$/i;const NODE_RE=/^node(\\.exe)?$/i;" \
           "const CLI_JS_RE=/claude-code[\\\\/].*cli\\.m?js$/i;const CHILD_DEPTH=3;" \
           "const KEEP_FLAGS=new Set(['--dangerously-skip-permissions','--allow-dangerously-skip-permissions']);" \
           "const KEEP_VALUE_FLAGS=new Set(['--permission-mode','--model','--add-dir','--plugin-dir','--settings']);"
    test = r'''
const live = findLive([{address:"t1",state:"live",labels:{}},{address:"mac/t2",state:"live",labels:{"claude.live":"1"}},
                       {address:"t3",state:"exited",labels:{"claude.live":"1"}},{address:"t4",state:"live",labels:{"claude.live":"1"}}]);
const argv = liveArgv("C:\\x\\live.json", ["claude","--resume","abc","--dangerously-skip-permissions","--model","opus","-c"]);
const found = findClaudeArgv([{ProcessId:2,ParentProcessId:1,Name:"claude.exe",CommandLine:'"C:\\a b\\claude.exe" --model=sonnet'}], 1);
console.log(JSON.stringify({live: live && live.address, argv, found}));
'''
    f = tmp_path / "t.mjs"
    f.write_text(head + body.replace("export function", "function") + test, encoding="utf-8")
    out = json.loads(subprocess.run([NODE, str(f)], capture_output=True, text=True, check=True).stdout)
    assert out["live"] == "t4"
    assert out["argv"] == ["claude", "--mcp-config", "C:\\x\\live.json", "--dangerously-load-development-channels",
                           "server:live-screen", "--dangerously-skip-permissions", "--model", "opus"]
    assert out["found"] == ["C:\\a b\\claude.exe", "--model=sonnet"]


def test_stop_words_only_at_start():
    sys.path.insert(0, LIVE_SCREEN)
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("lv_split", os.path.join(LIVE_SCREEN, "voice.py"))
        src = open(os.path.join(LIVE_SCREEN, "voice.py"), encoding="utf-8").read()
        # sounddevice 등 무거운 import 없이 split_stop 만 시험한다
        ns = {}
        exec("import re\n" + src[src.index("FILLERS = "):], ns)
    finally:
        sys.path.remove(LIVE_SCREEN)
    words = ["멈춰", "멈추고", "그만", "스톱", "정지", "중지", "취소"]
    assert ns["split_stop"]("멈추고 크롬 열어", words) == (True, "크롬 열어")
    assert ns["split_stop"]("야 그만해 메모장 닫아", words) == (True, "메모장 닫아")
    assert ns["split_stop"]("주문 취소 버튼 눌러", words) == (False, "")
    assert ns["split_stop"]("메모장 열어", words) == (False, "")
