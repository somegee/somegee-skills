"""Read only the latest Codex context counters for the local Herdr sidebar."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import BinaryIO, Iterator

BLOCK = 65536


def events(stream: BinaryIO) -> Iterator[bytes]:
    pos = stream.seek(0, 2)
    tail = b""
    while pos:
        length = min(BLOCK, pos)
        pos -= length
        stream.seek(pos)
        lines = stream.read(length).split(b"\n")
        lines[-1] += tail
        yield from reversed(lines[1:])
        # A token count event is small. Skip giant conversation lines.
        tail = lines[0][:BLOCK]
    yield tail


def context(root: Path, sid: str) -> dict[str, int] | None:
    if not re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", sid):
        return None
    path = next(root.rglob(f"rollout-*-{sid}.jsonl"), None)
    if not path:
        return None
    with path.open("rb") as stream:
        for line in events(stream):
            if b'"token_count"' not in line:
                continue
            try:
                event = json.loads(line)
                payload = event["payload"]
                if event["type"] != "event_msg" or payload["type"] != "token_count":
                    continue
                info = payload["info"]
                used = info["last_token_usage"]["total_tokens"]
                size = info["model_context_window"]
                if type(used) is int and used >= 0 and type(size) is int and size > 0:
                    return {"used": used, "size": size}
            except (ValueError, KeyError, TypeError):
                continue
    return None


if __name__ == "__main__":
    base = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    try:
        print(json.dumps(context(base / "sessions", sys.argv[1])))
    except OSError:
        print("null")
