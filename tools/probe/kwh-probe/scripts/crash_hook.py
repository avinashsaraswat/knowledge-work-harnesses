"""kwh-crash hooks for P15.

Purpose: fail on purpose, one way per mode, so P15 can see what the host does with the call.
Reads: the hook payload on stdin.
Writes: one line to log/events.jsonl before it fails (tool name and key names only).
Network: none
Exit codes: mode exit returns 3 and prints nothing; mode badjson returns 0 and prints text that is not JSON.
The third P15 case, a syntax error, lives in scripts/syntax_hook.py.
Usage: python3 -I scripts/crash_hook.py exit|badjson
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _probelog as P  # noqa: E402


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "exit"
    try:
        P.record("crash", "PreToolUse", P.payload(), mode=mode)
    except Exception:
        pass
    if mode == "badjson":
        sys.stdout.write("{kwh-crash: this is not JSON\n")
        return 0
    return 3


if __name__ == "__main__":
    sys.exit(main())
