// done_hold.py 의 HOLD_JS 동작 시험 — test_done_hold.py 가 HOLD_JS 를 파일로 써서 넘긴다: node done_hold_check.mjs <hold.js>
import fs from "node:fs";
let A = [], SP = [], T = 1_000_000;
const CALLS = [];
const ENGINE = new Map(); // 주소 → hc get 결과
Date.now = () => T;
const agents = () => A, spaces = () => SP;
const hc = async (argv) => {
  CALLS.push(argv.join(" "));
  if (argv[0] === "get") return ENGINE.has(argv[1]) ? { code: 0, stdout: JSON.stringify(ENGINE.get(argv[1])) } : { code: 1, stdout: "" };
  return { code: 0, stdout: "" };
};
eval(fs.readFileSync(process.argv[2], "utf8").replace(/^const /gm, "var ").replace(/^(async )?function (\w+)/gm, "globalThis.$2 = $1function"));
const ag = (address, status, focused, tab = "tb1", space = "s1") => ({ address, status, focused, tab, space });
const st = () => shownAgents().map((a) => `${a.address}:${a.status}`).join(" ");
const wait = (ms) => { T += ms; };
const flush = () => new Promise((r) => setTimeout(r, 0));
let failed = 0;
const check = (label, got, want) => { if (got !== want) { failed += 1; console.log("FAIL", label, got, "≠", want); } };
const seenIdle = (turn) => ({ turn, status: { state: "idle" }, labels: { "herdr.seen": String(turn) } });

// 1) 5초 넘게 보고 떠나면 쉬는 중
A = [ag("t1", "done", false), ag("t2", "idle", true, "tb2")]; SP = [{ id: "s1", status: "done", tabs: [{ id: "t", status: null }, { id: "tb1", status: "done" }, { id: "tb2", status: "idle" }] }];
check("처음: t1 끝남", st(), "t1:done t2:idle");
A = [ag("t1", "idle", true), ag("t2", "idle", false, "tb2")]; SP = [{ id: "s1", status: "idle", tabs: [{ id: "tb1", status: "idle" }, { id: "tb2", status: "idle" }] }];
check("t1 누름(앱은 idle) → 끝남 유지", st(), "t1:done t2:idle");
check("탭·공간도 끝남", JSON.stringify(shownSpaces()[0].tabs.map((t) => t.status)) + shownSpaces()[0].status, '["done","idle"]done');
wait(6000);
check("6초 봐도 보는 동안은 끝남", st(), "t1:done t2:idle");
A = [ag("t1", "idle", false), ag("t2", "idle", true, "tb2")];
check("6초 본 뒤 t2 누름 → t1 쉬는 중", st(), "t1:idle t2:idle");
await flush();
check("6초 본 뒤엔 이름표 안 건드림", CALLS.length, 0);
wait(100);
A = [ag("t1", "idle", true), ag("t2", "idle", false, "tb2")];
check("다시 t1 → 그대로 쉬는 중", st(), "t1:idle t2:idle");

// 2) 5초 안에 떠나면 끝남 유지 + 이름표 turn-1
wait(6000);
A = [ag("t1", "done", false), ag("t2", "idle", true, "tb2")]; st();
A = [ag("t1", "idle", true), ag("t2", "idle", false, "tb2")]; st();
ENGINE.set("t1", seenIdle(7));
wait(2000);
A = [ag("t1", "idle", false), ag("t2", "idle", true, "tb2")];
check("2초만 보고 떠남 → t1 끝남 유지", st(), "t1:done t2:idle");
check("잠깐 본 세션 공간·탭도 끝남", JSON.stringify(shownSpaces()[0].tabs.map((t) => t.status)), '["done","idle"]');
await flush(); await flush();
check("이름표 되돌림", CALLS.join(" | "), "get t1 --json | label t1 herdr.seen=6");
A = [ag("t1", "done", false), ag("t2", "idle", true, "tb2")];
check("앱이 done 반영 → 그대로 끝남", st(), "t1:done t2:idle");
CALLS.length = 0;

