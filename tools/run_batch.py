"""tools/run_batch.py

Purpose: run every planned run id of a committed batch declaration through run.py, one at a
  time, interleaved across scenarios. Refuses to start on an uncommitted declaration or a dirty
  tree, a content-hash mismatch, an agy version other than the declared one, a P16 census naming
  a tool policy.json does not classify (or missing when require_census is set), or global customizations the declaration
  did not allow: counted from the listings /skills, /agents, /hooks and /plugin list (one that
  does not answer is null, never 0) and from which global rule files exist. Checks the agy
  version before every run.
Reads: evals/<desk>/batches/<batch>.json, the desk files it hashes, git status, the desk's
  policy.json, .runs/probes/<agy-version>/P16.json, the names (never contents) of ~/.gemini/ rules.
Writes: evals/<desk>/receipts/<batch>/env.json; one receipt per run (run.py);
  .runs/env/<batch>/ (the raw customization listings).
Network: none in this script; the agy processes it starts reach their service.
Exit codes: 0 every planned run has a receipt, or the dry run found nothing to refuse;
  1 refused, abandoned (agy updated) or interrupted; 2 usage error.
Starts: git, agy, and once the python3 on PATH, to record which version the hooks will run under. hook_python()
  starts that one only if it is named python3 or python3.N before and after links resolve, and refuses otherwise.
"""
import argparse
import importlib.util
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
sys.dont_write_bytecode = True  # leave no bytecode cache in the checkout


def _load(name):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    if "kwh_" + name not in sys.modules:
        spec = importlib.util.spec_from_file_location("kwh_" + name, path)
        sys.modules["kwh_" + name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules["kwh_" + name])
    return sys.modules["kwh_" + name]


C = _load("_common")
LISTINGS = (("skills", "/skills"), ("agents", "/agents"), ("hooks", "/hooks"), ("plugins", "/plugin list"))
RULES = (("GEMINI.md", "AGENTS.md"), (("config", "rules"), ("antigravity-cli", "rules")))  # both documented sets


def git_problems(desk, rel_decl, batch_id):
    """Uncommitted declaration, or any change outside this batch's own receipts folder."""
    top = C.git(["rev-parse", "--show-toplevel"], C.REPO, check=False)
    if top.returncode != 0 or os.path.realpath(top.stdout.strip()) != os.path.realpath(C.REPO):
        return ["the repo is not a git work tree"]
    out = []
    if C.git(["ls-files", "--error-unmatch", "--", rel_decl], C.REPO, check=False).returncode != 0:
        out.append("the declaration %s is not committed" % rel_decl)
    own = "evals/%s/receipts/%s/" % (desk, batch_id)
    status = C.git(["-c", "core.quotepath=off", "status", "--porcelain", "-uall"], C.REPO).stdout
    dirty = [line[3:] for line in status.splitlines() if line[3:] and not line[3:].startswith(own)]
    if dirty:
        out.append("the tree is dirty: %s%s" % (", ".join(dirty[:5]), " and more" if len(dirty) > 5 else ""))
    return out


def census_problems(path, desk, policy):
    """The P16 census for this desk: no calls recorded, a tool policy.json does not classify, or a
    dispatch whose argument keys the gate cannot read (it reads TypeName or a Subagents list)."""
    per = ((C.read_json(path).get("answers") or {}).get("census") or {}).get(desk)
    if not isinstance(per, dict) or not per.get("calls"):
        return ["the P16 census at %s recorded no tool calls for %s" % (os.path.relpath(path, C.REPO), desk)]
    unknown = sorted((set(per.get("tools") or {}) | set(per.get("stream_tools") or {})) - classified(policy))
    keys = set(((per.get("tools") or {}).get(policy.get("subagent_tool", "invoke_subagent")) or {}).get("arg_keys") or [])
    return (["the census names tools %s/scripts/policy.json does not classify: %s" % (desk, ", ".join(unknown))] if unknown else []) + \
        (["the census saw dispatch arguments %s; the gate reads TypeName or Subagents" % sorted(keys)] if keys and not keys & {"TypeName", "Subagents"} else [])


def classified(policy):
    return set(sum((policy.get(k, []) for k in ("read_tools", "coordination_tools", "partial_write_tools", "denied_tools")), [])
               + [policy.get("subagent_tool"), policy.get("full_write_tool"), "run_command"])


def preflight(batch_id, dry_run=False):
    """(desk, declaration, problems, agy path, agy version)."""
    desk, path, decl = C.find_batch(batch_id)
    problems = git_problems(desk, os.path.relpath(path, C.REPO).replace(os.sep, "/"), batch_id)
    stale = C.hash_diff(decl.get("hashes", {}), C.desk_hashes(desk))
    if stale:
        problems.append("content hashes differ from the declaration: %s" % ", ".join(stale))
    census = os.path.join(C.REPO, ".runs", "probes", decl["agy_version"], "P16.json")
    if os.path.isfile(census):
        problems += census_problems(census, desk, C.read_json(os.path.join(C.desk_paths(desk)[0], "scripts", "policy.json"), {}))
    elif decl.get("require_census"):
        problems.append("no P16 census for agy %s at %s" % (decl["agy_version"], os.path.relpath(census, C.REPO)))
    agy = version = None
    if not dry_run:
        agy = shutil.which("agy")
        if not agy:
            problems.append("agy is not on PATH")
        else:
            version = _load("run").agy_version(agy)
            if version != decl["agy_version"]:
                problems.append("agy --version says %s; the declaration says %s" % (version, decl["agy_version"]))
    return desk, decl, problems, agy, version


