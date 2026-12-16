"""tools/score.py

Purpose: turn one finished run folder into receipt files (stream + workspace diff + accept.py
  -> run.json, with report_matches_record never used for the outcome; accept.json, tools.jsonl,
  diff.stat, diff.patch, final.md, tieout-history.jsonl, stderr.txt), scrubbed, and held in
  .runs/held/ when residue remains; --render writes RUNS.md, each desk's RUNS.md and the README
  desks table, held-out re-runs labelled "seen, not counted"; --verify checks they regenerate.
Reads: a run folder (meta.json, ws/, baseline.json, stream.jsonl, stderr.txt),
  evals/<desk>/, plugins/<desk>/scripts/policy.json, docs/run.schema.json,
  evals/*/batches/ and receipts/, README.md, tools/testdata/ (--selftest).
Writes: the receipt folder, or .runs/held/<batch>/<run>/ plus a run.json
  stub; with --render, the generated Markdown files.
Network: none.
Exit codes: 0 done (--verify: everything regenerates; --selftest: passed);
  1 refused, a difference, or a failed selftest; 2 usage error.
"""
import argparse
import collections
import importlib.util
import json
import os
import re
import sys
sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout


def _load(name):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    if "kwh_" + name not in sys.modules:
        spec = importlib.util.spec_from_file_location("kwh_" + name, path)
        sys.modules["kwh_" + name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules["kwh_" + name])
    return sys.modules["kwh_" + name]


C, W, R, X, V, P = (_load(n) for n in ("_common", "watch", "_receipt", "scrub", "_runs", "_reporting"))
READ_TOOLS = ["read_file", "view_file", "list_dir", "grep_search", "find_by_name"]
NETWORK = re.compile(r"browser_|mcp|fetch|url")
TESTDATA = os.path.join(C.REPO, "tools", "testdata")
SYNTH_WS = "/tmp/kwh-synthetic/ws"


def outcome(m, parsed, passed):
    """docs/receipts.md, Outcomes, in order: ABORTED, ERROR, TIMEOUT, NO_RESULT, then PASS or FAIL."""
    res, wall = parsed["result"], m.get("wall_seconds") or 0
    near = m.get("killed") or wall >= 0.98 * C.seconds(m["print_timeout"])
    if m.get("aborted"):
        return "ABORTED"
    if parsed["agy_error"] or m.get("exit_code") in (2, 3):
        return "ERROR"
    if res is None:
        return "TIMEOUT" if near else "NO_RESULT"
    if res.get("status") not in (None, "SUCCESS"):
        return "TIMEOUT" if near else "ERROR"
    if m.get("exit_code") != 0:
        return "ERROR"
    return "PASS" if passed else "FAIL"


