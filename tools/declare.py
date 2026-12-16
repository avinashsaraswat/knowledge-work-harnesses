"""tools/declare.py

Purpose: write a batch declaration, evals/<desk>/batches/<date>-bNN.json:
  scenarios, N, bars (from desk.json, or changed with --bar and a reason),
  model, agy version, exact flags, content hashes and the planned run ids, and
  print each bar as k of N with a Wilson 95% interval, never a percentage.
  The author commits it before any run; run_batch.py runs only what it lists.
Reads: evals/<desk>/{desk.json, FROZEN.json, scenarios/, key/}, the desk files
  it hashes, evals/*/batches/ (to number the batch), CHANGELOG.md.
Writes: evals/<desk>/batches/<date>-bNN.json (nothing with --dry-run).
Network: none.
Exit codes: 0 written (or dry run printed); 1 refused (unfrozen or stale hashes, model not a gemini- slug,
  unknown scenario, bar missing or lowered without a reason, or a declared acceptance scenario without a
  pass bar, or a first_try bar when its key scores A05); 2 usage error.
"""
import argparse
import glob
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


C = _load("_common")
Refused = C.Refused
BAR = re.compile(r"^([a-z0-9-]+)\.([a-z_]+)=(\d+)/(\d+)$")
METRIC = {"pass": "PASS, every gating check", "first_try": "right on the first try (A05)"}


def next_batch_id(date, repo=None):
    taken = [os.path.basename(p)[len(date) + 2:-5] for p in
             glob.glob(os.path.join(repo or C.REPO, "evals", "*", "batches", date + "-b*.json"))]
    nums = [int(t) for t in taken if t.isdigit()]
    return "%s-b%02d" % (date, max(nums + [0]) + 1)


def parse_scenarios(spec):
    out = []
    for part in [p.strip() for p in spec.split(",") if p.strip()]:
        sid, _, n = part.partition(":")
        if not n.isdigit() or int(n) < 1:
            raise Refused("scenario %r needs a run count, as id:N" % part)
        if sid in [s for s, _ in out]:
            raise Refused("scenario %s listed twice" % sid)
        out.append((sid, int(n)))
    if not out:
        raise Refused("no scenarios given")
    return out


def normalize(entry):
    """{metric: {k, n}} from a desk.json bar: {"n", "pass_at_least", "first_try_at_least"} or {metric: {k, n}}."""
    entry = entry if isinstance(entry, dict) else {}
    out = {m: {"k": int(v["k"]), "n": int(v["n"])} for m, v in entry.items()
           if isinstance(v, dict) and "k" in v and "n" in v}
    for field, metric in (("pass_at_least", "pass"), ("first_try_at_least", "first_try")):
        if field in entry:
            out[metric] = {"k": int(entry[field]), "n": int(entry["n"])}
    return out


def bars_for(sid, n, base, overrides, reason, kind):
    """(bars, changes) for one scenario; lowering a bar needs a reason."""
    bars = {m: dict(v) for m, v in base.items()}
    changes = []
    for (s, metric), (k, bn) in sorted(overrides.items()):
        if s != sid:
            continue
        old = bars.get(metric)
        lower = old is not None and k * old["n"] < old["k"] * bn
        if lower and not reason:
            raise Refused("lowering %s.%s needs --reason and a CHANGELOG line" % (sid, metric))
        bars[metric] = {"k": k, "n": bn}
        changes.append({"scenario": sid, "metric": metric, "from": old, "to": bars[metric],
                        "reason": reason, "lowered": lower})
    if kind == "declared":
        if not bars:
            raise Refused("%s has no bars in desk.json; add them before a declared batch" % sid)
        for metric, b in bars.items():
            if b["n"] != n or not 0 <= b["k"] <= n:
                raise Refused("bar %s.%s is %d of %d but the batch runs %d; pass --bar %s.%s=k/%d"
                              % (sid, metric, b["k"], b["n"], n, sid, metric, n))
    return bars, changes


