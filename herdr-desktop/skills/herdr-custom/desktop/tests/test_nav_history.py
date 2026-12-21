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
OLD_KEYS = {"alt-shift-left": "nav-history.back", "alt-shift-right": "nav-history.forward", "ctrl-shift-h": "nav-history.list"}
OLD_MAC_KEYS = {"alt-shift-left": "nav-history.back", "alt-shift-right": "nav-history.forward", "cmd-shift-h": "nav-history.list"}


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


# ---- 키는 걸지 않는다(예전 판이 건 것만 걷어냄) ----

def test_install_twice_then_remove(home, fake_app):
    assert run_env(home, "--status", fake_app=fake_app)[0] == fl.EXIT_CODES[fl.MISSING]
    code, out = run_env(home, fake_app=fake_app)
    assert code == 0 and "바뀜 → 최신" in out, out
    mod = home / "mods" / "nav-history"
    assert sorted(os.listdir(mod)) == ["LICENSE", "history.js", "main.js", "mod.json"]
    assert sorted(os.listdir(home / "mods" / "top-bar")) == ["main.js", "mod.json"]
    assert global_keys(home) == {}  # 키를 안 건다
    import top_bar
    layout_file = home / "layouts" / "my-main.json"
    assert top_bar.layout_ok(json.loads(layout_file.read_text(encoding="utf-8")))
    assert not [c for c in calls(fake_app) if "nav-history" in c]  # 설치는 앱에 아무 명령도 안 보낸다(켜는 건 사람이 팔레트로)

    before = tree(home)
    code, out = run_env(home, fake_app=fake_app)
    assert code == 0 and "변경 없음" in out, out
    assert tree(home) == before

    code, out = run_env(home, "--remove", fake_app=fake_app)
    assert code == 0, out
    assert not mod.exists() and not (home / "mods" / "top-bar").exists()
    from test_feature_status import LAYOUT
    assert json.loads(layout_file.read_text(encoding="utf-8")) == LAYOUT  # 띠를 빼면 넣기 전 그대로
    assert any("nav-history.stop" in c for c in calls(fake_app))  # 켜 둔 창을 끄고 폴더를 지운다


@pytest.mark.parametrize("old", [OLD_KEYS, OLD_MAC_KEYS])
def test_keys_from_old_version_are_removed_but_others_kept(home, fake_app, old):
    mine = {"alt-shift-h": "pane.swap:left", "alt-shift-left": "pane.swap:left"} if old is OLD_KEYS else {"ctrl-n": "tab.new"}
    keys = {"global": {**old, **mine}, "terminal": {}}
    if old is OLD_KEYS:
        keys["global"]["alt-shift-left"] = "pane.swap:left"  # 사람이 이 키를 다른 동작에 걸었으면 그대로
    (home / "keys.json").write_text(json.dumps(keys), encoding="utf-8")
    assert run_env(home, "--status", fake_app=fake_app)[0] != 0 or old is OLD_KEYS
    code, out = run_env(home, fake_app=fake_app)
    assert code == 0 and "바뀜 → 최신" in out, out
    got = global_keys(home)
    assert not any(v.startswith("nav-history.") for v in got.values())
    assert all(got[k] == v for k, v in mine.items())
    assert run_env(home, "--status", fake_app=fake_app)[0] == 0


def test_missing_keys_json_is_not_created(home, fake_app):
    (home / "keys.json").unlink()
    code, out = run_env(home, fake_app=fake_app)
    assert code == 0, out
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


# ---- 맨 위 띠(top-bar) — ← → 아이콘과 창 버튼. 탭 줄(my-tabs)의 창 버튼은 끈다 ----

BAR_ASSET = os.path.join(DESKTOP, "assets", "top-bar")

FAKE_TABS_FOR_NAV = "\n".join([
    'import { View, div } from "gpui-kit";',
    'import { spaces, panes, run, openOverlay, theme, window } from "herdr";',
    "export default class Tabs extends View {",
    "  render() {",
    "    const w = window();",
    "    const button = (id, label, action) => div().id(id).on_click(action).child(label);",
    "    return h_flex()",
    '      .child(h_flex().id("tab-scroll").flex_1().min_w(0).h_full())',
    '      .when(w?.buttons, el => el.child(button("minimize", "-", () => run("window.minimize"))));',
    "  }",
    "}",
    "",
])


def nav_patched():
    import install_tabs_agent_name as tabs
    from patchlib import apply_patches
    return apply_patches(FAKE_TABS_FOR_NAV, tabs.NAV_PATCHES, "tabs")


def bar_js():
    with open(os.path.join(BAR_ASSET, "main.js"), encoding="utf-8") as f:
        return f.read()


