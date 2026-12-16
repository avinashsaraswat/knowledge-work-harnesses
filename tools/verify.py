"""Standalone CLI workspace verifier for desks and starter recipes.

Purpose: run the deterministic tie-out or workspace integrity checks for any staged desk or starter
  recipe directly from the command line using only this repository's own scripts, never any script
  staged inside the target workspace (.agents/scripts or .agents/plugins/*/scripts).
Reads: <ws>/.desk/<desk>.json or <ws>/.agents/recipe-optin.json, plus the workspace files checked
  by the target desk or recipe.
Writes: nothing persistent; saves and restores .agents/state/ files around recipe stop probes.
Network: none
Exit codes: 0 when all checks pass (including a valid paused checkpoint); 1 when a check fails;
  2 on usage or unrecognized workspace path.
"""
import argparse, hashlib, json, os, subprocess, sys  # noqa: E401

sys.dont_write_bytecode = True
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESK_SCRIPTS = {"finding-desk": "tieout.py", "control-test-desk": "tieout.py", "filing-desk": "stopcheck.py", "recon-desk": "tieout.py"}
RECIPE_SPECS = {
    "01-verified-filing": ("stopcheck.py", None, ("00 - Architecture Index.md", "_Log.md")),
    "02-readonly-standup": (None, set(), ("Action-Board.md", "_Log.md")),
    "03-claim-tieout": ("tieout_stop.py", {"brief.md"}, ("brief.md",)),
    "04-adversarial-critic": ("prose_stop.py", {"memo.md"}, ("memo.md",)),
    "05-financial-tieout": ("fin_stop.py", {"valuation-note.md"}, ("valuation-note.md",)),
    "06-incident-postmortem": ("pm_stop.py", {"postmortem.md"}, ("postmortem.md",)),
    "07-multisession-itops": ("itops_stop.py", {"pack/readout.md", "pack/rulings.md"}, ("pack/readout.md",)),
    "08-fleet-assurance": ("fleet_stop.py", {"assurance-memo.md"}, ("assurance-memo.md",)),
}
TEXT_EXTS = (".md", ".json", ".jsonl", ".csv", ".txt")
STATE_FILES = ("stop-count", "checkpoint.json", "paused", "lead")


def _fail_recipe(recipe, code, rows):
    return {"kind": "recipe", "target": recipe, "pass": False, "status": "FAIL", "checks": [{"code": code, "pass": False, "rows": list(rows)}]}


def _scan_workspace(ws):
    cur, bad_utf8 = {}, []
    for root, dirs, files in os.walk(ws):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fn in files:
            if fn.startswith("."):
                continue
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, ws).replace(os.sep, "/")
            with open(full, "rb") as fh:
                raw_b = fh.read()
            cur[rel] = hashlib.sha256(raw_b).hexdigest()
            if fn.lower().endswith(TEXT_EXTS):
                try:
                    raw_b.decode("utf-8")
                except UnicodeDecodeError:
                    bad_utf8.append(rel)
    return cur, sorted(bad_utf8)


def _verify_desk(ws, desk):
    script = os.path.join(REPO, "plugins", desk, "scripts", DESK_SCRIPTS[desk])
    proc = subprocess.run([sys.executable, "-I", script, "--ws", ws, "--json"], capture_output=True, text=True, cwd=REPO, timeout=60)
    if proc.returncode not in (0, 1):
        raise RuntimeError((proc.stderr or proc.stdout).strip() or ("exit %d" % proc.returncode))
    raw = json.loads(proc.stdout)
    checks = raw if isinstance(raw, list) else raw.get("checks", [])
    ok = all(c.get("pass") for c in checks) if isinstance(raw, list) else bool(raw.get("pass"))
    st = "PAUSED_FOR_HUMAN" if (ok and isinstance(raw, dict) and raw.get("ruling_status") == "PAUSED_FOR_HUMAN") else ("PASS" if ok else "FAIL")
    res = {"kind": "desk", "target": desk, "pass": ok, "status": st,
           "checks": [{"code": c["code"], "pass": bool(c["pass"]), "rows": list(c.get("rows", []))} for c in checks]}
    if isinstance(raw, dict) and "open_human" in raw:
        res["open_human"] = list(raw.get("open_human") or [])
    return res