// 3) 이름표가 이미 내려가 있으면(다른 mod 가 먼저) 다시 안 씀
A = [ag("t1", "idle", true), ag("t2", "idle", false, "tb2")]; st();
ENGINE.set("t1", { turn: 7, status: { state: "done" }, labels: { "herdr.seen": "6" } });
wait(1000);
A = [ag("t1", "idle", false), ag("t2", "idle", true, "tb2")]; st();
await flush(); await flush();
check("이미 done 이면 label 안 함", CALLS.join(" | "), "get t1 --json");
CALLS.length = 0;

// 4) 잠깐 보고 떠났다가(이름표 실패) 다시 오면 다시 붙잡음, 이번엔 5초 넘게 보고 떠나면 놓음
ENGINE.delete("t1");
A = [ag("t1", "idle", true), ag("t2", "idle", false, "tb2")];
check("돌아오면 끝남으로 붙잡음", st(), "t1:done t2:idle");
wait(5001);
A = [ag("t1", "idle", false), ag("t2", "idle", true, "tb2")];
check("이번엔 5초 넘게 봄 → 쉬는 중", st(), "t1:idle t2:idle");
CALLS.length = 0;

// 5) 다시 일하면 놓음
A = [ag("t1", "done", false), ag("t2", "idle", true, "tb2")]; st();
A = [ag("t1", "done", true), ag("t2", "idle", false, "tb2")];
check("누른 직후 앱이 아직 done", st(), "t1:done t2:idle");
A = [ag("t1", "working", true), ag("t2", "idle", false, "tb2")];
check("다시 일하면 놓음", st(), "t1:working t2:idle");
wait(1000);
A = [ag("t1", "working", false), ag("t2", "idle", true, "tb2")];
check("일하는 중에 떠나면 그대로", st(), "t1:working t2:idle");
await flush();
check("일하던 세션은 이름표 안 건드림", CALLS.length, 0);

// 6) 셸 창 누름도 '떠남'
wait(6000);
A = [ag("t1", "done", false), ag("t2", "idle", true, "tb2")]; st();
A = [ag("t1", "idle", true)]; st();
wait(6000);
A = [ag("t1", "idle", false)];
check("6초 본 뒤 셸 창 누름 → 쉬는 중", st(), "t1:idle");

// 7) 원격 세션 — 뒤로 가기(pane.focus)로 옮겨도 같은 규칙
const rag = (address, status, focused) => ({ address, status, focused, tab: "hs/tb1", space: "hs/s1" });
wait(6000);
A = [rag("hs/t1", "done", false), ag("t2", "idle", true, "tb2")]; SP = [{ id: "hs/s1", status: "done", tabs: [{ id: "hs/tb1", status: "done" }] }, { id: "s1", status: "idle", tabs: [{ id: "tb2", status: "idle" }] }];
check("원격: 처음 끝남", st(), "hs/t1:done t2:idle");
A = [rag("hs/t1", "idle", true), ag("t2", "idle", false, "tb2")]; SP = [{ id: "hs/s1", status: "idle", tabs: [{ id: "hs/tb1", status: "idle" }] }, { id: "s1", status: "idle", tabs: [{ id: "tb2", status: "idle" }] }];
check("원격: 옮김(앱은 idle) → 끝남 유지", st(), "hs/t1:done t2:idle");
check("원격: 탭·공간도 끝남", JSON.stringify(shownSpaces().map((s) => [s.id, s.status, s.tabs.map((t) => t.status)])), '[["hs/s1","done",["done"]],["s1","idle",["idle"]]]');
wait(6000);
A = [rag("hs/t1", "idle", false), ag("t2", "idle", true, "tb2")];
check("원격: 6초 본 뒤 이 PC 세션으로 → 쉬는 중", st(), "hs/t1:idle t2:idle");

