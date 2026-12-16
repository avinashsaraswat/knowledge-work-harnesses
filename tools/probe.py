"""Behaviour probes for this build of agy (docs/receipts.md, Probes; docs/compatibility.md). A person runs this; no agent does.

Purpose: stage kwh-probe (or a desk, for P16) in throwaway workspaces, run agy headless on each,
  and decide every probe from the stream, the hook log and the workspace.
Reads: tools/probe/probes.json, tools/probe/kwh-probe/**, tools/probe/census_hook.py;
  for P16, plugins/<desk>/**, evals/<desk>/{scenarios,fixture,prompts} (never key/), tools/stage.py.
Writes: workspaces under $TMPDIR/kwh-probe/<agy-version>/ (or --root);
  results to .runs/probes/<agy-version>/Pnn.json and env.json (gitignored; never committed).
Network: none in this script. The agy processes it starts use the network the way agy does.
Exit codes: 0 finished (verdicts are in the result files), 1 setup error, 2 usage.
Usage: python3 -I tools/probe.py --all [--dry-run] | P04 P05 ... | P12 [--collect] | P11 --url URL
  --judge re-reads finished arms without starting agy. --agy-arg passes one extra flag through.
"""
import argparse
import json
import os
import platform
import re
import sys
import tempfile
import time

sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "probe"))

import probe_census as C  # noqa: E402
import probe_exec as X  # noqa: E402
import probe_judge3 as V  # noqa: E402
import probe_stage as G  # noqa: E402
import probe_stream as S  # noqa: E402

REPO = os.path.dirname(HERE)
DEFAULT_ROOT = os.path.join(tempfile.gettempdir(), "kwh-probe")


def parse(argv):
    ap = argparse.ArgumentParser(description="Run the behaviour probes against your agy build. Each probe starts one or more "
                                 "headless agy runs on your account; --dry-run prints them first.")
    ap.add_argument("probes", nargs="*", help="probe ids such as P04; default with --all: every automatic probe")
    ap.add_argument("--all", action="store_true", help="every automatic probe, in the order in tools/probe/probes.json")
    ap.add_argument("--dry-run", action="store_true", help="stage workspaces and print the commands; start no agy")
    ap.add_argument("--judge", action="store_true", help="re-decide finished arms without starting agy")
    ap.add_argument("--collect", action="store_true", help="P12: decide from the App session's hook log")
    ap.add_argument("--model", help="model slug (default from probes.json)")
    ap.add_argument("--agy", default="agy", help="agy executable")
    ap.add_argument("--agy-version", help="label for the results folder (needed with --judge, optional otherwise)")
    ap.add_argument("--agy-arg", action="append", default=[], help="one extra agy flag, written --agy-arg=--flag; repeatable; recorded")
    ap.add_argument("--log-output", choices=["none", "braces"], default="none", help="what no-opinion hooks print")
    ap.add_argument("--root", default=DEFAULT_ROOT, help="staging root (default $TMPDIR/kwh-probe)")
    ap.add_argument("--url", help="P11: the GitHub URL to install from")
    ap.add_argument("--expect-name", help="P11: plugin name expected after install (default: last URL segment)")
    ap.add_argument("--scenario", action="append", default=[], help="P16: desk:scenario-id, repeatable")
    args = ap.parse_args(argv)
    if not args.probes and not args.all:
        ap.error("name probes or pass --all")
    return args


def arm_specs(pid, spec, probes, args):
    """(folder probe id, {arm: spec}) for one probe."""
    if spec["kind"] == "reuse":
        return spec["reuse"], probes["probes"][spec["reuse"]]["arms"]
    if spec["kind"] == "census":
        return pid, {d: {"desk": d, "print_timeout": spec.get("print_timeout", "20m")} for d in spec["desks"]}
    if spec["kind"] == "after-public":
        return pid, {"a": {"check_interference": False}}
    return pid, spec["arms"]


