"""kwh-log hook: the name-only tool logger.

Purpose: record the event, tool name and argument key names of each hook call, never values.
Reads: the hook payload on stdin; scripts/probe-config.json.
Writes: one line to log/events.jsonl at the plugin root.
Network: none
Exit codes: 0 always. Prints nothing, or {} when probe-config.json sets log_output to braces.
Fails: open. A logging error is swallowed so the logger never changes a run.
Usage: python3 -I scripts/log_hook.py <EventName>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _probelog as P  # noqa: E402


def main():
    event = sys.argv[1] if len(sys.argv) > 1 else "unknown"
    cfg = P.config()
    try:
        P.record("log", event, P.payload())
    except Exception:  # observe only
        pass
    P.no_opinion(cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
