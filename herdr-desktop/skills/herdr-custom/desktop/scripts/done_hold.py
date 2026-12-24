"""'끝남'(done) 세션은 5초 넘게 본 뒤 다른 세션을 누를 때만 '쉬는 중'이 되게 — my-agents·my-spaces·my-tabs 공용.
보고 있는 중에 끝난 세션도 같다(5초는 끝난 때부터 센다).

앱 본체는 done 세션을 보는 순간 idle(쉬는 중)로 바꾼다(seen.json, mod 로 못 바꿈). 그래서 **표시만** 늦춘다:
mod 안의 agents()·spaces() 부름을 shownAgents()·shownSpaces() 로 바꿔, 보고 있는 세션이 '보기 직전에 done'
이었으면 그 세션(과 그 탭·공간)의 idle 을 done 으로 돌려준다. 5초(HOLD_MIN_VIEW_MS) 넘게 본 뒤 다른 세션(또는 셸 창)을
누르면 놓고, 5초 안에 떠나면 이름표 herdr.seen=<turn-1> 로 진짜 끝남으로 되돌린다(이름표가 반영될 때까지 표시도 유지).
다시 일하기 시작해도(working·blocked) 놓는다.
보는 중에 끝난 세션(작업 중 → idle, 포커스 그대로)도 그 순간부터 붙잡고, 5초는 끝난 때부터 센다. 앱·엔진 상태를 바꾸는 건 5초 안에 떠날 때의 이름표 하나뿐이다.

카드의 「쉬는 중으로 표시」(mark_done.markIdle)는 5초를 기다리지 않는다: shared(RELEASE_KEY) 에 {주소: 누른 시각}을 적고, 세 mod 가
각자 그 시각을 보고 붙잡은 것을 놓는다.

mod 마다 따로 계산하지만 규칙이 같아 같은 답이 나온다(서로 기다리지 않게 읽지는 않음).
"""
from __future__ import annotations

import re
import sys

from patchlib import HERDR_IMPORT, ensure_imports

