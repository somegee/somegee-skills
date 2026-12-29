"""사이드바 세 칸 스위치(sidebar_switch.py) — 레이아웃 넣고 빼기, 다시 넣어도 그대로, 패치 문장 점검.

  python -m pytest herdr-desktop/skills/herdr-custom/desktop/tests/test_sidebar_switch.py
"""
import copy
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import install_spaces_tree as spaces_tree  # noqa: E402
import sidebar_switch as ss  # noqa: E402
from patchlib import flat  # noqa: E402

NODE = shutil.which("node")


def block(i, mod, **extra):
    return {"id": i, "type": "block", "content": {"mod": mod}, **extra}


SIDEBAR = {"id": "root", "type": "row", "children": [
    {"id": "sidebar", "type": "column", "children": [
        block("brand", "workspace-chrome", size={"px": 46}),
        {"id": "sidebar-lists", "type": "column", "children": [
            block("spaces", "my-spaces", size={"weight": 1}, min=90),
            block("agents", "my-agents", size={"px": 240}, min=90),
        ]},
        block("footer", "workspace-chrome", size={"px": 69}),
    ]},
    block("main", "pane"),
]}


def lists(layout):
    return layout["children"][0]["children"][1]["children"]


def test_place_makes_switch_then_stack():
    before = copy.deepcopy(SIDEBAR)
    new = ss.placed(SIDEBAR)
    assert SIDEBAR == before  # 원래 것은 안 바꾼다
    assert ss.layout_ok(new) and not ss.layout_ok(SIDEBAR)
    switch, stack = lists(new)
    assert switch == {"id": ss.BLOCK_ID, "type": "block", "content": {"mod": ss.MOD}, "size": {"px": ss.SWITCH_PX}}
    assert stack["type"] == "stack" and stack["id"] == ss.STACK_ID and stack["active"] == "spaces"
    assert [k["id"] for k in stack["children"]] == ["spaces", "agents"]
    assert all(k["size"] == {"weight": 1} for k in stack["children"])  # 높이 맞춤이 남긴 px 는 풀린다
    assert stack["children"][0]["min"] == 90  # 다른 항목은 그대로


def test_place_is_idempotent_and_remove_restores_two_panels():
    new = ss.placed(SIDEBAR)
    assert ss.placed(new) == new
    back = ss.removed(new)
    assert not ss.layout_ok(back)
    assert [(c["id"], c["size"]) for c in lists(back)] == [("spaces", {"weight": 1}), ("agents", {"weight": 1})]
    assert ss.removed(SIDEBAR) == SIDEBAR  # 스위치가 없으면 그대로


def test_base_mods_count_too():
    plain = copy.deepcopy(SIDEBAR)
    lists(plain)[0]["content"]["mod"] = "spaces"
    lists(plain)[1]["content"]["mod"] = "agents"
    assert ss.layout_ok(ss.placed(plain))


def test_no_pair_leaves_layout_alone():
    lone = {"id": "root", "type": "column", "children": [block("spaces", "my-spaces")]}
    assert ss.placed(lone) == lone


def test_duplicate_switch_is_not_ok_and_gets_fixed():
    new = ss.placed(SIDEBAR)
    twice = copy.deepcopy(new)
    twice["children"].append(block("extra", ss.MOD))
    assert not ss.layout_ok(twice)
    assert ss.layout_ok(ss.placed(twice))


def test_patches_are_unique_targets_and_card_shared():
    for old, new in ss.AGENTS_PATCHES + ss.SPACES_PATCHES:
        assert old and old != new
    assert sum(ss.CARD_JS in new for _o, new in flat(ss.AGENTS_PATCHES)) == 1
    assert sum(ss.CARD_JS in new for _o, new in flat(ss.SPACES_PATCHES)) == 1
    assert "withCard(" in ss.CARD_JS and 'anchor("left_center")' in ss.CARD_JS


