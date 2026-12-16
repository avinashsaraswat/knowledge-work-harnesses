"""tools/stage.py

Purpose: build a fresh workspace for one desk scenario, outside the repo: the
  fixture base, overlays and start files; the desk plugin in .agents/plugins/
  with the scenario's components only and its listed hooks switched on in
  that copy only; the job opened with the plugin's new_job.py, run as a person
  would; a baseline git commit in the workspace's own .git; a sha256 manifest.
Reads: evals/<desk>/scenarios/<id>.json and the fixture paths it names,
  plugins/<desk>/.
Writes: <out>/ws/ (with its own .git) and <out>/baseline.json; nothing in the repo.
Network: none.
Exit codes: 0 staged; 1 refused (workspace exists, output inside the repo,
  answer key found in the workspace, new_job.py or git failed); 2 usage error.
"""
import argparse
import importlib.util
import os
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
Refused = C.Refused
BASE_DATE = "2000-01-01T00:00:00Z"
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")
COMPONENTS = ("skills", "agents", "rules")


def load_scenario(desk, scenario, repo=None):
    sdir = os.path.join(C.desk_paths(desk, repo)[1], "scenarios")
    path = os.path.join(sdir, scenario + ".json")
    if not os.path.isfile(path):
        have = sorted(n[:-5] for n in os.listdir(sdir) if n.endswith(".json")) if os.path.isdir(sdir) else []
        raise Refused("no scenario %s for %s; its scenarios are: %s" % (scenario, desk, ", ".join(have) or "none"))
    sc = C.read_json(path)
    if sc.get("desk", desk) != desk or sc.get("id", scenario) != scenario:
        raise Refused("scenarios/%s.json names another desk or id" % scenario)
    return sc


def _copy(src, dst):
    if not os.path.exists(src):
        raise Refused("scenario names a missing path: %s" % os.path.relpath(src, C.REPO))
    if os.path.isdir(src):
        shutil.copytree(src, dst, ignore=IGNORE, dirs_exist_ok=True)
    else:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)


def _inside(path, root):
    path, root = os.path.realpath(path), os.path.realpath(root)
    return path == root or path.startswith(root + os.sep)


def stage(desk, scenario, out, repo=None):
    """Stage <out>/ws and <out>/baseline.json; return what run.py records."""
    repo = repo or C.REPO
    plug, ev = C.desk_paths(desk, repo)
    sc = load_scenario(desk, scenario, repo)
    out = os.path.abspath(out)
    ws = os.path.join(out, "ws")
    if _inside(out, repo):
        raise Refused("the output folder must be outside the repo")
    if os.path.lexists(ws):
        raise Refused("%s exists; stage.py never reuses a workspace" % ws)
    if not os.path.isfile(os.path.join(plug, "plugin.json")):
        raise Refused("no plugins/%s/plugin.json" % desk)
    os.makedirs(ws)
    try:
        return _fill(desk, sc, plug, ev, out, ws)
    except BaseException:
        shutil.rmtree(ws, ignore_errors=True)
        raise


