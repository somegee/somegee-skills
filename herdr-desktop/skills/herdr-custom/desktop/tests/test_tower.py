"""Tower — 설치·제거, my-tabs Tower 버튼 패치, tower_cli.py 판단 로직(가짜 hc), mod 의 순수 함수(node).

  python -m pytest herdr-desktop/skills/herdr-custom/desktop/tests/test_tower.py
"""
import importlib
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
DESKTOP = os.path.dirname(HERE)
SCRIPTS = os.path.join(DESKTOP, "scripts")
ASSETS = os.path.join(DESKTOP, "assets")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ASSETS, "tower"))
import featurelib as fl  # noqa: E402
import install_tabs_agent_name as tabs  # noqa: E402
from patchlib import apply_patches  # noqa: E402
from test_feature_status import home, run, tree  # noqa: E402,F401  같은 가짜 앱 폴더

NODE = shutil.which("node")


# ---- 설치 ----

@pytest.fixture
def data(tmp_path, monkeypatch):
    d = tmp_path / "tower-data"
    monkeypatch.setenv("TOWER_DATA", str(d))
    return d


def test_install_twice_then_remove(home, data):
    assert run(home, "install_tower.py", "--status")[0] == fl.EXIT_CODES[fl.MISSING]
    code, out = run(home, "install_tower.py")
    assert code == 0 and "바뀜 → 최신" in out, out
    assert sorted(os.listdir(home / "mods" / "tower")) == ["main.js", "mod.json", "tower.svg"]
    assert sorted(os.listdir(home / "mods" / "tower-watch")) == ["main.js", "mod.json"]
    assert sorted(os.listdir(data)) == ["CLAUDE.md", "personal.md", "settings.json", "tower_cli.py"]
    layout = json.loads((home / "layouts" / "my-main.json").read_text(encoding="utf-8"))
    assert json.dumps(layout).count('"mod": "tower-watch"') == 1

    (data / "personal.md").write_text("내 규칙", encoding="utf-8")  # 사람이 고친 개인 규칙은 다시 깔아도 그대로
    before = tree(home)
    code, out = run(home, "install_tower.py")
    assert code == 0 and "변경 없음" in out, out
    assert tree(home) == before
    assert (data / "personal.md").read_text(encoding="utf-8") == "내 규칙"

    code, out = run(home, "install_tower.py", "--remove")
    assert code == 0, out
    assert not (home / "mods" / "tower").exists() and not (home / "mods" / "tower-watch").exists()
    assert '"tower-watch"' not in (home / "layouts" / "my-main.json").read_text(encoding="utf-8")
    assert (data / "personal.md").exists()  # 대화·개인 규칙 폴더는 남김


def test_setup_lists_tower_before_my_tabs(home, data):
    _code, out = run(home, "setup.py")
    names = [ln.split()[0] for ln in out.splitlines() if ln.strip()]
    assert names.index("tower") < names.index("my-tabs")


def test_tower_settings_deny_edits_and_allow_only_cli():
    with open(os.path.join(ASSETS, "tower", "settings.json"), encoding="utf-8") as f:
        perms = json.load(f)["permissions"]
    assert {"Edit", "Write"} <= set(perms["deny"])
    assert [a for a in perms["allow"] if a.startswith("Bash")] == ["Bash(python tower_cli.py:*)"]


# ---- my-tabs 버튼 ----

FAKE_TABS = "\n".join([
    "export default class Tabs extends View {",
    "    return h_flex().size_full().min_w(0).px(10)",
    tabs.FILES_BUTTON,
    "",
])


def test_my_agents_hides_commander():
    import install_agents_name_only as ia
    base = ia.mod_js("agents")
    if not os.path.exists(base):
        pytest.skip("herdr 앱 기본 agents mod 없음")
    with open(base, encoding="utf-8") as f:
        out = apply_patches(f.read(), ia.PATCHES, "agents")
    assert 'x.labels?.["tower.role"] === "commander"' in out and "!commanders.has(a.address)" in out


def test_tower_patch_only_when_mod_exists(tmp_path, monkeypatch):
    monkeypatch.setattr(tabs, "mod_js", lambda name: str(tmp_path / name / "main.js"))
    assert not any(p in tabs.patches() for p in tabs.TOWER_PATCHES)
    (tmp_path / "tower").mkdir()
    (tmp_path / "tower" / "main.js").write_text("//", encoding="utf-8")
    assert all(p in tabs.patches() for p in tabs.TOWER_PATCHES)


