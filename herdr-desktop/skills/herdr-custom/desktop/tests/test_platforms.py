"""플랫폼 가르기(0.35.0) — 맥이 없는 PC 에서도 HERDR_CUSTOM_PLATFORM=darwin 으로 macOS 길을 끝까지 돌려 본다.

  python -m pytest herdr-desktop/skills/herdr-custom/desktop/tests/test_platforms.py
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DESKTOP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(DESKTOP, "scripts"))
sys.path.insert(0, HERE)
import featurelib as fl  # noqa: E402
import platforms  # noqa: E402
from test_feature_status import home  # noqa: E402,F401  같은 가짜 앱 폴더


def run_as(home, platform, script, *args):
    env = {**os.environ, "HERDR_APP_HOME": str(home), "PYTHONIOENCODING": "utf-8", "HERDR_CUSTOM_PLATFORM": platform}
    path = os.path.join(DESKTOP, script) if script == "setup.py" else os.path.join(DESKTOP, "scripts", script)
    r = subprocess.run([sys.executable, path, *args], capture_output=True, env=env, timeout=90)
    return r.returncode, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")


def test_platform_names(monkeypatch):
    for raw, want in (("win32", "windows"), ("darwin", "macos"), ("macos", "macos"), ("linux", "linux")):
        monkeypatch.setenv("HERDR_CUSTOM_PLATFORM", raw)
        assert platforms.current() == want


def test_image_paste_mac_installs_without_build_and_ctrl_shift_v(home):
    code, out = run_as(home, "darwin", "install_image_paste.py")
    assert code == 0 and "바뀜 → 최신" in out, out
    mod = home / "mods" / "image-paste"
    assert sorted(os.listdir(mod)) == ["main.js", "mod.json", "previous-keys.json"]  # clipimg.cs·exe 없음
    keys = json.loads((home / "keys.json").read_text(encoding="utf-8"))
    assert keys["terminal"] == {"ctrl-shift-v": "image-paste.paste", "cmd-v": "image-paste.paste"}
    assert run_as(home, "darwin", "install_image_paste.py", "--status")[0] == 0
    code, out = run_as(home, "darwin", "install_image_paste.py", "--remove")
    assert code == 0, out
    keys = json.loads((home / "keys.json").read_text(encoding="utf-8"))
    assert keys["terminal"] == {}  # macOS 앱 기본엔 없는 키라 지움(Windows 는 terminal.paste 로 되돌림)
    assert "/tmp/herdr-paste" in out


def test_image_paste_mod_has_mac_path():
    src = open(os.path.join(DESKTOP, "assets", "image-paste", "main.js"), encoding="utf-8").read()
    assert 'window()?.platform === "macos"' in src and "osascript" in src and "«class PNGf»" in src


def test_newtab_key_unsupported_on_mac_and_left_out_of_choices(home):
    code, out = run_as(home, "darwin", "setup.py", "--choices", "--json")
    assert code == 0, out
    data = json.loads(out[out.index("{"):])
    names = [f["name"] for g in data["groups"] for f in g["features"]]
    assert data["platform"] == "macos" and "newtab-key" not in names
    why = {u["name"]: u["why"] for u in data["unsupported"]}
    assert sorted(why) == ["dictation", "newtab-key"] and "Cmd+T" in why["newtab-key"]
    assert all(f["platforms"] for g in data["groups"] for f in g["features"])
    _code, table = run_as(home, "darwin", "setup.py")
    assert "newtab-key   이 플랫폼 미지원" in table


def test_newtab_key_listed_on_windows(home):
    code, out = run_as(home, "win32", "setup.py", "--choices", "--json")
    data = json.loads(out[out.index("{"):])
    assert "newtab-key" in [f["name"] for g in data["groups"] for f in g["features"]] and data["unsupported"] == []


def test_apply_skips_unsupported(home):
    code, out = run_as(home, "darwin", "setup.py", "--apply", "newtab-key")
    assert "[newtab-key] 건너뜀" in out, out
    keys = json.loads((home / "keys.json").read_text(encoding="utf-8"))
    assert "ctrl-n" not in keys.get("global", {})


def test_all_patch_misses_are_listed_not_just_first():
    import patchlib
    src = "a b c"
    try:
        patchlib.apply_patches(src, [("x", "1"), ("b", "B"), ("y", "2")], "tabs")
    except fl.PatchError as e:
        msg = str(e.code)
    assert "2곳" in msg and "x" in msg and "y" in msg

    def build(s):  # 단계가 여러 개여도 끝까지 센다
        s = patchlib.apply_patches(s, [("x", "1")], "tabs")
        return patchlib.apply_patches(s, [("z", "3"), ("a", "A")], "tabs")
    try:
        patchlib.build_all_misses(build, src, "tabs")
    except fl.PatchError as e:
        msg = str(e.code)
    assert "2곳" in msg and "x" in msg and "z" in msg
    assert patchlib.build_all_misses(lambda s: patchlib.apply_patches(s, [("a", "A")], "t"), src, "t") == "A b c"


def test_appcheck_finds_missing_exports_and_app_errors():
    import appcheck
    gpui = 'declare module "gpui-base" {\n  export const HoverCard: any;\n  export function h_flex(): any;\n}\n' \
           'declare module "herdr" {\n  export function run(): null;\n}\n'
    exports = appcheck.exports_from(None, gpui)
    js = 'import { h_flex, ScrollHandle } from "gpui-base";\nimport { run, checking } from "herdr";\nimport { x } from "./y.js";'
    assert appcheck.missing_imports(js, exports) == ["gpui-base.ScrollHandle", "herdr.checking"]
    errs = ["mod nav-history: Could not find export 'checking' in module 'herdr'", "mod tabs: other", {"weird": 1}]
    assert appcheck.errors_for({"nav-history", "top-bar"}, errs) == ["앱 오류: mod nav-history: Could not find export 'checking' in module 'herdr'"]
    plan = fl.Plan("nav-history", files=(fl.Want(os.path.join("x", "mods", "nav-history", "main.js"), js.encode()),))
    got = appcheck.problems(plan, errs, exports)
    assert got[0].startswith("앱 오류: mod nav-history") and "herdr.checking" in got[1]


def test_status_line_shows_problems():
    st = fl.Status("nav-history", fl.LATEST, problems=("앱 오류: mod nav-history: x",))
    assert st.line().endswith("!! 앱 오류: mod nav-history: x") and st.as_dict()["problems"] == ["앱 오류: mod nav-history: x"]


def test_windows_upgrade_and_remove_paste(home):
    from test_feature_status import preinstall_image_paste
    preinstall_image_paste(home)
    path = home / "keys.json"
    write = lambda term: path.write_text(json.dumps({"terminal": term}), encoding="utf-8")
    read = lambda: json.loads(path.read_text(encoding="utf-8"))["terminal"]
    write({"ctrl-v": "terminal.paste_image", "ctrl-shift-v": "image-paste.paste"})
    script = "install_image_paste.py"
    assert run_as(home, "win32", script)[0] == 0
    assert read() == dict.fromkeys(["ctrl-v", "ctrl-shift-v"], "image-paste.paste")
    assert run_as(home, "win32", script)[0] == 0
    write({**read(), "ctrl-shift-v": "user.custom"})
    assert run_as(home, "win32", script, "--remove")[0] == 0
    assert read() == {"ctrl-v": "terminal.paste_image", "ctrl-shift-v": "user.custom"}
