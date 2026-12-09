"""맨 위 띠(top_bar.py) — 레이아웃 꼴마다 넣고 빼기, 다시 넣어도 그대로, 빼면 넣기 전 그대로.

  python -m pytest herdr-desktop/skills/herdr-custom/desktop/tests/test_top_bar.py
"""
import copy
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import top_bar as tb  # noqa: E402


def block(i, mod="pane"):
    return {"id": i, "type": "block", "content": {"mod": mod}}


# 기본 레이아웃(main) 복제본 꼴: 맨 바깥이 row, 맨 바깥 전용 항목이 거기
MAIN_LIKE = {"id": "root", "type": "row", "titlebar": "none", "traffic_lights": [12, 16], "preview": "p.svg",
             "options": {"pane_gaps": {}}, "background": "chrome",
             "children": [block("sidebar"), {"id": "work", "type": "column", "children": [block("tabs", "tabs"), block("main")]}]}
# 앱이 칸을 넣으며 맨 바깥을 두 겹 감싼 꼴: titlebar none 이 안쪽에 남아 안 먹는다(시스템 띠가 보임)
WRAPPED_BY_APP = {"id": "r1", "type": "row", "children": [
    {"id": "c1", "type": "column", "children": [copy.deepcopy(MAIN_LIKE)]}]}
COLUMN_TOP = {"id": "root", "type": "column", "children": [block("main"), block("status")]}
OLD_FORM = {"root": copy.deepcopy(COLUMN_TOP)}


@pytest.mark.parametrize("layout", [MAIN_LIKE, WRAPPED_BY_APP, COLUMN_TOP, OLD_FORM], ids=["main", "wrapped", "column", "old"])
def test_place_then_remove_round_trips(layout):
    before = copy.deepcopy(layout)
    placed = tb.placed(layout)
    assert layout == before  # 원래 것은 안 바꾼다
    assert tb.layout_ok(placed) and not tb.layout_ok(layout)
    assert tb.placed(placed) == placed  # 다시 넣어도 그대로
    assert tb.removed(placed) == before
    assert tb.removed(before) == before  # 띠가 없으면 그대로


def test_main_like_is_wrapped_and_root_keys_move_up():
    top = tb.top_of(tb.placed(MAIN_LIKE))
    assert top["id"] == tb.FRAME_ID and top["type"] == "column" and top["titlebar"] == "none"
    assert top["traffic_lights"] == [12, 16] and top["options"] == {"pane_gaps": {}} and top["preview"] == "p.svg"
    bar, inner = top["children"]
    assert tb.is_bar(bar) and bar["window_drag"] is True and bar["size"] == {"px": tb.BAR_PX}
    assert inner["id"] == "root" and not any(k in inner for k in tb.ROOT_KEYS)
    assert inner["background"] == "chrome"  # 칠하기 항목은 그대로


def test_wrapped_by_app_goes_into_existing_column_and_titlebar_on_outermost():
    top = tb.top_of(tb.placed(WRAPPED_BY_APP))
    assert top["id"] == "r1" and top["titlebar"] == "none"
    col = top["children"][0]
    assert col["id"] == "c1" and tb.is_bar(col["children"][0]) and col["children"][1]["id"] == "root"
    assert tb.removed(tb.placed(WRAPPED_BY_APP))["children"][0]["children"][0].get("titlebar") == "none"  # 안쪽 원래 값 그대로


def test_duplicates_and_misplaced_bars_are_fixed():
    stray = copy.deepcopy(COLUMN_TOP)
    stray["children"].append(tb.bar_block(None))
    stray["children"].append(tb.bar_block(None))
    fixed = tb.placed(stray)
    assert tb.layout_ok(fixed) and tb.bars(fixed) == 1
    assert tb.removed(fixed) == COLUMN_TOP


def test_previous_titlebar_value_is_restored():
    with_bar = {**COLUMN_TOP, "titlebar": "custom"}
    assert tb.removed(tb.placed(with_bar)) == with_bar
