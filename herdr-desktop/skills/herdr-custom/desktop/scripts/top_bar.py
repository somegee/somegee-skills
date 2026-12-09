"""맨 위 띠(top-bar mod) 칸을 레이아웃에 넣고 빼는 일 — 파일을 읽고 쓰지 않는 순수 함수만(install_nav_history.py 가 부른다).

띠는 레이아웃 맨 위 한 줄(높이 BAR_PX, window_drag)이다. 왼쪽에 ← →(nav-history), 오른쪽에 창 버튼을 그린다.
시스템 제목 표시줄은 레이아웃 **맨 바깥 칸**의 `"titlebar": "none"` 으로만 꺼진다(앱 AGENTS.md 'Root only').
앱이 mod 칸을 스스로 넣으며 맨 바깥을 한 겹 더 감싸면 이 설정이 안쪽에 남아 안 먹고 시스템 띠가 다시 보인다
(2026-12-09 실측 — 그 빈 띠 안에 ← → 를 넣어 달라는 요청에서 이 기능이 나왔다).

넣는 자리:
  - 맨 바깥부터 '자식이 하나뿐인 row/column' 을 따라 내려가다 처음 만나는 column 의 맨 앞.
  - 그런 column 이 없으면(기본 레이아웃 복제본은 맨 바깥이 row) 새 column(id FRAME_ID)으로 감싸고
    맨 바깥 전용 항목(ROOT_KEYS)을 그 column 으로 옮긴다.
  - 맨 바깥에 titlebar none. 원래 값은 띠 칸의 props.titlebar_was 에 적어 뺄 때 되돌린다.
"""
from __future__ import annotations

MOD = "top-bar"
BLOCK_ID = "top-bar"
FRAME_ID = "top-bar-frame"
BAR_PX = 32
ROOT_KEYS = ("preview", "titlebar", "traffic_lights", "window_blur", "options")  # 맨 바깥에서만 먹는 항목
WRAPPED = "wrapped"  # props.titlebar_was 대신: 감싼 경우(뺄 때 감싼 것을 벗긴다)


def is_bar(node) -> bool:
    return isinstance(node, dict) and (node.get("content") or {}).get("mod") == MOD


def top_of(layout: dict) -> dict:
    """레이아웃 파일의 맨 바깥 칸. 예전 꼴({"root": {...}})도 받는다."""
    if "type" not in layout and isinstance(layout.get("root"), dict):
        return layout["root"]
    return layout


def set_top(layout: dict, node: dict) -> dict:
    """맨 바깥 칸을 바꾼 새 레이아웃(파일 꼴은 그대로)."""
    if "type" not in layout and isinstance(layout.get("root"), dict):
        return {**layout, "root": node}
    return node


def column_slot(top: dict):
    """띠를 넣을 column — 맨 바깥부터 자식 하나뿐인 칸을 따라 내려가며 처음 만나는 column. 없으면 None."""
    node = top
    while isinstance(node, dict):
        if node.get("type") == "column":
            return node
        kids = [c for c in node.get("children") or [] if isinstance(c, dict)]
        if node.get("type") != "row" or len(kids) != 1:
            return None
        node = kids[0]
    return None


def bars(node) -> int:
    if isinstance(node, dict):
        return int(is_bar(node)) + sum(bars(c) for c in node.get("children") or [])
    return 0


def layout_ok(layout: dict) -> bool:
    """띠 칸이 딱 하나, 띠 자리 column 맨 앞에 있고, 맨 바깥에 titlebar none."""
    top = top_of(layout)
    slot = column_slot(top)
    first = (slot.get("children") or [None])[0] if slot else None
    return top.get("titlebar") == "none" and bars(top) == 1 and is_bar(first)


def _strip(node):
    """띠 칸을 모두 뺀 새 칸과 뺀 칸 목록."""
    if not isinstance(node, dict) or not isinstance(node.get("children"), list):
        return node, []
    kept, removed = [], []
    for c in node["children"]:
        if is_bar(c):
            removed.append(c)
            continue
        sub, gone = _strip(c)
        kept.append(sub)
        removed += gone
    return {**node, "children": kept}, removed


def bar_block(titlebar_was) -> dict:
    return {"id": BLOCK_ID, "type": "block", "size": {"px": BAR_PX}, "window_drag": True,
            "content": {"mod": MOD, "props": {"titlebar_was": titlebar_was}}}


def _insert_first(node: dict, target: dict, block: dict) -> dict:
    if node is target:
        return {**node, "children": [block] + list(node.get("children") or [])}
    return {**node, "children": [_insert_first(c, target, block) if isinstance(c, dict) else c
                                 for c in node.get("children") or []]}


def placed(layout: dict) -> dict:
    """띠를 넣은 새 레이아웃(이미 맞으면 같은 내용). 원래 레이아웃은 안 바꾼다."""
    if layout_ok(layout):
        return layout
    top, removed = _strip(top_of(layout))
    old = ((removed[0].get("content") or {}).get("props") or {}).get("titlebar_was", None) if removed else top.get("titlebar")
    slot = column_slot(top)
    if slot is None:
        moved = {k: top[k] for k in ROOT_KEYS if k in top}
        inner = {k: v for k, v in top.items() if k not in ROOT_KEYS}
        new_top = {"id": FRAME_ID, "type": "column", **moved, "children": [bar_block(WRAPPED), inner]}
    else:
        was = old if removed else top.get("titlebar")
        new_top = _insert_first(top, slot, bar_block(was))
    return set_top(layout, {**new_top, "titlebar": "none"})


def removed(layout: dict) -> dict:
    """띠를 뺀 새 레이아웃 — 넣기 전 모양으로(감쌌으면 벗기고, titlebar 는 원래 값)."""
    top, gone = _strip(top_of(layout))
    if not gone:
        return layout
    was = ((gone[0].get("content") or {}).get("props") or {}).get("titlebar_was", None)
    kids = [c for c in top.get("children") or [] if isinstance(c, dict)]
    if was == WRAPPED and top.get("id") == FRAME_ID and len(kids) == 1:
        inner = {**kids[0], **{k: top[k] for k in ROOT_KEYS if k in top}}
        return set_top(layout, inner)
    restored = {k: v for k, v in top.items() if k != "titlebar"}
    if was not in (None, WRAPPED):
        restored["titlebar"] = was
    return set_top(layout, restored)
