"""claude-branch — 설치·제거, my-tabs Branch 버튼 패치, mod 의 순수 함수(갈래 argv 만들기).

  python -m pytest herdr-desktop/skills/herdr-custom/desktop/tests/test_claude_branch.py
"""
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
DESKTOP = os.path.dirname(HERE)
SCRIPTS = os.path.join(DESKTOP, "scripts")
MAIN_JS = os.path.join(DESKTOP, "assets", "claude-branch", "main.js")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, HERE)
import featurelib as fl  # noqa: E402
import install_tabs_agent_name as tabs  # noqa: E402
from patchlib import apply_patches  # noqa: E402
from test_feature_status import home, run, tree  # noqa: E402,F401  같은 가짜 앱 폴더

NODE = shutil.which("node")


def test_install_twice_then_remove(home):
    assert run(home, "install_claude_branch.py", "--status")[0] == fl.EXIT_CODES[fl.MISSING]
    code, out = run(home, "install_claude_branch.py")
    assert code == 0 and "바뀜 → 최신" in out, out
    mod = home / "mods" / "claude-branch"
    assert sorted(os.listdir(mod)) == ["branch.svg", "main.js", "mod.json"]

    before = tree(home)
    code, out = run(home, "install_claude_branch.py")
    assert code == 0 and "변경 없음" in out, out
    assert tree(home) == before

    code, out = run(home, "install_claude_branch.py", "--remove")
    assert code == 0, out
    assert not mod.exists()


def test_setup_lists_claude_branch_before_my_tabs(home):
    _code, out = run(home, "setup.py")
    names = [ln.split()[0] for ln in out.splitlines() if ln.strip()]
    assert names.index("claude-branch") < names.index("my-tabs")


FAKE_TABS = "\n".join([
    "    return h_flex().size_full().min_w(0).px(10)",
    tabs.FILES_BUTTON,
    "",
])


def test_branch_patch_only_when_mod_exists(tmp_path, monkeypatch):
    monkeypatch.setattr(tabs, "mod_js", lambda name: str(tmp_path / name / "main.js"))
    assert not any(p in tabs.patches() for p in tabs.BRANCH_PATCHES)
    (tmp_path / "claude-branch").mkdir()
    (tmp_path / "claude-branch" / "main.js").write_text("//", encoding="utf-8")
    assert all(p in tabs.patches() for p in tabs.BRANCH_PATCHES)


def test_branch_button_sits_after_notes_left_of_files():
    out = apply_patches(FAKE_TABS, tabs.RESUME_PATCHES[2:] + tabs.NOTES_PATCHES[:1] + tabs.BRANCH_PATCHES, "tabs")
    lines = [ln.strip() for ln in out.splitlines()]
    order = [i for i, ln in enumerate(lines) if "resumeButton()" in ln or '"Notes"' in ln
             or 'id("claude-branch")' in ln or '"Files"' in ln]
    assert len(order) == 4 and order == sorted(order)
    assert 'mod: "claude-branch"' in out and "mods/claude-branch/branch.svg" in out


