"""row_info.py — 세션 줄 정보(주소·지난 시간·흐리게·공간 색 칩)와 Agents 칸 높이 맞춤.

  python -m pytest herdr-desktop/skills/herdr-custom/desktop/tests
앱 원본 mod 코드는 저장소에 넣지 않는다. 실제 원본으로도 보려면(판 폴더에 agents.js·spaces.js):
  HERDR_MOD_SRC=<폴더> python -m pytest desktop/tests/test_row_info.py
"""
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import install_agents_name_only as agents_mod  # noqa: E402
import install_spaces_tree as spaces_tree  # noqa: E402
import row_info  # noqa: E402
from featurelib import PatchError  # noqa: E402

NODE = shutil.which("node")
SRC_DIR = os.environ.get("HERDR_MOD_SRC")


@pytest.mark.skipif(not NODE, reason="Node required")
def test_session_drop_marker_follows_tab_move_and_split_tabs():
    method = re.search(r"  dropMarker\(list\) \{\n.*?\n  \}", spaces_tree.METHODS, re.S)
    assert method
    result = node("class Spaces {\n" + method.group(0) + r"""
    }
    const view = new Spaces();
    const list = ["a", "b", "b", "c"].map((tab, address) => ({tab, address: String(address)}));
    function marker(from, to) {
      view.dragAgent = from;
      view.dropRow = to;
      return view.dropMarker(list);
    }
    console.log(JSON.stringify([marker("0","1"), marker("3","2"), marker("1","2"),
      marker("3","0"), marker("0","3"), marker("0",null), marker("x","2")]));
    """)
    assert json.loads(result) == [
        {"address": "2", "after": True}, {"address": "1", "after": False}, None,
        {"address": "0", "after": False}, {"address": "3", "after": True}, None, None,
    ]

# 기본 agents mod 에서 row_info 패치가 짚는 문장만 모은 것
SRC = "\n".join([
    'import { agents, run, theme, shared, openOverlay } from "herdr";',
    "export default class Agents extends View {",
    "  init(_props, cx) {",
    "    this.migratingPins = new Set();",
    "  }",
    "  track(list, now) {",
    "    for (const a of list) {",
    '      const s = a.status === "done" ? "idle" : a.status;',
    "      if (this.changed[a.address]?.s === s) continue;",
    "      this.changed[a.address] = { s, at: now };",
    "    }",
    "  }",
    "  since(a) {",
    "    return this.changed[a.address]?.at ?? 0;",
    "  }",
    "  sortMenu(t) {",
    "    return v_flex().children(SORTS.map((s) => h_flex()",
    '        .when(s.id === on, (el) => el.child(svg("mods/workspace-chrome/check.svg").size(14).flex_none().text_color(t.foreground)))));',
    "  }",
    "  render(cx) {",
    "    this.track(list, now);",
    "    setAgentOrder(list.map((a) => a.address));",
    "    const row = (a, i, subs = []) => {",
    "      const pic = icon(a.program, 16, t.foreground);",
    "      const more = detail.get(a.address);",
    "      return h_flex()",
    "        .when(Boolean(machine), el => el.child(div().text_size(10).text_color(t.dim).child(machine)))",
    "        .child(this.status(t, a));",
    "    };",
    "    const rows = collapsed",
    "      ? list.flatMap(withKids)",
    "      : groups.flatMap((g) => [header(g), ...(this.folded.has(g.id) ? [] : g.members.flatMap(withKids))]);",
    "    return v_flex()",
    "      .size_full()",
    "      .min_h(0)",
    "      .bg(t.chrome)",
    "      .border_t(1)",
    '      .child(div().on_click(() => openOverlay({ mod: "agents", kind: "popup", width: 200, height: 140, props: { sortMenu: true } })));',
    "  }",
    "}",
    "",
])


def node(script: str) -> str:
    r = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def js_fn(src: str, head: str) -> str:
    """src 에서 head 로 시작하는 함수 하나(닫는 줄까지)를 잘라 낸다."""
    m = re.search(re.escape(head) + r".*?\n\}\n", src, re.S)
    assert m, head
    return m.group(0)


