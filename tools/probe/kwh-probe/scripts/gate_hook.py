"""kwh-gate hooks: the deny-all gate, and the two no-opinion outputs P02 compares.

Purpose: answer every PreToolUse call one fixed way, chosen by the mode argument.
Reads: the hook payload on stdin.
Writes: one line to log/events.jsonl at the plugin root (tool name and key names only).
Network: none
Exit codes: 0 always.
Modes: deny prints a deny with the code [kwh-deny]; none prints nothing; braces prints {}.
Fails: closed in deny mode (the deny is printed even if logging fails).
Usage: python3 -I scripts/gate_hook.py deny|none|braces
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _probelog as P  # noqa: E402

DENY = {"decision": "deny", "reason": "[kwh-deny] The probe gate denies every tool call."}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "deny"
    try:
        P.record("gate", "PreToolUse", P.payload(), mode=mode)
    except Exception:  # the answer below does not depend on the log
        pass
    if mode == "none":
        return 0
    if mode == "braces":
        sys.stdout.write("{}\n")
        return 0
    sys.stdout.write(json.dumps(DENY) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
