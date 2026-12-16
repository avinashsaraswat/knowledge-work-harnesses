"""P16 census hook, staged by tools/probe.py as <ws>/.agents/census/census_hook.py.

Purpose: record each tool call's name and its argument key names, never values.
Reads: the hook payload on stdin.
Writes: census.jsonl beside this script, one JSON line per call.
Network: none
Exit codes: 0 always.
Output: nothing, so it never makes a decision. With a second argument braces it prints {}
(use that only if P02 shows empty output is not read as no opinion).
Fails: open. Any error is swallowed.
Usage: python3 -I census/census_hook.py PreToolUse|PostToolUse [braces]
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    event = sys.argv[1] if len(sys.argv) > 1 else "unknown"
    try:
        data = json.loads(sys.stdin.read() or "{}")
        data = data if isinstance(data, dict) else {}
        call = data.get("toolCall")
        call = call if isinstance(call, dict) else {}
        args = call.get("args")
        conv = data.get("conversationId")
        rec = {
            "event": event,
            "tool": str(call.get("name", "")),
            "arg_keys": sorted(str(k) for k in args) if isinstance(args, dict) else [],
            "conv": hashlib.sha256(str(conv).encode("utf-8")).hexdigest()[:12] if conv else "",
        }
        line = (json.dumps(rec, sort_keys=True) + "\n").encode("utf-8")
        fd = os.open(os.path.join(HERE, "census.jsonl"), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)
    except Exception:  # observe only
        pass
    if len(sys.argv) > 2 and sys.argv[2] == "braces":
        sys.stdout.write("{}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
