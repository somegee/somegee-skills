"""앱 0.1.16 대응 — my-spaces 의 activeAt(활성 공간으로 스크롤) 보정과, 옛·새 원본 모두에 패치가 걸리는지.

앱 원본 mod 코드는 저장소에 넣지 않는다(공개 저장소). 실제 원본으로도 보려면 원본 폴더를 주고 돌린다:
  HERDR_MOD_SRC=<폴더> python -m pytest desktop/tests/test_app_0116.py
  <폴더>/<판 이름>/tabs.js·spaces.js (판 이름은 아무거나, 예: v115·v116) — 판마다 패치가 끝까지 걸리고 node --check 통과
"""
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import install_spaces_tree as spaces_tree  # noqa: E402
import install_tabs_agent_name as tabs  # noqa: E402

NODE = shutil.which("node")
SRC = os.environ.get("HERDR_MOD_SRC")


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_space_group_is_one_scroll_item_even_when_open_or_empty():
    methods = spaces_tree.METHODS
    group = methods[methods.index("  spaceGroup("):methods.index("  sessionRows(")]
    draw = next(new for old, new in (x for x in spaces_tree.TREE_PATCHES if isinstance(x, tuple))
                if old.startswith("const draw ="))
    script = """
const assert = require("node:assert/strict");
const shared = () => ({A: "ansi2"});
const MARK = {ansi2:"#ff7700"};
function v_flex() {
  return {items:[], flex_none(){return this}, pb(){return this}, p(){return this},
    rounded(){return this}, border(){return this}, border_color(c){this.color=c;return this},
    bg(){return this}, child(x){this.items.push(x);return this},
    children(xs){this.items.push(...xs);return this}};
}
class Fake {
  row(r){return r.w.id}
  compact(r){return r.w.id}
  sessionRows(w){return w.rows}
%s
  draw(rows,collapsed){
    const t={border:"#444444",foreground:"#ffffff"};
    %s
    return rows.map(draw);
  }
}
const rows=[{w:{id:"A",active:true,rows:["t1","t2"]}},{w:{id:"B",rows:[]}}];
const list=new Fake().draw(rows,false);
assert.equal(list.length,2);
assert.deepEqual(list[0].items[0].items,["A","t1","t2"]);
assert.deepEqual(list[1].items[0].items,["B"]);
assert.ok(list[0].items[0].color.startsWith("#ff7700"));
assert.equal(list[1].items[0].color,"#444444");
assert.deepEqual(new Fake().draw(rows,true),["A","B"]);
""" % (group, draw)
    subprocess.run([NODE, "-"], input=script, text=True, encoding="utf8", check=True)
    assert ".child(addressTag(t, a.address, a.status))" in methods
    assert "this.spaceFrame(this.keptRow(g, t)" in methods


@pytest.mark.skipif(not SRC, reason="HERDR_MOD_SRC 없음(실제 앱 원본으로 볼 때만)")
def test_patches_apply_to_each_app_version(tmp_path):
    versions = sorted(d for d in os.listdir(SRC) if os.path.isdir(os.path.join(SRC, d)))
    assert versions
    for v in versions:
        for name, build in (("tabs", tabs.patched), ("spaces", spaces_tree.build)):
            with open(os.path.join(SRC, v, name + ".js"), encoding="utf-8") as f:
                out = build(f.read())  # 고칠 문장을 못 찾으면 PatchError 로 멈춘다
            assert ("closeArm" in out) == (name == "tabs")
            if NODE:
                path = tmp_path / ("%s-%s.mjs" % (v, name))
                path.write_text(out, encoding="utf-8")
                r = subprocess.run([NODE, "--check", str(path)], capture_output=True, text=True, timeout=30)
                assert r.returncode == 0, (v, name, r.stderr)
