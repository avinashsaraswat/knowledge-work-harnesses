"""tools/run.py

Purpose: one headless run, which the author starts in his own terminal: stage
  a fresh workspace, run agy -p with the scenario prompt (docs/receipts.md, The command), then
  score it with score.py: accept.py outside the agent, scrub, receipt.
  --dry-run stages the workspace and prints the exact argv; agy never starts.
Reads: evals/<desk>/scenarios/<id>.json and its prompt; with --batch, the
  committed declaration; plugins/<desk>/.
Writes: $TMPDIR/kwh/<batch>/<run>/ (ws/, baseline.json, stream.jsonl,
  stderr.txt, meta.json); .runs/raw/<batch>/ (raw stream, run-to-conversation
  map); the receipt in evals/<desk>/receipts/<batch>/<run>/, or .runs/adhoc/.
Network: none in this script; the agy process it starts reaches its service.
Exit codes: 0 run scored, whatever its outcome, or dry run staged; 1 refused
  (no agy, bad model, run folder holds an unscored run); 2 usage error.
"""
import argparse
import importlib.util
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout


def _load(name):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    if "kwh_" + name not in sys.modules:
        spec = importlib.util.spec_from_file_location("kwh_" + name, path)
        sys.modules["kwh_" + name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules["kwh_" + name])
    return sys.modules["kwh_" + name]


C = _load("_common")
S = _load("stage")
Refused = C.Refused
GRACE = 300


def agy_version(agy):
    p = subprocess.run([agy, "--version"], capture_output=True, text=True, timeout=60)
    return C.version_of(p.stdout + p.stderr)


def run_folder(batch_id, run_id):
    """A fresh run folder; refuses when an earlier attempt started agy and was never scored."""
    base = os.path.join(tempfile.gettempdir(), "kwh", batch_id)
    for i in range(1, 100):
        d = os.path.join(base, run_id if i == 1 else "%s.%d" % (run_id, i))
        if os.path.exists(os.path.join(d, "meta.json")):
            raise Refused("%s holds a run that was never scored; run score.py --rundir on it first" % d)
        if not os.path.exists(d):
            return d
    raise Refused("too many staged copies of %s in %s" % (run_id, base))


def plan(desk, scenario, batch=None, run_id=None, model=None, timeout="20m"):
    """Everything about a run that is known before agy starts."""
    sc = S.load_scenario(desk, scenario)
    if batch:
        bdesk, _, decl = C.find_batch(batch)
        if bdesk != desk or scenario not in [s["id"] for s in decl["scenarios"]]:
            raise Refused("batch %s does not declare %s for %s" % (batch, scenario, desk))
        planned = [r for s in decl["scenarios"] if s["id"] == scenario for r in s["runs"]]
        run_id = run_id or planned[0]
        if run_id not in planned:
            raise Refused("%s is not a planned run of batch %s" % (run_id, batch))
        flags, model, kind = decl["flags"], decl["model"], "pilot" if decl["kind"] == "pilot" else None
        receipt = os.path.join("evals", desk, "receipts", batch, run_id)
        if os.path.exists(os.path.join(C.REPO, receipt, "run.json")):
            raise Refused("%s already has a receipt; receipts are never replaced" % run_id)
    else:
        if not model or not C.MODEL.match(model):
            raise Refused("an ad hoc run needs --model with one gemini- slug")
        batch, flags, kind = "adhoc-" + C.today(), C.agy_flags(model, timeout), None
        n = 1
        while os.path.exists(os.path.join(C.REPO, ".runs", "adhoc", batch, "%s-r%02d" % (scenario, n))):
            n += 1
        run_id = run_id or "%s-r%02d" % (scenario, n)
        receipt = os.path.join(".runs", "adhoc", batch, run_id)
    hashes = C.desk_hashes(desk)
    prompt_rel = os.path.join("evals", desk, sc["prompt"])
    with open(os.path.join(C.REPO, prompt_rel), encoding="utf-8") as f:
        prompt = f.read().rstrip("\n")
    shown = 'agy -p "$(cat %s)" %s' % (prompt_rel, " ".join(shlex.quote(x) for x in flags))
    return {"desk": desk, "desk_version": C.desk_version(desk), "scenario": scenario,
            "kind": kind or sc.get("kind", "acceptance"), "batch_id": batch, "run_id": run_id,
            "date": C.today(), "model": model, "flags": flags, "argv": ["agy", "-p", prompt] + flags,
            "print_timeout": flags[flags.index("--print-timeout") + 1],
            "permission_mode": flags[flags.index("--mode") + 1], "sandbox": "--sandbox" in flags,
            "command": shown, "receipt_dir": receipt, "held_dir": os.path.join(".runs", "held", batch, run_id),
            "hashes": {"plugin_tree": hashes["plugin_tree"], "fixture_tree": hashes["fixture_tree"],
                       "accept": hashes["accept"], "key": hashes["keys"].get(sc.get("key")),
                       "prompt": hashes["prompts"].get(sc.get("prompt"))}}