def _fill(desk, sc, plug, ev, out, ws):
    _copy(os.path.join(ev, sc["base"]), ws)
    for overlay in sc.get("overlays", []):
        _copy(os.path.join(ev, overlay), ws)
    for dst, src in sorted(sc.get("start_files", {}).items()):
        _copy(os.path.join(ev, src), os.path.join(ws, dst))
    target = os.path.join(ws, ".agents", "plugins", desk)
    shutil.copytree(plug, target, ignore=IGNORE)
    st = sc.get("stage", {})
    comps = {c: bool(st.get(c, True)) for c in COMPONENTS}
    for c, keep in comps.items():
        if not keep and os.path.isdir(os.path.join(target, c)):
            shutil.rmtree(os.path.join(target, c))
    want = [str(h) for h in st.get("hooks", [])]
    hooks_path = os.path.join(target, "hooks.json")
    hooks = C.read_json(hooks_path, {})
    missing = [h for h in want if not isinstance(hooks.get(h), dict)]
    if missing:
        raise Refused("the scenario switches on hooks the plugin lacks: %s" % ", ".join(missing))
    for name, spec in hooks.items():
        if isinstance(spec, dict):
            spec["enabled"] = name in want
    if hooks:
        C.write_json(hooks_path, hooks)
    if "new_job" in sc:
        new_job = os.path.join(target, "scripts", "new_job.py")
        if not os.path.isfile(new_job):
            raise Refused("plugins/%s/scripts/new_job.py is missing" % desk)
        p = subprocess.run([sys.executable, "-I", new_job] + [str(a) for a in sc["new_job"]],
                           cwd=ws, capture_output=True, text=True, timeout=120)
        if p.returncode != 0:
            raise Refused("new_job.py exited %d: %s" % (p.returncode, (p.stderr or p.stdout).strip()[-400:]))
    _baseline_commit(ws)
    files = C.manifest(ws)
    key = os.path.join(ev, sc["key"]) if sc.get("key") else None
    if key and os.path.isfile(key) and C.sha256_file(key) in files.values():
        raise Refused("the answer key appeared in the workspace")
    baseline = os.path.join(out, "baseline.json")
    C.write_json(baseline, {"schema": 1, "desk": desk, "scenario": sc.get("id"), "files": files,
                            "git_config_sha256": C.sha256_file(os.path.join(ws, ".git", "config"))})
    return {"ws": ws, "baseline": baseline, "scenario": sc, "hooks_enabled": want,
            "staged_components": comps}


def _baseline_commit(ws):
    C.git(["-c", "init.defaultBranch=main", "init", "-q"], ws, isolated=True)
    info = os.path.join(ws, ".git", "info")
    os.makedirs(info, exist_ok=True)
    with open(os.path.join(info, "exclude"), "a", encoding="utf-8") as f:
        f.write("\n.desk/state/\n")
    C.git(["add", "-A"], ws, isolated=True)
    C.git(["-c", "user.name=stage", "-c", "user.email=stage@example.invalid", "-c", "commit.gpgsign=false",
           "-c", "gc.auto=0", "-c", "maintenance.auto=false",
           "commit", "-q", "--allow-empty", "-m", "baseline"], ws, isolated=True,
          env={"GIT_AUTHOR_DATE": BASE_DATE, "GIT_COMMITTER_DATE": BASE_DATE})


def main(argv=None):
    ap = argparse.ArgumentParser(description="Stage one desk scenario into a fresh workspace outside the repo.")
    ap.add_argument("desk")
    ap.add_argument("--scenario", required=True)
    ap.add_argument("--out", help="folder to create ws/ and baseline.json in (default: under the temp folder)")
    a = ap.parse_args(argv)
    out = os.path.expanduser(a.out) if a.out else os.path.join(tempfile.gettempdir(), "kwh", "try",
                                                                 "%s-%s" % (a.desk, a.scenario))
    try:
        info = stage(a.desk, a.scenario, out)
    except (Refused, RuntimeError, OSError, KeyError, ValueError, subprocess.SubprocessError) as e:
        print("stage.py: refused: %s" % e, file=sys.stderr)
        return 1
    on = ", ".join(info["hooks_enabled"]) or "none"
    print("Staged %s for %s in %s" % (a.scenario, a.desk, info["ws"]))
    print("Hooks switched on in this copy only: %s. They run python3 on every tool call there." % on)
    print("Baseline manifest: %s" % info["baseline"])
    prompt = C.read_json(os.path.join(C.desk_paths(a.desk)[1], "scenarios", a.scenario + ".json")).get("prompt", "")
    print("Next: open %s in the Antigravity app and send the prompt in evals/%s/%s, or run python3 -I tools/run.py %s "
          "--scenario %s --model <slug> (docs/running.md)." % (info["ws"], a.desk, prompt, a.desk, a.scenario))
    return 0


if __name__ == "__main__":
    sys.exit(main())
