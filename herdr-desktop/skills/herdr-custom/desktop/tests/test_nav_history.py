"""nav-history — 원본 고정(commit·해시), 설치·제거, 윈도우·맥 키, 앱 버전 문턱, 원본의 기록 시험.

  python -m pytest herdr-desktop/skills/herdr-custom/desktop/tests/test_nav_history.py
"""
import hashlib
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
ASSET = os.path.join(DESKTOP, "assets", "nav-history")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, HERE)
import featurelib as fl  # noqa: E402
from test_feature_status import home, run, tree  # noqa: E402,F401  같은 가짜 앱 폴더

NODE = shutil.which("node")
WIN_KEYS = {"alt-shift-left": "nav-history.back", "alt-shift-right": "nav-history.forward", "ctrl-shift-h": "nav-history.list"}
MAC_KEYS = {"alt-shift-left": "nav-history.back", "alt-shift-right": "nav-history.forward", "cmd-shift-h": "nav-history.list"}


FAKE_APP_BAT = "@echo off\r\necho %*>> \"%~dp0calls.log\"\r\nif \"%1\"==\"--version\" echo herdr-app %FAKE_APP_VERSION% 1>&2\r\nexit /b 0\r\n"
FAKE_APP_SH = "#!/bin/sh\necho \"$@\" >> \"$(dirname \"$0\")/calls.log\"\n[ \"$1\" = \"--version\" ] && echo \"herdr-app $FAKE_APP_VERSION\" >&2\nexit 0\n"


@pytest.fixture
def fake_app(tmp_path):
    """가짜 herdr-app — 시험이 이 PC 에 켜져 있는 진짜 앱에 명령(nav-history.stop 등)을 보내지 않게 PATH 맨 앞에 둔다.
    부르면 calls.log 에 인자를 남기고, --version 은 FAKE_APP_VERSION 을 stderr 로 찍는다(앱 판마다 어느 쪽인지 달라서)."""
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    if os.name == "nt":
        (bin_dir / "herdr-app.bat").write_bytes(FAKE_APP_BAT.encode("ascii"))
    else:
        exe = bin_dir / "herdr-app"
        exe.write_text(FAKE_APP_SH, encoding="utf-8")
        exe.chmod(0o755)
    return bin_dir


def calls(fake_app):
    log = fake_app / "calls.log"
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def run_env(home, *args, fake_app, version="0.1.20", script="install_nav_history.py", **env):
    path = (os.path.join(SCRIPTS, script) if script != "setup.py" else os.path.join(DESKTOP, script))
    full = {**os.environ, "HERDR_APP_HOME": str(home), "PYTHONIOENCODING": "utf-8", "FAKE_APP_VERSION": version,
            "PATH": str(fake_app) + os.pathsep + os.environ.get("PATH", ""), "LOCALAPPDATA": str(fake_app), **env}
    r = subprocess.run([sys.executable, path, *args], capture_output=True, env=full, timeout=60)
    return r.returncode, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")


def global_keys(home):
    return json.loads((home / "keys.json").read_text(encoding="utf-8")).get("global", {})


def read_normalized(path):
    with open(path, "rb") as f:
        return f.read().replace(b"\r\n", b"\n")


# ---- 원본 고정 ----

def upstream():
    with open(os.path.join(ASSET, "UPSTREAM.json"), encoding="utf-8") as f:
        return json.load(f)


def test_vendored_files_match_pinned_hashes():
    """원본 파일이 조금이라도 바뀌면 여기서 걸린다 — 올릴 땐 새 commit 코드를 검토하고 UPSTREAM.json 을 같이 고친다."""
    up = upstream()
    assert re.fullmatch(r"[0-9a-f]{40}", up["commit"])
    for name, meta in up["files"].items():
        got = hashlib.sha256(read_normalized(os.path.join(ASSET, name))).hexdigest()
        assert got == meta["sha256"], name


def test_vendored_version_matches_pin():
    with open(os.path.join(ASSET, "main.js"), encoding="utf-8") as f:
        assert 'export const VERSION = "%s";' % upstream()["version"] in f.read()