def test_tower_button_is_leftmost_before_files():
    out = apply_patches(FAKE_TABS, tabs.TOWER_PATCHES + tabs.RESUME_PATCHES + tabs.BRANCH_PATCHES, "tabs")
    lines = [ln.strip() for ln in out.splitlines()]
    order = [i for i, ln in enumerate(lines) if 'id("tower")' in ln or "resumeButton()" in ln
             or 'id("claude-branch")' in ln or '"Files"' in ln]
    assert len(order) == 4 and order == sorted(order)
    assert 'mod: "tower"' in out and "mods/tower/tower.svg" in out and "function towerBlockedCount()" in out


# ---- tower_cli.py (가짜 hc) ----

class FakeHC:
    def __init__(self, terms):
        self.terms = terms
        self.calls = []
        self.fail_send = False

    def __call__(self, args, timeout=20):
        self.calls.append(args)
        sub = args[1] if len(args) > 1 else ""
        if args[0] == "hc" and sub == "ls":
            return 0, json.dumps({"terminals": self.terms})
        if args[0] == "hc" and sub == "send":
            return (1, "busy") if self.fail_send else (0, "")
        if args[0] == "hc" and sub == "get":
            t = next((x for x in self.terms if x["address"] == args[2]), None)
            labels = {"claude.session": t["session"]} if t and t.get("session") else {}
            return (0, json.dumps({"status": {"app": "claude-code", "state": t["status"]}, "labels": labels})) if t else (1, "no")
        if args[0] == "hc" and sub == "run":
            return 0, json.dumps({"address": "t99"})
        return 0, ""

    def sends(self):
        return [(c[2], c[3]) for c in self.calls if c[:2] == ["hc", "send"]]


def term(addr, status, where, turn=1, agent="claude-code"):
    return {"address": addr, "agent": agent, "state": "live", "status": status, "turn": turn, "where": where, "cwd": "C:\\p"}


@pytest.fixture
def cli(tmp_path, monkeypatch):
    import tower_cli
    importlib.reload(tower_cli)
    monkeypatch.setattr(tower_cli, "DATA", tmp_path / "td")
    monkeypatch.setattr(tower_cli, "HC", "hc")
    fake = FakeHC([term("t1", "idle", "개발 / 동물농장"), term("t2", "working", "개발 / 동물농장-서버", turn=4),
                   term("t3", "blocked", "일상 / 스토어"), term("homeserver/t6", "done", "ai / 보안크론"),
                   term("t5", "idle", "개발 / 코덱스", agent="codex")])
    monkeypatch.setattr(tower_cli, "run_cmd", fake)
    tower_cli.fake = fake
    return tower_cli


def test_resolve_by_address_name_and_unique_part(cli):
    s = cli.sessions(cli.list_terminals(), None)
    assert [t["address"] for t in s] == ["t1", "t2", "t3", "homeserver/t6"]  # 코덱스는 지휘 대상 아님
    assert cli.resolve("homeserver/t6", s)["address"] == "homeserver/t6"
    assert cli.resolve("@동물농장", s)["address"] == "t1"  # 같은 이름이 먼저
    assert cli.resolve("보안", s)["address"] == "homeserver/t6"
    with pytest.raises(SystemExit, match="여럿"):
        cli.resolve("농장-", s + [dict(s[1], address="t9", where="개발 / 농장-둘")])
    with pytest.raises(SystemExit, match="못 찾음"):
        cli.resolve("없는탭", s)


def test_send_idle_delivers_and_records_assignment(cli, capsys):
    assert cli.cmd_send("t1", "테스트 돌려줘") == 0
    assert cli.fake.sends() == [("t1", "테스트 돌려줘")]
    assigned = json.loads((cli.DATA / "assigned.json").read_text(encoding="utf-8"))
    assert assigned["t1"]["turn"] == 1 and "보냄" in capsys.readouterr().out


def test_send_working_goes_to_queue(cli, capsys):
    cli.cmd_send("t2", "끝나면 이것도")
    assert cli.fake.sends() == [] and len(cli.queued()) == 1
    assert "대기열" in capsys.readouterr().out