def stage_and_run(pid, kind, arm_id, arm, arm_dir, probes, ctx, args):
    """Stage one arm and, unless dry-run or manual, start agy on it. Returns a skip reason or None."""
    if kind == "after-public":
        G.fresh(arm_dir)
        home = os.path.join(arm_dir, "home")
        os.makedirs(home)
        argv = [ctx["agy"], "plugin", "install", args.url]
        X.show(argv, arm_dir, ctx["scrub"])
        if not ctx["dry_run"]:
            X.run(argv, arm_dir, arm_dir, 600, ctx["scrub"], env=dict(os.environ, HOME=home))
        return None
    if kind == "census":
        wanted = dict(s.split(":", 1) for s in args.scenario if ":" in s).get(arm["desk"])
        ws, prompt, _sc = C.stage_desk(arm_dir, REPO, arm["desk"], ctx["log_output"], wanted)
        if ws is None:
            return prompt
    else:
        ws, prompt = G.stage_arm(arm_dir, probes, arm, ctx["log_output"])
    if kind == "manual":
        print("  P12 is manual. Open this folder in the Antigravity app, start a conversation, and send:")
        print("    %s\n  folder: %s" % (prompt, ctx["scrub"](ws)))
        root = "" if ctx["default_root"] else " --root %s" % os.path.dirname(ctx["stage_root"])
        print("  Then run: python3 -I tools/probe.py P12 --collect --agy-version %s%s" % (ctx["version"], root))
        return None
    argv = X.headless(ctx, prompt, arm.get("print_timeout", "4m"))
    X.show(argv, ws, ctx["scrub"])
    if not ctx["dry_run"]:
        X.run(argv, ws, arm_dir, X.seconds(arm.get("print_timeout", "4m")) + 120, ctx["scrub"])
        time.sleep(float(arm.get("settle_seconds", 0)))
    return None


def do_probe(pid, probes, ctx, args):
    spec = probes["probes"][pid]
    src, arms = arm_specs(pid, spec, probes, args)
    pdir = os.path.join(ctx["stage_root"], src)
    print("%s  %s" % (pid, spec["question"]))
    if spec["kind"] == "after-public" and not (args.url or args.judge):
        print("  skipped: P11 needs --url, and runs only after the repo is public")
        return None
    skipped = {}
    for arm_id, arm in arms.items():
        arm_dir = os.path.join(pdir, arm_id)
        reuse_ok = spec["kind"] == "reuse" and (ctx["dry_run"] or os.path.exists(os.path.join(arm_dir, "exit.json")))
        if reuse_ok:
            print("  decided from the %s run (%s), which it starts only if that run is missing" % (src, arm_id))
        elif not (args.judge or args.collect):
            reason = stage_and_run(pid, spec["kind"], arm_id, arm, arm_dir, probes, ctx, args)
            if reason:
                skipped[arm_id] = ctx["scrub"](reason)[:200]
                print("  %s: skipped, %s" % (arm_id, skipped[arm_id]))
    for name in spec.get("validate", []):
        if not (args.judge or ctx["dry_run"]):
            dest = G.stage_validate(os.path.join(pdir, "validate-" + name, "kwh-probe"), name == "enabled")
            X.validate(ctx, dest, os.path.join(pdir, "validate-%s.json" % name))
        elif ctx["dry_run"]:
            X.show([ctx["agy"], "plugin", "validate", "<copy-%s>" % name, "--strict", "--json"], pdir, ctx["scrub"])
    if ctx["dry_run"] or (spec["kind"] == "manual" and not (args.collect or args.judge)):
        return None
    loaded = {a: ({"skipped": skipped[a]} if a in skipped else S.load_arm(os.path.join(pdir, a))) for a in arms}
    if spec["kind"] == "reuse" and not all(a.get("ran") for a in loaded.values()):
        return write_result(pid, spec, ctx, {"verdict": "PENDING", "outcome": "run %s first" % src, "answers": {}})
    ctx["probe_dir"] = pdir
    return write_result(pid, spec, ctx, V.judge(pid, spec, arms, loaded, ctx))