def test_spaces_rows_take_since_from_since_of_which_also_reads_app_since():
    """스위치가 켜지면 my-agents 는 stack 의 안 보이는 칸이라 공유값(agent.since)이 낡을 수 있다.
    my-spaces 줄·카드의 지난 시간은 sinceOf 에서 오고, sinceOf 는 앱 값(a.since)도 본다(늦은 쪽)."""
    spaces_rows = "".join(new for _o, new in flat(ss.SPACES_PATCHES))
    assert "rowCard(t, a, { name: nm, since, now, close: a.pane ? closeButton(t, a) : null })" in spaces_rows  # 카드도 줄과 같은 since
    assert "const since = this.sinceOf(a);" in spaces_tree.METHODS  # 줄의 since 는 sinceOf
    method = re.search(r"  sinceOf\(a\) \{\n.*?\n  \}\n", spaces_tree.METHODS, re.S).group(0)
    assert "Math.max(" in method and "a.since" in method


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_since_of_uses_later_of_shared_and_app_since():
    method = re.search(r"  sinceOf\(a\) \{\n.*?\n  \}\n", spaces_tree.METHODS, re.S).group(0)
    script = "\n".join([
        'const SINCE_KEY = "agent.since";',
        "const store = { [SINCE_KEY]: { t5v: 1000, fresh: 9000 } };",
        "const shared = (k) => store[k];",
        "class Fake { constructor(on) { this.sharedMsgs = on; }",
        method,
        "}",
        "const on = new Fake(true), off = new Fake(false);",
        "console.log(JSON.stringify([",
        "  on.sinceOf({ address: 't5v', since: 5000 }),",   # 공유값이 낡음(7d) → 앱 값
        "  on.sinceOf({ address: 'fresh', since: 5000 }),",  # 공유값이 더 늦음 → 공유값
        "  on.sinceOf({ address: 'fresh', since: null }),",  # 앱이 모름 → 공유값
        "  on.sinceOf({ address: 'none', since: null }),",   # 둘 다 모름 → 0
        "  off.sinceOf({ address: 'fresh', since: 5000 }),", # my-agents 가 레이아웃에 없음 → 앱 값만
        "  on.sinceOf({ address: 't5v', status: 'done', since: 5000 }),",
        "]));",
    ])
    r = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [5000, 9000, 9000, 0, 5000, 1000]

@pytest.mark.skipif(not NODE, reason="node missing")
def test_codex_context_card(tmp_path):
    sid = "12345678-1234-1234-1234-123456789abc"
    folder = tmp_path / "sessions" / "2026" / "12" / "17"
    folder.mkdir(parents=True)
    rollout = folder / f"rollout-test-{sid}.jsonl"

    def event(used):
        info = {"last_token_usage": {"total_tokens": used}, "model_context_window": 258400}
        return json.dumps({"type": "event_msg", "payload": {"type": "token_count", "info": info}})

    rollout.write_text(event(5) + "\n" + event(60525) + "\n" + "x" * 150000 + '\n{"type":"token_count"')
    check = r"""
const assert = require("node:assert/strict");
const sid = process.env.TEST_ID;
let app = "codex", calls = 0;
const terminals = () => [{address:"t1", status:{app}, labels:{"codex.session":sid, "claude.session":sid}}];
const exec = async (cmd, args) => {
  calls++;
  const r = require("node:child_process").spawnSync(cmd, args, {encoding:"utf8"});
  assert.equal(r.status, 0, r.stderr);
  return {code:r.status, stdout:r.stdout};
};
(async () => {
  assert.equal(cardSession("remote/t1"), null);
  assert.equal(await cardExtra("t1"), true);
  assert.equal(CARD_CACHE.get("t1").ctx.pct, 20);
  assert.equal(await cardExtra("t1"), false);
  assert.equal(calls, 1);
  app = "claude-code";
  assert.equal(cardSession("t1").codex, false);
  for (const [used,size,pct] of [[56000,258400,18],[12001,12200,0],[5,258400,0],[300000,258400,100],[5,100,100]])
    assert.equal(codexPercent({used,size}), pct);
})().catch(e => { console.error(e); process.exitCode = 1; });
"""
    subprocess.run([NODE, "-"], input=ss.CARD_JS + check, text=True, encoding="utf8",
                   env={**os.environ, "CODEX_HOME": str(tmp_path), "TEST_ID": sid}, check=True)


@pytest.mark.skipif(not NODE, reason="node missing")
def test_codex_display_name_and_space_icons():
    import install_tabs_agent_name as tabs

    assert any("codexDisplayName" in new for _, new in flat(ss.AGENTS_PATCHES))
    assert any("codexDisplayName" in new for _, new in flat(ss.SPACES_PATCHES))
    assert all("codexDisplayName" in new for _, new in tabs.PATCHES[0])
    assert ".when(a.program?.icon" in spaces_tree.METHODS
    script = r"""
const assert = require("node:assert/strict");
const pane = {app:"codex", cwd:"C:\\work\\projects"};
assert.equal(codexDisplayName("A | B | projects",pane), "A | B");
assert.equal(codexDisplayName("A | B",pane), "A | B");
assert.equal(codexDisplayName("A | projects",{...pane,app:"claude-code"}), "A | projects");
assert.equal(codexDisplayName("A | projects",null), "A | projects");
assert.equal(codexDisplayName("A | repo",{program:{key:"codex"},cwd:"/home/repo/"}), "A");
assert.equal(codexDisplayName("A | C:\\work\\projects",pane), "A");
const image = path => ({w: n => ({h: m => ({flex_none: () => [path,n,m]})})});
const svg = path => ({size: n => ({flex_none: () => ({text_color: c => [path,n,c]})})});
assert.deepEqual(spaceAgentIcon({icon:"picture"}, "gray"), ["picture",13,13]);
assert.deepEqual(spaceAgentIcon({icon:"glyph",tint:true}, "gray"), ["glyph",13,"gray"]);
"""
    subprocess.run([NODE, "-"], input=ss.DISPLAY_NAME_JS + spaces_tree.SPACE_ICON_JS + script,
                   text=True, encoding="utf8", check=True)