def test_mod_json_has_no_layout_slot():
    with open(os.path.join(ASSET, "mod.json"), encoding="utf-8") as f:
        assert json.load(f)["place"] == "none"


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_upstream_history_tests_pass():
    r = subprocess.run([NODE, "--test", os.path.join(HERE, "nav_history_upstream.test.mjs")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


# ---- 키: 윈도우·맥 ----

def test_wanted_keys_per_platform(monkeypatch):
    import install_nav_history as nav
    monkeypatch.delenv("HERDR_CUSTOM_PLATFORM", raising=False)
    monkeypatch.setattr(sys, "platform", "win32")
    assert {k: a for _g, k, a in nav.wanted_keys()} == WIN_KEYS
    monkeypatch.setattr(sys, "platform", "darwin")
    assert {k: a for _g, k, a in nav.wanted_keys()} == MAC_KEYS
    monkeypatch.setenv("HERDR_CUSTOM_PLATFORM", "win32")
    assert {k: a for _g, k, a in nav.wanted_keys()} == WIN_KEYS
    assert {k: a for _g, k, a in nav.wanted_keys(every_platform=True)} == {**WIN_KEYS, **MAC_KEYS}


@pytest.mark.parametrize("platform, expected", [("win32", WIN_KEYS), ("darwin", MAC_KEYS)])
def test_install_twice_then_remove(home, fake_app, platform, expected):
    env = {"HERDR_CUSTOM_PLATFORM": platform}
    assert run_env(home, "--status", fake_app=fake_app, **env)[0] == fl.EXIT_CODES[fl.MISSING]
    code, out = run_env(home, fake_app=fake_app, **env)
    assert code == 0 and "바뀜 → 최신" in out, out
    mod = home / "mods" / "nav-history"
    assert sorted(os.listdir(mod)) == ["LICENSE", "history.js", "main.js", "mod.json"]
    assert global_keys(home) == expected
    assert not [c for c in calls(fake_app) if "nav-history" in c]  # 설치는 앱에 아무 명령도 안 보낸다(켜는 건 사람이 팔레트로)

    before = tree(home)
    code, out = run_env(home, fake_app=fake_app, **env)
    assert code == 0 and "변경 없음" in out, out
    assert tree(home) == before

    code, out = run_env(home, "--remove", fake_app=fake_app, **env)
    assert code == 0, out
    assert not mod.exists() and global_keys(home) == {}
    assert any("nav-history.stop" in c for c in calls(fake_app))  # 켜 둔 창을 끄고 폴더를 지운다


def test_remove_finds_keys_of_the_other_platform(home, fake_app):
    assert run_env(home, fake_app=fake_app, HERDR_CUSTOM_PLATFORM="darwin")[0] == 0
    assert "cmd-shift-h" in global_keys(home)
    assert run_env(home, "--remove", fake_app=fake_app, HERDR_CUSTOM_PLATFORM="win32")[0] == 0
    assert global_keys(home) == {}


def test_other_keys_are_kept(home, fake_app):
    keys = {"global": {"alt-shift-left": "pane.swap:left", "ctrl-n": "tab.new"}, "terminal": {}}
    (home / "keys.json").write_text(json.dumps(keys), encoding="utf-8")
    code, out = run_env(home, fake_app=fake_app, HERDR_CUSTOM_PLATFORM="win32")
    assert code == 0 and "바뀜 → 최신" in out and "건너뜀" in out, out
    got = global_keys(home)
    assert got["alt-shift-left"] == "pane.swap:left" and got["ctrl-n"] == "tab.new"  # 사람이 건 키는 그대로
    assert got["alt-shift-right"] == "nav-history.forward" and got["ctrl-shift-h"] == "nav-history.list"
    code, _ = run_env(home, "--remove", fake_app=fake_app, HERDR_CUSTOM_PLATFORM="win32")
    assert code == 0
    assert global_keys(home) == {"alt-shift-left": "pane.swap:left", "ctrl-n": "tab.new"}


def test_missing_keys_json_is_not_created(home, fake_app):
    """앱이 아직 한 번도 안 켜졌으면 keys.json 이 없다 — 우리가 새로 만들면 앱 기본 키가 사라진다."""
    (home / "keys.json").unlink()
    code, out = run_env(home, fake_app=fake_app)
    assert code == 0 and "keys.json 없음" in out, out
    assert not (home / "keys.json").exists()
    assert (home / "mods" / "nav-history" / "main.js").exists()


@pytest.mark.parametrize("text", ["{bad", "[]", '{"global": []}', '{"global": null}'])
def test_odd_keys_json_never_overwritten_and_never_crashes(home, fake_app, text):
    (home / "keys.json").write_text(text, encoding="utf-8")
    for args in ((), ("--status",), ("--remove",)):
        code, out = run_env(home, *args, fake_app=fake_app)
        assert "Traceback" not in out, out
    assert (home / "keys.json").read_text(encoding="utf-8") == text  # 사람이 쓴 파일은 그대로


def test_hand_edited_mod_stops_without_force(home, fake_app):
    assert run_env(home, fake_app=fake_app)[0] == 0
    main = home / "mods" / "nav-history" / "main.js"
    main.write_text(main.read_text(encoding="utf-8") + "\n// 손으로 고침\n", encoding="utf-8")
    code, out = run_env(home, fake_app=fake_app)
    assert code == fl.EXIT_CODES[fl.HAND] and "멈춤" in out, out


# ---- 앱 버전 문턱 ----

def test_old_app_is_refused_with_reason(home, fake_app):
    code, out = run_env(home, "--status", fake_app=fake_app, version="0.1.15")
    assert code == fl.EXIT_CODES[fl.ERROR] and "0.1.16" in out and "0.1.15" in out, out
    code, out = run_env(home, fake_app=fake_app, version="0.1.15")
    assert code != 0 and not (home / "mods" / "nav-history").exists(), out


def test_version_read_from_stderr_too(home, fake_app):
    """가짜 앱은 --version 을 stderr 로 찍는다 — 그래도 문턱이 작동해야 한다."""
    assert run_env(home, "--status", fake_app=fake_app, version="0.1.20")[0] == fl.EXIT_CODES[fl.MISSING]
    assert run_env(home, "--status", fake_app=fake_app, version="0.1.16")[0] == fl.EXIT_CODES[fl.MISSING]


def test_unknown_app_version_does_not_block(monkeypatch):
    import install_nav_history as nav
    monkeypatch.setattr(nav, "app_version", lambda: None)
    assert not nav.plan().error


def test_every_feature_has_one_line_blurb():
    import setup
    assert set(setup.BLURB) == set(setup.BY_NAME)
    assert all(text.strip().endswith(".") for text in setup.BLURB.values())


def test_setup_lists_nav_history_in_keys_group(home, fake_app):
    code, out = run_env(home, "--choices", "--json", fake_app=fake_app, script="setup.py")
    groups = {g["title"]: [f["name"] for f in g["features"]] for g in json.loads(out)["groups"]}
    assert "nav-history" in groups["키·설정"]
    assert all(len(names) <= 4 for names in groups.values())  # 질문 하나에 선택지 4개까지