# ---- 패치 넣기 ----

def test_apply_agents_adds_every_piece():
    out = row_info.apply_agents(SRC, "agents")
    assert out.count(row_info.MARK) == 4  # 도우미 머리말 + shareSince·sinceTick·track 주석
    assert "cx.timer.every(SINCE_TICK_MS, () => this.sinceTick());" in out  # 안 보이는 칸에서도 기록
    assert "const at = known ? appAt : now;" in out
    assert "{ s, at: now }" not in out
    assert "const pic = mixed ? icon(a.program, 16, t.foreground) : spaceChip(t, a);" in out
    assert "function sessionTags(" in out
    assert out.count("this.shareSince(list);") == 2  # 그릴 때마다 + sinceTick 에서 부르고, 안에서 바뀐 때만 쓴다
    assert "this.fitWant = this.contentHeight(groups, list, all, collapsed);" in out
    assert "cx.timer.every(FIT_TICK_MS, () => this.fitTick());" in out
    assert "height: %d, props: { sortMenu: true }" % row_info.SORT_MENU_H[1] in out
    assert '.id("fit-height")' in out
    head = out.split('from "herdr";')[0]
    for name in row_info.NEEDED:
        assert re.search(r"\b%s\b" % name, head), name
    assert out.index(row_info.MARK) > out.index('from "herdr";')


def test_apply_agents_twice_stops():
    with pytest.raises(SystemExit):
        row_info.apply_agents(row_info.apply_agents(SRC, "agents"), "agents")


def test_missing_anchor_raises():
    with pytest.raises(PatchError):
        row_info.apply_agents(SRC.replace("setAgentOrder(", "setOrder("), "agents")


def test_both_mods_get_the_same_row_helpers():
    """mod 끼리 import 가 안 돼 같은 도우미를 각각 넣는다 — 원천은 ROW_JS 하나."""
    assert row_info.ROW_JS in row_info.AGENTS_JS
    assert row_info.ROW_JS in spaces_tree.HELPERS


def test_fit_block_name_matches_clone():
    assert row_info.CLONE == agents_mod.CLONE
    assert 'findMod(layout(), "%s")' % agents_mod.CLONE in row_info.METHODS_JS


def test_clone_blocks_lists_only_that_mod(monkeypatch):
    layout = {"root": {"type": "column", "children": [
        {"id": "spaces", "type": "block", "content": {"mod": "my-spaces"}},
        {"id": "agents", "type": "block", "content": {"mod": "my-agents"}},
        {"id": "main", "type": "block", "content": {"tab": "active"}},
    ]}}
    monkeypatch.setattr(agents_mod, "load", lambda _name: layout)
    assert agents_mod.clone_blocks("any", "my-agents") == ["agents"]
    assert agents_mod.clone_blocks("any", "agents") == []


# ---- JS 동작(node) ----

