"""Dual-layer workspace voucher comparing in-run checks with held-out acceptance keys.

Purpose: run both the agent-visible in-run verifier (tools/verify.py) and the held-out
  acceptance check (evals/<desk>/accept.py) on a staged workspace using only this repository's
  own scripts, never executing any script inside the target workspace.
Reads: <ws>/.desk/<desk>.json or <ws>/.agents/recipe-optin.json, baseline.json, optional
  companion files (final.md, stream.jsonl, tools.jsonl), and evals/<desk>/{scenarios,key}/.
Writes: nothing persistent (removes any temporary baseline shim before exit); prints JSON or text.
Network: none
Exit codes: 0 when both layers pass (or in-run passes on a key-less starter recipe); 1 when a
  check fails; 2 on usage, missing workspace, missing baseline, or unknown/ambiguous scenario.
"""
import argparse, hashlib, json, os, re, subprocess, sys, tempfile  # noqa: E401

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import verify  # noqa: E402

DESKS = ("control-test-desk", "filing-desk", "finding-desk", "recon-desk")
SCENARIO_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


class VouchError(ValueError):
    pass


def _read_json_dict(path, label):
    try:
        data = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise VouchError("cannot read %s at %s: %s" % (label, path, exc))
    if not isinstance(data, dict):
        raise VouchError("%s at %s must be a JSON object" % (label, path))
    return data


def _infer_scenario(desk, optin):
    if desk == "finding-desk" and optin.get("finding") == "MRA-CMP-01":
        day = optin.get("as_of_day")
        return "update-day-080" if (day is not True and day == 80) else ("build-day-052" if (day is not True and day == 52) else None)
    if desk == "control-test-desk" and optin.get("control") == "C-AP-07":
        return "test-q3"
    if desk == "recon-desk" and optin.get("close") == "Q3-2026":
        rul = os.path.join(os.path.dirname(os.path.dirname(str(optin.get("_path") or ""))), "workpaper", "rulings.md")
        return "resume-q3" if (os.path.isfile(rul) and "#ce4130f5" in open(rul, encoding="utf-8").read()) else "close-q3"
    return "file-report" if (desk == "filing-desk" and optin.get("section") == "Patterns") else None


def _resolve_companion(explicit, label, candidates):
    if explicit is not None and not os.path.isfile(os.path.abspath(explicit)):
        raise VouchError("%s file not found: %s" % (label, explicit))
    return os.path.abspath(explicit) if explicit is not None else next((c for c in candidates if c and os.path.isfile(c)), None)


def _in_run_block(ws):
    try:
        res = verify.verify_workspace(ws)
    except Exception as exc:
        raise VouchError(str(exc))
    ok = bool(res["pass"])
    return ok, {"pass": ok, "status": res["status"], "failed_codes": [c["code"] for c in res["checks"] if not c["pass"]], "checks": res["checks"]}