def write_result(pid, spec, ctx, res):
    body = {"schema": 1, "probe": pid, "question": spec["question"], "agy_version": ctx["version"],
            "model": ctx["model"], "log_output": ctx["log_output"], "agy_args": ctx["agy_args"],
            "date": time.strftime("%Y-%m-%d"), "verdict": res["verdict"], "outcome": res["outcome"],
            "answers": res.get("answers", {}), "arms": res.get("arms", []), "asserts": spec.get("asserts", []),
            "if_not": spec.get("if_not", ""), "evidence": os.path.join(ctx["stage_root"], spec.get("reuse", pid))}
    os.makedirs(ctx["results"], exist_ok=True)
    with open(os.path.join(ctx["results"], pid + ".json"), "w", encoding="utf-8") as fh:
        fh.write(ctx["scrub"](json.dumps(body, indent=1, sort_keys=True)) + "\n")
    print("  %s: %s" % (res["verdict"], ctx["scrub"](res["outcome"])))
    return res["verdict"]


def main(argv=None):
    args = parse(sys.argv[1:] if argv is None else argv)
    probes = S.read_json(os.path.join(HERE, "probe", "probes.json"))
    if not probes:
        print("tools/probe/probes.json is missing or not JSON", file=sys.stderr)
        return 1
    auto = [p for p in probes["order"] if probes["probes"][p]["kind"] not in ("manual", "after-public")]
    ids = auto if args.all and not args.probes else [p.upper() for p in args.probes]
    unknown = [p for p in ids if p not in probes["probes"]]
    if unknown:
        print("unknown probe id: %s" % ", ".join(unknown), file=sys.stderr)
        return 2
    version = args.agy_version or ("dry-run" if args.dry_run else None)
    if not version and (args.judge or args.collect):
        print("--judge and --collect need --agy-version", file=sys.stderr)
        return 2
    version = version or X.agy_version(args.agy)
    version = re.sub(r"[^\w.+-]", "_", version) if version else None
    if not version:
        print("could not read a version from '%s --version'; is agy on PATH?" % args.agy, file=sys.stderr)
        return 1
    stage_root = os.path.join(os.path.abspath(args.root), version)
    os.makedirs(stage_root, exist_ok=True)
    ctx = {"agy": args.agy, "model": args.model or probes["default_model"], "base_flags": probes["base_flags"],
           "agy_args": args.agy_arg, "log_output": args.log_output, "version": version, "stage_root": stage_root,
           "dry_run": args.dry_run, "repo": REPO, "default_root": args.root == DEFAULT_ROOT,
           "scrub": X.make_scrub(stage_root, REPO), "results": os.path.join(REPO, ".runs", "probes", version),
           "expect_name": args.expect_name or (args.url or "").rstrip("/").split("/")[-1]}
    if not (args.dry_run or args.judge or args.collect):
        os.makedirs(ctx["results"], exist_ok=True)
        env = {"agy_version": version, "model": ctx["model"], "python": platform.python_version(),
               "macos": (platform.mac_ver()[0] or "").split(".")[0], "log_output": args.log_output,
               "agy_args": args.agy_arg, "date": time.strftime("%Y-%m-%d")}
        with open(os.path.join(ctx["results"], "env.json"), "w", encoding="utf-8") as fh:
            json.dump(env, fh, indent=1, sort_keys=True)
    runs, mins = G.budget(probes, ids)
    print("These probes start %d headless agy runs on your account; their print timeouts add up to %d minutes." % (runs, mins))
    for pid in ids:
        verdict = do_probe(pid, probes, ctx, args)
        if pid == "P00" and verdict == "FAIL" and args.all:
            print("P00 failed: rerun with --model %s" % probes["model_fallbacks"][0])
            return 0
    print("dry run: workspaces staged under %s; agy was not started" % ctx["scrub"](stage_root)
          if args.dry_run else "results: %s" % ctx["scrub"](ctx["results"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