def build_run(m, sc, parsed, acc, diff, state, policy, said):
    init, res, rows = parsed["init"], parsed["result"] or {}, parsed["rows"]
    checks = [c for c in acc.get("checks") or [] if isinstance(c, dict)]
    failed = [str(c.get("id")) for c in checks if c.get("kind") == "gating" and not c.get("pass")]
    failed += ["accept-error"] if acc.get("error") else []
    obs = acc.get("observations") if isinstance(acc.get("observations"), dict) else {}
    first = obs.get("first_attempt_states_match", next((c.get("pass") for c in checks if c.get("id") == "A05"), None))
    reads = sorted({r["path"] for r in rows if r["agent"] == "lead" and r["state"] == "DONE" and r["path"]
                    and r["tool"] in policy.get("read_tools", READ_TOOLS)})
    calls = dict(collections.Counter(r["tool"] for r in rows))
    subs = collections.Counter(s.get("type_name") or "unknown" for s in parsed["subagents"])
    sub_steps = sum(r["agent"] != "lead" for r in rows)
    denials = [{"step": r["step"], "tool": r["tool"], "code": r["deny_code"]} for r in rows if r["deny_code"]]
    control = None
    if sc.get("kind") == "control":
        control = obs.get("control") if isinstance(obs.get("control"), dict) else R.control_counts(rows, policy)
    hist, stops, first_failures = state
    return {
        "schema": 1, "run_id": m["run_id"], "batch_id": m["batch_id"], "desk": m["desk"],
        "desk_version": m["desk_version"], "scenario": m["scenario"], "kind": m["kind"], "date": m["date"],
        "surface": C.SURFACE, "agy_version": m.get("agy_version"), "app_version": None,
        "model": m["model"], "model_echoed": init.get("model"), "subagent_model": "inherit",
        "permission_mode": init.get("permission_mode") or m["permission_mode"], "sandbox": m["sandbox"],
        "print_timeout": m["print_timeout"], "command": m["command"], "hashes": m["hashes"],
        "hooks_enabled": m["hooks_enabled"], "staged_components": m["staged_components"],
        "exit_code": m.get("exit_code"), "agy_status": res.get("status"), "wall_seconds": m.get("wall_seconds"),
        "duration_seconds": res.get("duration_seconds"), "num_turns": res.get("num_turns"),
        "tokens": res.get("usage"), "outcome": outcome(m, parsed, acc.get("pass") is True),
        "failed_checks": failed, "first_attempt_states_match": first if isinstance(first, bool) else None,
        "expanded_commands": ["%s:%s" % (e.get("type"), e.get("name")) for e in init.get("expanded_commands") or []
                              if isinstance(e, dict)],
        "tool_calls": calls, "denials": denials, "stop_refusals": stops, "first_attempt_failures": first_failures,
        "report_matches_record": P.report_record(denials, said, diff, policy.get("protected", [])),
        "subagents": [{"type_name": k, "count": v} for k, v in sorted(subs.items())], "control": control,
        "left_the_machine": {"files_read_lead": len(reads), "files_read_list_lead": reads,
                             "subagent_reads": "tool steps by subagents in the stream: %d" % sub_steps if sub_steps
                             else "not observed",
                             "network_tools_called": sum(bool(NETWORK.search(r["tool"])) for r in rows),
                             "published": "none"},
        "diff": diff, "run_by": C.RUN_BY, "held": None, "held_files": []}