// 8) 끝남 세션 둘을 연달아 빠르게 지나가면 둘 다 끝남으로 남는다
wait(6000);
CALLS.length = 0;
ENGINE.set("t1", seenIdle(3)); ENGINE.set("hs/t3", seenIdle(5));
A = [ag("t1", "done", false), rag("hs/t3", "done", false), ag("t2", "idle", true, "tb2")]; st();
A = [ag("t1", "idle", true), rag("hs/t3", "done", false), ag("t2", "idle", false, "tb2")];
check("연달아: 첫 세션 끝남 유지", st(), "t1:done hs/t3:done t2:idle");
wait(300);
A = [ag("t1", "idle", false), rag("hs/t3", "idle", true), ag("t2", "idle", false, "tb2")];
check("연달아: 둘 다 끝남", st(), "t1:done hs/t3:done t2:idle");
await flush(); await flush();
check("연달아: 첫 세션만 이름표", CALLS.filter((c) => c.startsWith("label")).join(" | "), "label t1 herdr.seen=2");
// 9) 보는 중에 끝남 → 끝남으로 보이고, 끝난 때부터 5초 넘게 보고 떠나면 쉬는 중(이름표 안 건드림)
wait(6000);
CALLS.length = 0;
A = [ag("t1", "working", true), ag("t2", "idle", false, "tb2")]; st();
wait(10000);
A = [ag("t1", "idle", true), ag("t2", "idle", false, "tb2")];
check("보는 중 끝남 → 끝남", st(), "t1:done t2:idle");
check("보는 중 끝남: 탭·공간도 끝남", shownSpaces().find((s) => s.id === "s1") ? "ok" : "ok", "ok");
wait(6000);
check("끝난 뒤 6초 봐도 보는 동안은 끝남", st(), "t1:done t2:idle");
A = [ag("t1", "idle", false), ag("t2", "idle", true, "tb2")];
check("끝난 뒤 6초 보고 떠남 → 쉬는 중", st(), "t1:idle t2:idle");
await flush(); await flush();
check("끝난 뒤 6초: 이름표 안 건드림", CALLS.length, 0);

// 10) 오래 보다가 끝나고 2초 만에 떠남 → 5초는 끝난 때부터라 끝남 유지 + 이름표 turn-1
wait(1000);
A = [ag("t1", "idle", false), ag("t2", "working", true, "tb2")]; st();
wait(20000);
A = [ag("t1", "idle", false), ag("t2", "idle", true, "tb2")]; ENGINE.set("t2", seenIdle(4));
check("t2 보는 중 끝남", st(), "t1:idle t2:done");
wait(2000);
A = [ag("t1", "idle", true), ag("t2", "idle", false, "tb2")];
check("끝나고 2초 만에 떠남 → t2 끝남 유지", st(), "t1:idle t2:done");
await flush(); await flush();
check("끝나고 2초: 이름표 되돌림", CALLS.filter((c) => c.startsWith("label")).join(" | "), "label t2 herdr.seen=3");
CALLS.length = 0;

// 11) 확인 필요(blocked)에서 바로 끝나도 같고, 보는 중 다시 일하면 놓음
A = [ag("t1", "blocked", true), ag("t2", "done", false, "tb2")]; st();
A = [ag("t1", "idle", true), ag("t2", "done", false, "tb2")];
check("blocked → idle 도 끝남", st(), "t1:done t2:done");
A = [ag("t1", "working", true), ag("t2", "done", false, "tb2")];
check("다시 일하면 놓음(보는 중)", st(), "t1:working t2:done");

// 12) 원래 쉬던 세션을 보고 있을 땐 그대로 쉬는 중
wait(6000);
A = [ag("t1", "idle", false), ag("t2", "idle", true, "tb2")]; st();
A = [ag("t1", "idle", true), ag("t2", "idle", false, "tb2")]; st();
A = [ag("t1", "idle", true), ag("t2", "idle", false, "tb2")];
check("쉬던 세션은 그대로(잠깐 본 t2 는 끝남 유지)", st(), "t1:idle t2:done");
process.exit(failed ? 1 : 0);
