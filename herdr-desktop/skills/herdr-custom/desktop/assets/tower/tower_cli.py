"""Tower 지휘 도구 — 지휘 세션(숨긴 claude)과 herdr 앱 mod(tower·tower-watch)가 같이 쓴다.

데이터는 버전과 무관한 고정 자리 ~/.claude/tower-data/ (TOWER_DATA 로 바꿀 수 있음, 시험용):
  state.json       지휘 세션 {session, terminal, model}
  config.json      {model}  — 기본 opus (sonnet 등으로 바꿀 수 있음)
  excluded.json    지휘에서 뺀 터미널 주소 목록
  assigned.json    Tower 가 맡긴 일 {주소: {name, text, at, turn}}  — 끝나면 지휘 세션에 알리고 지운다
  reported.json    최근 끝나서 알린 일 [{address, name, turn, at}]  — 현황판 「Tower가 보고함」
  queue/<id>.json  일하는 중인 세션에 보낼 지시(턴이 끝나면 tick 이 보냄)
  chat-cache.json  지휘 대화 요약본 캐시(대화 기록 파일이 안 바뀌면 다시 읽지 않음)

지휘 세션이 쓰는 명령 (작업 폴더가 이 폴더라 python tower_cli.py ... 로 부른다):
  roster                 지휘할 수 있는 세션 목록(주소·이름·공간·기기·상태·하는 일)
  send <대상> <지시>      대상 = 주소(t7, homeserver/t6d) 또는 탭 이름. 일하는 중이면 대기열에 넣는다
  read <대상> [--lines N] 그 세션 화면 끝부분(끝남 보고를 쓸 때)
  new --folder F --task T [--machine M] [--name N]   새 Claude 탭(사용자가 허락한 뒤에만)
앱 mod 가 쓰는 명령:
  tick       대기열 보내기 + 맡긴 일 끝남 감지 → 지휘 세션에 알림 (tower-watch 가 상태가 바뀔 때 부름)
  ensure     지휘 세션이 없으면 숨긴 터미널로 띄움(있던 대화는 --resume)
  say <말>   지휘 세션에 사람의 말을 보냄(필요하면 먼저 띄움)
  board      현황판 보조 정보(JSON): 하는 일·마지막 답·notes 진행도·뺌·맡김·대기 지시
  chat       지휘 대화(JSON): 사람 말·Tower 답·보낸 지시·tower-watch 알림
  exclude <주소> [--off]   지휘에서 빼기/다시 넣기
  reset      새 대화(지휘 세션을 끄고 다음에 새 세션으로)
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shlex
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Optional

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DATA = Path(os.environ.get("TOWER_DATA") or (Path.home() / ".claude" / "tower-data"))
HC = os.environ.get("TOWER_HC", "hc")
APP = os.environ.get("TOWER_APP", "herdr-app")
CLAUDE = os.environ.get("TOWER_CLAUDE", "claude")
ROLE_LABEL = "tower.role=commander"
WATCH_PREFIX = "[tower-watch]"
SEND_RE = re.compile(r"tower_cli\.py\s+send\s+([^\n`]+)")
HC_WRAP_RE = re.compile(r"^<hc\b[^>]*>([\s\S]*)</hc>\s*$")
RESULT_RE = re.compile(r"(보냄|대기열|바로 못 보내|못 찾음|여럿|뺀 세션|권한 질문|새 세션)[^\n]*")
DEFAULT_MODEL = "opus"  # 지휘 세션의 핵심 일이 작업 세션에 줄 지시문 쓰기라 (2026-12-02 결정)
HC_TIMEOUT = 20
SEND_TIMEOUT = 40
READY_WAIT_S = 25
REPORTED_KEEP = 60
CHAT_MAX = 120
LOCK_STALE_S = 15
TEXT_MAX = 4000
CTX_HIGH_PCT = 60
CTX_FULL_PCT = 80
MODEL_ID_RE = re.compile(r"claude-([a-z]+)-(\d+)-(\d+)(?:-\d{8})?")

# ---- hc 부르기 (시험에서 바꿔 끼운다) ----

def run_cmd(args: list[str], timeout: int = HC_TIMEOUT) -> tuple[int, str]:
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except FileNotFoundError:
        return 127, args[0] + " 을(를) 찾을 수 없음"
    except subprocess.TimeoutExpired:
        return 124, "시간 초과: " + " ".join(args[:3])
    return p.returncode, (p.stdout or "") + (p.stderr if p.returncode else "")


def hc(*args: str, timeout: int = HC_TIMEOUT) -> tuple[int, str]:
    return run_cmd([HC, *args], timeout)


# ---- 파일 ----

def load_json(path: Path, default: Any) -> Any:
    try:
        with open(path, encoding="utf-8") as f:
            v = json.load(f)
        return v if isinstance(v, type(default)) else default
    except (OSError, ValueError):
        return default


def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp%d" % os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


class Lock:
    """assigned.json 처럼 tick 과 send 가 같이 고치는 파일을 지킨다(파일 하나로 배타 생성)."""

    def __init__(self, name: str = ".lock") -> None:
        self.path = DATA / name

    def __enter__(self) -> "Lock":
        DATA.mkdir(parents=True, exist_ok=True)
        for _ in range(100):
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > LOCK_STALE_S:
                        self.path.unlink()
                        continue
                except OSError:
                    pass
                time.sleep(0.05)
        raise SystemExit("잠금을 못 얻음: " + str(self.path))

    def __exit__(self, *_exc: Any) -> None:
        try:
            self.path.unlink()
        except OSError:
            pass


def state() -> dict:
    return load_json(DATA / "state.json", {})


def model() -> str:
    m = load_json(DATA / "config.json", {}).get("model")
    return m if isinstance(m, str) and re.fullmatch(r"[A-Za-z0-9._\[\]-]{1,60}", m) else DEFAULT_MODEL


def excluded() -> set[str]:
    return {a for a in load_json(DATA / "excluded.json", []) if isinstance(a, str)}


# ---- 터미널 목록 ----

def list_terminals() -> list[dict]:
    code, out = hc("ls", "--json")
    if code != 0:
        raise SystemExit("hc ls 실패: " + out.strip()[:300])
    try:
        terms = json.loads(out).get("terminals", [])
    except ValueError:
        raise SystemExit("hc ls 결과를 못 읽음")
    return [t for t in terms if isinstance(t, dict) and t.get("address")]


def tab_name(t: dict) -> str:
    where = str(t.get("where") or "")
    return where.split(" / ")[-1].strip() or str(t.get("name") or t["address"])


def space_name(t: dict) -> str:
    where = str(t.get("where") or "")
    return where.split(" / ")[0].strip() if " / " in where else ""


def machine_of(address: str) -> str:
    return address.split("/")[0] if "/" in address else "PC"


def status_of(t: dict) -> str:
    s = t.get("status")
    if isinstance(s, dict):
        s = s.get("state")
    return s if s in ("working", "blocked", "done", "idle") else "idle"


def is_claude(t: dict) -> bool:
    return t.get("agent") == "claude-code" or (isinstance(t.get("status"), dict) and t["status"].get("app") == "claude-code")


def tower_address(terms: list[dict]) -> Optional[str]:
    addr = state().get("terminal")
    return addr if any(t["address"] == addr and t.get("state") == "live" for t in terms) else None


def sessions(terms: list[dict], tower: Optional[str]) -> list[dict]:
    """지휘할 수 있는 Claude 세션(지휘 세션 자신 제외)."""
    return [t for t in terms if t.get("state") == "live" and is_claude(t) and t["address"] != tower]


def resolve(target: str, cands: list[dict]) -> dict:
    """주소 → 그대로, 아니면 탭 이름(같음 → 포함 순). 여럿이면 후보를 보이며 멈춘다."""
    target = target.strip().lstrip("@")
    for t in cands:
        if t["address"] == target:
            return t
    low = target.lower()
    exact = [t for t in cands if tab_name(t).lower() == low]
    if len(exact) == 1:
        return exact[0]
    part = exact or [t for t in cands if low and low in tab_name(t).lower()]
    if len(part) == 1:
        return part[0]
    if not part:
        raise SystemExit("대상 '%s' 을(를) 못 찾음. roster 로 주소를 확인하세요." % target)
    raise SystemExit("대상 '%s' 이(가) 여럿: %s — 주소로 다시 지정하세요." % (
        target, ", ".join("%s(%s)" % (tab_name(t), t["address"]) for t in part)))


# ---- 맡긴 일·대기열 ----

def assign(t: dict, text: str) -> None:
    with Lock():
        data = load_json(DATA / "assigned.json", {})
        data[t["address"]] = {"name": tab_name(t), "text": text[:300], "at": int(time.time()), "turn": int(t.get("turn") or 0)}
        save_json(DATA / "assigned.json", data)


def enqueue(t: dict, text: str) -> Path:
    qid = "%d-%s" % (int(time.time() * 1000), uuid.uuid4().hex[:6])
    path = DATA / "queue" / (qid + ".json")
    save_json(path, {"id": qid, "to": t["address"], "name": tab_name(t), "text": text, "at": int(time.time())})
    return path


def queued() -> list[dict]:
    items = []
    for p in sorted((DATA / "queue").glob("*.json")):
        item = load_json(p, {})
        if item.get("to") and item.get("text"):
            items.append({**item, "_path": str(p)})
    return items


def deliver(t: dict, text: str) -> tuple[bool, str]:
    code, out = hc("send", t["address"], text, timeout=SEND_TIMEOUT)
    return code == 0, out.strip()


# ---- 명령: 지휘 세션용 ----

def term_detail(address: str) -> dict:
    code, out = hc("get", address, "--json")
    if code != 0:
        return {}
    try:
        g = json.loads(out)
    except ValueError:
        return {}
    return g if isinstance(g, dict) else {}


def ctx_text(ctx: Optional[dict]) -> str:
    """모델·컨텍스트 한 줄. 80% 넘으면 큰 일을 보내지 말라는 경고를 붙인다."""
    if not ctx:
        return ""
    used, size = ctx.get("used") or 0, ctx.get("size")
    amount = "%dk/%dk(%d%%)" % (used // 1000, size // 1000, used * 100 // size) if size else "%dk" % (used // 1000)
    warn = " — 거의 참, 큰 일은 보내지 말 것" if size and used * 100 >= CTX_FULL_PCT * size else ""
    return "모델 %s, 컨텍스트 %s%s" % (ctx.get("model") or "?", amount, warn)


def cmd_roster(as_json: bool) -> int:
    terms = list_terminals()
    tower = tower_address(terms)
    ex = excluded()
    assigned = load_json(DATA / "assigned.json", {})
    q = queued()
    rows = []
    for t in sessions(terms, tower):
        addr = t["address"]
        g = term_detail(addr)
        session = (g.get("labels") or {}).get("claude.session", "")
        rows.append({
            "address": addr, "name": tab_name(t), "space": space_name(t), "machine": machine_of(addr),
            "status": status_of(t), "cwd": t.get("cwd") or "",
            "msg": str(((g.get("status") or {}).get("msg")) or "")[:200] if status_of(t) == "working" else "",
            "excluded": addr in ex, "assigned": addr in assigned, "queued": sum(1 for i in q if i["to"] == addr),
            "ctx": context_of(session) if "/" not in addr and session else None,
        })
    others = [t for t in terms if t.get("state") == "live" and not is_claude(t) and t.get("agent")]
    if as_json:
        print(json.dumps({"sessions": rows, "others": [{"address": t["address"], "agent": t.get("agent"), "name": tab_name(t)} for t in others]}, ensure_ascii=False))
        return 0
    if not rows:
        print("지휘할 Claude 세션이 없습니다.")
    for r in rows:
        tags = [x for x, on in (("지휘에서 뺌(보내지 말 것)", r["excluded"]), ("Tower가 맡긴 일 진행 중", r["assigned"]),
                                ("대기 지시 %d" % r["queued"], r["queued"])) if on]
        print("%s | %s | 공간 %s | %s | %s | %s%s%s%s" % (
            r["address"], r["name"], r["space"] or "-", r["machine"], STATUS_KO[r["status"]], r["cwd"],
            " | 하는 일: " + r["msg"] if r["msg"] else "", " | " + ctx_text(r["ctx"]) if r["ctx"] else "",
            " | " + ", ".join(tags) if tags else ""))
    for t in others:
        print("%s | %s | %s 세션 — 지휘 대상 아님" % (t["address"], tab_name(t), t.get("agent")))
    return 0


STATUS_KO = {"idle": "쉬는 중", "done": "방금 끝남", "working": "일하는 중", "blocked": "권한 질문 대기"}


def cmd_send(target: str, text: str) -> int:
    text = text.strip()
    if not text:
        raise SystemExit("보낼 지시가 비었습니다.")
    if len(text) > TEXT_MAX:
        raise SystemExit("지시가 너무 깁니다(%d자). %d자 안으로 줄이세요." % (len(text), TEXT_MAX))
    terms = list_terminals()
    t = resolve(target, sessions(terms, tower_address(terms)))
    name = "%s(%s)" % (tab_name(t), t["address"])
    if t["address"] in excluded():
        raise SystemExit("%s 은(는) 지휘에서 뺀 세션이라 보내지 않습니다." % name)
    st = status_of(t)
    if st == "blocked":
        raise SystemExit("%s 은(는) 권한 질문을 기다리는 중이라 보내지 않습니다. 사람이 그 탭에서 처리해야 합니다." % name)
    if st == "working":
        enqueue(t, text)
        print("대기열: %s 은(는) 일하는 중이라 지금 턴이 끝나면 보냅니다." % name)
        return 0
    ok, out = deliver(t, text)
    if not ok:
        enqueue(t, text)
        print("바로 못 보내서 대기열에 넣음: %s (%s)" % (name, out[:160]))
        return 0
    assign(t, text)
    print("보냄: %s" % name)
    return 0


def cmd_read(target: str, lines: int) -> int:
    terms = list_terminals()
    t = resolve(target, sessions(terms, None))
    code, out = hc("read", t["address"], "--lines", str(max(lines * 3, 120)))
    if code != 0:
        raise SystemExit("화면을 못 읽음: " + out.strip()[:200])
    rows = [ln.rstrip() for ln in out.splitlines()]
    while rows and not rows[-1].strip():
        rows.pop()
    print("\n".join(rows[-lines:]))
    return 0


def cmd_new(folder: str, task: str, machine: Optional[str], name: Optional[str]) -> int:
    before = {t["address"] for t in list_terminals()}
    args: dict = {"argv": [CLAUDE], "task": task, "folder": folder, "focus": False}
    if name:
        args["name"] = name
    if machine and machine.upper() != "PC":
        cmd, args = "space.new", {**args, "machine": machine, "name": name or "tower"}
    else:
        cmd = "tab.new"
    code, out = run_cmd([APP, "do", cmd, json.dumps(args, ensure_ascii=False)])
    if code != 0:
        raise SystemExit("새 탭을 못 엶: " + out.strip()[:200])
    for _ in range(20):  # 새 터미널 주소를 찾아 맡긴 일로 적는다(끝나면 보고되게)
        time.sleep(0.5)
        new = [t for t in list_terminals() if t["address"] not in before and t.get("state") == "live"]
        if new:
            assign(new[0], task)
            print("새 세션을 열어 맡김: %s(%s)" % (tab_name(new[0]), new[0]["address"]))
            return 0
    print("새 탭을 열었지만 주소를 아직 못 찾음. 잠시 뒤 roster 로 확인하세요.")
    return 0


# ---- 명령: 앱 mod 용 ----

def finished_now(a: dict, t: Optional[dict]) -> bool:
    """맡긴 일이 끝났는가: 세션이 사라졌거나, 보낸 뒤 턴이 늘었고 지금 일하지 않음."""
    if t is None or t.get("state") != "live":
        return True
    return int(t.get("turn") or 0) > int(a.get("turn") or 0) and status_of(t) in ("idle", "done")


def cmd_tick() -> int:
    terms = list_terminals()
    by = {t["address"]: t for t in terms}
    tower = tower_address(terms)
    notes: list[str] = []
    sent = 0
    for item in queued():
        t = by.get(item["to"])
        path = Path(item["_path"])
        if t is None or t.get("state") != "live":
            path.unlink(missing_ok=True)
            notes.append("대기 지시를 못 보냄: %s(%s) 세션이 없어짐" % (item.get("name"), item["to"]))
            continue
        if status_of(t) in ("working", "blocked") or item["to"] in excluded():
            continue
        ok, _out = deliver(t, item["text"])
        if ok:
            path.unlink(missing_ok=True)
            assign(t, item["text"])
            sent += 1
    done: list[dict] = []
    with Lock():
        assigned = load_json(DATA / "assigned.json", {})
        for addr, a in list(assigned.items()):
            t = by.get(addr)
            if finished_now(a, t):
                done.append({"address": addr, "name": a.get("name") or addr, "gone": t is None or t.get("state") != "live",
                             "turn": int((t or {}).get("turn") or 0)})
                del assigned[addr]
            elif t is not None and status_of(t) == "blocked" and not a.get("blocked_noted"):
                a["blocked_noted"] = True
                notes.append("확인 필요: %s(%s) 이(가) 권한 질문을 기다림. 대신 승인하지 말고 사용자에게 알리기만 하세요." % (a.get("name"), addr))
            elif t is not None and status_of(t) == "working":
                a.pop("blocked_noted", None)
        save_json(DATA / "assigned.json", assigned)
    if done:
        rep = load_json(DATA / "reported.json", [])
        rep = (rep + [{**d, "at": int(time.time())} for d in done if not d["gone"]])[-REPORTED_KEEP:]
        save_json(DATA / "reported.json", rep)
        live = [d for d in done if not d["gone"]]
        if live:
            notes.insert(0, "끝남: %s. 각각 python tower_cli.py read <주소> 로 결과를 읽고 채팅에 짧게 보고하세요." % ", ".join(
                "%s(%s)" % (d["name"], d["address"]) for d in live))
        notes += ["사라짐: %s(%s) 세션이 꺼져 결과를 못 읽음" % (d["name"], d["address"]) for d in done if d["gone"]]
    told = False
    held = [n for n in load_json(DATA / "held-notes.json", []) if isinstance(n, str)]
    if notes and not tower:  # 꺼진 동안: 모아 두었다가 켜지면 전한다
        save_json(DATA / "held-notes.json", (held + notes)[-HELD_NOTES_MAX:])
    elif tower and (held or notes):
        code, _ = hc("send", tower, WATCH_PREFIX + " " + " / ".join(held + notes), timeout=SEND_TIMEOUT)
        told = code == 0
        if told and held:
            (DATA / "held-notes.json").unlink(missing_ok=True)
    print(json.dumps({"queued": len(queued()), "open": len(load_json(DATA / "assigned.json", {})), "sent": sent,
                      "finished": [d["address"] for d in done], "notes": len(notes), "told": told}, ensure_ascii=False))
    return 0


def transcript_path(session: str) -> Optional[Path]:
    if not session or not re.fullmatch(r"[0-9a-f-]{36}", session):
        return None
    # 설정 폴더를 바꿔 쓰는 PC(CLAUDE_CONFIG_DIR=~/.claude-keyring 등)는 그쪽 기록을 먼저. ~ 와 %USERPROFILE% 는 풀어 준다.
    custom = os.environ.get("CLAUDE_CONFIG_DIR")
    roots = [os.path.expanduser(os.path.expandvars(custom)) if custom else None, str(Path.home() / ".claude")]
    for root in [r for r in roots if r]:
        hits = glob.glob(os.path.join(root, "projects", "*", session + ".jsonl"))
        if hits:
            return Path(hits[0])
    return None


def wait_ready(address: str) -> str:
    """claude 가 켜져 상태를 알릴 때까지 기다린다. 돌려주는 값: 상태 낱말."""
    end = time.time() + READY_WAIT_S
    while time.time() < end:
        code, out = hc("get", address, "--json")
        if code == 0:
            try:
                s = json.loads(out).get("status")
            except ValueError:
                s = None
            if isinstance(s, dict) and s.get("state"):
                return s["state"]
        time.sleep(0.5)
    return "unknown"


def ensure() -> str:
    terms = list_terminals()
    addr = tower_address(terms)
    if addr:
        return addr
    st = state()
    session = st.get("session") if isinstance(st.get("session"), str) else None
    resume = bool(session and transcript_path(session))
    if not session:
        session = str(uuid.uuid4())
    DATA.mkdir(parents=True, exist_ok=True)
    argv = [CLAUDE, "--resume" if resume else "--session-id", session, "--model", model(),
            "--settings", str(DATA / "settings.json"), "--permission-mode", "default", "-n", "Tower"]
    code, out = hc("run", "--bg", "--no-parent", "--json", "--cwd", str(DATA), "--label", ROLE_LABEL, "--", *argv)
    if code != 0:
        raise SystemExit("지휘 세션을 못 띄움: " + out.strip()[:300])
    try:
        addr = json.loads(out).get("address")
    except ValueError:
        m = re.search(r"\bt[0-9a-z]+\b", out)
        addr = m.group(0) if m else None
    if not addr:
        raise SystemExit("지휘 세션 주소를 못 읽음: " + out.strip()[:200])
    save_json(DATA / "state.json", {"session": session, "terminal": addr, "model": model(), "started": int(time.time())})
    wait_ready(addr)
    return addr


def cmd_ensure() -> int:
    print(ensure())
    return 0


def cmd_say(text: str) -> int:
    text = text.strip()
    if not text:
        raise SystemExit("빈 말은 보내지 않습니다.")
    addr = ensure()
    st = wait_ready(addr)
    if st == "blocked":
        print("지휘 세션이 권한 질문을 기다리는 중입니다. 「터미널로 보기」에서 처리하세요.", file=sys.stderr)
        return 3
    code, out = hc("send", addr, text, timeout=SEND_TIMEOUT)
    if code != 0:
        print("지휘 세션에 못 보냄: " + out.strip()[:200], file=sys.stderr)
        return 1
    print(addr)
    return 0


HELD_NOTES_MAX = 20


def cmd_stop() -> int:
    """지휘 세션만 끈다. 세션 id 는 남겨 두어 다음 say 때 --resume 으로 이 대화를 잇는다."""
    addr = tower_address(list_terminals())
    if not addr:
        print("Tower는 이미 꺼져 있습니다.")
        return 0
    code, out = hc("kill", addr)
    if code != 0:
        raise SystemExit("지휘 세션을 못 끔: " + out.strip()[:200])
    st = state()
    save_json(DATA / "state.json", {k: v for k, v in st.items() if k != "terminal"})
    print("Tower를 껐습니다. 다음에 말을 보내면 이 대화를 이어서 켭니다. 꺼진 동안의 끝남 보고는 모아 두었다가 켜지면 전합니다.")
    return 0


def cmd_reset() -> int:
    terms = list_terminals()
    addr = tower_address(terms)
    if addr:
        hc("kill", addr)
    save_json(DATA / "state.json", {})
    (DATA / "chat-cache.json").unlink(missing_ok=True)
    print("새 대화: 다음에 말을 보내면 새 지휘 세션이 켜집니다.")
    return 0


def cmd_exclude(address: str, off: bool) -> int:
    if not re.fullmatch(r"([A-Za-z0-9._-]{1,64}/)?t[0-9a-z]{1,12}", address):
        raise SystemExit("주소 모양이 아님: " + address)
    with Lock():
        ex = excluded()
        ex = ex - {address} if off else ex | {address}
        save_json(DATA / "excluded.json", sorted(ex))
    print("다시 넣음" if off else "뺌", address)
    return 0


# ---- 현황판 보조 정보 ----

def tail_text(path: Path, size: int = 96_000) -> str:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - size))
            return f.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


def last_assistant_text(path: Optional[Path]) -> str:
    if not path:
        return ""
    for line in reversed(tail_text(path).splitlines()):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("type") != "assistant":
            continue
        texts = [b.get("text", "") for b in (e.get("message") or {}).get("content") or [] if isinstance(b, dict) and b.get("type") == "text"]
        text = " ".join(re.sub(r"[*`#|]+|-{3,}", " ", " ".join(texts)).split())
        if text:
            return text[:220]
    return ""


def pretty_model(model_id: str) -> str:
    """claude-opus-5-5 → Opus 5.5 (상태줄 스냅숏이 없을 때만 씀)."""
    m = MODEL_ID_RE.fullmatch(model_id or "")
    return "%s %s.%s" % (m.group(1).title(), m.group(2), m.group(3)) if m else (model_id or "")


def usage_from_transcript(path: Optional[Path]) -> Optional[dict]:
    """대화 기록의 마지막 실제 응답에서 모델·쓴 양. 전체 크기는 기록에 없어 비운다."""
    if not path:
        return None
    for line in reversed(tail_text(path).splitlines()):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        msg = e.get("message") if e.get("type") == "assistant" else None
        if not isinstance(msg, dict) or msg.get("model") in (None, "<synthetic>"):
            continue
        u = msg.get("usage") or {}
        used = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        if used:
            return {"model": pretty_model(msg["model"]), "used": used, "size": None}
    return None


def context_of(session: str) -> Optional[dict]:
    """세션의 {model, used, size}. 상태줄이 남긴 값(/context 와 같음)을 먼저, 없으면 대화 기록."""
    if not re.fullmatch(r"[0-9a-f-]{36}", session or ""):
        return None
    snap = load_json(DATA / "ctx" / (session + ".json"), {})
    if not (isinstance(snap.get("used"), int) and isinstance(snap.get("size"), int) and snap["size"] > 0):
        return usage_from_transcript(transcript_path(session))
    # 모델은 대화 기록에서 마지막으로 실제 답한 모델 — 상태줄 값은 --model 로 켠 세션에서 설정 기본값을 보일 때가 있다
    past = usage_from_transcript(transcript_path(session))
    model_name = (past or {}).get("model") or str(snap.get("model") or pretty_model(str(snap.get("modelId") or "")))
    if snap["used"] > 0:
        return {"model": model_name, "used": snap["used"], "size": snap["size"]}
    # 막 이어서 연 세션은 상태줄이 0 을 남긴다 → 쓴 양은 대화 기록, 전체 크기는 상태줄 값
    return {"model": model_name, "used": past["used"], "size": snap["size"]} if past else None


def notes_progress(session: str) -> Optional[dict]:
    """notes 플러그인의 그 세션 최근 탭: {done, total, next, title}."""
    base = Path.home() / ".claude" / "notes-data"
    live = load_json(base / "live" / (session + ".json"), {})
    rel = live.get("file") if isinstance(live.get("file"), str) else None
    cands = [rel] if rel and re.fullmatch(r"(?:_all|sessions/[A-Za-z0-9-]{1,80}|[A-Za-z0-9-]{1,200})\.json", rel) else ["sessions/%s.json" % session, "_all.json"]
    for c in cands:
        book = load_json(base / c, {})
        tabs = [t for t in book.get("tabs", []) if isinstance(t, dict) and (t.get("session") or {}).get("id") == session]
        if not tabs:
            continue
        tab = max(tabs, key=lambda t: str(t.get("updatedAt") or ""))
        items = [i for i in tab.get("items", []) if isinstance(i, dict)]
        if not items:
            return None
        nxt = next((i.get("text", "") for i in items if not i.get("isDone")), "")
        return {"done": sum(1 for i in items if i.get("isDone")), "total": len(items), "next": str(nxt)[:120], "title": str(tab.get("title", ""))[:40]}
    return None


def cmd_board() -> int:
    terms = list_terminals()
    tower = tower_address(terms)
    ex = excluded()
    assigned = load_json(DATA / "assigned.json", {})
    q = queued()
    reported = {(r.get("address"), int(r.get("turn") or 0)) for r in load_json(DATA / "reported.json", []) if isinstance(r, dict)}
    out: dict = {"tower": tower, "towerStatus": None, "sessions": {}}
    if tower:
        out["towerStatus"] = next((status_of(t) for t in terms if t["address"] == tower), None)
        session = state().get("session")
        out["towerCtx"] = context_of(session) if isinstance(session, str) else None
    for t in sessions(terms, tower):
        addr = t["address"]
        info: dict = {"excluded": addr in ex, "assigned": addr in assigned, "queued": sum(1 for i in q if i["to"] == addr),
                      "reported": (addr, int(t.get("turn") or 0)) in reported}
        g = term_detail(addr)
        info["msg"] = str(((g.get("status") or {}).get("msg")) or "")[:200]
        info["title"] = str(g.get("title") or "")[:120]
        session = (g.get("labels") or {}).get("claude.session", "")
        if "/" not in addr and session:  # 이 PC 세션만 기록 파일을 읽는다
            info["last"] = last_assistant_text(transcript_path(session))
            info["todo"] = notes_progress(session)
            info["ctx"] = context_of(session)
        out["sessions"][addr] = info
    print(json.dumps(out, ensure_ascii=False))
    return 0


# ---- 지휘 대화 ----

def _user_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def send_calls(text: str) -> list[tuple[str, str]]:
    """도구 입력(Bash 명령이든 Code Mode 의 REPL 코드든) 안의 tower_cli.py send 호출들 → [(대상, 지시)]."""
    calls = []
    for m in SEND_RE.finditer(text or ""):
        rest = m.group(1).rstrip().rstrip(");,").rstrip()
        try:
            parts = shlex.split(rest, posix=True)
        except ValueError:
            continue
        if len(parts) >= 2:
            calls.append((parts[0], " ".join(parts[1:])))
    return calls


def _tool_text(inp: Any) -> str:
    if not isinstance(inp, dict):
        return ""
    return "\n".join(str(v) for k, v in inp.items() if k in ("command", "code") and isinstance(v, str))


def parse_chat(lines: list[str]) -> list[dict]:
    """대화 기록(jsonl 줄들) → 화면에 그릴 말 목록."""
    msgs: list[dict] = []
    pending: dict[str, list] = {}
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        kind = e.get("type")
        msg = e.get("message") or {}
        if kind == "user" and not e.get("isMeta"):
            content = msg.get("content")
            if isinstance(content, list):
                for b in content:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in pending:
                        res = b.get("content")
                        text = _user_text(res) if not isinstance(res, str) else res
                        found = [m.group(0) for m in RESULT_RE.finditer(text)]
                        for row, line in zip(pending.pop(b["tool_use_id"]), found or [" ".join(text.split())[:200]]):
                            row["result"] = line.strip()[:200]
            text = _user_text(content).strip()
            wrapped = HC_WRAP_RE.match(text)  # hc send 로 온 말은 <hc from="…">…</hc> 로 감싸여 적힌다
            if wrapped:
                text = wrapped.group(1).strip()
            if not text or text.startswith("<"):
                continue
            if text.startswith(WATCH_PREFIX):
                msgs.append({"k": "watch", "text": text[len(WATCH_PREFIX):].strip()})
            else:
                msgs.append({"k": "user", "text": text})
        elif kind == "assistant":
            for b in msg.get("content") or []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text" and b.get("text", "").strip():
                    if msgs and msgs[-1]["k"] == "ai":
                        msgs[-1]["text"] += "\n\n" + b["text"].strip()
                    else:
                        msgs.append({"k": "ai", "text": b["text"].strip()})
                elif b.get("type") == "tool_use":
                    rows = [{"k": "send", "to": to, "text": txt[:300], "result": ""} for to, txt in send_calls(_tool_text(b.get("input")))]
                    if rows:
                        msgs.extend(rows)
                        pending[str(b.get("id"))] = rows
    return msgs[-CHAT_MAX:]


def cmd_chat() -> int:
    session = state().get("session")
    path = transcript_path(session) if isinstance(session, str) else None
    if not path:
        print(json.dumps({"session": session, "messages": []}, ensure_ascii=False))
        return 0
    st = path.stat()
    key = [session, st.st_mtime_ns, st.st_size]
    cache = load_json(DATA / "chat-cache.json", {})
    if cache.get("key") == key:
        print(json.dumps(cache.get("data"), ensure_ascii=False))
        return 0
    with open(path, encoding="utf-8", errors="replace") as f:
        data = {"session": session, "messages": parse_chat(f.read().splitlines())}
    save_json(DATA / "chat-cache.json", {"key": key, "data": data})
    print(json.dumps(data, ensure_ascii=False))
    return 0


# ---- 진입점 ----

def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="tower_cli.py", description="Tower 지휘 도구")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("roster")
    r.add_argument("--json", action="store_true")
    s = sub.add_parser("send")
    s.add_argument("target")
    s.add_argument("text", nargs="+")
    rd = sub.add_parser("read")
    rd.add_argument("target")
    rd.add_argument("--lines", type=int, default=60)
    n = sub.add_parser("new")
    n.add_argument("--folder", required=True)
    n.add_argument("--task", required=True)
    n.add_argument("--machine")
    n.add_argument("--name")
    for name in ("tick", "ensure", "board", "chat", "reset", "stop"):
        sub.add_parser(name)
    sy = sub.add_parser("say")
    sy.add_argument("text", nargs="+")
    e = sub.add_parser("exclude")
    e.add_argument("address")
    e.add_argument("--off", action="store_true")
    a = ap.parse_args(argv)
    handlers: dict[str, Callable[[], int]] = {
        "roster": lambda: cmd_roster(a.json),
        "send": lambda: cmd_send(a.target, " ".join(a.text)),
        "read": lambda: cmd_read(a.target, max(5, min(a.lines, 400))),
        "new": lambda: cmd_new(a.folder, a.task, a.machine, a.name),
        "tick": cmd_tick, "ensure": cmd_ensure, "board": cmd_board, "chat": cmd_chat, "reset": cmd_reset, "stop": cmd_stop,
        "say": lambda: cmd_say(" ".join(a.text)),
        "exclude": lambda: cmd_exclude(a.address, a.off),
    }
    return handlers[a.cmd]()


if __name__ == "__main__":
    sys.exit(main())
