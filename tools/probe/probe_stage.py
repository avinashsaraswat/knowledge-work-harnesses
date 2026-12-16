"""Stage throwaway workspaces for the probes.

Purpose: build one workspace per probe arm, with kwh-probe (or a desk, for P16) under .agents/plugins/.
Reads: tools/probe/kwh-probe/**, tools/probe/probes.json.
Writes: <arm>/ws/** with its own .git, <arm>/baseline.json, <arm>/prompt.txt, <arm>/tokens.json.
  Nothing inside the repo.
Network: none
Exit codes: none (imported module).
subprocess runs git only. P16's desk staging is in probe_census.py.
"""
import json
import os
import secrets
import shutil
import subprocess

import probe_stream as S

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.join(HERE, "kwh-probe")
COMPONENTS = ("skills", "agents", "rules")
GIT_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z"}
BROKEN_LINE = "\ndef kwh_broken(:\n"


def fresh(path):
    if os.path.isdir(path):
        shutil.rmtree(path)
    os.makedirs(path)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def git_init(ws, exclude=()):
    env = dict(os.environ)
    env.update(GIT_ENV)
    ident = ["-c", "user.name=stage", "-c", "user.email=stage@example.invalid"]
    subprocess.run(["git", "init", "-q", ws], check=True, env=env)
    if exclude:
        with open(os.path.join(ws, ".git", "info", "exclude"), "a", encoding="utf-8") as fh:
            fh.write("\n".join(exclude) + "\n")
    subprocess.run(["git", "-C", ws, "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", ws] + ident + ["commit", "-q", "--allow-empty", "-m", "baseline"],
                   check=True, env=env)


def hooks_for(enabled, keep_disabled=(), enable_all=False):
    """The shipped hooks.json cut down to the listed hooks, in file order."""
    shipped = S.read_json(os.path.join(PLUGIN, "hooks.json"), {})
    out = {}
    for name, body in shipped.items():
        if enable_all or name in enabled or name in keep_disabled:
            body = dict(body)
            body["enabled"] = bool(enable_all or name in enabled)
            out[name] = body
    return out


def copy_plugin(dest, arm, token, log_output):
    """Copy kwh-probe to dest and shape it for one arm."""
    shutil.copytree(PLUGIN, dest, ignore=shutil.ignore_patterns("__pycache__", "log"))
    keep = set(arm.get("components", []))
    for comp in COMPONENTS:
        if comp not in keep:
            shutil.rmtree(os.path.join(dest, comp), ignore_errors=True)
    hooks = hooks_for(arm.get("hooks", []), arm.get("keep_disabled", []))
    write(os.path.join(dest, "hooks.json"), json.dumps(hooks, indent=2) + "\n")
    cfg = S.read_json(os.path.join(PLUGIN, "scripts", "probe-config.json"), {})
    cfg.update({"token": token, "log_output": log_output})
    write(os.path.join(dest, "scripts", "probe-config.json"), json.dumps(cfg) + "\n")
    for base, _dirs, files in os.walk(dest):
        for name in files:
            if name.endswith(".md"):
                path = os.path.join(base, name)
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
                write(path, text.replace("{{TOKEN}}", token))
    if arm.get("break_syntax"):
        with open(os.path.join(dest, "scripts", "syntax_hook.py"), "a", encoding="utf-8") as fh:
            fh.write(BROKEN_LINE)
    os.makedirs(os.path.join(dest, "log"), exist_ok=True)


def stage_arm(arm_dir, probes, arm, log_output):
    """One kwh-probe workspace. Returns (ws, prompt)."""
    fresh(arm_dir)
    ws = os.path.join(arm_dir, "ws")
    token = secrets.token_hex(4).upper()
    for rel, text in probes.get("files", {}).items():
        write(os.path.join(ws, rel), text.replace("{{TOKEN}}", token))
    copy_plugin(os.path.join(ws, ".agents", "plugins", "kwh-probe"), arm, token, log_output)
    git_init(ws, exclude=[".agents/plugins/kwh-probe/log/"])
    write(os.path.join(arm_dir, "baseline.json"), json.dumps(S.manifest(ws), indent=1, sort_keys=True))
    write(os.path.join(arm_dir, "tokens.json"), json.dumps({"token": token}))
    write(os.path.join(arm_dir, "prompt.txt"), arm["prompt"])
    return ws, arm["prompt"]


def stage_validate(dest, enable_all):
    """A copy of kwh-probe for agy plugin validate: as shipped, or with every hook enabled."""
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    shutil.copytree(PLUGIN, dest, ignore=shutil.ignore_patterns("__pycache__", "log"))
    if enable_all:
        write(os.path.join(dest, "hooks.json"), json.dumps(hooks_for((), enable_all=True), indent=2) + "\n")
    return dest


def budget(probes, ids):
    """(headless agy runs, total print-timeout minutes) that these probe ids start; a reused or
    manual probe starts none, and the census starts one full desk procedure per desk."""
    runs = mins = 0
    for pid in ids:
        spec = probes["probes"][pid]
        if spec["kind"] in ("reuse", "manual", "after-public"):
            continue
        arms = [spec] * len(spec["desks"]) if spec["kind"] == "census" else list(spec["arms"].values())
        runs += len(arms)
        mins += sum(int(str(a.get("print_timeout", "0m")).rstrip("m") or 0) for a in arms)
    return runs, mins
