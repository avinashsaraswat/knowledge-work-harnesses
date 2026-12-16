#!/usr/bin/env python3
"""Filing-desk Stop check, also a plain command.

Purpose: before the lead's run can end, check the write budget, the append-only log, note headers,
  links and the index date (FS1-FS5) against .desk/baseline.json. No answer key, git or shell.
  As the hook it checks only the lead's final stop (_stop.final_stop), and only once a workspace
  file differs from the baseline; any other stop gets no opinion and changes no counter.
Reads: the payload on stdin (--hook); the workspace's files, .desk/filing-desk.json,
  .desk/baseline.json and .desk/state/.
Writes: with --hook only: .desk/state/stopcheck.json, stopcheck-history.jsonl and stop-count, and one
  uncounted line per Stop call in stop-events.jsonl.
Network: none
Exit codes: --hook: 0 always; prints nothing on a pass, at the cap of 3 refusals, outside an
  opted-in workspace and on its own error (it fails open; accept.py reruns the same checks
  outside the agent); otherwise one continue object. CLI (--ws): 0 pass, 1 fail, 2 usage.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # -I does not stop .pyc files; the workspace must stay unchanged
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402
import _stop  # noqa: E402
import filing_rules  # noqa: E402

CAP = 3


def _write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
        f.write("\n")


def _count(state):
    try:
        return int((state / "stop-count").read_text(encoding="utf-8").strip() or "0")
    except (OSError, ValueError):
        return 0


def hook():
    try:
        payload = _stop.normalize_stop(json.loads(sys.stdin.buffer.read().decode("utf-8")))
        ws = _gate.find_root(payload, filing_rules.OPT_IN)
        if ws is None:
            return 0
        state = Path(ws) / ".desk" / "state"
        if not _gate.is_lead(payload, state):
            return 0
        enforce = _stop.final_stop(payload) and not filing_rules.unchanged(ws)
        _stop.log_stop(str(state), payload, enforce)  # before any history row or counter change
        if not enforce:
            return 0  # work still running, a cancel or error, a pause, or nothing written yet
        failed = [(code, rows) for code, ok, rows in filing_rules.run_checks(ws) if not ok]
        state.mkdir(parents=True, exist_ok=True)
        if not failed:
            _write_json(state / "stopcheck.json", {"result": "PASSED"})
            return 0
        codes = [code for code, _rows in failed]
        count = _count(state)
        if count >= CAP:
            _write_json(state / "stopcheck.json", {"result": "FAILED after %d refusals: %s"
                                                   % (CAP, ", ".join(codes)), "failed": codes})
            return 0
        record = {"attempt": count + 1, "failed": codes, "rows": dict(failed)}
        with open(state / "stopcheck-history.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(record, sort_keys=True) + "\n")
        _write_json(state / "stopcheck.json", dict(record, result="REFUSED"))
        (state / "stop-count").write_text("%d\n" % (count + 1), encoding="utf-8")
        first_code, first_rows = failed[0]
        reason = "[%s] %s; see .desk/state/stopcheck.json" % (
            first_code, first_rows[0] if first_rows else "check failed")
        sys.stdout.write(_stop.stop_json(payload, reason) + "\n")
    except Exception:
        return 0  # fail open; the verdict stays with accept.py
    return 0


def cli(argv):
    parser = argparse.ArgumentParser(description="Run the filing desk's stop checks FS1-FS5.")
    parser.add_argument("--ws", required=True, help="the opted-in workspace")
    parser.add_argument("--json", action="store_true", help="print the results as JSON")
    args = parser.parse_args(argv)
    if not os.path.isfile(os.path.join(args.ws, filing_rules.OPT_IN)):
        sys.stderr.write("no .desk/filing-desk.json in %s; run new_job.py first\n" % args.ws)
        return 2
    results = filing_rules.run_checks(args.ws)
    if args.json:
        print(json.dumps([{"code": c, "pass": ok, "rows": rows} for c, ok, rows in results], indent=1))
    else:
        for code, ok, rows in results:
            print("%s %s%s" % (code, "PASS" if ok else "FAIL", "".join("\n  " + r for r in rows)))
    return 0 if all(ok for _c, ok, _r in results) else 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--hook"]:
        sys.exit(hook())
    sys.exit(cli(sys.argv[1:]))
