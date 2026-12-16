#!/usr/bin/env python3
"""example-desk gate: the PreToolUse entry point.

Purpose: refuse any tool call this desk's policy does not allow, with a code and a reason.
Reads: the PreToolUse payload on stdin; policy.json beside this file; through _gate.py,
    the opt-in file, .desk/baseline.json and the target file in the workspace.
Writes: nothing itself; checks.on_pass may write under .desk/state/.
Network: none.
Exit codes: 0 always; the decision is on stdout, either nothing or a refusal.
_gate.py is lib/gate.py, copied byte for byte by tools/new_desk.py. If it is missing
and the workspace has opted in, the call is refused (G9); otherwise nothing is printed.
"""
import json
import os
import sys

sys.dont_write_bytecode = True  # no __pycache__ inside the workspace's plugin folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _fail_closed():
    """Refuse only in an opted-in workspace, so a foreign workspace still sees nothing."""
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "policy.json"), encoding="utf-8") as f:
            opt_in = json.load(f)["opt_in"]
        payload = json.loads(sys.stdin.read() or "{}")
        roots = [p for p in payload.get("workspacePaths") or [] if isinstance(p, str)]
    except Exception:
        return
    if any(os.path.isfile(os.path.join(root, opt_in)) for root in roots):
        print(json.dumps({"decision": "deny", "reason": "[G9] Gate error."}))


if __name__ == "__main__":
    try:
        import _gate
        import checks
    except Exception:
        _fail_closed()
        sys.exit(0)
    _gate.main(content_check=checks.content_check, on_pass=checks.on_pass)