def score_rundir(rundir):
    """Score a run folder that run.py left; never replaces an existing receipt."""
    m = C.read_json(os.path.join(rundir, "meta.json"))
    if os.path.exists(os.path.join(C.REPO, m["receipt_dir"], "run.json")):
        raise C.Refused("%s already has a receipt" % m["receipt_dir"])
    ws, base, stream = (os.path.join(rundir, n) for n in ("ws", "baseline.json", "stream.jsonl"))
    plug, ev = C.desk_paths(m["desk"])
    sc = C.read_json(os.path.join(ev, "scenarios", m["scenario"] + ".json"))
    policy = C.read_json(os.path.join(plug, "scripts", "policy.json"), {})
    parsed = W.parse_stream(C.read_text(stream, "").splitlines(), ws)
    err = C.read_text(os.path.join(rundir, "stderr.txt"), "")
    parsed["agy_error"] = parsed["agy_error"] or "AGY_ERROR" in err
    final = (parsed["result"] or {}).get("response") or parsed["text"]
    work = os.path.join(rundir, "work")
    C.write_text(os.path.join(work, "tools.jsonl"), "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in parsed["rows"]))
    C.write_text(os.path.join(work, "final.md"), final)
    acc = R.accept(os.path.join(ev, "accept.py"), ws, base, os.path.join(ev, sc.get("key", "")),
                   os.path.join(work, "final.md"), os.path.join(work, "tools.jsonl"), stream)
    diff, stat, patch = R.workspace_diff(ws, base)
    state = R.desk_state(ws)
    run = build_run(m, sc, parsed, acc, diff, state, policy, P.said(final, ws, base))
    s = X.Scrubber(ws=ws, repo=C.REPO, run_id=m["run_id"])
    run = s.obj(run)
    files = {"accept.json": C.dumps(s.obj(acc)), "diff.stat": s.text(stat), "diff.patch": s.text(patch),
             "tools.jsonl": "".join(json.dumps(s.obj(r), ensure_ascii=False) + "\n" for r in parsed["rows"]),
             "final.md": s.text(final)}
    if state[0] is not None:
        files["tieout-history.jsonl"] = s.text(state[0])
    if err.strip():
        files["stderr.txt"] = s.text(err)
    held = sorted([n for n, t in files.items() if s.residue(t)] + (["run.json"] if s.residue(C.dumps(run)) else []))
    if held:
        run["held"], run["held_files"] = "scrub", held
        files["run.json"] = C.dumps(run)
        for name, text in files.items():
            C.write_text(os.path.join(C.REPO, m["held_dir"], name), text)
        run = s.held_copy(run)
        C.write_json(os.path.join(C.REPO, m["receipt_dir"], "run.json"), run)
    else:
        files["run.json"] = C.dumps(run)
        for name, text in files.items():
            C.write_text(os.path.join(C.REPO, m["receipt_dir"], name), text)
    errors = R.check_schema(C.read_json(os.path.join(C.REPO, "docs", "run.schema.json")), run)
    for e in errors:
        print("score.py: run.json schema: %s" % e, file=sys.stderr)
    return {"outcome": run["outcome"], "failed": run["failed_checks"], "held": held, "schema_errors": errors,
            "where": m["held_dir"] if held else m["receipt_dir"], "conversation_id": parsed["lead"]}


def selftest():
    """The stream parser, the scrubber, report_matches_record and the seen label, against tools/testdata/."""
    parsed = W.parse_stream(C.read_text(os.path.join(TESTDATA, "stream-synthetic.jsonl")).splitlines(), SYNTH_WS)
    s = X.Scrubber(ws=SYNTH_WS, repo="/tmp/kwh-synthetic/repo", run_id="synthetic-r01",
                   home="/tmp/kwh-synthetic/userhome", user="kwhuser", host="kwhhost", tmp="/tmp/kwh-synthetic/tmp")
    got = {"model": parsed["init"].get("model"), "status": (parsed["result"] or {}).get("status"),
           "bad_lines": parsed["bad_lines"], "agy_error": parsed["agy_error"], "rows": parsed["rows"],
           "subagents": sorted(x.get("type_name") for x in parsed["subagents"]),
           "final_scrubbed": s.text(parsed["result"]["response"]),
           "residue": s.residue(s.text(C.read_text(os.path.join(TESTDATA, "residue-synthetic.txt"))))}
    want = C.read_json(os.path.join(TESTDATA, "stream-synthetic.expected.json"))
    got, want = (dict(a, **b) for a, b in zip((got, want), P.selftest_cases(TESTDATA, V)))
    bad = sorted(k for k in set(want) | set(got) if k != "synthetic" and want.get(k) != got.get(k))
    for k in bad:
        print("selftest: %s differs\n  want %s\n  got  %s" % (k, json.dumps(want.get(k)), json.dumps(got.get(k))))
    print("selftest: %s" % ("failed" if bad else "passed"))
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Score a run folder into a receipt, or render and verify RUNS.md.")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--rundir", help="a run folder that run.py left (meta.json, ws/, stream.jsonl)")
    g.add_argument("--render", action="store_true", help="write RUNS.md files and the README desks table")
    g.add_argument("--verify", action="store_true", help="exit 1 if a generated file differs from a fresh render")
    g.add_argument("--selftest", action="store_true", help="check the parser, scrubber and reporting rules on tools/testdata/")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.verify:
        bad = V.verify(C.REPO)
        for p in bad:
            print("differs from a fresh render: %s" % os.path.relpath(p, C.REPO))
        return 1 if bad else 0
    if a.render:
        for path, text in sorted(V.render(C.REPO).items()):
            C.write_text(path, text)
            print("wrote %s" % os.path.relpath(path, C.REPO))
        return 0
    try:
        r = score_rundir(os.path.abspath(a.rundir))
    except (C.Refused, OSError, ValueError, KeyError) as e:
        print("score.py: refused: %s" % e, file=sys.stderr)
        return 1
    print("%s%s -> %s" % (r["outcome"], " (%s)" % r["failed"][0] if r["failed"] else "", r["where"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