def test_send_refuses_blocked_and_excluded(cli):
    with pytest.raises(SystemExit, match="권한 질문"):
        cli.cmd_send("t3", "승인해")
    cli.cmd_exclude("t1", False)
    with pytest.raises(SystemExit, match="뺀 세션"):
        cli.cmd_send("t1", "해줘")
    cli.cmd_exclude("t1", True)
    assert cli.excluded() == set()


def test_failed_send_falls_back_to_queue(cli):
    cli.fake.fail_send = True
    cli.cmd_send("t1", "보내 봐")
    assert len(cli.queued()) == 1 and not (cli.DATA / "assigned.json").exists()


def test_tick_delivers_queue_and_reports_finished(cli, capsys):
    cli.save_json(cli.DATA / "state.json", {"session": "x", "terminal": "t9"})
    cli.fake.terms.append(term("t9", "idle", "", agent="claude-code"))
    cli.cmd_send("t2", "다음 일")          # 일하는 중 → 대기열
    cli.cmd_send("t1", "첫 일")            # 쉬는 중 → 바로, turn 1 로 기록
    cli.fake.calls.clear()
    cli.fake.terms[1]["status"] = "idle"   # t2 턴 끝남 → 대기 지시가 감
    cli.fake.terms[0].update(turn=2, status="done")  # t1 은 일을 마침
    capsys.readouterr()
    cli.cmd_tick()
    out = json.loads(capsys.readouterr().out)
    sends = cli.fake.sends()
    assert ("t2", "다음 일") in sends
    tower_msgs = [m for a, m in sends if a == "t9"]
    assert len(tower_msgs) == 1 and tower_msgs[0].startswith("[tower-watch] 끝남: 동물농장(t1)")
    assert out["finished"] == ["t1"] and out["queued"] == 0 and out["open"] == 1  # t2 는 이제 맡긴 일
    reported = json.loads((cli.DATA / "reported.json").read_text(encoding="utf-8"))
    assert reported[-1]["address"] == "t1" and reported[-1]["turn"] == 2


def test_tick_tells_blocked_once(cli):
    cli.save_json(cli.DATA / "state.json", {"terminal": "t9"})
    cli.fake.terms.append(term("t9", "idle", ""))
    cli.cmd_send("t1", "일")
    cli.fake.terms[0]["status"] = "blocked"
    cli.cmd_tick()
    cli.cmd_tick()
    msgs = [m for a, m in cli.fake.sends() if a == "t9"]
    assert len(msgs) == 1 and "확인 필요: 동물농장(t1)" in msgs[0] and "대신 승인하지 말고" in msgs[0]


def test_tick_drops_queue_for_gone_session(cli):
    cli.save_json(cli.DATA / "state.json", {"terminal": "t9"})
    cli.fake.terms.append(term("t9", "idle", ""))
    cli.cmd_send("t2", "남은 일")
    cli.fake.terms[:] = [t for t in cli.fake.terms if t["address"] != "t2"]
    cli.cmd_tick()
    assert cli.queued() == []
    assert any("못 보냄" in m for a, m in cli.fake.sends() if a == "t9")


def test_ensure_starts_hidden_tower_with_session_id_then_resumes(cli, monkeypatch):
    monkeypatch.setattr(cli, "wait_ready", lambda addr: "idle")
    assert cli.ensure() == "t99"
    run_args = next(c for c in cli.fake.calls if c[:2] == ["hc", "run"])
    assert "--no-parent" in run_args and cli.ROLE_LABEL in run_args and "--session-id" in run_args
    assert run_args[run_args.index("--model") + 1] == "opus"
    assert run_args[run_args.index("--permission-mode") + 1] == "default"  # 이 PC 기본이 auto 여도 허용 목록만
    st = json.loads((cli.DATA / "state.json").read_text(encoding="utf-8"))
    assert st["terminal"] == "t99" and re.fullmatch(r"[0-9a-f-]{36}", st["session"])
    # 터미널이 사라졌고 대화 기록이 있으면 --resume 으로 같은 대화를 잇는다
    monkeypatch.setattr(cli, "transcript_path", lambda s: cli.DATA / "x.jsonl")
    cli.fake.calls.clear()
    cli.ensure()
    run_args = next(c for c in cli.fake.calls if c[:2] == ["hc", "run"])
    assert run_args[run_args.index("--resume") + 1] == st["session"]