def test_tabs_window_buttons_off_only_when_nav_installed(tmp_path, monkeypatch):
    import install_tabs_agent_name as tabs
    monkeypatch.setattr(tabs, "mod_js", lambda name: str(tmp_path / name / "main.js"))
    assert not any(p in tabs.patches() for p in tabs.NAV_PATCHES)
    (tmp_path / "nav-history").mkdir()
    (tmp_path / "nav-history" / "main.js").write_text("//", encoding="utf-8")
    assert all(p in tabs.patches() for p in tabs.NAV_PATCHES)
    out = nav_patched()
    assert ".when(false && w?.buttons" in out
    assert 'button("nav-back"' not in out  # ← → 는 탭 줄이 아니라 맨 위 띠에


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_nav_patched_tabs_parses(tmp_path):
    p = tmp_path / "tabs.mjs"
    p.write_text(nav_patched(), encoding="utf-8")
    r = subprocess.run([NODE, "--check", str(p)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_top_bar_asset_parses(tmp_path):
    p = tmp_path / "bar.mjs"
    p.write_text(bar_js(), encoding="utf-8")
    r = subprocess.run([NODE, "--check", str(p)], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr


def test_top_bar_draws_arrows_left_and_window_buttons_right():
    src = bar_js()
    order = [src.index(s) for s in ('button("nav-back"', 'button("nav-forward"', "div().flex_1()", 'button("minimize"')]
    assert order == sorted(order)
    assert "on_mouse_down(\"left\", stop)" in src  # 버튼을 눌러도 창이 끌리지 않게
    with open(os.path.join(BAR_ASSET, "mod.json"), encoding="utf-8") as f:
        assert json.load(f)["place"] == "none"


def nav_click_js():
    """top-bar main.js 의 ← → 처리 부분(상수 + navClick) — 시험 틀에 그대로 넣는다."""
    src = bar_js()
    return src[src.index("const NAV_MOD"):src.index("export default class")]


NAV_CLICK_HARNESS = r"""
const files = new Set(FILES);
const calls = [];
let now = 1000000;
Date.now = () => now;
const appHome = () => "C:/me/herdr-app/";
const readTextFile = async (p) => { if (p.includes("BROKEN")) throw new Error("io"); return files.has(p) ? "x" : null; };
const run = (name) => calls.push(["run", name]);
const openOverlay = (spec) => calls.push(["open", spec]);
const pending = [];
const cx = { spawn: (body) => pending.push(body(cx)) };
NAV_JS
(async () => {
  for (const [dir, wait] of CLICKS) { now += wait; navClick(dir, cx); await Promise.all(pending.splice(0)); }
  console.log(JSON.stringify(calls));
})();
"""
BASE = "C:/me/herdr-app/data/nav-history"  # appHome() 끝의 / 는 떼고 붙인다


def nav_clicks(files, clicks):
    script = (NAV_CLICK_HARNESS.replace("FILES", json.dumps(files)).replace("CLICKS", json.dumps(clicks))
              .replace("NAV_JS", nav_click_js()))
    r = subprocess.run([NODE, "-e", script], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


START = ["open", {"mod": "nav-history", "kind": "window", "frame": "none", "width": 2, "height": 2, "at": {"x": 0, "y": 0}}]


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_icon_starts_mod_when_never_started():
    # 기록 파일이 없으면(설치 뒤 한 번도 안 켬) 명령 대신 켠다 — 5초 안에 또 누르면 다시 켜지 않는다, 지나면 다시 켠다
    got = nav_clicks([], [["back", 0], ["back", 1000], ["forward", 6000]])
    assert got == [START, START]


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_icon_sends_command_when_running():
    got = nav_clicks([BASE + "/history.json"], [["back", 0], ["forward", 10]])
    assert got == [["run", "nav-history.menu-back"], ["run", "nav-history.menu-forward"]]


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_icon_restarts_after_stop():
    # Nav history: stop 뒤(off 있음)에도 아이콘을 누르면 다시 켠다 — start 역할이 off 를 지운다
    assert nav_clicks([BASE + "/history.json", BASE + "/off"], [["back", 0]]) == [START]


def test_start_overlay_matches_upstream_start_role():
    """아이콘이 여는 창은 원본의 'start' 역할에 기대므로, 원본이 그 약속을 바꾸면 여기서 걸린다."""
    with open(os.path.join(ASSET, "main.js"), encoding="utf-8") as f:
        src = f.read()
    assert 'this.role = p.role ?? "start";' in src  # 역할 없이 열면 start
    assert "await fs.unlink(offPath())" in src  # start 가 off 를 지운다
    assert "if (p.overlay) closeOverlay(p.overlay);" in src  # 켜고 스스로 닫힌다
    assert "return `${home()}/data/${NAME}`;" in src and "/history.json`" in src and "/off`" in src
    size = re.search(r"const NAV_START_SIZE = (\d+);", bar_js()).group(1)
    assert "const SIZE = %s;" % size in src
    with open(os.path.join(ASSET, "mod.json"), encoding="utf-8") as f:
        start = next(p for p in json.load(f)["palette"] if p["title"] == "Nav history: start")
    assert start == {**start, "command": "mod.open", "args": {"name": "nav-history"}}  # 팔레트도 역할 없이 연다


def test_status_shows_run_state(home, fake_app):
    assert run_env(home, fake_app=fake_app)[0] == 0
    code, out = run_env(home, "--status", fake_app=fake_app)
    assert code == 0 and "아직 안 켬" in out, out
    data = home / "data" / "nav-history"
    data.mkdir(parents=True)
    (data / "history.json").write_text("{}", encoding="utf-8")
    code, out = run_env(home, "--status", fake_app=fake_app)
    assert code == 0 and "켜짐" in out, out
    (data / "off").write_text("stopped", encoding="utf-8")
    code, out = run_env(home, "--status", fake_app=fake_app)
    assert code == 0 and "꺼 둠" in out, out


def test_window_button_anchor_exists_in_installed_tabs_source():
    path = os.path.expanduser("~/.config/herdr-app/mods/tabs/main.js")
    if not os.path.exists(path):
        pytest.skip("앱 원본 tabs 없음")
    import install_tabs_agent_name as tabs
    with open(path, encoding="utf-8") as f:
        assert f.read().count(tabs.WIN_ANCHOR) == 1


def test_top_bar_window_icons_exist_in_shipped_tabs():
    d = os.path.expanduser("~/.config/herdr-app/mods/tabs")
    if not os.path.isdir(d):
        pytest.skip("앱 원본 tabs 없음")
    for name in re.findall(r"mods/tabs/([a-z-]+)\.svg", bar_js()):
        assert os.path.exists(os.path.join(d, name + ".svg")), name
    assert "win-restore" in bar_js() and os.path.exists(os.path.join(d, "win-restore.svg"))


# ---- 앱 버전 문턱 ----

def test_old_app_is_refused_with_reason(home, fake_app):
    code, out = run_env(home, "--status", fake_app=fake_app, version="0.1.15")
    assert code == fl.EXIT_CODES[fl.ERROR] and "0.1.16" in out and "0.1.15" in out, out
    code, out = run_env(home, fake_app=fake_app, version="0.1.15")
    assert code != 0 and not (home / "mods" / "nav-history").exists(), out


def test_version_read_from_stderr_too(home, fake_app):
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


def test_setup_lists_nav_history_before_my_tabs(home, fake_app):
    code, out = run_env(home, "--choices", "--json", fake_app=fake_app, script="setup.py")
    data = json.loads(out)
    groups = {g["title"]: [f["name"] for f in g["features"]] for g in data["groups"]}
    assert "nav-history" in groups["키·설정"]
    assert all(len(names) <= 4 for names in groups.values())  # 질문 하나에 선택지 4개까지
    nav = next(f for g in data["groups"] for f in g["features"] if f["name"] == "nav-history")
    assert nav["needs"] == ["my-tabs"]
    _c, status = run_env(home, fake_app=fake_app, script="setup.py")
    names = [ln.split()[0] for ln in status.splitlines() if ln and not ln.startswith(" ")]
    assert names.index("nav-history") < names.index("my-tabs")


def test_installed_main_wraps_checking_for_apps_without_it():
    """macOS 앱 0.1.21 의 herdr 모듈엔 checking 이 없다 → 설치본은 이름 import 대신 네임스페이스로(0.35.0). assets 원본은 그대로."""
    import install_nav_history as nh
    import appcheck
    src = open(os.path.join(nh.SRC, "main.js"), "rb").read()
    out = nh.compat_main(src).decode("utf-8")
    assert "checking," in src.decode("utf-8")  # 원본은 이름 import(해시 테스트가 지킴)
    no_checking = {"herdr": {"focused", "panes", "spaces", "layout", "run", "props", "theme", "appHome", "readTextFile",
                             "openOverlay", "closeOverlay", "nextCommand", "notify", "shared"}}
    assert appcheck.missing_imports(out, no_checking) == []
    assert 'typeof herdrCompat.checking === "function"' in out
    assert nh.compat_main(nh.compat_main(src)) == nh.compat_main(src)  # 두 번 걸어도 같음