@pytest.mark.skipif(not NODE, reason="node missing")
def test_card_actions_revalidate_target_and_require_two_clicks():
    import mark_done

    script = mark_done.MARK_JS + ss.CARD_JS + ss.SPACE_CLOSE_JS + r'''
const assert = require("node:assert/strict");
const a={address:"t7",pane:"p7",status:"idle"}, b={address:"remote/t7",pane:"remote/p7",status:"idle"};
let live=[a,b], calls=[], timers=[], now=10;
const agents=()=>live;
const run=(...args)=>calls.push(args);
const cx={notify(){},timer:{after(ms,cb){assert.equal(ms,3000);timers.push(cb)}}};
Date.now=()=>now;
tryClosePane(a,cx);
tryClosePane(b,cx);
assert.deepEqual(calls,[]);
timers[0](cx);
tryClosePane(b,cx);
assert.deepEqual(calls.pop(),["pane.close",{pane:b.pane}]);
tryClosePane(a,cx);cancelClose(a,cx);tryClosePane(a,cx);
now+=3001;tryClosePane(a,cx);
live=[b];tryClosePane(a,cx);
assert.deepEqual(calls,[]);
assert.equal(canMarkDone({...a,focused:true}),false);
assert.equal(canMarkDone({...a,status:"working"}),false);
let seen=5;
const hc=async args=>{calls.push(args);return {code:0,stdout:JSON.stringify({turn:5,status:{state:"done"},labels:{"herdr.seen":seen}})}};
(async()=>{
  assert.equal(await markDone(b.address),null);
  assert.deepEqual(calls.pop(),["label",b.address,"herdr.seen=4"]);
  seen=4;
  assert.ok(await markDone(b.address));
  assert.equal(calls.filter(args=>args[0]==="label").length,0);
})().catch(e=>{console.error(e);process.exitCode=1});
'''
    subprocess.run([NODE, "-"], input=script, text=True, encoding="utf8", check=True)


def test_alt_arrow_order_follows_shown_view():
    """Alt+↑/↓(agent.next/prev) 순서: 상태·최근 칸은 my-agents, 공간 칸은 my-spaces 가 setAgentOrder 로 내놓는다."""
    agents_new = dict(flat(ss.AGENTS_PATCHES))[ss.AGENTS_ORDER_OLD]
    assert 'if (!sw || shared("sidebar.view") === "status" || shared("sidebar.view") === "recent") setAgentOrder(' in agents_new
    spaces_new = "".join(new for _o, new in (e[0] if isinstance(e, list) else e for e in ss.SPACES_PATCHES))  # Windows 판 대안
    assert spaces_new.count("this.publishOrder(rows,") == 2  # 기기 하나일 때·여럿일 때
    assert "publishOrder(rows, machineNames) {" in spaces_new
    src = 'import { spaces, run } from "herdr";\n'
    assert "setAgentOrder" in ss.ensure_imports(src, ("setAgentOrder",))


