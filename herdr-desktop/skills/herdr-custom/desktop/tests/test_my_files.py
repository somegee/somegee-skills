"""my-files — 원본 files mod 에 패치 걸기·설치(오른쪽 패널 칸)·시험판 충돌·되돌리기, 받기·열기·따라가기 동작(node).

  python -m pytest herdr-desktop/skills/herdr-custom/desktop/tests/test_my_files.py
원본 files 가 없어서 FAKE_FILES 는 사용자 PC 시험판 diff(2026-12-16)의 앞뒤 문장으로 만든 가짜다.
진짜 원본으로는 HERDR_MOD_SRC=<앱 mods 폴더> 를 주면 test_patches_apply_to_real_files 가 돈다.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
DESKTOP = os.path.dirname(HERE)
SCRIPTS = os.path.join(DESKTOP, "scripts")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, HERE)
sys.path.insert(0, DESKTOP)
import featurelib as fl  # noqa: E402
import install_my_files as mf  # noqa: E402
from test_feature_status import tree  # noqa: E402

NODE = shutil.which("node")

FAKE_FILES = r'''// A lazy file browser for the focused pane's folder, with bounded read-only previews.
import { View, div, svg } from "gpui-kit";
import { v_flex, h_flex, Editor, EditorState } from "gpui-base";
import { spaces, panes, focused, exec, readTextFile, watchFolder, theme, settings, window, props } from "herdr";

function location() {
  const space = spaces().find(s => s.active), f = focused();
  const pane = f?.pane ? panes().find(p => p.pane === f.pane) : null;
  const on = f?.pane === null ? (f.terminal?.includes("/") ? f.terminal.split("/")[0] : null) : space?.machine ?? null;
  return { cwd: pane?.cwd || f?.cwd || space?.folder, on, space: space?.id };
}
const key = () => JSON.stringify(location());
const under = (root, path) => `${root.endsWith("/") ? root : root + "/"}${path}`;

export default class Files extends View {
  init(_props, cx) {
    this.saved = new Map();
    this.entries = new Map(); this.folders = new Set(); this.pending = new Set(); this.marks = {};
    this.root = null; this.on = null; this.file = null;
  }

  refresh(cx) { this.refreshed = (this.refreshed ?? 0) + 1; }

  show(path, cx) { this.file = path; }

  toggle(path, cx) {
    if (this.folders.has(path)) this.folders.delete(path); else this.folders.add(path);
  }

  rows(prefix, depth, out, t) {
    for (const entry of this.entries.get(prefix) ?? []) {
      const path = prefix ? `${prefix}/${entry.name}` : entry.name, open = this.folders.has(path), mark = this.marks[under(this.root, path)];
      out.push(h_flex().id(`file-${path}`).h(28).flex_none().pl(8 + depth * 18).pr(8).gap(7).items_center().rounded(7).cursor_pointer().hover(s => s.bg(t.hover))
        .on_click((_e, cx) => entry.dir ? this.toggle(path, cx) : this.show(path, cx))
        .child(entry.dir ? svg(`mods/files/chevron-${open ? "down" : "right"}.svg`).size(12).flex_none().text_color(t.dim) : div().w(12).flex_none())
        .child(svg(`mods/files/${entry.dir ? "folder" : "file"}.svg`).size(14).flex_none().text_color(t.muted))
        .child(div().flex_1().min_w(0).truncate().child(entry.name))
        .when(Boolean(mark), el => el.child(div().text_size(11).child(mark))));
      if (entry.dir && open) this.rows(path, depth + 1, out, t);
    }
    return out;
  }

  render() {
    const t = theme(), bare = false;
    return v_flex().size_full()
      .child(h_flex().id("files-head").h(34)
        .when(Boolean(this.file), el => el.child(div().id("files-back").child("←")))
        .child((bare ? div().font_medium() : div().font_semibold()).child("Files"))
        .child(div().flex_1().child(this.file ?? "")))
      .when(!this.file, el => el.child(v_flex().id("files-tree").flex_1().children(this.rows("", 0, [], t))));
  }
}
'''

PANEL_LAYOUT = {"root": {"type": "row", "children": [
    {"id": "main", "type": "block", "content": {"mod": "pane"}},
    {"id": "panel", "type": "column", "hidden": True, "children": [
        {"id": "panel-body", "type": "stack", "active": "files", "children": [
            {"id": "claude-notes", "type": "block", "content": {"mod": "claude-notes"}},
            {"id": "files", "type": "block", "content": {"mod": "files"}},
            {"id": "changes", "type": "block", "content": {"mod": "changes"}},
        ]},
    ]},
    {"id": "status", "type": "block", "size": {"px": 24}, "content": {"mod": "status"}},
]}}

FAKE_APP = r'''#!/usr/bin/env python3
# 가짜 herdr-app: do mod.clone 만 흉내(폴더 통째 복사), 나머지는 무시
import json, os, shutil, sys
home = os.environ["HERDR_APP_HOME"]
if sys.argv[1:3] == ["do", "mod.clone"]:
    a = json.loads(sys.argv[3])
    shutil.copytree(os.path.join(home, "mods", a["name"]), os.path.join(home, "mods", a["as"]))
'''


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "herdr-app"
    (h / "layouts").mkdir(parents=True)
    (h / "mods" / "files").mkdir(parents=True)
    (h / "mods" / "files" / "main.js").write_bytes(FAKE_FILES.replace("\n", "\r\n").encode("utf-8"))
    (h / "mods" / "files" / "file.svg").write_text("<svg/>", encoding="utf-8")
    (h / "shared.json").write_text(json.dumps({"layout": "my-main"}), encoding="utf-8")
    (h / "layouts" / "my-main.json").write_text(json.dumps(PANEL_LAYOUT, indent=2), encoding="utf-8")
    (h / "keys.json").write_text(json.dumps({"global": {}, "terminal": {}}, indent=2), encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    app = bin_dir / "herdr-app"
    app.write_text(FAKE_APP, encoding="utf-8")
    app.chmod(app.stat().st_mode | stat.S_IEXEC)
    if os.name == "nt":
        # Windows ignores the shebang and may otherwise launch the real app.
        (bin_dir / "herdr-app.cmd").write_text(
            '@echo off\n"%FAKE_APP_PYTHON%" "%~dp0herdr-app" %*\n', encoding="ascii"
        )
    return h


def run(home, *args):
    env = {**os.environ, "HERDR_APP_HOME": str(home), "PYTHONIOENCODING": "utf-8",
           "FAKE_APP_PYTHON": sys.executable,
           "PATH": str(home.parent / "bin") + os.pathsep + os.environ.get("PATH", "")}
    r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "install_my_files.py"), *args], capture_output=True, env=env, timeout=60)
    return r.returncode, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")


def slot_mods(home):
    layout = json.loads((home / "layouts" / "my-main.json").read_text(encoding="utf-8"))
    return [(c["id"], c["content"]["mod"]) for c in layout["root"]["children"][1]["children"][0]["children"]]


def built():
    return mf.build(FAKE_FILES)


# ---- 패치 ----

def test_build_applies_every_patch_and_keeps_anchors_once():
    out = built()
    assert out.startswith("// [herdr-custom my-files]")
    assert "function baseLocation() {" in out and out.count("function location() {") == 1
    assert "@@" not in out
    assert 'import * as herdrApi from "herdr";' in out
    assert "shared, setShared, notify" in out and "InputState, Input }" in out
    assert "checking" not in re.search(r'import \{([^}]*)\} from "herdr";', out).group(1)  # 0.1.15 에서도 mod 가 뜨게
    assert "pickFolder" not in out and "joinLocal" not in out  # 시험판에서 안 쓰던 것은 안 가져옴


def test_rename_self_points_icons_at_clone():
    import patchlib
    out = patchlib.rename_self(built(), "files", "my-files")
    assert "mods/files/" not in out and out.count("mods/my-files/") == 2


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_built_mod_parses(tmp_path):
    p = tmp_path / "main.mjs"
    p.write_text(built(), encoding="utf-8")
    r = subprocess.run([NODE, "--check", str(p)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr


def test_patch_missing_stops():
    with pytest.raises(fl.PatchError):
        mf.build(FAKE_FILES.replace("  toggle(path, cx) {", "  toggleFolder(path, cx) {"))


def test_patches_apply_to_real_files():
    real = os.path.join(os.environ.get("HERDR_MOD_SRC", ""), "files", "main.js")
    if not os.environ.get("HERDR_MOD_SRC") or not os.path.exists(real):
        pytest.skip("HERDR_MOD_SRC 없음(앱 원본 mod 폴더)")
    with open(real, encoding="utf-8") as f:
        mf.build(f.read().replace("\r\n", "\n"))


# ---- 설치·상태·되돌리기 ----

def test_install_then_idempotent_then_remove(home):
    assert run(home, "--status")[0] == fl.EXIT_CODES[fl.MISSING]
    code, out = run(home)
    assert code == 0 and "바뀜 → 최신" in out, out
    assert ("files", "my-files") in slot_mods(home)  # 칸 id 는 files 그대로 → 상단 Files 버튼이 그 칸을 연다
    main = (home / "mods" / "my-files" / "main.js").read_bytes()
    assert b"\r\n" in main and b"mods/my-files/" in main
    assert (home / "mods" / "my-files" / "file.svg").exists()  # mod.clone 이 아이콘을 같이 복사

    before = tree(home)
    code, out = run(home)
    assert code == 0 and "변경 없음" in out, out
    assert tree(home) == before

    code, out = run(home, "--remove")
    assert code == 0, out
    assert ("files", "files") in slot_mods(home)
    assert (home / "mods" / "my-files" / "main.js").exists()
    assert run(home, "--status")[0] == fl.EXIT_CODES[fl.MISSING]


def test_trial_without_record_stops_until_force(home):
    trial = home / "mods" / "my-files"
    trial.mkdir()
    (trial / "main.js").write_text("// my-files: 기본 Files 복제본(시험판)\n", encoding="utf-8")
    layout = json.loads((home / "layouts" / "my-main.json").read_text(encoding="utf-8"))
    layout["root"]["children"][1]["children"][0]["children"][1]["content"]["mod"] = "my-files"
    (home / "layouts" / "my-main.json").write_text(json.dumps(layout), encoding="utf-8")

    code, out = run(home, "--status")
    assert code == fl.EXIT_CODES[fl.HAND] and "설치 기록 없이" in out, out
    code, out = run(home)
    assert code == fl.EXIT_CODES[fl.HAND] and "멈춤" in out, out
    assert "시험판" in (trial / "main.js").read_text(encoding="utf-8")

    code, out = run(home, "--force")
    assert code == 0 and "백업" in out, out
    assert "[herdr-custom my-files]" in (trial / "main.js").read_text(encoding="utf-8")
    backups = list((home / ".herdr-custom" / "backup").rglob("main.js"))
    assert backups and "시험판" in backups[0].read_text(encoding="utf-8")
    assert run(home, "--status")[0] == 0


def test_layout_without_panel_stops_before_cloning(home):
    plain = {"root": {"type": "column", "children": [{"id": "status", "type": "block", "content": {"mod": "status"}}]}}
    (home / "layouts" / "my-main.json").write_text(json.dumps(plain), encoding="utf-8")
    code, out = run(home)
    assert code != 0 and "오른쪽 패널" in out, out
    assert not (home / "mods" / "my-files").exists()


def test_panel_without_files_slot_stops(home):
    layout = json.loads((home / "layouts" / "my-main.json").read_text(encoding="utf-8"))
    body = layout["root"]["children"][1]["children"][0]
    body["children"] = [c for c in body["children"] if c["id"] != "files"]
    (home / "layouts" / "my-main.json").write_text(json.dumps(layout), encoding="utf-8")
    code, out = run(home)
    assert code != 0 and "Files 칸이 0개" in out, out


def test_setup_knows_my_files():
    import setup
    assert "my-files" in setup.BY_NAME and "my-files" in setup.SHORT and "my-files" in setup.BLURB
    assert any("my-files" in names for _t, names in setup.GROUPS)


# ---- 원격 셸 조각 (이 서버 = Linux 원격과 같은 조건) ----

def js_string(name):
    with open(os.path.join(DESKTOP, "assets", "my-files", "helpers.js"), encoding="utf-8") as f:
        src = f.read()
    m = re.search(r"const %s = ('(?:[^'\\]|\\.)*');" % name, src)
    return subprocess.run([NODE, "-e", "process.stdout.write(%s)" % m.group(1)], capture_output=True, text=True, encoding="utf-8", check=True).stdout


@pytest.mark.skipif(not NODE or not shutil.which("sh"), reason="node·sh 없음")
def test_stat_script_reports_size_mtime_and_missing(tmp_path):
    f = tmp_path / "a b.html"
    f.write_bytes(b"x" * 7)
    r = subprocess.run(["sh", "-c", js_string("MF_STAT_SH"), "x", str(f), str(tmp_path / "none")], capture_output=True, text=True, encoding="utf-8")
    lines = r.stdout.strip().split("\n")
    assert lines[0] == "7 %d" % int(f.stat().st_mtime) and lines[1] == "x x"


@pytest.mark.skipif(not NODE or not shutil.which("sh"), reason="node·sh 없음")
def test_resolve_script_expands_home_and_kinds(tmp_path):
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "f.txt").write_text("x")
    env = {**os.environ, "HOME": str(tmp_path)}
    sh = js_string("MF_RESOLVE_SH")
    got = [subprocess.run(["sh", "-c", sh, "x", p], capture_output=True, text=True, encoding="utf-8", env=env).stdout.strip().split("\n")
           for p in ("~/d", "~/d/f.txt", "~/nope")]
    # sh 의 pwd 는 Git Bash 에서 /tmp/... 같은 유닉스 경로를 낸다 → 기대값도 sh 가 보는 경로로 맞춘다.
    base = subprocess.run(["sh", "-c", 'cd "$1" && pwd', "x", str(tmp_path)], capture_output=True, text=True, encoding="utf-8").stdout.strip()
    assert got[0] == ["d", base + "/d"] and got[1] == ["f", base + "/d/f.txt"] and got[2] == ["x"]


@pytest.mark.skipif(not NODE or not shutil.which("sh"), reason="node·sh 없음")
def test_save_script_quotes_osascript_and_suggests_free_name(tmp_path):
    (tmp_path / "a.html").write_text("x")
    stub = 'osascript(){ for a; do printf "[%s]\\n" "$a"; done; }; '
    r = subprocess.run(["sh", "-c", stub + js_string("MF_SAVE_SH"), "x", "a.html", str(tmp_path)], capture_output=True, text=True, encoding="utf-8")
    args = re.findall(r"\[(.*)\]", r.stdout)
    assert args[3].startswith('POSIX path of (choose file name with prompt "Save as" default name')  # 따옴표가 한 덩어리
    assert args[-2:] == ["a (1).html", str(tmp_path)]


@pytest.mark.skipif(not NODE or not shutil.which("sh") or not shutil.which("base64"), reason="node·sh·base64 없음")
def test_fetch_script_roundtrips_and_keeps_dest_on_failure(tmp_path):
    src = tmp_path / "src.bin"
    src.write_bytes(os.urandom(5000))
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    hc = bin_dir / "hc"  # 가짜 hc: exec --on <m> -- <명령…> 을 여기서 돌림
    hc.write_text('#!/bin/sh\nshift 3; [ "$1" = "--" ] && shift; exec "$@"\n')
    hc.chmod(0o755)
    env = {**os.environ, "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"]}
    sh = js_string("MF_FETCH_SH")
    dest = tmp_path / "out.bin"
    r = subprocess.run(["sh", "-c", sh, "x", "mac", str(src), str(dest)], capture_output=True, env=env)
    assert r.returncode == 0, r.stderr
    assert dest.read_bytes() == src.read_bytes()
    dest.write_bytes(b"old")
    r = subprocess.run(["sh", "-c", sh, "x", "mac", str(tmp_path / "none"), str(dest)], capture_output=True, env=env)
    assert r.returncode != 0 and dest.read_bytes() == b"old"


# ---- 받기·열기·따라가기 동작 (가짜 herdr·gpui 위에서 node 로) ----

HARNESS = r'''
const calls = []; const store = {}; const notes = [];
const shared = k => store[k]; const setShared = (k, v) => { store[k] = v; };
const notify = n => notes.push(n.title);
let platform = "macos"; const window = () => ({ platform });
const herdrApi = { checking: () => false };
let remote = { uname: "Linux", stat: "10 100" }, localFiles = new Set(), saveTo = "/dl/a.html";
async function exec(cmd, args, opts) {
  const s = args[1] ?? "";
  calls.push(cmd === "sh" ? (s === "uname" ? "uname" : s.includes("stat -c") ? "stat" : s.includes("osascript") ? "save" : s.includes("hc exec") ? "fetch" : s.includes("open") ? "open" : "sh?") : cmd);
  if (s === "uname") return { code: 0, stdout: remote.uname + "\n", stderr: "" };
  if (s.includes("stat -c")) return { code: 0, stdout: args.slice(3).map(() => remote.stat).join("\n"), stderr: "" };
  if (s.includes("osascript")) return { code: 0, stdout: saveTo ?? "", stderr: "" };
  if (s.includes("hc exec")) { localFiles.add(args[5]); return { code: 0, stdout: "", stderr: "" }; }
  if (cmd === "test") return { code: localFiles.has(args[1]) ? 0 : 1, stdout: "", stderr: "" };
  return { code: 0, stdout: "", stderr: "" };
}
const proxy = () => new Proxy(function () {}, { get: () => proxy(), apply: () => proxy() });
const div = proxy, svg = proxy, h_flex = proxy, v_flex = proxy, Editor = proxy(), EditorState = proxy(), Input = proxy();
const InputState = { new: () => ({ on() {}, value: () => "" }) };
const spaces = () => [], panes = () => [], focused = () => null, theme = () => ({}), settings = () => ({}), props = () => ({});
const readTextFile = async () => null, watchFolder = () => null;
class View {}
'''


def node_run(tmp_path, scenario):
    src = re.sub(r"^import .*$", "", built(), flags=re.M).replace("export default class", "class")
    p = tmp_path / "run.mjs"
    p.write_text(HARNESS + src + "\nconst cx = { timer: { every() {} }, spawn: f => f(cx), notify() {} };\n"
                 "const v = new Files(); v.init({}, cx); v.on = 'mini';\n(async () => {\n" + scenario
                 + "\nconsole.log(JSON.stringify({ calls, store, notes }));\n})();\n", encoding="utf-8")
    r = subprocess.run([NODE, str(p)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_first_click_asks_where_then_downloads_without_opening(tmp_path):
    got = node_run(tmp_path, "await v.fileAction('/u/a.html', 'mini', cx, {});")
    assert got["calls"] == ["uname", "stat", "save", "fetch"]
    rec = got["store"]["my-files.downloads"]["mini|/u/a.html"]
    assert rec["local"] == "/dl/a.html" and rec["follow"] is True and rec["size"] == 10
    assert got["store"]["my-files.lastDir"] == "/dl" and got["notes"] == ["받았습니다 — 다시 누르면 열립니다"]


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_second_click_opens_and_changed_remote_only_downloads(tmp_path):
    got = node_run(tmp_path, "\n".join([
        "await v.fileAction('/u/a.html', 'mini', cx, {}); calls.length = 0;",
        "await v.fileAction('/u/a.html', 'mini', cx, {}); const same = calls.slice(); calls.length = 0;",
        "remote.stat = '12 200'; await v.fileAction('/u/a.html', 'mini', cx, {}); const changed = calls.slice(); calls.length = 0;",
        "remote.stat = '13 300'; await v.fileAction('/u/a.html', 'mini', cx, { force: true }); const forced = calls.slice(); calls.length = 0;",
        "calls.push(JSON.stringify({ same, changed, forced }));",
    ]))
    seq = json.loads(got["calls"][-1])
    assert seq["same"] == ["stat", "test", "open"]  # 안 바뀌었으면 바로 연다(uname 은 기억)
    assert seq["changed"] == ["stat", "test", "fetch"]  # 바뀌었으면 받기만(새로고침하면 보임)
    assert seq["forced"] == ["stat", "test", "fetch", "open"]  # 우클릭 「열기」는 받은 뒤 연다
    assert got["notes"].count("바뀐 파일을 받았습니다") == 1
    assert got["store"]["my-files.downloads"]["mini|/u/a.html"]["mtime"] == 300


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_windows_remote_and_huge_files_are_refused(tmp_path):
    got = node_run(tmp_path, "\n".join([
        "remote.uname = 'MINGW64_NT-10.0'; await v.fileAction('/u/a.html', 'win', cx, {});",
        "remote.uname = 'Darwin'; remote.stat = String(200 * 1024 * 1024) + ' 1'; await v.fileAction('/u/big.bin', 'mini', cx, {});",
    ]))
    assert got["notes"] == ["받을 수 없는 기기", "너무 큰 파일"]
    assert "save" not in got["calls"] and "fetch" not in got["calls"]


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_follow_tick_refetches_changed_and_skips_off_old_and_deleted(tmp_path):
    got = node_run(tmp_path, "\n".join([
        "const now = Date.now(), old = now - 8 * 86400000;",
        "localFiles = new Set(['/dl/a', '/dl/b', '/dl/c']);",
        "store['my-files.downloads'] = {",
        "  'mini|/u/a': { local: '/dl/a', size: 1, mtime: 1, at: now, changedAt: now, follow: true },",
        "  'mini|/u/b': { local: '/dl/b', size: 1, mtime: 1, at: now, changedAt: now, follow: false },",
        "  'mini|/u/c': { local: '/dl/c', size: 1, mtime: 1, at: old, changedAt: old, follow: true },",
        "  'mini|/u/d': { local: '/dl/gone', size: 1, mtime: 1, at: now, changedAt: now, follow: true },",
        "  '|C:/local': { local: 'C:/local', size: 1, mtime: 1, at: now, changedAt: now, follow: true } };",
        "await mfFollowTick();",
    ]))
    assert got["calls"] == ["stat", "test", "fetch", "test"]  # 기기마다 stat 한 번, 켠 것·7일 안·원격만
    assert got["notes"] == ["바뀐 파일을 받았습니다"]
    assert got["store"]["my-files.downloads"]["mini|/u/a"]["size"] == 10
