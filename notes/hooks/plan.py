"""Silent plan mirror. Never send instructions or tool output back to the model."""

import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("NOTES_ROOT", Path.home() / ".claude" / "notes-data"))
ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def rollout(event):
    path = event.get("transcript_path")
    if not path:
        candidates = (Path.home() / ".codex" / "sessions").glob(
            "*/*/*/rollout-*-" + event["session_id"] + ".jsonl"
        )
        path = next(candidates, None)
        if not path:
            return None
    log = Path(path).resolve()
    if not log.is_relative_to(
        Path.home() / ".codex" / "sessions"
    ) and not log.is_relative_to(ROOT.resolve()):
        return None
    if not log.name.endswith("-" + event["session_id"] + ".jsonl"):
        return None
    with log.open("rb") as stream:
        stream.seek(max(0, log.stat().st_size - 2097152))
        for line in reversed(stream.readlines()):
            try:
                row = json.loads(line)
                data = row.get("payload") or {}
                if row.get("type") != "response_item" or not isinstance(data, dict):
                    continue
                if (
                    data.get("type") == "function_call"
                    and data.get("name") == "update_plan"
                ):
                    return json.loads(data["arguments"])
            except (ValueError, KeyError):
                continue
    return None


def item(label, status, key):
    return dict(
        text=label[:500],
        isDone=status == "completed",
        active=status == "in_progress",
        key=str(key),
    )


def tasks(path, tool, args, response):
    tabs = json.loads(path.read_text("utf8"))["tabs"] if path.exists() else []
    existing = tabs[0]["items"] if tabs else []
    task = response.get("task") or {}
    key = str(args.get("taskId") or task.get("id") or response.get("taskId") or "")
    if not key:
        return None
    if tool == "TaskCreate":
        if any(x["key"] == key for x in existing):
            return None
        return existing + [item(args["subject"], "pending", key)]
    if args.get("status") == "deleted":
        return [x for x in existing if x["key"] != key]
    return [
        item(
            args.get("subject", x["text"]),
            args.get(
                "status",
                "completed"
                if x["isDone"]
                else "in_progress"
                if x["active"]
                else "pending",
            ),
            key,
        )
        if x["key"] == key
        else x
        for x in existing
    ]


def mirror(event):
    sid = event.get("session_id", "")
    if not ID.fullmatch(sid) or event.get("agent_id"):
        return
    path = ROOT / "plans" / (sid + ".json")
    tool = event.get("tool_name")
    args = event.get("tool_input") or {}
    if isinstance(args, str):
        args = json.loads(args)
    if event.get("hook_event_name") == "Stop":
        args = rollout(event)
        if not args:
            return
        tool = "update_plan"
    if tool not in ("TaskCreate", "TaskUpdate", "TodoWrite", "update_plan"):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt

            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
        save(path, sid, tool, args, event.get("tool_response") or {})


def save(path, sid, tool, args, response):
    if tool in ("TaskCreate", "TaskUpdate"):
        items = tasks(path, tool, args, response)
    elif tool in ("TodoWrite", "update_plan"):
        rows, label = ("todos", "content") if tool == "TodoWrite" else ("plan", "step")
        items = [item(x[label], x["status"], n) for n, x in enumerate(args[rows])]
    else:
        return
    if items is None:
        return
    tab = dict(
        title="Codex" if tool == "update_plan" else "Claude Code",
        session={"id": sid},
        updatedAt=datetime.now(timezone.utc).isoformat(),
        items=items,
    )
    with tempfile.NamedTemporaryFile(
        dir=path.parent, delete=False, mode="w", encoding="utf8"
    ) as f:
        json.dump({"tabs": [tab] if items else []}, f)
    try:
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        mirror(json.load(sys.stdin.buffer))
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        OSError,
    ) as exc:
        print("Notes mirror:", type(exc).__name__, file=sys.stderr)
