"""Stage a desk for the P16 census: the scenario as a batch run stages it, desk hooks off, census on.

Purpose: one workspace per desk, so census_hook.py can record the tool names a full procedure uses.
Reads: plugins/<desk>/**, evals/<desk>/scenarios, fixture and prompts (never key/), tools/stage.py
  when present, tools/probe/census_hook.py.
Writes: <arm>/ws/** with its own .git, <arm>/baseline.json, <arm>/prompt.txt, <arm>/tokens.json.
  Nothing inside the repo.
Network: none
Exit codes: none (imported module).
subprocess runs git (through probe_stage.git_init) and the desk's new_job.py as a person would,
only when tools/stage.py is absent; otherwise tools/stage.py does both.
"""
import json
import os
import re
import shutil
import subprocess
import sys

import probe_stage as G
import probe_stream as S

COMPONENTS = G.COMPONENTS
HERE = G.HERE
fresh, git_init, write = G.fresh, G.git_init, G.write


def pick_scenario(evals, wanted=None):
    folder = os.path.join(evals, "scenarios")
    names = sorted(n for n in os.listdir(folder) if n.endswith(".json")) if os.path.isdir(folder) else []
    for name in names:
        sc = S.read_json(os.path.join(folder, name), {}) or {}
        if (wanted and sc.get("id") == wanted) or (not wanted and sc.get("kind") == "acceptance"):
            return sc
    return None


def census_hooks(log_output):
    tail = " braces" if log_output == "braces" else ""
    def entry(ev):
        cmd = "python3 -I census/census_hook.py %s%s" % (ev, tail)
        return [{"matcher": "", "hooks": [{"type": "command", "command": cmd, "timeout": 5}]}]
    return {"kwh-census": {"enabled": True, "PreToolUse": entry("PreToolUse"), "PostToolUse": entry("PostToolUse")}}


def gist(message):
    """The line of an error message that names the error, else its first line."""
    lines = [ln.strip() for ln in message.strip().splitlines() if ln.strip()] or ["no message"]
    named = [ln for ln in lines if re.match(r"^[\w.]*(Error|Exception|Refused)\b", ln)]
    return named[-1] if named else lines[0]  # callers scrub, then shorten


def shared_stager(repo):
    """tools/stage.py's stage(desk, scenario, out, repo=), when it exists; else None."""
    if not os.path.isfile(os.path.join(repo, "tools", "stage.py")):
        return None
    sys.path.insert(0, os.path.join(repo, "tools"))
    try:
        import stage as shared
    except Exception:
        return None
    return getattr(shared, "stage", None)


def own_stage(ws, sc, plug, evals, desk):
    """docs/receipts.md, The clean copy, steps 2 to 4, for a tree without tools/stage.py. Returns an error or None."""
    for rel in [sc["base"]] + list(sc.get("overlays", [])):
        shutil.copytree(os.path.join(evals, rel), ws, dirs_exist_ok=True)
    for dest, src in sc.get("start_files", {}).items():
        os.makedirs(os.path.dirname(os.path.join(ws, dest)), exist_ok=True)
        shutil.copyfile(os.path.join(evals, src), os.path.join(ws, dest))
    staged = os.path.join(ws, ".agents", "plugins", desk)
    shutil.copytree(plug, staged, ignore=shutil.ignore_patterns("__pycache__"))
    for comp in COMPONENTS:
        if not sc.get("stage", {}).get(comp, True):
            shutil.rmtree(os.path.join(staged, comp), ignore_errors=True)
    new_job = os.path.join(staged, "scripts", "new_job.py")
    if os.path.isfile(new_job):
        p = subprocess.run([sys.executable, "-I", new_job] + [str(a) for a in sc.get("new_job", [])], cwd=ws,
                           capture_output=True, text=True, timeout=120)
        if p.returncode != 0:
            return "new_job.py exited %d: %s" % (p.returncode, gist(p.stderr or p.stdout or ""))
    git_init(ws, exclude=[".desk/state/"])
    return None


def stage_desk(arm_dir, repo, desk, log_output, scenario=None):
    """P16: the scenario staged as a batch run stages it, then every desk hook off and the census hook on.
    Returns (ws, prompt, scenario id) or (None, reason, None)."""
    plug, evals = os.path.join(repo, "plugins", desk), os.path.join(repo, "evals", desk)
    if not os.path.isfile(os.path.join(plug, "plugin.json")):
        return None, "plugins/%s is not built yet" % desk, None
    sc = pick_scenario(evals, scenario)
    if not sc:
        return None, "evals/%s has no acceptance scenario yet" % desk, None
    fresh(arm_dir)
    ws = os.path.join(arm_dir, "ws")
    shared = shared_stager(repo)
    if shared:
        try:
            shared(desk, sc["id"], arm_dir, repo=repo)
        except Exception as exc:
            return None, "tools/stage.py refused: %s" % gist(str(exc)), None
    else:
        os.makedirs(ws)
        err = own_stage(ws, sc, plug, evals, desk)
        if err:
            return None, err, None
    hooks_path = os.path.join(ws, ".agents", "plugins", desk, "hooks.json")
    hooks = S.read_json(hooks_path, {}) or {}
    for body in hooks.values():
        if isinstance(body, dict):
            body["enabled"] = False
    if hooks:
        write(hooks_path, json.dumps(hooks, indent=2) + "\n")
    os.makedirs(os.path.join(ws, ".agents", "census"))
    shutil.copyfile(os.path.join(HERE, "census_hook.py"), os.path.join(ws, ".agents", "census", "census_hook.py"))
    write(os.path.join(ws, ".agents", "hooks.json"), json.dumps(census_hooks(log_output), indent=2) + "\n")
    with open(os.path.join(ws, ".git", "info", "exclude"), "a", encoding="utf-8") as fh:
        fh.write(".agents/census/\n")
    with open(os.path.join(evals, sc["prompt"]), encoding="utf-8") as fh:
        prompt = fh.read().strip()
    write(os.path.join(arm_dir, "baseline.json"), json.dumps(S.manifest(ws), indent=1, sort_keys=True))
    write(os.path.join(arm_dir, "prompt.txt"), prompt)
    write(os.path.join(arm_dir, "tokens.json"), json.dumps({"scenario": sc.get("id", ""),
                                                            "stager": "tools/stage.py" if shared else "probe_stage"}))
    return ws, prompt, sc.get("id", "")
