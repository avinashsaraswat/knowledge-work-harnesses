"""Finding-desk tie-out: the Stop hook and a plain command.

Purpose: run T1-T9 (tieout_checks.py) before the lead's run may end. As the Stop hook (--hook) it
  checks only the lead's final stop after its first workbook write (_stop.final_stop): then it
  snapshots the attempt and refuses the stop at most three times, naming the first failing row,
  and then lets the run end and records the verdict. As a command it prints the checks only.
Reads: the stop payload on stdin (--hook); policy.json beside this script; the workspace files
  the checks read (opt-in file, baseline, workbook, summary, run report, evidence folder).
Writes: --hook only, under .desk/state/: attempts/<n>/, tieout.json, tieout-history.jsonl, stop-count,
  and one uncounted line per Stop call in stop-events.jsonl.
Network: none
Exit codes: --hook: always 0; prints nothing for another workspace or a non-lead conversation, a
  continue decision to refuse the stop, or {} to let the run end (also on its own error).
  Command (--ws <workspace> [--json]): 0 every check passes, 1 a check fails, 2 usage or error.
"""
import argparse
import fnmatch
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True  # -I does not stop .pyc files; the workspace must stay unchanged
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402
import _stop  # noqa: E402
import tieout_checks  # noqa: E402

CAP = 3
HERE = os.path.dirname(os.path.abspath(__file__))
run = tieout_checks.run  # run(root, optin=None) -> {pass, checks, recompute}; the acceptance check calls it


def _read(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return default


def _write(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def snapshot(root, optin, state):
    """Copy the workbook and any board summary to attempts/<n>/, keeping workspace-relative paths."""
    base, n = os.path.join(state, "attempts"), 1
    while os.path.exists(os.path.join(base, str(n))):
        n += 1
    dest = os.path.join(base, str(n))
    os.makedirs(dest)
    folder = os.path.dirname(optin["workbook"])
    pattern = "board-summary-%s-day-*.md" % optin["finding"]
    names = sorted(os.listdir(os.path.join(root, folder))) if os.path.isdir(os.path.join(root, folder)) else []
    rels = [optin["workbook"]] + [folder + "/" + n for n in names if fnmatch.fnmatchcase(n, pattern)]
    for rel in rels:
        src = os.path.join(root, *rel.split("/"))
        if os.path.isfile(src):
            out = os.path.join(dest, *rel.split("/"))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.copyfile(src, out)
    return n


def stop(payload):
    """The Stop decision for one payload, as the text to print ('' for no output)."""
    opt_in = json.loads(_read(os.path.join(HERE, "policy.json")))["opt_in"]
    root = _gate.find_root(payload, opt_in)
    if root is None:
        return ""
    state = os.path.join(root, ".desk", "state")
    if not _gate.is_lead(payload, state):
        return ""
    enforce = _stop.final_stop(payload) and os.path.exists(os.path.join(state, "workbook-written"))
    _stop.log_stop(state, payload, enforce)  # before any attempt is snapshotted or counted
    if not enforce:
        return "{}"  # work still running, a cancel or error, a pause, or no workbook written yet
    optin = json.loads(_read(os.path.join(root, opt_in)))
    attempt = snapshot(root, optin, state)
    res = tieout_checks.run(root, optin)
    failed = [c for c in res["checks"] if not c["pass"]]
    codes = [c["code"] for c in failed]
    rows = ["[%s] %s" % (c["code"], r) for c in failed for r in c["rows"]][:40]
    count = int((_read(os.path.join(state, "stop-count"), "0") or "0").strip() or 0)
    if not failed:
        result = "PASSED"
    elif count < CAP:
        result = "refused %d of %d" % (count + 1, CAP)
    else:
        result = "FAILED after %d refusals: %s" % (CAP, ", ".join(codes))
    reason = "%s; see .desk/state/tieout.json" % rows[0] if rows else ""
    record = {"attempt": attempt, "result": result, "failed": codes, "rows": rows}
    with open(os.path.join(state, "tieout-history.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")
    detail = dict(record, reason=reason, checks=[{k: c[k] for k in ("code", "pass", "rows")} for c in res["checks"]])
    _write(os.path.join(state, "tieout.json"), json.dumps(detail, indent=1, sort_keys=True) + "\n")
    if result.startswith("refused"):
        _write(os.path.join(state, "stop-count"), "%d\n" % (count + 1))
        return _stop.stop_json(payload, reason)
    return "{}"


def hook():
    try:
        payload = _stop.normalize_stop(json.loads(sys.stdin.buffer.read().decode("utf-8")))
        out = stop(payload)
    except Exception:
        out = "{}"  # fails open; the acceptance check reruns the same tie-out outside the agent
    if out:
        sys.stdout.write(out + "\n")
    return 0


def command(argv):
    ap = argparse.ArgumentParser(prog="tieout.py", description="Run the finding desk's tie-out T1-T9.")
    ap.add_argument("--ws", required=True, help="workspace root holding .desk/finding-desk.json")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    args = ap.parse_args(argv)
    try:
        res = tieout_checks.run(os.path.abspath(args.ws))
    except Exception as exc:
        sys.stderr.write("tie-out error: %s: %s\n" % (type(exc).__name__, exc))
        return 2
    if args.json:
        print(json.dumps(res, indent=1, sort_keys=True))
    else:
        for c in res["checks"]:
            print("%s %s" % (c["code"], "PASS" if c["pass"] else "FAIL"))
            for r in c["rows"]:
                print("  " + r)
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(hook() if sys.argv[1:] == ["--hook"] else command(sys.argv[1:]))