MARK = "[herdr-use done-hold]"
RELEASE_KEY = "done.released"  # shared {주소: 「쉬는 중으로 표시」를 누른 시각(ms)} — mark_done.py 가 적는다
CALLS = re.compile(r"(?<![\w.$])(agents|spaces)\(\)")
SHOWN = {"agents": "shownAgents()", "spaces": "shownSpaces()"}
HOLD_JS = f'\nconst HOLD_RELEASE_KEY = "{RELEASE_KEY}";' + r'''
// [herdr-use done-hold] '끝남'(done) 세션은 5초 넘게 본 뒤 다른 세션을 누를 때만 쉬는 중이 된다.
// 앱은 보는 순간 쉬는 중(idle)으로 바꾸므로 보는 동안은 표시만 늦추고, 5초 안에 떠나면 이름표
// herdr.seen=<turn-1> 로 다시 끝남을 만든다(「끝남으로 표시」와 같은 길). 보는 중에 끝난 세션(작업 중 → idle)도
// 끝남으로 붙잡고, 5초는 끝난 때부터 센다. 설치 스크립트 done_hold.py 가 넣는다.
const HOLD_MIN_VIEW_MS = 5000;
const HOLD_RELEASE_GRACE_MS = 3000; // 누른 뒤 앱이 done → idle 로 바꿀 때까지 다시 붙잡지 않는 시간
const DONE_HOLD = { focus: null, since: 0, held: null, last: new Map(), unread: new Map(), at: 0 };
const releasedAt = (address) => Number((shared(HOLD_RELEASE_KEY) ?? {})[address]) || 0;
const HOLD_RANK = { blocked: 4, done: 3, working: 2, idle: 1 };
// 잠깐만 보고 떠난 세션을 진짜 끝남으로 되돌린다. 세 mod 가 같이 불러도 둘째부터는 이미 done 이라 건너뛴다.
async function restoreDone(address) {
  const leftAt = Date.now();
  try {
    const r = await hc(["get", address, "--json"]);
    if (r.code !== 0) return;
    const cur = JSON.parse(r.stdout);
    const turn = Number(cur.turn);
    if (!Number.isSafeInteger(turn) || turn < 1 || cur.status?.state !== "idle") return;
    if (Number(cur.labels?.["herdr.seen"]) !== turn) return;
    if (agents().find((a) => a.address === address)?.focused) return; // 다시 보고 있으면 앱이 곧 봤음으로 붙임
    if (releasedAt(address) >= leftAt) return; // 그사이 「쉬는 중으로 표시」를 누름
    await hc(["label", address, `herdr.seen=${turn - 1}`]);
  } catch {}
}
// 끝남으로 보여 줄 세션 주소들: 지금 보고 있는(보기 직전에 done 이던) 세션 + 잠깐 보고 떠난 세션.
function holdDone(list) {
  const cur = list.find((a) => a.focused)?.address ?? null;
  const now = Date.now();
  // 「쉬는 중으로 표시」를 누른 세션은 바로 놓는다. 숨은 칸은 render 가 안 돌아 늦게 보므로 시각으로 견준다.
  if (DONE_HOLD.held !== null && releasedAt(DONE_HOLD.held) >= DONE_HOLD.since) DONE_HOLD.held = null;
  for (const [addr, at] of [...DONE_HOLD.unread]) if (releasedAt(addr) >= at) DONE_HOLD.unread.delete(addr);
  const freedAt = cur === null ? 0 : releasedAt(cur);
  const freedSinceLast = freedAt > 0 && freedAt >= DONE_HOLD.at;
  const freed = freedSinceLast || now - freedAt < HOLD_RELEASE_GRACE_MS;
  DONE_HOLD.at = now;
  if (cur !== DONE_HOLD.focus) {
    const left = DONE_HOLD.held;
    if (left !== null && now - DONE_HOLD.since < HOLD_MIN_VIEW_MS) {
      DONE_HOLD.unread.set(left, now);
      restoreDone(left);
    }
    DONE_HOLD.focus = cur;
    DONE_HOLD.since = now;
    DONE_HOLD.held = cur !== null && ((DONE_HOLD.last.get(cur) === "done" && !freed) || DONE_HOLD.unread.has(cur)) ? cur : null;
    if (cur !== null) DONE_HOLD.unread.delete(cur);
  } else if (cur !== null && cur !== DONE_HOLD.held) {
    // 보는 중에 끝남: 앱은 끝나자마자 봤음(idle)으로 두므로 그 순간부터 붙잡는다.
    const before = DONE_HOLD.last.get(cur);
    if (list.find((a) => a.address === cur)?.status === "idle" &&
      (((before === "working" || before === "blocked") && !freedSinceLast) || (before === "done" && !freed))) {
      DONE_HOLD.held = cur;
      DONE_HOLD.since = now;
    }
  }
  const held = list.find((a) => a.address === DONE_HOLD.held) ?? null;
  if (!held || (held.status !== "idle" && held.status !== "done")) DONE_HOLD.held = null;
  // 앱이 다시 done 으로 보이거나(이름표 반영) 일을 시작하거나 사라지면 표시용 기억은 놓는다.
  for (const addr of [...DONE_HOLD.unread.keys()]) {
    if (list.find((a) => a.address === addr)?.status !== "idle") DONE_HOLD.unread.delete(addr);
  }
  DONE_HOLD.last = new Map(list.map((a) => [a.address, a.status]));
  const shown = new Set(DONE_HOLD.unread.keys());
  if (DONE_HOLD.held) shown.add(DONE_HOLD.held);
  return shown;
}
// Codex 질문은 엔진이 working인 동안에도 제목에 표시된다. 매번 현재 제목만 본다.
function actionRequired(a) {
  return (a.app ?? a.program?.key) === "codex" && /^\[ . \] Action Required(?: \| |$)/u.test(a.title ?? "");
}
function displayAgents() {
  const raw = agents();
  return raw.map((a) => actionRequired(a) ? { ...a, status: "blocked" } : a);
}
function shownAgents() {
  const raw = displayAgents();
  const hold = holdDone(raw);
  return hold.size ? raw.map((a) => (hold.has(a.address) && a.status === "idle" ? { ...a, status: "done" } : a)) : raw;
}
function shownSpaces() {
  const raw = spaces();
  const list = displayAgents();
  const hold = holdDone(list);
  const marked = list.filter((a) => hold.has(a.address) || actionRequired(a));
  if (!marked.length) return raw;
  const up = (status, rows) => rows.reduce((best, a) => {
    const next = a.status === "blocked" ? "blocked" : "done";
    return (HOLD_RANK[best] ?? 0) < HOLD_RANK[next] ? next : best;
  }, status);
  return raw.map((s) => {
    const rows = marked.filter((a) => a.space === s.id);
    if (!rows.length) return s;
    return { ...s, status: up(s.status, rows), tabs: (s.tabs ?? []).map((tab) =>
      ({ ...tab, status: up(tab.status, rows.filter((a) => a.tab === tab.id)) })) };
  });
}
'''


def apply(src: str, label: str) -> str:
    """원본 mod 코드의 agents()·spaces() 를 감싼 판으로 바꾸고 도우미를 import 줄 뒤에 넣는다."""
    if MARK in src:
        sys.exit("%s mod 에 done-hold 가 이미 들어 있음 — 원본에서 다시 고쳐야 함" % label)
    src = ensure_imports(CALLS.sub(lambda m: SHOWN[m.group(1)], src), ("agents", "spaces", "hc", "shared"))
    m = HERDR_IMPORT.search(src)
    return src[:m.end()] + "\n" + HOLD_JS + src[m.end():]
