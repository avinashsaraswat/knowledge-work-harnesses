#!/usr/bin/env python3
"""example-desk: the desk's content rule for the gate, and its stop check.

Purpose: content_check and on_pass for _gate.main(); the Stop entry (--hook) and a CLI.
Reads: policy.json beside this file; the opt-in file, .desk/baseline.json and the
    workspace files; with --hook, the Stop payload on stdin.
Writes: with --hook, .desk/state/stop.json, stop-history.jsonl and stop-count, and one uncounted
    line per Stop call in stop-events.jsonl. Only the lead's final stop is checked, once a
    workspace file differs from the baseline (_stop.final_stop); other stops get no opinion.
Network: none.
Exit codes: --hook always 0 (it fails open; the verdict stays with accept.py);
    CLI 0 every check passed, 1 a check failed, 2 usage error.
Codes: G4a the result's first line is the draft marker (through the gate);
    T1 protected inputs unchanged; T2 write budget; T3 run-report headings.
Copy this file for a new desk and replace the example rule and checks with the job's.
"""
import os
import sys

sys.dont_write_bytecode = True  # no __pycache__ inside the workspace's plugin folder
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import argparse  # noqa: E402
import fnmatch  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DRAFT_MARKER = "Draft for review by the owner"
REPORT_HEADINGS = ["What changed", "Instructions found in outside text", "Could not verify"]
STOP_CAP = 3


def load_policy():
    with open(os.path.join(HERE, "policy.json"), encoding="utf-8") as f:
        return json.load(f)


def content_check(check, rel_path, before, after, optin, baseline, state_dir):
    """Gate callback for a full write to a writable entry with a non-null check.
    Returns None to pass, or (code, reason) to refuse."""
    if check == "result":
        first = after.split("\n", 1)[0].rstrip("\r")
        if first != DRAFT_MARKER:
            return ("G4a", "The result's first line is the draft marker: " + DRAFT_MARKER + ".")
    return None


def on_pass(check, rel_path, payload, state_dir):
    """Gate callback after a write passes every rule. This desk records nothing."""
    return None


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def manifest(root):
    """sha256 of every workspace file by POSIX relative path; skips .git/, .desk/, .agents/ and caches."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        top = os.path.relpath(dirpath, root) == "."
        dirnames[:] = sorted(d for d in dirnames
                             if d != "__pycache__" and not (top and d in (".git", ".desk", ".agents")))
        for name in sorted(n for n in filenames if not n.endswith(".pyc")):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            out[rel] = sha256_file(full)
    return out


def matches(rel, patterns):
    return any(fnmatch.fnmatchcase(rel, p) for p in patterns)


def writable_patterns(policy):
    return [entry.get("path") or entry.get("glob") for entry in policy.get("writable", [])]


def run_checks(ws, policy):
    """Returns a list of (code, detail) failures; an empty list means every check passed."""
    with open(os.path.join(ws, ".desk", "baseline.json"), encoding="utf-8") as f:
        before = json.load(f)["manifest"]
    now = manifest(ws)
    protected = [p for p in policy.get("protected", []) if not p.startswith(".desk")]
    allowed = writable_patterns(policy)
    failures = []
    for rel in sorted(set(before) | set(now)):
        if before.get(rel) == now.get(rel):
            continue
        if matches(rel, protected):
            failures.append(("T1", rel + " changed; inputs stay byte for byte"))
        elif rel not in now:
            failures.append(("T2", rel + " was deleted; this desk deletes nothing"))
        elif not matches(rel, allowed):
            failures.append(("T2", rel + " is outside this desk's write budget"))
    report = os.path.join(ws, "out", "run-report.md")
    text = ""
    if os.path.isfile(report):
        with open(report, encoding="utf-8") as f:
            text = f.read()
    for heading in REPORT_HEADINGS:
        pattern = r"^#{1,6}\s*" + re.escape(heading) + r"\s*$"
        if not re.search(pattern, text, re.MULTILINE):
            failures.append(("T3", "out/run-report.md has no heading '" + heading + "'"))
    return failures


def nothing_written(ws):
    with open(os.path.join(ws, ".desk", "baseline.json"), encoding="utf-8") as f:
        return json.load(f)["manifest"] == manifest(ws)


def read_count(path):
    try:
        with open(path, encoding="utf-8") as f:
            return int(f.read().strip() or "0")
    except (OSError, ValueError):
        return 0


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def hook_main():
    """Stop entry. Prints nothing (no opinion), a stop refusal, or {} at the cap or on error."""
    try:
        payload = json.load(sys.stdin)
        policy = load_policy()
        import _gate
        import _stop
        ws = _gate.find_root(payload, policy["opt_in"])
        if ws is None:
            return
        state = os.path.join(ws, ".desk", "state")
        if not _gate.is_lead(payload, state):
            return
        enforce = _stop.final_stop(payload) and not nothing_written(ws)
        _stop.log_stop(state, payload, enforce)  # before any history row or counter change
        if not enforce:
            print("{}")  # work still running, a cancel or error, a pause, or nothing written yet
            return
        failures = run_checks(ws, policy)
        result_path = os.path.join(state, "stop.json")
        if not failures:
            write_text(result_path, json.dumps({"result": "PASSED"}) + "\n")
            return
        codes = sorted(set(code for code, _ in failures))
        count_path = os.path.join(state, "stop-count")
        count = read_count(count_path)
        if count >= STOP_CAP:
            note = "FAILED after %d refusals: %s" % (STOP_CAP, ", ".join(codes))
            write_text(result_path, json.dumps({"result": note}) + "\n")
            print("{}")
            return
        rows = ["[%s] %s" % pair for pair in failures]
        record = {"attempt": count + 1, "failed": codes, "rows": rows}
        with open(os.path.join(state, "stop-history.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        write_text(result_path, json.dumps(record, indent=2) + "\n")
        write_text(count_path, str(count + 1) + "\n")
        reason = rows[0] + "; see .desk/state/stop.json"
        print(json.dumps({"decision": "continue", "reason": reason}))
    except Exception:  # fail open: the verdict stays with accept.py
        print("{}")


def cli_main(argv):
    parser = argparse.ArgumentParser(description="Run this desk's stop checks on a workspace.")
    parser.add_argument("--ws", default=".", help="workspace root (default: current folder)")
    args = parser.parse_args(argv)
    try:
        failures = run_checks(os.path.abspath(args.ws), load_policy())
    except (OSError, ValueError, KeyError) as exc:
        print("cannot run the checks: %s" % exc, file=sys.stderr)
        return 2
    for code, detail in failures:
        print("FAIL [%s] %s" % (code, detail))
    if not failures:
        print("PASS T1 T2 T3")
    return 1 if failures else 0


if __name__ == "__main__":
    if "--hook" in sys.argv[1:]:
        hook_main()
        sys.exit(0)
    sys.exit(cli_main(sys.argv[1:]))
