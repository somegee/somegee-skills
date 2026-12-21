"""resume-all: read Claude transcripts for the popup (local machine only, Windows·macOS·Linux).

Replaces read_sessions.ps1 (0.35.0) so the same reader runs on every platform the app runs on.
Input : argv[1] = "<session id>:<project folder name>,<session id>:<project folder name>,..."
        (both are checked against strict patterns below; anything else is reported as not found)
        project "@codex" means a Codex session: only whether its rollout record exists is reported.
Output: JSON array [{ s, found, file, cwd, last, mtime, bypass, mode }] on stdout (UTF-8)
  cwd    = first "cwd" in the transcript (the folder claude started in)
  last   = timestamp of the last assistant message (UTC ISO), else null
  mtime  = transcript last write time (UTC ISO)
  bypass = the session ever ran in bypassPermissions (only reachable when started with the flag)
  mode   = last permission mode recorded
Read-only: never writes anything. Standard library only (run with python -I).
"""
import datetime
import glob
import json
import os
import re
import sys

ID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
PROJ_RE = re.compile(r"^[A-Za-z0-9_-]{1,200}$")
CWD_RE = re.compile(r'"cwd":"((?:[^"\\]|\\.)*)"')
TS_RE = re.compile(r'"timestamp":"([0-9T:.\-]+Z)"')
MODE_RE = re.compile(r'"permissionMode":"([A-Za-z]+)"')


def roots() -> list:
    out = []
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        out.append(os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "projects"))
    out.append(os.path.join(os.path.expanduser("~"), ".claude", "projects"))
    return out


def iso_utc(ts: float) -> str:
    d = datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc)
    return d.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (d.microsecond // 1000)


def codex_found(s: str) -> bool:
    root = os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")
    pattern = os.path.join(glob.escape(root), "sessions", "*", "*", "*", "rollout-*-%s.jsonl" % s)
    return any(os.path.isfile(f) and os.path.getsize(f) > 0 for f in glob.glob(pattern))


def unescape(raw: str) -> str:
    try:
        return json.loads('"%s"' % raw)
    except ValueError:
        return raw


def user_mode(line: str):
    """User turns carry a top-level permissionMode. Parse the line so text that merely mentions
    "permissionMode" (tool output) doesn't count."""
    try:
        o = json.loads(line)
    except ValueError:
        return None
    if isinstance(o, dict) and o.get("type") == "user" and o.get("permissionMode"):
        return str(o["permissionMode"])
    return None


def scan(path: str) -> dict:
    cwd = last_line = mode = None
    bypass = False
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if line.startswith('{"type":"permission-mode"'):
                m = MODE_RE.search(line)
                if m:
                    mode = m.group(1)
                    bypass = bypass or mode == "bypassPermissions"
                continue
            if line.startswith('{"parentUuid"') and '"permissionMode":"' in line:
                found = user_mode(line)
                if found:
                    mode = found
                    bypass = bypass or mode == "bypassPermissions"
            if cwd is None and '"cwd":"' in line:
                m = CWD_RE.search(line)
                if m:
                    cwd = unescape(m.group(1))
            if line.startswith('{"parentUuid"') and '"role":"assistant"' in line:
                last_line = line
    stamps = TS_RE.findall(last_line) if last_line else []
    return {"cwd": cwd, "last": stamps[-1] if stamps else None, "mtime": iso_utc(os.path.getmtime(path)),
            "bypass": bypass, "mode": mode}


def read_one(s: str, p: str) -> dict:
    if ID_RE.match(s) and p == "@codex":
        return {"s": s, "found": codex_found(s)}
    if not ID_RE.match(s) or not PROJ_RE.match(p):
        return {"s": s, "found": False}
    path = next((f for f in (os.path.join(r, p, s + ".jsonl") for r in roots()) if os.path.isfile(f)), None)
    if not path:
        return {"s": s, "found": False}
    try:
        return {"s": s, "found": True, "file": path, **scan(path)}
    except OSError as e:
        return {"s": s, "found": True, "file": path, "error": str(e)}


def parse(arg: str) -> list:
    pairs = [pair.split(":", 1) for pair in arg.split(",")]
    return [(kv[0], kv[1]) for kv in pairs if len(kv) == 2]


def main() -> int:
    items = parse(sys.argv[1] if len(sys.argv) > 1 else "")
    out = json.dumps([read_one(s, p) for s, p in items], ensure_ascii=False, separators=(",", ":"))
    sys.stdout.buffer.write(out.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