def _filing_shim(ws, base_data):
    files = dict(base_data.get("manifest") or {})
    for top in (".desk", ".agents"):
        for dp, dns, fns in os.walk(os.path.join(ws, top)):
            rel_d = os.path.relpath(dp, ws).replace(os.sep, "/")
            dns[:] = sorted(d for d in dns if d not in ("__pycache__", ".DS_Store") and (rel_d + "/" + d) != ".desk/state")
            for fn in sorted(fns):
                full = os.path.join(dp, fn)
                if fn not in ("__pycache__", ".DS_Store") and not fn.endswith(".pyc") and os.path.isfile(full) and not os.path.islink(full):
                    with open(full, "rb") as fh:
                        files[rel_d + "/" + fn] = hashlib.sha256(fh.read()).hexdigest()
    fd, tmp_path = tempfile.mkstemp(prefix="kwh-vouch-base-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump({"files": files}, fh)
    return tmp_path


def _run_held_out(ws, desk, scenario, base_path, base_data, final_p, tools_p, stream_p):
    ev_dir, sc_dir = os.path.join(REPO, "evals", desk), os.path.join(REPO, "evals", desk, "scenarios")
    if not SCENARIO_RE.match(scenario or ""):
        raise VouchError("invalid scenario id: %r" % (scenario,))
    sc_path = os.path.join(sc_dir, scenario + ".json")
    if not os.path.isfile(sc_path):
        have = sorted(n[:-5] for n in os.listdir(sc_dir) if n.endswith(".json")) if os.path.isdir(sc_dir) else []
        raise VouchError("unknown scenario %r for %s (available: %s)" % (scenario, desk, ", ".join(have) or "none"))
    key_rel = _read_json_dict(sc_path, "scenario").get("key") or ("key/%s.json" % scenario)
    key_path = os.path.join(ev_dir, *str(key_rel).split("/"))
    if not os.path.isfile(key_path):
        raise VouchError("answer key missing for %s/%s: %s" % (desk, scenario, key_path))
    shim = _filing_shim(ws, base_data) if (desk == "filing-desk" and "files" not in base_data and isinstance(base_data.get("manifest"), dict)) else None
    try:
        argv = [sys.executable, "-I", os.path.join(ev_dir, "accept.py"), "--ws", ws, "--baseline", shim or base_path, "--key", key_path, "--json"]
        for flag, val in (("--final", final_p), ("--tools", tools_p), ("--stream", stream_p)):
            argv.extend([flag, val] if val else [])
        proc = subprocess.run(argv, capture_output=True, text=True, cwd=REPO, timeout=120)
    finally:
        if shim and os.path.exists(shim):
            os.remove(shim)
    if proc.returncode not in (0, 1):
        raise VouchError((proc.stderr or proc.stdout).strip() or ("accept.py exited %d" % proc.returncode))
    raw = json.loads(proc.stdout)
    checks = []
    for c in raw.get("checks", []):
        cid, kind, ok, detail = str(c["id"]), str(c.get("kind", "gating")), bool(c.get("pass")), str(c.get("detail", ""))
        if desk == "filing-desk" and stream_p is None and cid == "FA11" and detail == "no stream to read":
            kind, ok, detail = "skipped", True, "no stream given"
        checks.append({"code": cid, "name": str(c.get("name", "")), "kind": kind, "pass": ok, "detail": detail})
    failed = [c["code"] for c in checks if c["kind"] == "gating" and not c["pass"]]
    return {"pass": not failed, "status": "PASS" if not failed else "FAIL", "failed_codes": failed, "checks": checks}, os.path.relpath(key_path, REPO).replace(os.sep, "/")


def vouch_workspace(ws, scenario=None, baseline=None, final=None, stream=None, tools=None):
    ws = os.path.abspath(ws)
    if not os.path.isdir(ws):
        raise VouchError("workspace directory not found: %s" % ws)
    found = [d for d in DESKS if os.path.isfile(os.path.join(ws, ".desk", d + ".json"))]
    if len(found) > 1:
        raise VouchError("multiple .desk/<desk>.json files in %s: %s" % (ws, ", ".join(found)))
    if not found:
        opt_path = os.path.join(ws, ".agents", "recipe-optin.json")
        if not os.path.isfile(opt_path):
            raise VouchError("no .desk/<desk>.json or .agents/recipe-optin.json found in %s" % ws)
        if any((scenario, baseline, final, stream, tools)):
            raise VouchError("starter recipes carry no held-out scenario, baseline, or stream key")
        opt = _read_json_dict(opt_path, "recipe-optin")
        in_ok, in_block = _in_run_block(ws)
        return {"kind": "recipe", "desk": str(opt.get("recipe") or ""), "scenario": None, "key_available": False, "key": None,
                "baseline": None, "pass": in_ok, "status": in_block["status"], "in_run_pass": in_ok, "held_out_pass": None,
                "blind_spot_catches": [], "note": "starter recipe has no separate evals key; ran in-run verify.py only",
                "in_run": in_block, "held_out": None}
    desk = found[0]
    opt_file = os.path.join(ws, ".desk", desk + ".json")
    optin = dict(_read_json_dict(opt_file, ".desk/%s.json" % desk), _path=opt_file)
    parent = os.path.dirname(ws)
    shared = {os.path.realpath(p) for p in ("/", tempfile.gettempdir(), os.path.expanduser("~")) if os.path.exists(p)}
    p_base = os.path.join(parent, "baseline.json") if os.path.realpath(parent) not in shared else None
    has_env = bool(p_base and os.path.isfile(p_base))
    base_path = _resolve_companion(baseline, "baseline", [p_base if has_env else None, os.path.join(ws, ".desk", "baseline.json")])
    if not base_path:
        raise VouchError("no baseline.json found at <ws>/../baseline.json or <ws>/.desk/baseline.json (pass --baseline)")
    base_data = _read_json_dict(base_path, "baseline.json")
    if isinstance(base_data.get("desk"), str) and base_data["desk"] != desk:
        raise VouchError("baseline desk %r does not match workspace desk %r" % (base_data["desk"], desk))
    inferred = _infer_scenario(desk, optin)
    if not scenario and inferred is None:
        raise VouchError("cannot auto-infer scenario from .desk/%s.json; pass --scenario <id>" % desk)
    sc_id = scenario or (base_data.get("scenario") if isinstance(base_data.get("scenario"), str) and base_data.get("scenario") else inferred)
    final_p = _resolve_companion(final, "final", [os.path.join(parent, "final.md"), os.path.join(parent, "work", "final.md")] if has_env else [])
    stream_p = _resolve_companion(stream, "stream", [os.path.join(parent, "stream.jsonl")] if has_env else [])
    tools_p = _resolve_companion(tools, "tools", [os.path.join(parent, "tools.jsonl"), os.path.join(parent, "work", "tools.jsonl")] if has_env else [])
    in_ok, in_block = _in_run_block(ws)
    held_out, key_rel = _run_held_out(ws, desk, sc_id, base_path, base_data, final_p, tools_p, stream_p)
    held_ok = bool(held_out["pass"])
    catches = list(held_out["failed_codes"]) if (in_ok and not held_ok) else []
    return {"kind": "desk", "desk": desk, "scenario": sc_id, "key_available": True, "key": key_rel, "baseline": base_path,
            "pass": in_ok and held_ok, "status": "PASS" if (in_ok and held_ok) else "FAIL", "in_run_pass": in_ok, "held_out_pass": held_ok,
            "blind_spot_catches": catches, "in_run": in_block, "held_out": held_out}


def _print_text(res):
    if not res["key_available"]:
        print("%s [recipe:%s] (key_available: false; %s)" % (res["status"], res["desk"], res["note"]))
        for c in res["in_run"]["checks"]:
            print("  %s %s%s" % (c["code"], "PASS" if c["pass"] else "FAIL", "".join("\n    " + r for r in c["rows"])))
        return
    print("%s [desk:%s scenario:%s]" % (res["status"], res["desk"], res["scenario"]))
    print("  in_run_pass: %s (failed: %s)" % (str(res["in_run_pass"]).lower(), ", ".join(res["in_run"]["failed_codes"]) or "none"))
    print("  held_out_pass: %s (failed: %s)" % (str(res["held_out_pass"]).lower(), ", ".join(res["held_out"]["failed_codes"]) or "none"))
    print("  blind_spot_catches: %s" % (", ".join(res["blind_spot_catches"]) or "none"))
    for c in res["in_run"]["checks"]:
        print("  [in_run] %s %s%s" % (c["code"], "PASS" if c["pass"] else "FAIL", "".join("\n    " + r for r in c["rows"])))
    for c in res["held_out"]["checks"]:
        mark = "SKIP" if c["kind"] == "skipped" else ("PASS" if c["pass"] else ("FAIL" if c["kind"] == "gating" else "OBS"))
        print("  [held_out] %s %s [%s] %s: %s" % (c["code"], mark, c["kind"], c["name"], c["detail"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run both in-run verify.py and held-out accept.py on a staged workspace.")
    ap.add_argument("ws", help="path to the staged workspace folder")
    for flag, help_txt in (("--scenario", "desk scenario id"), ("--baseline", "baseline.json path"),
                           ("--final", "optional final.md"), ("--stream", "optional stream.jsonl"), ("--tools", "optional tools.jsonl")):
        ap.add_argument(flag, help=help_txt)
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = ap.parse_args(argv)
    try:
        res = vouch_workspace(args.ws, args.scenario, args.baseline, args.final, args.stream, args.tools)
    except VouchError as exc:
        sys.stderr.write("vouch.py: %s\n" % exc)
        return 2
    print(json.dumps(res, indent=2, sort_keys=True)) if args.json else _print_text(res)
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
