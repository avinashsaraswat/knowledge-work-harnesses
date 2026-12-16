"""Recon desk tie-out: the Stop hook and standalone command.

Purpose: run T1-T8 (tieout_checks.py) before the lead's turn ends. As --hook, snapshots attempts,
  refuses up to three times on agent errors, and on a clean pass writes .desk/state/checkpoint.json
  (setting .desk/state/paused when open human rulings remain so Session 2 rotates lead and verifies
  SHA-256 input pins). As --ws <workspace> [--json], prints checks without mutating workspace state.
Reads: Stop payload on stdin (--hook); policy.json; workspace Office/CSV inputs, workpaper, rulings.md, run report.
Writes: --hook only, under .desk/state/: attempts/<n>/, tieout.json, tieout-history.jsonl, stop-count,
  stop-events.jsonl, checkpoint.json, and paused.
Network: none
Exit codes: --hook: always 0; command (--ws <workspace> [--json]): 0 pass, 1 fail, 2 usage/error.
"""
import argparse
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402
import _ledger as L  # noqa: E402
import _stop  # noqa: E402
import recon_engine as E  # noqa: E402
import tieout_checks  # noqa: E402

CAP = 3
HERE = os.path.dirname(os.path.abspath(__file__))
run = tieout_checks.run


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
    """Copy the workpaper and run report to attempts/<n>/; an opt-in path outside the workspace is refused first."""
    rels = (optin["workpaper"], optin.get("report", "out/run-report.md"))
    pairs = [(os.path.relpath(tieout_checks.W.inside(root, r), os.path.realpath(root)), tieout_checks.W.inside(root, r)) for r in rels]
    base, n = os.path.join(state, "attempts"), 1
    while os.path.exists(os.path.join(base, str(n))):
        n += 1
    dest = os.path.join(base, str(n))
    os.makedirs(dest)
    for rel, src in pairs:
        if os.path.isfile(src):
            out = os.path.join(dest, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            shutil.copyfile(src, out)
    return n


def stop(payload):
    opt_in = json.loads(_read(os.path.join(HERE, "policy.json")))["opt_in"]
    root = _gate.find_root(payload, opt_in)
    if root is None:
        return ""
    state = os.path.join(root, ".desk", "state")
    if not _gate.is_lead(payload, state):
        return ""
    enforce = _stop.final_stop(payload) and os.path.exists(os.path.join(state, "workpaper-written"))
    _stop.log_stop(state, payload, enforce)
    if not enforce:
        return "{}"
    optin = json.loads(_read(os.path.join(root, opt_in)))
    attempt = snapshot(root, optin, state)
    res = tieout_checks.run(root, optin)
    failed = [c for c in res["checks"] if not c["pass"]]
    codes = [c["code"] for c in failed]
    rows = ["[%s] %s" % (c["code"], r) for c in failed for r in c["rows"]][:40]
    count = int((_read(os.path.join(state, "stop-count"), "0") or "0").strip() or 0)
    if not failed:
        open_raw = [
            {"rule_key": x["token"].split(" #")[0], "mark": x["token"].split(" #")[1], "message": x["message"]}
            for x in (res.get("open_human") or []) if " #" in x.get("token", "")
        ]
        L.write_checkpoint(state, root, E.IMMUTABLE_DIRS, open_raw, ["T1-T8"],
                           str(payload.get("conversationId") or "lead"), pause=bool(open_raw))
        result = "PAUSED_FOR_HUMAN" if open_raw else "PASSED"
    elif count < CAP:
        result = "refused %d of %d" % (count + 1, CAP)
    else:
        result = "FAILED after %d refusals: %s" % (CAP, ", ".join(codes))
    reason = "%s; see .desk/state/tieout.json" % rows[0] if rows else ""
    record = {"attempt": attempt, "result": result, "failed": codes, "rows": rows}
    with open(os.path.join(state, "tieout-history.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")
    detail = dict(record, reason=reason, ruling_status=res.get("ruling_status"),
                  open_human=res.get("open_human", []), checks=res["checks"])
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
        out = "{}"
    if out:
        sys.stdout.write(out + "\n")
    return 0


def command(argv):
    ap = argparse.ArgumentParser(prog="tieout.py", description="Run the recon desk's tie-out T1-T8.")
    ap.add_argument("--ws", required=True, help="workspace root holding .desk/recon-desk.json")
    ap.add_argument("--json", action="store_true", help="print result as JSON")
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