@pytest.mark.skipif(not NODE, reason="node 없음")
def test_stale_and_short_address():
    out = node("\n".join([
        row_info.ROW_JS,
        "const now = 10 * STALE_MS, day = STALE_MS;",
        "const a = (status, focused) => ({ status, focused });",
        "console.log(JSON.stringify([",
        '  shortAddress("server/t7"), shortAddress("t10f"), shortAddress(null),',
        '  isStale(a("idle", false), now - day, now),',       # 딱 하루: 흐리게
        '  isStale(a("idle", false), now - day + 1, now),',   # 하루가 안 됨
        '  isStale(a("idle", true), now - 3 * day, now),',    # 보고 있는 세션
        '  isStale(a("done", false), now - 3 * day, now),',   # 끝남(안 본 것)은 흐리게 하지 않는다
        '  isStale(a("idle", false), 0, now),',               # 시각을 모름
        "]));",
    ]))
    assert json.loads(out) == ["t7", "t10f", "", True, False, False, False, False]


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_tags_have_fixed_width_and_only_done_background_pulses():
    node(row_info.ROW_JS + r"""
import assert from "node:assert/strict";
function div() {
  const data = {children: []};
  const el = new Proxy({}, {get: (_, k) => k === "data" ? data : (...args) => {
    if (k === "when") { if (args[0]) args[1](el); }
    else if (k === "child") data.children.push(args[0]);
    else data[k] = args;
    return el;
  }});
  return el;
}
const h_flex = div;
const t = {muted:"gray",idle:"#444444"};
for (const [status,label,color] of [["working","working","#7eb2ff"],["done","3h","#6bd697"],["blocked","확인","#ff9b52"],["idle","3h","gray"]]) {
  const tags = sessionTags(t,{status,address:"server/t7"},1000,10801000).data.children;
  const [addr,time] = tags.map(el => el.data);
  assert.deepEqual(addr.w,[34]);
  assert.deepEqual(time.w,[34]);
  assert.deepEqual(addr.children,["t7"]);
  assert.deepEqual(addr.text_color,["gray"]);
  assert.deepEqual(time.text_color,[color]);
  assert.equal(time.loop,undefined);
  if (status==="done") assert.equal(time.children[0].data.loop[1].period,2000);
  else assert.equal(time.children.length,1);
  if (status==="working") {
    const [frames,interval] = time.children[0].data.children[0].data.frames;
    assert.ok(frames.length > 24);
    assert.ok(frames.every(frame => frame.trimStart().startsWith(label + "\u2003" + label)));
    assert.ok(frames.slice(1).every((frame,i) => frames[i].slice(1) === frame));
    assert.ok(Math.abs(interval * frames.length - 2000) < frames.length);
  }
  else assert.equal(time.children.at(-1),label);
}
""")


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_fit_height_limits():
    consts = "\n".join(line for line in row_info.AGENTS_JS.split("\n") if line.startswith("const FIT_"))
    out = node("\n".join([
        consts,
        js_fn(row_info.AGENTS_JS, "function fitHeight(want, total) {"),
        "console.log(JSON.stringify([",
        "  fitHeight(300.2, 1000),",   # 내용만큼(올림)
        "  fitHeight(800, 1000),",     # 두 목록 합의 절반까지
        "  fitHeight(20, 1000),",      # 칸 최소 높이
        "  fitHeight(800, 0),",        # 위 목록 높이를 모르면 고정 한도
        "  fitHeight(300, 120),",      # 한도가 최소보다 작아도 최소는 지킨다
        "  FIT_MIN, FIT_FALLBACK_MAX,",
        "]));",
    ]))
    got = json.loads(out)
    assert got[:5] == [301, 500, got[5], got[6], got[5]]


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_content_height_counts_drawn_rows():
    consts = "\n".join(line for line in row_info.AGENTS_JS.split("\n") if line.startswith("const FIT_H"))
    method = re.search(r"  contentHeight\(groups, list, all, collapsed\) \{\n.*?\n  \}\n", row_info.METHODS_JS, re.S).group(0)
    out = node("\n".join([
        consts,
        "class Fake {",
        "  constructor() { this.folded = new Set(['sec-1', 'b']); }",
        "  tree(_all, addr) { return addr === 'a' ? [1, 2] : addr === 'b' ? [1] : []; }",
        method,
        "}",
        "const A = { address: 'a', status: 'working' }, B = { address: 'b', status: 'working' }, C = { address: 'c', status: 'idle' };",
        "const groups = [{ id: 'sec-2', members: [A, B] }, { id: 'sec-1', members: [C] }];",
        "const f = new Fake();",
        "console.log(JSON.stringify([f.contentHeight(groups, [A, B, C], [], false), f.contentHeight(groups, [A, B, C], [], true), f.contentHeight([], [], [], false), FIT_H]));",
    ]))
    wide, rail, empty, h = json.loads(out)
    # 머리 + 묶음 2개 + A(하위 2) + B(하위는 접힘) — 접힌 묶음의 C 는 안 센다
    assert wide == h["head"] + 2 * h["group"] + (h["row"] + 2 * h["sub"]) + h["row"]
    assert rail == 3 * h["rail"] + h["railFoot"]
    assert empty == h["head"] + h["empty"]


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_elapsed_matches_agents_list_format():
    out = node(js_fn(spaces_tree.HELPERS, "function elapsed(ms) {")
               + "console.log(JSON.stringify([0, 59e3, 60e3, 59 * 60e3, 3600e3, 23 * 3600e3, 24 * 3600e3, 72 * 3600e3].map(elapsed)));")
    assert json.loads(out) == ["<1m", "<1m", "1m", "59m", "1h", "23h", "1d", "3d"]


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_rollup_shows_most_urgent_status_and_count():
    method = re.search(r"  rollup\(w, t\) \{\n.*?\n  \}\n", spaces_tree.METHODS, re.S).group(0)
    out = node("\n".join([
        next(line for line in spaces_tree.HELPERS.split("\n") if line.startswith("const ROLL_RANK")),
        "const seen = [];",
        "const el = () => ({ flex_none() { return this; }, gap() { return this; }, items_center() { return this; }, text_size() { return this; },",
        "  text_color() { return this; }, when(c, f) { return c ? f(this) : this; }, child(x) { seen.push(x); return this; } });",
        "const h_flex = el;",
        "const rollMark = (_t, s) => 'mark:' + s;",
        "class Fake {",
        "  sessionsOf(w) { return w.list; }",
        method,
        "}",
        "const f = new Fake();",
        "f.rollup({ list: [{ status: 'idle' }, { status: 'working' }, { status: 'done' }] }, {});",
        "f.rollup({ list: [{ status: 'idle' }, { status: 'idle' }] }, {});",
        "f.rollup({ list: [{ status: 'blocked' }, { status: 'done' }] }, {});",
        "console.log(JSON.stringify(seen));",
    ]))
    assert json.loads(out) == ["mark:done", "3", "2", "mark:blocked", "2"]


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_fit_tick_waits_grows_at_once_and_shrinks_late():
    consts = "\n".join(line for line in row_info.AGENTS_JS.split("\n") if re.match(r"const (FIT_|SPACES_MOD|HEIGHT_KEY)", line))
    method = re.search(r"  fitTick\(\) \{\n.*?\n  \}\n", row_info.METHODS_JS, re.S).group(0)
    out = node("\n".join([
        consts,
        js_fn(row_info.AGENTS_JS, "function findMod(node, mod) {"),
        js_fn(row_info.AGENTS_JS, "function fitHeight(want, total) {"),
        "const sent = [];",
        "const run = (name, args) => sent.push([name, args]);",
        "let tree = { children: [{ id: 'sp', content: { mod: 'my-spaces' } }, { id: 'ag', content: { mod: '%s' } }] };" % row_info.CLONE,
        "const layout = () => tree;",
        "const store = { 'spaces.height': 700 };",
        "const shared = (k) => store[k];",
        "class Fake {",
        "  constructor() { this.fitPx = null; this.fitWant = 290; this.ownH = 300; this.fitTotal = -1; this.shrinkTicks = 0; }",
        method,
        "}",
        "const f = new Fake();",
        "const ticks = (n) => { for (let i = 0; i < n; i++) f.fitTick(); return sent.length; };",
        "const log = [];",
        "log.push(ticks(1));",                       # 첫 박자: 합을 기억만
        "log.push(ticks(1), sent.at(-1));",          # 둘째 박자: 내용 + 여백
        "log.push(ticks(3));",                       # 같은 값이면 다시 안 보냄
        "f.fitWant = 800; log.push(ticks(1), sent.at(-1));",   # 늘어남: 바로, 두 목록 합(1000)의 절반까지
        "f.fitWant = 290; log.push(ticks(FIT_SHRINK_TICKS - 1));",  # 줄어듦: 아직 안 보냄
        "f.fitWant = 800; ticks(1); f.fitWant = 290; log.push(ticks(FIT_SHRINK_TICKS - 1));",  # 중간에 돌아오면 처음부터 다시 센다
        "log.push(ticks(1), sent.at(-1));",          # 끝까지 그대로면 줄인다
        "tree = { children: [{ id: 'ag', content: { mod: '%s' } }] };" % row_info.CLONE,
        "f.fitWant = 800; f.ownH = 300; ticks(2); log.push(sent.at(-1));",  # my-spaces 가 없으면 옛 높이를 안 쓰고 고정 한도
        "store['agents.fit'] = false; log.push(ticks(2), sent.at(-1), f.fitPx);",  # 끄면 weight 1 로 한 번만
        "tree = {}; store['agents.fit'] = true; log.push(ticks(3));",      # 자기 칸이 없으면 아무것도 안 함
        "console.log(JSON.stringify([log, FIT_PAD, FIT_FALLBACK_MAX]));",
    ]))
    log, pad, fallback = json.loads(out)
    resize = lambda args: ["layout.resize", {"id": "ag", **args}]  # noqa: E731
    assert log == [
        0,
        1, resize({"px": 290 + pad}),
        1,
        2, resize({"px": 500}),
        2,
        2,
        3, resize({"px": 290 + pad}),
        resize({"px": fallback}),
        5, resize({"weight": 1}), None,
        5,
    ]


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_track_prefers_app_since_and_timer_shares_while_hidden():
    """늦게 발견한 변화도 앱 시각(a.since)으로, 같은 상태라도 앱 시각이 더 늦으면 고친다. sinceTick 은 render 없이 내놓는다."""
    out = row_info.apply_agents(SRC, "agents")
    track = re.search(r"  track\(list, now, all = terminals\(\)\) \{\n.*?\n  \}\n", out, re.S).group(0)
    tick = re.search(r"  sinceTick\(\) \{\n.*?\n  \}\n", out, re.S).group(0)
    share = re.search(r"  shareSince\(list\) \{\n.*?\n  \}\n", out, re.S).group(0)
    since = re.search(r"  since\(a\) \{\n.*?\n  \}\n", out, re.S).group(0)
    got = node("\n".join([
        'const SINCE_KEY = "agent.since";',
        "const store = {};",
        "const setShared = (k, v) => { store[k] = v; };",
        "let live = [];",
        "const agents = () => live;",
        "let turn = 3;",
        "const terminals = () => [{address:'w', turn}];",
        "class Fake {",
        "  constructor() { this.changed = { old: { s: 'idle', at: 1000 } }; this.sinceJson = null; }",
        track, since, share, tick,
        "}",
        "const f = new Fake();",
        "const now = 10_000_000;",
        "const log = [];",
        # 안 보는 사이 일하고 다시 쉼(앱 시각 9_000_000): 같은 idle 이어도 앱 시각으로 고친다
        "f.track([{ address: 'old', status: 'idle', since: 9_000_000 }], now); log.push(f.changed.old);",
        # 늦게 발견한 변화: now 가 아니라 앱 시각
        "f.track([{ address: 'w', status: 'working', since: 5_000_000 }], now); log.push(f.changed.w);",
        # 앱 시각을 모르면 now, 앞날 시각(기기 시계 차이)은 안 믿고 now
        "f.track([{ address: 'n', status: 'idle', since: null }, { address: 'fut', status: 'blocked', since: now + 5000 }], now); log.push(f.changed.n, f.changed.fut);",
        # 끝남을 봐서 쉬는 중(앱 시각 그대로): 다시 안 적는다
        "f.track([{ address: 'w', status: 'done', since: 6_000_000 }], now); const doneAt = f.changed.w.at;",
        "f.track([{ address: 'w', status: 'idle', since: 6_000_000 }], now + 1); log.push(doneAt, f.changed.w.at);",
        # 타이머: render 없이 기록해 내놓는다
        "live = [{ address: 'x', status: 'working', since: 7_000_000 }];",
        "f.sinceTick(); log.push(store[SINCE_KEY]);",
        "const finish = (status, since) => { f.track([{address:'w', status, since}], now); log.push(f.changed.w.at); };",
        "finish('done', 9_000_000); finish('idle', 9_100_000); finish('done', 9_200_000);",
        "turn++; finish('done', 9_300_000);",
        "turn = undefined; finish('done', 9_400_000);",
        "finish('working', 9_500_000); finish('done', 9_600_000);",
        "turn = 5; finish('done', null); finish('done', 9_800_000); finish('done', 9_900_000);",
        "console.log(JSON.stringify(log));",
    ]))
    old, w, n, fut, done_at, after_look, shared, *times = json.loads(got)
    assert times == [6_000_000] * 3 + [9_300_000] * 2 + [9_500_000, 9_600_000, 10_000_000, 9_800_000, 9_800_000]
    assert old == {"s": "idle", "at": 9_000_000}
    assert w == {"s": "working", "at": 5_000_000}
    assert n == {"s": "idle", "at": 10_000_000}
    assert fut == {"s": "blocked", "at": 10_000_000}
    assert done_at == after_look == 6_000_000
    assert shared == {"x": 7_000_000}


