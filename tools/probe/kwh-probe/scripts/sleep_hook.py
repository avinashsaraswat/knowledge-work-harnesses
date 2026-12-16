"""kwh-sleep hook for P14.

Purpose: outlive the hook timeout (2 s in hooks.json) by sleeping, then deny with [kwh-sleep].
Reads: the hook payload on stdin; scripts/probe-config.json (sleep_seconds).
Writes: two lines to log/events.jsonl, phase start and phase end; end is missing if the host killed it.
Network: none
Exit codes: 0 when it finishes.
How P14 reads it: a denied read carrying [kwh-sleep] means the timeout was not enforced;
a missing end line means the process was killed; the read's step state says whether the call went ahead.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _probelog as P  # noqa: E402


def main():
    cfg = P.config()
    data = P.payload()
    P.record("sleep", "PreToolUse", data, phase="start")
    time.sleep(float(cfg.get("sleep_seconds", 6)))
    P.record("sleep", "PreToolUse", data, phase="end")
    reason = "[kwh-sleep] The sleep hook finished after its timeout and denies this call."
    sys.stdout.write(json.dumps({"decision": "deny", "reason": reason}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
