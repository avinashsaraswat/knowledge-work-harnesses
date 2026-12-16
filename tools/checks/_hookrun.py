"""tools/checks/_hookrun.py

Purpose: build a throwaway workspace with one plugin staged at .agents/plugins/<desk>/, run one
  hook command there the way the host does (cwd at the plugin root, payload on stdin), and judge
  what it printed. hookcases.py drives it.
Reads: the plugin folder and hook-case data files a caller names.
Writes: only inside the temporary folder it creates; the caller removes it.
Network: none
Exit codes: none; hookcases.py imports it.
"""
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

NO_OPINION = ("", "{}")
SHAPES = {"PreToolUse": ({"decision", "reason"}, "deny"), "Stop": ({"decision", "reason"}, "continue")}
REASON = re.compile(r"^\[([A-Za-z0-9-]+)\] \S")
FILL = "Filler text for a size test.\n"  # ASCII, so characters and bytes count the same


def handlers(spec, name):
    """[(event, command, timeout)] for one hook in hooks.json."""
    out = []
    for ev, entries in (spec.get(name) or {}).items():
        if ev == "enabled" or not isinstance(entries, list):
            continue
        for e in entries:
            for h in (e.get("hooks", []) if ev in ("PreToolUse", "PostToolUse") else [e]):
                out.append((ev, h.get("command", ""), h.get("timeout", 10)))
    return out


def make_ws(plugin_dir, desk):
    tmp = tempfile.mkdtemp(prefix="kwh-hc-")
    ws = os.path.realpath(os.path.join(tmp, "ws"))
    plug = os.path.join(ws, ".agents", "plugins", desk)
    shutil.copytree(plugin_dir, plug, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return tmp, ws, plug


def put(ws, relpath, text):
    path = os.path.join(ws, *relpath.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def resolve(value, data_dir, ws):
    """Replace "@data/<file>" strings with that file's text and "@fill/<n>" with n bytes of plain
    ASCII text lines (both unless data_dir is None), and "<ws>" with the workspace path."""
    if isinstance(value, dict):
        return {k: resolve(v, data_dir, ws) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, data_dir, ws) for v in value]
    if data_dir is not None and isinstance(value, str) and value.startswith("@fill/") and value[6:].isdigit():
        n = int(value[6:])  # a size test's text, made here so no large file is kept in the repo
        return (FILL * (n // len(FILL) + 1))[:n]
    if data_dir is not None and isinstance(value, str) and value.startswith("@data/"):
        path = os.path.join(data_dir, *value[len("@data/"):].split("/"))
        if not os.path.isfile(path):
            raise KeyError("%s does not exist under hook-cases/data/" % value)
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    if isinstance(value, str):
        return value.replace("<ws>", ws)
    return value


def run(command, cwd, stdin, timeout):
    """(exit code, stdout, stderr, timed out). python3 resolves to the interpreter running the checks."""
    argv = shlex.split(command)
    if argv and argv[0] == "python3":
        argv[0] = sys.executable
    try:
        p = subprocess.run(argv, cwd=cwd, input=stdin, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "", "", True
    return p.returncode, p.stdout, p.stderr, False


def snapshot(root):
    out = {}
    for d, _, files in os.walk(root):
        for f in files:
            p = os.path.join(d, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, root).replace(os.sep, "/")] = hashlib.sha256(fh.read()).hexdigest()
    return out


def changed(before, after):
    return sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))


def shape(event, obj):
    """None when the output is one this repo's hooks may print, else why not."""
    if event == "SessionStart":
        steps = obj.get("injectSteps")
        ok = set(obj) == {"injectSteps"} and isinstance(steps, list) and steps and all(
            isinstance(s, dict) and set(s) == {"systemMessage"} and isinstance(s["systemMessage"], dict)
            and set(s["systemMessage"]) == {"systemMessage"} and isinstance(s["systemMessage"]["systemMessage"], str)
            for s in steps)
        return None if ok else "SessionStart may print only injectSteps holding systemMessage text"
    keys, decision = SHAPES.get(event, (set(), None))
    if decision is None:
        return "%s hooks in this repo print nothing" % event
    if set(obj) - keys or obj.get("decision") != decision:
        return "%s may print only {decision: %s, reason}; got keys %s" % (event, decision, sorted(obj))
    return None


def judge(event, expect, rc, out, timed_out, timeout):
    """[(code, message)] problems with one hook run against its expectation."""
    if timed_out:
        return [("HKC-TIMEOUT", "the hook ran past its %ss timeout" % timeout)]
    problems = [] if rc == 0 else [("HKC-EXIT", "exit code %s; hooks here always exit 0" % rc)]
    text, want = out.strip(), expect.get("decision")
    if want == "none":
        if text not in NO_OPINION:
            problems.append(("HKC-DECISION", "printed %r; expected no output" % text[:140]))
        return problems
    try:
        obj = json.loads(text)
    except ValueError:
        obj = None
    if not isinstance(obj, dict):
        return problems + [("HKC-OUTPUT", "expected one JSON object, got %r" % text[:140])]
    why = shape(event, obj)
    if why:
        problems.append(("HKC-SHAPE", why))
    got = "inject" if "injectSteps" in obj else obj.get("decision")
    if got != want:
        problems.append(("HKC-DECISION", "decision %r; expected %r" % (got, want)))
    elif want in ("deny", "continue"):
        m = REASON.match(str(obj.get("reason", "")))
        if not m:
            problems.append(("HKC-REASON", "reason does not start with [CODE] and a sentence: %r" % str(obj.get("reason"))[:100]))
        elif expect.get("code") and m.group(1) != expect["code"]:
            problems.append(("HKC-CODE", "code %s; expected %s (%s)" % (m.group(1), expect["code"], str(obj.get("reason"))[:100])))
    return problems