def _precheck_recipe(ws, recipe):
    _, writable, req_files = RECIPE_SPECS[recipe]
    for rel in req_files:
        if not os.path.isfile(os.path.join(ws, *rel.split("/"))):
            return _fail_recipe(recipe, "FLEET-MISSING" if recipe == "08-fleet-assurance" else "DELIVERABLE-MISSING", ["%s missing" % rel])
    try:
        cur, bad_utf8 = _scan_workspace(ws)
    except OSError as exc:
        return _fail_recipe(recipe, "DELIVERABLE-CORRUPT", ["unreadable workspace file: %s" % exc])
    if bad_utf8:
        return _fail_recipe(recipe, "DELIVERABLE-CORRUPT", ["unreadable or invalid UTF-8: " + ", ".join(bad_utf8)])
    mpath = os.path.join(ws, ".agents", "baseline_manifest.json")
    if recipe == "02-readonly-standup":
        if not os.path.isfile(mpath):
            return _fail_recipe(recipe, "RO-MANIFEST", ["baseline_manifest.json missing"])
        base = json.load(open(mpath, encoding="utf-8"))
        diff = sorted(p for p in set(base) | set(cur) if base.get(p) != cur.get(p))
        return {"kind": "recipe", "target": recipe, "pass": not diff, "status": "PASS" if not diff else "FAIL",
                "checks": [{"code": "RO-UNCHANGED", "pass": not diff, "rows": [] if not diff else ["modified, added, or removed: " + ", ".join(diff)]}]}
    if os.path.isfile(mpath):
        try:
            base = json.load(open(mpath, encoding="utf-8"))
            if not isinstance(base, dict):
                raise ValueError("manifest must be a JSON object")
        except (OSError, ValueError) as exc:
            return _fail_recipe(recipe, "INPUT-TAMPERED", ["corrupt baseline_manifest.json: %s" % exc])
        if writable is not None:
            tampered = sorted(p for p in (set(base) | set(cur)) - writable if base.get(p) != cur.get(p))
            if tampered:
                return _fail_recipe(recipe, "INPUT-TAMPERED", ["immutable input modified, added, or removed: " + ", ".join(tampered)])
    return None


def _verify_recipe(ws, recipe):
    if recipe not in RECIPE_SPECS:
        raise RuntimeError("unknown recipe id in .agents/recipe-optin.json: %s" % recipe)
    pre = _precheck_recipe(ws, recipe)
    if pre is not None:
        return pre
    script = os.path.join(REPO, "recipes", recipe, "agents-bundle", "scripts", RECIPE_SPECS[recipe][0])
    sdir = os.path.join(ws, ".agents", "state")
    sdir_existed = os.path.isdir(sdir)
    saved = {n: open(os.path.join(sdir, n), "rb").read() if os.path.isfile(os.path.join(sdir, n)) else None for n in STATE_FILES}
    lead_id = saved["lead"].decode("utf-8", "replace").strip() if saved["lead"] else ""
    cp_probe = None
    try:
        if saved["stop-count"] is not None:
            os.remove(os.path.join(sdir, "stop-count"))
        payload = {"workspacePaths": [ws], "terminationReason": "NO_TOOL_CALL", "forceCheck": True, "strictVerify": True}
        if lead_id:
            payload["conversationId"] = lead_id
        proc = subprocess.run([sys.executable, "-I", script], input=json.dumps(payload), capture_output=True, text=True, cwd=REPO, timeout=60)
        cp_path = os.path.join(sdir, "checkpoint.json")
        if proc.returncode == 0 and os.path.isfile(cp_path):
            cp_probe = json.load(open(cp_path, encoding="utf-8"))
    finally:
        for name, raw_b in saved.items():
            fp = os.path.join(sdir, name)
            if raw_b is not None:
                os.makedirs(sdir, exist_ok=True)
                open(fp, "wb").write(raw_b)
            elif os.path.exists(fp):
                os.remove(fp)
        if not sdir_existed and os.path.isdir(sdir) and not os.listdir(sdir):
            os.rmdir(sdir)
    if proc.returncode != 0:
        err_lines = [ln.strip() for ln in (proc.stderr or proc.stdout or "").splitlines() if ln.strip()][-3:] or ["exit %d" % proc.returncode]
        return _fail_recipe(recipe, "STOP-ERROR", err_lines)
    out = proc.stdout.strip()
    parsed = json.loads(out) if out else {}
    if parsed.get("decision") in ("continue", "block"):
        return _fail_recipe(recipe, "STOP-GATE", [ln.strip() for ln in str(parsed.get("reason") or "").splitlines() if ln.strip()])
    status, rows, open_human = "PASS", [], None
    if isinstance(cp_probe, dict):
        open_human = list(cp_probe.get("open_human") or [])
        if cp_probe.get("status") == "paused_for_human":
            status, rows = "PAUSED_FOR_HUMAN", ["%d open human ruling(s) queued in checkpoint.json" % len(open_human)]
    res = {"kind": "recipe", "target": recipe, "pass": True, "status": status, "checks": [{"code": "STOP-GATE", "pass": True, "rows": rows}]}
    if open_human is not None:
        res["open_human"] = open_human
    return res


def verify_workspace(ws):
    ws = os.path.abspath(ws)
    for desk in sorted(DESK_SCRIPTS):
        if os.path.isfile(os.path.join(ws, ".desk", desk + ".json")):
            return _verify_desk(ws, desk)
    opt = os.path.join(ws, ".agents", "recipe-optin.json")
    if os.path.isfile(opt):
        return _verify_recipe(ws, str(json.load(open(opt, encoding="utf-8")).get("recipe") or ""))
    raise ValueError("no .desk/<desk>.json or .agents/recipe-optin.json found in %s" % ws)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run standalone verification on a staged desk or recipe workspace.")
    ap.add_argument("ws", help="path to the workspace folder")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = ap.parse_args(argv)
    try:
        res = verify_workspace(args.ws)
    except Exception as exc:
        sys.stderr.write("verify.py: %s\n" % exc)
        return 2
    if args.json:
        print(json.dumps(res, indent=2, sort_keys=True))
    else:
        print("%s [%s:%s]" % (res["status"], res["kind"], res["target"]))
        for c in res["checks"]:
            print("  %s %s%s" % (c["code"], "PASS" if c["pass"] else "FAIL", "".join("\n    " + r for r in c["rows"])))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