def global_rules():
    """How many global rule files exist under ~/.gemini/. Counts only: no file is opened or copied."""
    base = os.path.join(os.path.expanduser("~"), ".gemini")
    dirs = [os.path.join(base, *p) for p in RULES[1] if os.path.isdir(os.path.join(base, *p))]
    return sum(os.path.isfile(os.path.join(base, f)) for f in RULES[0]) + sum(
        len([f for f in os.listdir(d) if f.endswith(".md")]) for d in dirs)


def global_counts(agy, batch_id):
    """({listing: count or None}, [problems]): lines in each listing that name a global location,
    builtins aside, plus the global rule files. A first cut: calibrate it on a real listing."""
    out_dir = os.path.join(C.REPO, ".runs", "env", batch_id)
    empty = tempfile.mkdtemp(prefix="kwh-empty-")
    C.git(["init", "-q"], empty, isolated=True)
    home, counts, problems = os.path.expanduser("~"), {"rules": global_rules()}, []
    for name, prompt in LISTINGS:
        try:
            p = subprocess.run([agy, "-p", prompt], cwd=empty, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:  # a listing that hangs is recorded as unanswered
            p = None
        if p is None or p.returncode != 0:  # recorded as null, never as 0
            counts[name], problems = None, problems + ["listing %s did not answer" % prompt]
            continue
        C.write_text(os.path.join(out_dir, name + ".txt"), p.stdout + p.stderr)
        counts[name] = sum(1 for line in p.stdout.splitlines() if "builtin" not in line.lower()
                           and ("global" in line.lower() or home in line or "~" + os.sep in line))
    return counts, problems


def planned(decl):
    """[(scenario, run id)] interleaved: r01 of every scenario, then r02, and so on."""
    width = max(s["n"] for s in decl["scenarios"])
    return [(s["id"], s["runs"][i]) for i in range(width) for s in decl["scenarios"] if i < s["n"]]


def hook_python():
    """The python3 on PATH, which the hooks run under: refused unless it is a Python interpreter by name; else its version."""
    exe = shutil.which("python3")
    if exe and not all(re.match(r"^python3(\.\d+)?$", os.path.basename(x)) for x in (exe, os.path.realpath(exe))):
        raise C.Refused("the python3 on PATH resolves to %s, which is not named as a Python interpreter" % os.path.realpath(exe))
    argv = [exe, "-I", "-c", "import platform; print(platform.python_version())"]  # a Python interpreter, checked above
    return (subprocess.run(argv, capture_output=True, text=True, timeout=30).stdout.strip() or None) if exe else None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run every planned run of a committed batch declaration.")
    ap.add_argument("batch_id")
    ap.add_argument("--allow-global", action="store_true", help="only if the declaration also allows it")
    ap.add_argument("--dry-run", action="store_true", help="check, stage the first planned run, print its argv")
    a = ap.parse_args(argv)
    R = _load("run")
    try:
        desk, decl, problems, agy, version = preflight(a.batch_id, a.dry_run)
        if a.allow_global and not decl.get("allow_global"):
            problems.append("--allow-global needs a declaration made with --allow-global")
        rdir = os.path.join(C.REPO, "evals", desk, "receipts", a.batch_id)
        todo = [(s, r) for s, r in planned(decl) if not os.path.exists(os.path.join(rdir, r, "run.json"))]
        if not problems and not a.dry_run:
            counts, unanswered = global_counts(agy, a.batch_id)
            problems += unanswered
            if any(counts.values()) and not (a.allow_global and decl.get("allow_global")):
                problems.append("global customizations found %s; see .runs/env/%s/" % (counts, a.batch_id))
        if problems:
            print("\n".join("refused: %s" % p for p in problems), file=sys.stderr)
            return 1
        if a.dry_run:
            print("Batch %s (%s): checks passed; agy checks skipped in a dry run." % (a.batch_id, desk))
            print("Planned, in order: %s" % (", ".join(r for _, r in todo) or "nothing left"))
            if todo:
                R.run(desk, todo[0][0], a.batch_id, todo[0][1], dry_run=True)
            return 0
        env_path = os.path.join(rdir, "env.json")
        env = C.read_json(env_path, {}) or {
            "schema": 1, "batch_id": a.batch_id, "agy_version": version, "python_version": platform.python_version(),
            "hook_python_version": hook_python(), "macos_major": (platform.mac_ver()[0] or "").split(".")[0] or None,
            "global_customizations": counts, "allow_global": bool(decl.get("allow_global")), "abandoned": None}
        C.write_json(env_path, env)
        for scenario, run_id in todo:
            now = R.agy_version(agy)
            if now != decl["agy_version"]:
                env["abandoned"] = "agy updated"
                C.write_json(env_path, env)
                print("Abandoned: agy is now %s, not %s. Finished runs are kept." % (now, decl["agy_version"]))
                return 1
            result = R.run(desk, scenario, a.batch_id, run_id, version=now)
            if result and result["outcome"] == "ABORTED":
                print("Interrupted at %s; the remaining runs stay OPEN until the batch resumes." % run_id)
                return 1
    except (C.Refused, RuntimeError, OSError, KeyError, ValueError, subprocess.SubprocessError) as e:
        print("run_batch.py: refused: %s" % e, file=sys.stderr)
        return 1
    print("Batch %s finished. Next: python3 -I tools/score.py --render, then commit the receipts." % a.batch_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