def test_parse_chat_turns_transcript_into_rows(cli):
    lines = [json.dumps(x, ensure_ascii=False) for x in [
        {"type": "user", "message": {"role": "user", "content": "동물농장에 테스트 돌려줘"}},
        {"type": "user", "isMeta": True, "message": {"content": "숨김"}},
        {"type": "user", "message": {"content": "<system-reminder>x</system-reminder>"}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "동물농장(t1)에 보냅니다."},
            {"type": "tool_use", "id": "u1", "name": "Bash", "input": {"command": "python tower_cli.py send t1 \"테스트 돌려줘\""}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "u1", "content": "보냄: 동물농장(t1)"}]}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "보냈습니다."}]}},
        {"type": "user", "message": {"content": "[tower-watch] 끝남: 동물농장(t1)."}},
    ]]
    rows = cli.parse_chat(lines)
    assert [r["k"] for r in rows] == ["user", "ai", "send", "ai", "watch"]
    assert rows[2] == {"k": "send", "to": "t1", "text": "테스트 돌려줘", "result": "보냄: 동물농장(t1)"}
    assert rows[4]["text"] == "끝남: 동물농장(t1)."


def test_parse_chat_unwraps_hc_send_and_reads_code_mode_calls(cli):
    code = "const a = await $`python tower_cli.py send t1 \"앱 빌드\"`;\nconst b = await $`python tower_cli.py send homeserver/t6 '점검 다시'`;"
    lines = [json.dumps(x, ensure_ascii=False) for x in [
        {"type": "user", "origin": {"kind": "human"}, "message": {"content": "<hc from=\"t7\">둘 다 해줘</hc>"}},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "r1", "name": "REPL", "input": {"code": code}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "r1",
            "content": "<result>보냄: 동물농장(t1)\n대기열: 보안크론(homeserver/t6) 은(는) 일하는 중</result>"}]}},
    ]]
    rows = cli.parse_chat(lines)
    assert rows[0] == {"k": "user", "text": "둘 다 해줘"}
    assert [(r["to"], r["text"], r["result"][:3]) for r in rows[1:]] == [("t1", "앱 빌드", "보냄:"), ("homeserver/t6", "점검 다시", "대기열")]


SID1 = "11111111-2222-3333-4444-555555555555"
SID2 = "66666666-7777-8888-9999-000000000000"


def write_ctx(cli, sid, used, size, model="Opus 5.5"):
    d = cli.DATA / "ctx"
    d.mkdir(parents=True, exist_ok=True)
    (d / (sid + ".json")).write_text(json.dumps({"session": sid, "model": model, "used": used, "size": size}), encoding="utf-8")


@pytest.mark.parametrize("value", ["~/.claude-keyring", "%USERPROFILE%/.claude-keyring", "{home}/.claude-keyring"])
def test_transcript_found_in_custom_config_dir(cli, tmp_path, monkeypatch, value):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", value.replace("{home}", str(tmp_path)))
    log = tmp_path / ".claude-keyring" / "projects" / "C--work" / (SID1 + ".jsonl")
    log.parent.mkdir(parents=True)
    log.write_text("", encoding="utf-8")
    assert cli.transcript_path(SID1) == log


def test_context_prefers_statusline_snapshot_then_transcript(cli, tmp_path, monkeypatch):
    write_ctx(cli, SID1, 142000, 200000)
    assert cli.context_of(SID1) == {"model": "Opus 5.5", "used": 142000, "size": 200000}  # 기록이 없으면 상태줄 모델
    log = tmp_path / "s.jsonl"
    real = {"type": "assistant", "message": {"model": "claude-sonnet-5-5", "content": [],
            "usage": {"input_tokens": 10, "cache_read_input_tokens": 50000, "cache_creation_input_tokens": 990}}}
    fake = {"type": "assistant", "message": {"model": "<synthetic>", "content": [], "usage": {"input_tokens": 0}}}
    log.write_text(json.dumps(real) + "\n" + json.dumps(fake) + "\n", encoding="utf-8")
    monkeypatch.setattr(cli, "transcript_path", lambda s: log if s == SID2 else None)
    # 상태줄 값이 없으면 대화 기록의 마지막 실제 응답(<synthetic> 건너뜀): 전체 크기는 모름
    assert cli.context_of(SID2) == {"model": "Sonnet 5.5", "used": 51000, "size": None}
    write_ctx(cli, SID2, 0, 1000000)  # 막 이어서 연 세션: 쓴 양은 기록에서, 크기는 상태줄에서
    assert cli.context_of(SID2) == {"model": "Sonnet 5.5", "used": 51000, "size": 1000000}
    write_ctx(cli, SID2, 70000, 1000000)  # 상태줄이 다른 모델을 말해도 실제로 답한 모델을 쓴다
    assert cli.context_of(SID2) == {"model": "Sonnet 5.5", "used": 70000, "size": 1000000}
    assert cli.context_of("../../etc") is None and cli.pretty_model("claude-opus-5-5-20261101") == "Opus 5.5"


