"""Start agy for one probe step and record what came back; scrub paths out of results.

Purpose: the only place the probe kit starts agy. A person runs it; dry-run never reaches here.
Reads: nothing from the repo.
Writes: <arm>/stream.jsonl, <arm>/stderr.txt, <arm>/exit.json, <arm>/command.json;
  for validate, <probe>/validate-<name>.json.
Network: none in this script. The agy processes it starts use the network the way agy does.
Exit codes: none (imported module).
subprocess runs agy only.
"""
import getpass
import json
import os
import re
import shlex
import signal
import subprocess
import time


def seconds(text):
    """'20m' -> 1200, '90s' -> 90, '1h' -> 3600."""
    m = re.match(r"^(\d+)([smh]?)$", str(text).strip())
    if not m:
        return 1200
    return int(m.group(1)) * {"": 1, "s": 1, "m": 60, "h": 3600}[m.group(2)]


def make_scrub(stage_root, repo):
    pairs = []
    for path, label in ((stage_root, "<stage>"), (repo, "<repo>"), (os.path.expanduser("~"), "~")):
        for val in {path, os.path.realpath(path)}:
            if val and len(val) > 1:
                pairs.append((val, label))
    pairs.sort(key=lambda p: -len(p[0]))
    try:
        user = getpass.getuser()
    except Exception:
        user = ""
    user_re = re.compile(r"\b%s\b" % re.escape(user)) if len(user) > 2 else None

    def scrub(text):
        for val, label in pairs:
            text = text.replace(val, label)
        return user_re.sub("<user>", text) if user_re else text
    return scrub


def agy_version(agy):
    try:
        p = subprocess.run([agy, "--version"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"\d+\.\d+\.\d+[\w.+-]*", (p.stdout or "") + " " + (p.stderr or ""))
    return m.group(0) if m else None


def headless(ctx, prompt, print_timeout):
    """The command in docs/receipts.md (The command), plus any --agy-arg the person passed."""
    return ([ctx["agy"], "-p", prompt, "--model", ctx["model"]] + list(ctx["base_flags"])
            + ["--print-timeout", print_timeout, "--output-format", "stream-json"] + list(ctx["agy_args"]))


def show(argv, cwd, scrub):
    print("  $ (cd %s && %s)" % (scrub(cwd), scrub(" ".join(shlex.quote(a) for a in argv))))


def run(argv, cwd, arm_dir, timeout_s, scrub, env=None):
    """Run one agy process in its own process group; kill the group if it outlives timeout_s."""
    t0 = time.monotonic()
    timed_out, code = False, None
    with open(os.path.join(arm_dir, "stream.jsonl"), "wb") as so, \
            open(os.path.join(arm_dir, "stderr.txt"), "wb") as se:
        proc = subprocess.Popen(argv, cwd=cwd, stdout=so, stderr=se, env=env, start_new_session=True)
        try:
            code = proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
    rec = {"exit_code": code, "timed_out": timed_out, "wall_seconds": round(time.monotonic() - t0, 1)}
    with open(os.path.join(arm_dir, "exit.json"), "w", encoding="utf-8") as fh:
        json.dump(rec, fh)
    with open(os.path.join(arm_dir, "command.json"), "w", encoding="utf-8") as fh:
        json.dump({"argv": [scrub(a) for a in argv], "cwd": scrub(cwd)}, fh)
    return rec


def validate(ctx, plugin_dir, out_path):
    """agy plugin validate --strict --json on one staged copy; keeps exit code and findings."""
    argv = [ctx["agy"], "plugin", "validate", plugin_dir, "--strict", "--json"]
    show(argv, os.path.dirname(plugin_dir), ctx["scrub"])
    if ctx["dry_run"]:
        return None
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=120)
        code, body = p.returncode, p.stdout
    except (OSError, subprocess.TimeoutExpired) as exc:
        code, body = None, ""
        print("  validate did not run: %s" % exc.__class__.__name__)
    try:
        data = json.loads(body)
    except ValueError:
        data = {}
    findings = data.get("findings") if isinstance(data, dict) else None
    rec = {"exit_code": code, "findings": findings if isinstance(findings, list) else None,
           "components": data.get("components") if isinstance(data, dict) else None}
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(ctx["scrub"](json.dumps(rec, indent=1)))
    return rec