def run(desk, scenario, batch=None, run_id=None, model=None, timeout="20m", watch=False,
        dry_run=False, version=None):
    m = plan(desk, scenario, batch, run_id, model, timeout)
    agy = None if dry_run else shutil.which("agy")
    if not dry_run and not agy:
        raise Refused("agy is not on PATH")
    rundir = tempfile.mkdtemp(prefix="kwh-dry-") if dry_run else run_folder(m["batch_id"], m["run_id"])
    staged = S.stage(desk, scenario, rundir)
    m.update(hooks_enabled=staged["hooks_enabled"], staged_components=staged["staged_components"])
    if dry_run:
        print("Staged: %s" % staged["ws"])
        print("cwd: %s" % staged["ws"])
        print("argv: %s" % json.dumps(m["argv"], ensure_ascii=False))
        prompt_abs = os.path.join(C.REPO, "evals", desk, S.load_scenario(desk, scenario)["prompt"])  # terminal only
        typed = 'agy -p "$(cat %s)" %s' % (shlex.quote(prompt_abs), " ".join(shlex.quote(x) for x in m["flags"]))
        print("as typed: cd %s && %s" % (shlex.quote(staged["ws"]), typed))
        print("Receipt would go to %s. agy was not started." % m["receipt_dir"])
        return None
    m["agy_version"] = version or agy_version(agy)
    m.update(exit_code=None, wall_seconds=None, aborted=False, killed=False)
    C.write_json(os.path.join(rundir, "meta.json"), m)
    watcher = _load("watch").Watcher(staged["ws"]) if watch else None
    start, state = time.time(), {}
    with open(os.path.join(rundir, "stream.jsonl"), "wb") as out, \
            open(os.path.join(rundir, "stderr.txt"), "wb") as err:
        proc = subprocess.Popen([agy] + m["argv"][1:], cwd=staged["ws"], stderr=err,
                                stdout=subprocess.PIPE if watch else out)

        def kill():
            state["killed"] = True
            proc.kill()
        timer = threading.Timer(C.seconds(m["print_timeout"]) + GRACE, kill)
        timer.start()
        try:
            if watch:
                for line in iter(proc.stdout.readline, b""):
                    out.write(line)
                    shown = watcher.feed(line.decode("utf-8", "replace"))
                    if shown:
                        print(shown, flush=True)
            proc.wait()
        except KeyboardInterrupt:
            state["aborted"] = True
            proc.terminate()
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        finally:
            timer.cancel()
    m.update(exit_code=proc.returncode, wall_seconds=round(time.time() - start, 1),
             aborted=bool(state.get("aborted")), killed=bool(state.get("killed")))
    C.write_json(os.path.join(rundir, "meta.json"), m)
    if watcher:
        print(watcher.summary(), flush=True)
    result = _load("score").score_rundir(rundir)
    _keep_raw(m, rundir, result)
    print("%s: %s%s -> %s" % (m["run_id"], result["outcome"],
                              " (%s)" % result["failed"][0] if result["failed"] else "", result["where"]))
    return result


def _keep_raw(m, rundir, result):
    raw = os.path.join(C.REPO, ".runs", "raw", m["batch_id"])
    os.makedirs(os.path.join(raw, m["run_id"]), exist_ok=True)
    for name in ("stream.jsonl", "stderr.txt", "meta.json"):
        if os.path.exists(os.path.join(rundir, name)):
            shutil.copyfile(os.path.join(rundir, name), os.path.join(raw, m["run_id"], name))
    conv_map = C.read_json(os.path.join(raw, "conversations.json"), {})
    conv_map[m["run_id"]] = {"conversation_id": result.get("conversation_id"), "rundir": rundir}
    C.write_json(os.path.join(raw, "conversations.json"), conv_map)


def main(argv=None):
    ap = argparse.ArgumentParser(description="One ad hoc headless run of a desk scenario, scored into "
                                 ".runs/adhoc/. Declared batches run through run_batch.py.")
    ap.add_argument("desk")
    ap.add_argument("--scenario", required=True)
    ap.add_argument("--model", default="gemini-4-argon-high", help="one gemini- slug")
    ap.add_argument("--print-timeout", default="20m")
    ap.add_argument("--watch", action="store_true", help="also print one line per tool step")
    ap.add_argument("--dry-run", action="store_true", help="stage and print the argv; never start agy")
    a = ap.parse_args(argv)
    try:
        C.seconds(a.print_timeout)
        run(a.desk, a.scenario, None, None, a.model, a.print_timeout, a.watch, a.dry_run)
    except (Refused, RuntimeError, OSError, KeyError, ValueError, subprocess.SubprocessError) as e:
        print("run.py: refused: %s" % e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