def test_roster_shows_context_and_warns_when_full(cli, capsys):
    cli.fake.terms[0]["session"] = SID1
    cli.fake.terms[3]["session"] = SID2  # 서버 세션은 이 PC 에서 읽지 않는다
    write_ctx(cli, SID1, 170000, 200000)
    write_ctx(cli, SID2, 10000, 200000)
    cli.cmd_roster(False)
    out = capsys.readouterr().out
    assert "모델 Opus 5.5, 컨텍스트 170k/200k(85%) — 거의 참" in out
    assert out.count("컨텍스트") == 1
    cli.cmd_roster(True)
    rows = {r["address"]: r for r in json.loads(capsys.readouterr().out)["sessions"]}
    assert rows["t1"]["ctx"]["used"] == 170000 and rows["homeserver/t6"]["ctx"] is None
    assert cli.ctx_text({"model": "Sonnet 5.5", "used": 51000, "size": None}) == "모델 Sonnet 5.5, 컨텍스트 51k"


def test_board_has_commander_context(cli, capsys):
    cli.fake.terms.append(dict(term("t9", "idle", ""), labels={"tower.role": "commander"}))
    cli.save_json(cli.DATA / "state.json", {"session": SID1, "terminal": "t9"})
    write_ctx(cli, SID1, 30000, 200000, model="Sonnet 5.5")
    cli.cmd_board()
    out = json.loads(capsys.readouterr().out)
    assert out["tower"] == "t9" and out["towerCtx"] == {"model": "Sonnet 5.5", "used": 30000, "size": 200000}
    assert "t9" not in out["sessions"]


def test_stop_keeps_session_and_holds_notes_until_restart(cli, capsys):
    tower = dict(term("t9", "idle", ""), labels={"tower.role": "commander"})
    cli.fake.terms.append(tower)
    cli.save_json(cli.DATA / "state.json", {"session": SID1, "terminal": "t9", "model": "sonnet"})
    assert cli.cmd_stop() == 0
    assert ["hc", "kill", "t9"] in cli.fake.calls
    assert cli.load_json(cli.DATA / "state.json", {}) == {"session": SID1, "model": "sonnet"}  # 다음 say 때 이어서 켠다
    # 꺼진 동안 맡긴 일이 끝나면: 보내지 않고 모아 둔다
    cli.fake.terms.remove(tower)
    cli.save_json(cli.DATA / "assigned.json", {"t1": {"name": "동물농장", "turn": 0}})
    cli.fake.terms[0]["turn"] = 3
    cli.cmd_tick()
    assert cli.fake.sends() == [] and "끝남: 동물농장(t1)" in cli.load_json(cli.DATA / "held-notes.json", [])[0]
    # 다시 켜지면 다음 tick 에 모아 둔 것을 전하고 비운다
    cli.fake.terms.append(tower)
    cli.save_json(cli.DATA / "state.json", {"session": SID1, "terminal": "t9"})  # ensure 가 다시 켠 모습
    cli.cmd_tick()
    assert cli.fake.sends()[-1][0] == "t9" and "끝남: 동물농장(t1)" in cli.fake.sends()[-1][1]
    assert not (cli.DATA / "held-notes.json").exists()
    cli.fake.terms.remove(tower)
    capsys.readouterr()
    cli.cmd_stop()  # 이미 꺼진 뒤
    assert "이미 꺼져" in capsys.readouterr().out


