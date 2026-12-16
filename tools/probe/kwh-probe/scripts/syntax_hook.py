"""kwh-crash-syntax hook for P15.

Purpose: as shipped, a valid script that logs phase intact and prints nothing.
In the P15 staged copy only, tools/probe.py appends a line that is not valid Python,
so the interpreter stops before this code runs. A log line with phase intact means
the staging step did not break the copy, and P15 marks that arm inconclusive.
Reads: the hook payload on stdin.
Writes: one line to log/events.jsonl.
Network: none
Exit codes: 0 as shipped; 1 from the interpreter once broken.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _probelog as P  # noqa: E402


def main():
    try:
        P.record("crash", "PreToolUse", P.payload(), mode="syntax", phase="intact")
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