@pytest.mark.skipif(not NODE, reason="node missing")
def test_publish_order_spaces_view_machine_then_space_then_tab():
    script = "\n".join([
        "const store = {}; const shared = (k) => store[k]; let published = [];",
        "const setAgentOrder = (o) => published.push(o); let on = true; const switchOn = () => on;",
        "class Fake { sessionsOf(w) { return w.list.map((address) => ({ address })); }",
        ss.PUBLISH_ORDER_JS,
        "}",
        "const rows = [",
        "  { w: { machine: 'srv', list: ['srv/t1'] } },",
        "  { w: { machine: null, list: ['t2', 't3'] } },",
        "  { w: { machine: null, list: [] } },",
        "  { w: { machine: null, list: ['t4'] } },",
        "];",
        "const f = new Fake();",
        "f.publishOrder(rows, [null, 'srv']);",                  # 기본 칸(=공간)
        "f.publishOrder(rows, [null, 'srv']);",                  # 같은 순서면 다시 안 냄
        "store['sidebar.view'] = 'status'; f.publishOrder(rows, [null, 'srv']);",  # 상태 칸이면 안 냄
        "store['sidebar.view'] = 'spaces'; store['sidebar.viewAt'] = 5; f.publishOrder(rows, [null, 'srv']);",  # 칸을 다시 고르면 다시 냄
        "on = false; store['sidebar.viewAt'] = 6; f.publishOrder(rows, [null]);",  # 스위치 없으면 안 냄
        "console.log(JSON.stringify(published));",
    ])
    r = subprocess.run([NODE, "-"], input=script, capture_output=True, text=True, encoding="utf8", timeout=30)
    assert r.returncode == 0, r.stderr
    want = ["t2", "t3", "t4", "srv/t1"]
    assert json.loads(r.stdout) == [want, want]


def test_status_and_recent_cards_have_close_button_too():
    """상태·최근 칸(my-agents) 카드에도 공간 칸처럼 「세션 닫기」(3초 안에 두 번)."""
    agents_new = "".join(new for _o, new in flat(ss.AGENTS_PATCHES))
    assert agents_new.count(ss.SPACE_CLOSE_JS) == 1
    assert "close: a.pane ? closeButton(t, a) : null" in agents_new


def test_alt_left_right_keys_switch_views_and_restore(monkeypatch):
    import install_agents_name_only as ag
    monkeypatch.setenv("HERDR_CUSTOM_PLATFORM", "win32")
    keys = {"global": {"alt-left": "pane.go:left", "alt-right": "pane.go:right", "alt-h": "pane.go:left"}, "terminal": {"ctrl-v": "x"}}
    on = ag.keyed(keys, True)
    assert on["global"]["alt-left"] == "sidebar-switch.prev" and on["global"]["alt-right"] == "sidebar-switch.next"
    assert on["global"]["alt-h"] == "pane.go:left" and on["terminal"] == keys["terminal"]
    assert keys["global"]["alt-left"] == "pane.go:left"  # 원래 것은 안 바꾼다
    assert ag.keys_ok(on) and not ag.keys_ok(keys)
    assert ag.keyed(on, False) == keys  # 되돌리면 앱 기본
    assert ag.keyed({"global": {}}, True)["global"]["alt-right"] == "sidebar-switch.next"  # 비어 있으면 건다
    mine = {"global": {"alt-left": "tab.prev", "alt-right": "pane.go:right"}}
    assert ag.keyed(mine, True)["global"]["alt-left"] == "tab.prev"  # 손으로 건 다른 동작은 그대로
    assert ag.keys_ok(ag.keyed(mine, True))


def test_mac_keys_are_ctrl_cmd_arrows_and_drop_old_alt(monkeypatch):
    """macOS(사용자 결정 2026-12-21): Ctrl+Cmd+←/→ = 칸, Ctrl+Cmd+↑/↓ = 세션 이동. 0.34.0 이 건 Alt+←/→ 는 걷어내고 다시 안 건다."""
    import install_agents_name_only as ag
    monkeypatch.setenv("HERDR_CUSTOM_PLATFORM", "darwin")
    old = {"global": {"alt-left": "sidebar-switch.prev", "alt-right": "sidebar-switch.next", "cmd-]": "agent.next"},
           "terminal": {"alt-left": "send:\u001bb"}}
    on = ag.keyed(old, True)
    assert on["global"] == {"cmd-]": "agent.next", "ctrl-cmd-left": "sidebar-switch.prev", "ctrl-cmd-right": "sidebar-switch.next",
                            "ctrl-cmd-up": "agent.prev", "ctrl-cmd-down": "agent.next"}
    assert on["terminal"] == old["terminal"]  # 단어 이동(앱 기본)은 그대로
    assert ag.keys_ok(on) and not ag.keys_ok(old)
    assert ag.keyed(on, False)["global"] == {"cmd-]": "agent.next"}  # 되돌리면 우리 키만 빠짐(앱 기본엔 없는 키)
    mine = {"global": {"ctrl-cmd-left": "tab.prev"}}
    assert ag.keyed(mine, True)["global"]["ctrl-cmd-left"] == "tab.prev"  # 손으로 건 다른 동작은 그대로
    assert "Ctrl+Cmd" in ag.keys_label()


def test_switch_mod_handles_prev_and_next():
    src = open(os.path.join(os.path.dirname(HERE), "assets", "sidebar-switch", "main.js"), encoding="utf-8").read()
    assert 'c === "next" || c === "prev"' in src