# ---- 실제 앱 원본(있을 때만) ----

@pytest.mark.skipif(not SRC_DIR, reason="HERDR_MOD_SRC 없음(실제 앱 원본으로 볼 때만)")
def test_builds_from_real_sources(tmp_path):
    versions = sorted(d for d in os.listdir(SRC_DIR) if os.path.isdir(os.path.join(SRC_DIR, d)))
    assert versions
    for v in versions:
        for name, build, marks in (("agents", agents_mod.build, ("spaceChip(t, a)", "fitTick()", "isStale(a, when, now)")),
                                   ("spaces", spaces_tree.build, ("this.rollup(w, t)", "BARE_ROW_H", "sessionTags(t, a, since, now)"))):
            path = os.path.join(SRC_DIR, v, name + ".js")
            if not os.path.exists(path):
                continue
            with open(path, encoding="utf-8") as f:
                out = build(f.read().replace("\r\n", "\n"))  # 고칠 문장을 못 찾으면 PatchError 로 멈춘다
            for mark in marks:
                assert mark in out, (v, name, mark)
            if name == "agents":  # FIT_H 는 render 가 그리는 줄 높이와 같아야 한다
                h = json.loads(re.search(r"const FIT_H = (\{.*?\});", out).group(1).replace(" ", "").replace("{", '{"').replace(":", '":').replace(",", ',"'))
                assert re.search(r"\.px\(8\)\s+\.h\(%d\)" % h["row"], out)  # 세션 줄
                for pattern in (r"\.px\(16\)\s+\.h\(%d\)\s+\.pt\(14\)" % h["head"],      # Agents 머리줄
                                r"\.pt\(8\)\s+\.h\(%d\)\s+\.flex_none\(\)\s+\.gap\(6\)" % h["group"],  # 묶음 머리줄
                                r"\.rounded\(8\)\s+\.h\(%d\)\s+\.flex_none\(\)\s+\.gap\(0\)" % h["sub"],   # 하위 에이전트 줄
                                r"\.h\(%d\)\s+\.mx\(6\)" % h["rail"],                          # 좁힌 줄
                                r"\.h\(%d\)\s+\.items_center\(\)\s+\.justify_center\(\)\s+\.child\(\s+div\(\)\s+\.id\(\"collapse\"\)" % h["railFoot"]):
                    assert re.search(pattern, out), (v, pattern)
            if NODE:
                js = tmp_path / ("%s-%s.mjs" % (v, name))
                js.write_text(out, encoding="utf-8")
                r = subprocess.run([NODE, "--check", str(js)], capture_output=True, text=True, timeout=30)
                assert r.returncode == 0, (v, name, r.stderr)