def test_finished_needs_turn_growth_and_not_working(cli):
    a = {"turn": 3}
    assert not cli.finished_now(a, {"state": "live", "turn": 3, "status": "idle"})
    assert not cli.finished_now(a, {"state": "live", "turn": 4, "status": "working"})
    assert cli.finished_now(a, {"state": "live", "turn": 4, "status": "done"})
    assert cli.finished_now(a, None)


# ---- mod 의 순수 함수 (node) ----

def pure(path, cut):
    with open(path, encoding="utf-8") as f:
        src = f.read().split(cut)[0]
    src = re.sub(r"^import .*$", "", src, flags=re.M)
    return src.replace("export ", "").replace("const checking =", "const _checking =")


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_tower_board_functions(tmp_path):
    script = "const herdrApi = {};\n" + pure(os.path.join(ASSETS, "tower", "main.js"), "// ---- 화면 ----") + "\n".join([
        "const terms = [",
        "  {address:'t1', state:'live', agent:'claude-code', status:'working', labels:{where:'개발 / 동물농장', 'herdr.tab':'tb1'}},",
        "  {address:'t9', state:'live', agent:'claude-code', status:'idle', labels:{'tower.role':'commander'}},",
        "  {address:'homeserver/t6', state:'live', agent:'claude-code', status:{app:'claude-code', state:'blocked'}, labels:{where:'ai / 보안크론'}},",
        "  {address:'t5', state:'live', agent:'codex', status:'done', labels:{where:'개발 / 코덱스'}},",
        "  {address:'t7', state:'live', labels:{where:'셸'}},",
        "];",
        "const board = {sessions:{t1:{msg:'시험 추가 중', assigned:true, ctx:{model:'Opus 5.5', used:142500, size:200000}}, 'homeserver/t6':{excluded:true}}};",
        "const cards = boardCards(terms, board, 't9');",
        "const seen = boardCards(terms, board, 't9', agentStatusMap([{address:'t5', status:'idle'}, {address:'t1', status:'idle'}], 't1'));",
        "const now = 10*60000;",
        "console.log(JSON.stringify({",
        "  cards: cards.map(c => [c.address, c.status, c.machine, c.name, c.claude, c.msg, c.excluded]),",
        "  status: columns(cards, 'status').map(c => [c.key, c.items.length]),",
        "  machine: columns(cards, 'machine', ['homeserver']).map(c => [c.label, c.items.length]),",
        "  say: composeSay('테스트', [{name:'동물농장', address:'t1'}]), plain: composeSay(' 그냥 ', []),",
        "  e1: elapsedLabel('working', {working_since: now - 12*60000}, now), e2: elapsedLabel('done', {changed_at: now - 30000}, now),",
        "  tones: [watchTone('끝남: a'), watchTone('확인 필요: b'), watchTone('기타')],",
        "  sum: summary(cards, 2), line: cleanLine('- **굵게** \\x60코드\\x60'), short: shorten('가나다라마바', 4),",
        "  seen: seen.map(c => [c.address, c.status]),",
        "  ctx: [cards[0].ctx.model, cards[1].ctx, ctxLabel(cards[0].ctx), ctxLabel({used:51000, size:null}), ctxLabel(null)],",
        "  pend: pendingSends([{k:'send',to:'t1'},{k:'user'},{k:'ai'},{k:'send',to:'동물농장',result:''},{k:'send',to:'t3',result:'보냄'}], true).map(s => s.to),",
        "  pendOff: pendingSends([{k:'user'},{k:'send',to:'t1'}], false).length,",
        "  sendTo: [sendingTo({address:'t1', name:'동물농장'}, [{to:'동물농장'}]) !== null, sendingTo({address:'t2', name:'x'}, [{to:'t1'}])],",
        "  wt: [workingText(true, []), workingText(false, [{to:'t1'},{to:'t1'},{to:'t2'}]), workingText(false, [])],",
        "  lv: [ctxLevel({used:100,size:1000}), ctxLevel({used:600,size:1000}), ctxLevel({used:800,size:1000}), ctxLevel({used:900})],",
        "  groups: groupRows([{k:'user'},{k:'send',to:'t1'},{k:'send',to:'t2'},{k:'ai'},{k:'send',to:'t3'}]).map(g => g.k + (g.items ? g.items.length : '')),",
        "  light: [isLight('#f6f7f9'), isLight('#21252b')], dots: ['blocked','working','done','idle'].map(s => statusColor(SODA.dark, s)),",
        "}));",
    ])
    p = tmp_path / "t.js"
    p.write_text(script, encoding="utf-8")
    out = json.loads(subprocess.run([NODE, str(p)], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert out["cards"] == [["t1", "working", "PC", "동물농장", True, "시험 추가 중", False],
                            ["homeserver/t6", "blocked", "homeserver", "보안크론", True, "", True],
                            ["t5", "done", "PC", "코덱스", False, "", False]]  # 지휘 세션·셸은 안 보임
    assert out["status"] == [["idle", 0], ["working", 1], ["blocked", 1], ["done", 1]]
    assert out["machine"] == [["PC", 2], ["homeserver", 1]]
    assert out["say"] == "대상: 동물농장(t1)\n테스트" and out["plain"] == "그냥"
    assert out["e1"] == "12분째" and out["e2"] == "방금"
    assert out["tones"] == ["done", "blocked", "info"]
    assert out["sum"] == "기기 2대, Claude 세션 1개. 작업 중 1, 확인 필요 0"  # 뺀 세션·코덱스는 안 셈
    assert out["line"] == "• 굵게 코드" and out["short"] == "가나다…"
    # Agents 와 같게: 본 끝남(t5)은 쉼, done_hold 가 붙잡은 t1 은 끝남, agents() 에 없는 터미널은 core 상태
    assert out["seen"] == [["t1", "done"], ["homeserver/t6", "blocked"], ["t5", "idle"]]
    assert out["ctx"] == ["Opus 5.5", None, "142k/200k", "51k", ""]
    assert out["pend"] == ["동물농장"] and out["pendOff"] == 0  # 마지막 사람 말 뒤, 결과 없는 것만
    assert out["sendTo"] == [True, None]
    assert out["wt"] == ["Tower에 전하는 중…", "t1, t2에 보내는 중…", "지휘 세션이 일하는 중"]
    assert out["lv"] == ["ok", "high", "full", "ok"]  # 상태줄과 같은 기준, 전체 크기를 모르면 색 없음
    assert out["groups"] == ["user", "sends2", "ai", "sends1"]  # 이어진 보낸 줄은 한 줄로 접는다
    assert out["light"] == [True, False]
    assert out["dots"] == ["#eab444", "#4a9cf1", "#60c473", "#707c87"]  # 답 기다림 주황·일하는 중 파랑·끝남 초록·쉼 회색


@pytest.mark.skipif(not NODE, reason="node 없음")
def test_watch_ticks_only_on_change_or_pending(tmp_path):
    script = "const herdrApi = {};\n" + pure(os.path.join(ASSETS, "tower-watch", "main.js"), "export default class") + "\n".join([
        "const a = [{address:'t1', state:'live', agent:'claude-code', status:'idle', turn:1}, {address:'t2', state:'live', status:'idle'}];",
        "const s1 = signature(a); a[0].turn = 2; const s2 = signature(a);",
        "console.log(JSON.stringify({ s1, changed: s1 !== s2,",
        "  same: shouldTick(s1, {sig: s1, at: 0, pending: 0}, 100000),",
        "  diff: shouldTick(s2, {sig: s1, at: 0, pending: 0}, 100000),",
        "  pendingRetry: shouldTick(s1, {sig: s1, at: 0, pending: 2}, 100000),",
        "  pendingSoon: shouldTick(s1, {sig: s1, at: 95000, pending: 2}, 100000),",
        "  backoff: shouldTick(s2, {sig: s1, at: 0, pending: 0, backoffUntil: 200000}, 100000),",
        "  cli: cliPath('C:\\\\Users\\\\u\\\\'),",
        "}));",
    ])
    p = tmp_path / "w.js"
    p.write_text(script, encoding="utf-8")
    out = json.loads(subprocess.run([NODE, str(p)], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert out["s1"] == "t1:idle:1" and out["changed"]  # Claude 아닌 터미널은 지문에 안 들어감
    assert (out["same"], out["diff"], out["pendingRetry"], out["pendingSoon"], out["backoff"]) == (False, True, True, False, False)
    assert out["cli"] == "C:\\Users\\u/.claude/tower-data/tower_cli.py"