def mod_pure_source():
    with open(MAIN_JS, encoding="utf-8") as f:
        src = f.read().split("// ---- 지금 보고 있는 터미널 ----")[0]
    src = re.sub(r"^import .*$", "", src, flags=re.M)
    return src.replace("export ", "").replace("const checking =", "const _checking =")


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_branch_argv(tmp_path):
    sid = "0ed30cb5-0830-4bcd-b41d-ebbafde413a3"
    script = "const herdrApi = {};\n" + mod_pure_source() + "\n".join([
        "const exe = 'C:\\\\Users\\\\u\\\\.local\\\\bin\\\\claude.exe';",
        "console.log(JSON.stringify({",
        "  bypass: branchArgv('%s', [exe, '--dangerously-skip-permissions'])," % sid,
        "  mixed: keptFlags([exe, '--resume', 'old', '--model', 'opus', '--permission-mode=plan', '-c',",
        "    '--fork-session', '--session-id', 'x', 'hello', '--add-dir', 'D:\\\\w', '--verbose']),",
        "  dangling: keptFlags([exe, '--model']), valueIsFlag: keptFlags([exe, '--model', '--dangerously-skip-permissions']),",
        "  none: keptFlags(null),",
        "  named: branchArgv('s', [exe], 'a_br'),",
        "  b1: branchName('작업 A', []), b2: branchName('x', ['x_br']), b3: branchName('x_br', ['x_br2']),",
        "  b4: branchName('x_br2', []), bNull: branchName(null, []),",
        "  t1: baseTitle('\u2733 herdr 작업'), t2: baseTitle('\u2810 일하는 중'), t3: baseTitle('Claude Code'),",
        "  t4: baseTitle('claude · resume'), t5: baseTitle(''), t6: baseTitle(null),",
        "  isExe: isClaudeProcess({argv: [exe]}), isBare: isClaudeProcess({argv: ['claude']}),",
        "  notShell: isClaudeProcess({argv: ['pwsh.exe']}), notNull: isClaudeProcess(null),",
        "  notLookalike: isClaudeProcess({argv: ['claude-helper.exe']}),",
        "}));",
    ])
    p = tmp_path / "pure.mjs"
    p.write_text(script, encoding="utf-8")
    r = subprocess.run([NODE, str(p)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got["bypass"] == ["claude", "--resume", sid, "--fork-session", "--dangerously-skip-permissions"]
    assert got["mixed"] == ["--model", "opus", "--permission-mode=plan", "--add-dir", "D:\\w"]
    assert got["dangling"] == [] and got["valueIsFlag"] == ["--dangerously-skip-permissions"]
    assert got["none"] == []
    assert got["named"] == ["claude", "--resume", "s", "--fork-session", "--name", "a_br"]
    assert got["b1"] == "작업 A_br" and got["b2"] == "x_br2" and got["b3"] == "x_br3"
    assert got["b4"] == "x_br" and got["bNull"] is None
    assert got["t1"] == "herdr 작업" and got["t2"] == "일하는 중"
    assert got["t3"] is None and got["t4"] is None and got["t5"] is None and got["t6"] is None
    assert got["isExe"] and got["isBare"]
    assert not (got["notShell"] or got["notNull"] or got["notLookalike"])


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_claude_under_shell(tmp_path):
    """Windows 셸 탭: foreground 가 셸이라 셸 아래 claude 프로세스 CommandLine 에서 argv 를 찾는다."""
    procs = [
        {"ProcessId": 10, "ParentProcessId": 1, "Name": "pwsh.exe", "CommandLine": "pwsh.exe"},
        {"ProcessId": 11, "ParentProcessId": 10, "Name": "claude.exe",
         "CommandLine": '"C:\\x y\\claude.exe" --resume abc --dangerously-skip-permissions'},
        {"ProcessId": 20, "ParentProcessId": 1, "Name": "pwsh.exe", "CommandLine": "pwsh.exe"},
        {"ProcessId": 21, "ParentProcessId": 20, "Name": "cmd.exe", "CommandLine": 'cmd /c "C:\\npm\\claude.cmd" --model opus'},
        {"ProcessId": 22, "ParentProcessId": 21, "Name": "node.exe",
         "CommandLine": '"C:\\node\\node.exe" "C:\\npm\\node_modules\\@anthropic-ai\\claude-code\\cli.js" --model opus'},
        {"ProcessId": 30, "ParentProcessId": 1, "Name": "pwsh.exe", "CommandLine": "pwsh.exe"},
        {"ProcessId": 31, "ParentProcessId": 30, "Name": "node.exe", "CommandLine": "node server.js"},
    ]
    script = "const herdrApi = {};\n" + mod_pure_source() + "\n".join([
        "const procs = %s;" % json.dumps(procs),
        "const split = splitCommandLine(procs[1].CommandLine);",
        "console.log(JSON.stringify({",
        "  split, kept: keptFlags(split), empty: splitCommandLine(''), quotedEmpty: splitCommandLine('a \"\" b'),",
        "  native: findClaudeArgv(procs, 10), npm: findClaudeArgv(procs, 20), other: findClaudeArgv(procs, 30),",
        "  none: findClaudeArgv(procs, 99), nullList: findClaudeArgv(null, 10),",
        "}));",
    ])
    p = tmp_path / "under.mjs"
    p.write_text(script, encoding="utf-8")
    r = subprocess.run([NODE, str(p)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got["split"] == ["C:\\x y\\claude.exe", "--resume", "abc", "--dangerously-skip-permissions"]
    assert got["kept"] == ["--dangerously-skip-permissions"]
    assert got["empty"] == [] and got["quotedEmpty"] == ["a", "", "b"]
    assert got["native"][0] == "C:\\x y\\claude.exe"
    assert got["npm"] == ["claude", "--model", "opus"]
    assert got["other"] is None and got["none"] is None and got["nullList"] is None


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_remote_machine_and_ps(tmp_path):
    """다른 기기 탭(0.20.3): 주소에서 기기 이름, 그 기기 ps 출력에서 셸 아래 claude 를 찾는다."""
    ps = "\n".join([
        "      1       0 /sbin/init",
        "   3288762       1 bash -i",
        "   3288775 3288762 /home/u/.local/bin/claude --dangerously-skip-permissions --model opus",
        "   4000000       1 bash -i",
        "   4000001 4000000 node /usr/lib/node_modules/@anthropic-ai/claude-code/cli.js --permission-mode plan",
        "garbage line",
    ])
    script = "const herdrApi = {};\n" + mod_pure_source() + "\n".join([
        "const procs = psToProcs(%s);" % json.dumps(ps),
        "console.log(JSON.stringify({",
        "  m1: machineOf('homeserver/t70'), m2: machineOf('t9q'), m3: machineOf(null),",
        "  n: procs.length, name: procs[2].Name,",
        "  native: findClaudeArgv(procs, 3288762), npm: findClaudeArgv(procs, 4000000), none: findClaudeArgv(procs, 999),",
        "}));",
    ])
    p = tmp_path / "remote.mjs"
    p.write_text(script, encoding="utf-8")
    r = subprocess.run([NODE, str(p)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert got["m1"] == "homeserver" and got["m2"] is None and got["m3"] is None
    assert got["n"] == 5 and got["name"] == "claude"
    assert got["native"] == ["/home/u/.local/bin/claude", "--dangerously-skip-permissions", "--model", "opus"]
    assert got["npm"] == ["claude", "--permission-mode", "plan"]
    assert got["none"] is None  # 없는 셸 pid


def test_remote_tabs_not_blocked():
    with open(MAIN_JS, encoding="utf-8") as f:
        src = f.read()
    assert "다른 기기의 탭은 아직" not in src
    assert "claudeUnder(fg ?? info, target.machine)" in src


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_mod_parses(tmp_path):
    p = tmp_path / "main.mjs"
    shutil.copy(MAIN_JS, p)
    r = subprocess.run([NODE, "--check", str(p)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_local_mac_uses_ps(tmp_path):
    """macOS 이 PC(0.35.0): PowerShell 대신 ps. 로그인 셸은 argv0 이 '-zsh'."""
    ps = "\n".join([
        "  501   1 -zsh",
        "  777 501 /Users/me/.local/bin/claude --permission-mode acceptEdits",
    ])
    script = "const herdrApi = {};\n" + mod_pure_source() + "\n".join([
        "console.log(JSON.stringify({",
        "  win: processLister('windows', null), mac: processLister('macos', null), linux: processLister('linux', null),",
        "  remoteFromWin: processLister('windows', 'homeserver'), unknown: processLister(undefined, null),",
        "  argv: findClaudeArgv(psToProcs(%s), 501)," % json.dumps(ps),
        "}));",
    ])
    p = tmp_path / "mac.mjs"
    p.write_text(script, encoding="utf-8")
    r = subprocess.run([NODE, str(p)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    assert (got["win"], got["mac"], got["linux"], got["remoteFromWin"]) == ("powershell", "ps", "ps", "ps")
    assert got["unknown"] == "ps"
    assert got["argv"] == ["/Users/me/.local/bin/claude", "--permission-mode", "acceptEdits"]
