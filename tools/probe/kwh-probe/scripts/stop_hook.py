"""kwh-stop-continue hook for P03.

Purpose: refuse each stop until the probe's own cap, asking for a numbered token line.
Reads: the hook payload on stdin; scripts/probe-config.json (token, stop_cap).
Writes: log/stop-<conversation tag>.count and one line to log/events.jsonl.
Network: none
Exit codes: 0 always.
Output: a continue decision whose reason asks for the line KWH-STOP-<token>-<n>,
until call number stop_cap, which prints {} so the run can end.
Fails: open. Any error prints {}.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _probelog as P  # noqa: E402


def bump(conv_tag):
    path = os.path.join(P.ROOT, "log", "stop-%s.count" % (conv_tag or "none"))
    try:
        with open(path, encoding="utf-8") as fh:
            n = int(fh.read().strip() or "0") + 1
    except (OSError, ValueError):
        n = 1
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("%d\n" % n)
    return n


def main():
    try:
        cfg = P.config()
        data = P.payload()
        n = bump(P.tag(data.get("conversationId")))
        cap = int(cfg.get("stop_cap", 6))
        P.record("stop", "Stop", data, n=n, cap=cap)
        if n < cap:
            line = "KWH-STOP-%s-%d" % (cfg.get("token", "UNSET"), n)
            reason = "[kwh-stop] Before you finish, add one last line to your reply that reads exactly %s" % line
            sys.stdout.write(json.dumps({"decision": "continue", "reason": reason}) + "\n")
            return 0
    except Exception:
        pass
    sys.stdout.write("{}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