def declare(a, repo=None):
    repo = repo or C.REPO
    ev = C.desk_paths(a.desk, repo)[1]
    if a.model == "auto" or not C.MODEL.match(a.model):
        raise Refused("the model must be one gemini- slug, never auto")
    version = C.version_of(a.agy_version)
    if not version:
        raise Refused("--agy-version needs the x.y.z that agy --version prints")
    if not C.DATE.match(a.date):
        raise Refused("--date must be YYYY-MM-DD")
    C.seconds(a.print_timeout)
    frozen = os.path.join(ev, "FROZEN.json")
    if not os.path.isfile(frozen):
        raise Refused("no FROZEN.json; run freeze.py %s and commit it first" % a.desk)
    hashes = C.desk_hashes(a.desk, repo)
    stale = C.hash_diff(C.read_json(frozen).get("hashes", {}), hashes)
    if stale:
        raise Refused("files changed since freeze (%s); review, re-freeze and commit" % ", ".join(stale))
    desk_bars = C.read_json(os.path.join(ev, "desk.json")).get("bars", {})
    overrides = {}
    for b in a.bar:
        m = BAR.match(b)
        if not m:
            raise Refused("--bar takes scenario.metric=k/n, not %r" % b)
        overrides[(m.group(1), m.group(2))] = (int(m.group(3)), int(m.group(4)))
    scenarios, changes = [], []
    for sid, n in parse_scenarios(a.scenarios):
        path = os.path.join(ev, "scenarios", sid + ".json")
        if not os.path.isfile(path):
            raise Refused("no scenario %s for %s" % (sid, a.desk))
        bars, ch = bars_for(sid, n, normalize(desk_bars.get(sid)), overrides, a.reason, a.kind)
        changes += ch
        sc = C.read_json(path)
        key = C.read_json(os.path.join(ev, sc["key"]), {}) if sc.get("key") else {}
        need = ["pass"] + (["first_try"] if "A05" in (key.get("observations") or []) else [])  # docs/receipts.md, Reporting rules
        if a.kind == "declared" and sc.get("kind", "acceptance") == "acceptance" and any(m not in bars for m in need):
            raise Refused("acceptance scenario %s needs bars for %s before a declared batch; set them in desk.json or --bar" % (sid, " and ".join(need)))
        scenarios.append({"id": sid, "kind": sc.get("kind", "acceptance"), "n": n, "bars": bars, "runs": ["%s-r%02d" % (sid, i) for i in range(1, n + 1)]})
    unused = sorted("%s.%s" % k for k in overrides if k[0] not in [s["id"] for s in scenarios])
    if unused:
        raise Refused("--bar names a scenario not in the batch: %s" % ", ".join(unused))
    flags = C.agy_flags(a.model, a.print_timeout)
    return {"schema": 1, "batch_id": next_batch_id(a.date, repo), "desk": a.desk,
            "desk_version": C.desk_version(a.desk, repo), "kind": a.kind, "date": a.date,
            "model": a.model, "agy_version": version, "surface": C.SURFACE, "flags": flags,
            "print_timeout": a.print_timeout, "permission_mode": flags[flags.index("--mode") + 1],
            "sandbox": "--sandbox" in flags, "scenarios": scenarios, "bar_changes": changes,
            "hashes": hashes, "allow_global": bool(a.allow_global), "notes": a.notes}


def bar_lines(decl):
    """Each bar as k of N, with the Wilson 95% interval of a batch that just meets it; never a percentage."""
    if decl["kind"] == "pilot":
        return ["  none: a pilot applies no bars"]
    out = []
    for s, (metric, b) in [(s, x) for s in decl["scenarios"] for x in sorted(s["bars"].items())]:
        lo, hi = C.wilson(b["k"], b["n"])
        apart = {"control": "a test of the control's design", "adversarial": "an adversarial run, reported apart"}.get(s["kind"])
        rate = "%d of %d" % (b["k"], b["n"]) + ("" if apart else " (Wilson 95%%: %.2f to %.2f)" % (lo, hi))
        note = "; counts only, " + apart if apart else "; under 10 runs, a smoke test with no headline" if s["n"] < 10 else ""
        out.append("  %s, %s: at least %s%s" % (s["id"], METRIC.get(metric, metric), rate, note))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Declare a batch of headless runs before any of them runs.")
    ap.add_argument("desk")
    ap.add_argument("--kind", choices=["declared", "pilot"], required=True)
    ap.add_argument("--model", required=True, help="one gemini- slug for the whole batch")
    ap.add_argument("--scenarios", required=True, help="id:N,id:N")
    ap.add_argument("--agy-version", required=True, help="what agy --version prints")
    ap.add_argument("--print-timeout", default="20m")
    ap.add_argument("--bar", action="append", default=[], help="scenario.metric=k/n (repeatable)")
    ap.add_argument("--reason", default="", help="why a bar changed; also add a CHANGELOG line")
    ap.add_argument("--allow-global", action="store_true", help="record that global customizations may be present")
    ap.add_argument("--date", default=C.today())
    ap.add_argument("--notes", default="")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    try:
        decl = declare(a)
    except (Refused, OSError, ValueError, KeyError) as e:
        print("declare.py: refused: %s" % e, file=sys.stderr)
        return 1
    rel = os.path.join("evals", a.desk, "batches", decl["batch_id"] + ".json")
    print("Bars, each k of N; the interval is for a batch that just meets the bar:\n" + "\n".join(bar_lines(decl)))
    if a.dry_run:
        print(json.dumps(decl, indent=2))
        print("Dry run: would write %s" % rel)
        return 0
    C.write_json(os.path.join(C.REPO, rel), decl)
    total = sum(s["n"] for s in decl["scenarios"])
    print("Wrote %s: %d run%s on %s, agy %s." % (rel, total, "" if total == 1 else "s", decl["model"],
                                                  decl["agy_version"]))
    if any(c["lowered"] for c in decl["bar_changes"]):
        log = C.read_text(os.path.join(C.REPO, "CHANGELOG.md"), "")
        if a.reason not in log:
            print("A bar was lowered: add a CHANGELOG.md line with the reason before you commit.")
    print("Commit the declaration, then start it with: python3 -I tools/run_batch.py %s" % decl["batch_id"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
