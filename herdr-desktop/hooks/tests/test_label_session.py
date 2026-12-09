import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("label_session", Path(__file__).parent.parent / "label_session.py")
label_session = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(label_session)

SID = "d87e042f-285f-454f-bbcd-a9116cb29879"


def test_labels_from_windows_transcript_path():
    event = {"session_id": SID, "transcript_path": f"C:\\Users\\me\\.claude\\projects\\C--Users-me-Desktop\\{SID}.jsonl"}
    # Path 는 실행 OS 기준이라 윈도우 경로를 리눅스에서 읽으면 통째로 이름 하나가 된다 → '/' 경로도 따로 시험
    labels = label_session.labels_from({**event, "transcript_path": f"/home/me/.claude/projects/-home-me-ws/{SID}.jsonl"})
    assert labels == [f"claude.session={SID}", "claude.project=-home-me-ws"]


def test_labels_from_rejects_bad_session_id():
    assert label_session.labels_from({"session_id": "x; rm -rf /", "transcript_path": "/a/b/c.jsonl"}) is None


def test_labels_from_rejects_odd_project_folder():
    event = {"session_id": SID, "transcript_path": f"/home/me/.claude/projects/bad name$/{SID}.jsonl"}
    assert label_session.labels_from(event) is None


def test_labels_from_requires_transcript():
    assert label_session.labels_from({"session_id": SID}) is None


def test_main_outside_herdr_does_nothing(monkeypatch):
    monkeypatch.delenv("HC_TERMINAL_ID", raising=False)
    called = []
    monkeypatch.setattr(label_session.subprocess, "run", lambda *a, **k: called.append(a))
    assert label_session.main() == 0
    assert called == []


def run_main(monkeypatch, entrypoint):
    """herdr 터미널 안, 정상 훅 입력으로 main() 을 돌려 hc label 을 불렀는지 돌려준다."""
    import io
    import json
    monkeypatch.setenv("HC_TERMINAL_ID", "t9q")
    if entrypoint is None:
        monkeypatch.delenv("CLAUDE_CODE_ENTRYPOINT", raising=False)
    else:
        monkeypatch.setenv("CLAUDE_CODE_ENTRYPOINT", entrypoint)
    event = {"session_id": SID, "transcript_path": f"/home/me/.claude/projects/-home-me-ws/{SID}.jsonl"}
    monkeypatch.setattr(label_session.sys, "stdin", io.StringIO(json.dumps(event)))
    monkeypatch.setattr(label_session, "find_hc", lambda: "hc")
    called = []
    monkeypatch.setattr(label_session.subprocess, "run", lambda args, **k: called.append(args))
    assert label_session.main() == 0
    return called


def test_main_interactive_labels_terminal(monkeypatch):
    for entry in ("cli", None):  # 예전 판 claude 는 값을 안 줄 수 있다 → 그때도 단다
        assert run_main(monkeypatch, entry) == [["hc", "label", "t9q", f"claude.session={SID}", "claude.project=-home-me-ws"]]


def test_main_skips_claude_p_and_sdk(monkeypatch):
    """훅·스크립트가 띄운 claude -p 는 부모 창의 HC_TERMINAL_ID 를 물려받는다 — 부모 이름표를 덮으면 안 된다."""
    for entry in ("sdk-cli", "sdk-ts", "sdk-py"):
        assert run_main(monkeypatch, entry) == []


def test_hook_command_runs_in_any_windows_shell():
    """cmd 로 켠 claude 는 훅을 cmd 문법으로 돌린다 — bash 전용 >/dev/null 이 있으면 통째로 실패했다(0.11.3)."""
    import json
    from pathlib import Path
    config = json.loads((Path(__file__).resolve().parents[1] / "hooks.json").read_text(encoding="utf-8"))
    for group in config["hooks"]["SessionStart"]:
        for hook in group["hooks"]:
            assert "/dev/null" not in hook["command"] and "true" not in hook["command"]
