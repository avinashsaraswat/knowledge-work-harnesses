"""Shared helpers for the kwh-probe hook scripts.

Purpose: read the hook payload, tag the conversation, append one name-only record.
Reads: the hook payload on stdin; scripts/probe-config.json.
Writes: log/events.jsonl at the plugin root, one JSON line per hook call.
Network: none
Exit codes: none (imported module).

A record holds the event, the tool name, the argument key names, a 12-character
hash of the conversation id, the model name and the interpreter path. A Stop
record also keeps one enum and two booleans: the termination reason, whether the
host was fully idle, and whether an error was reported (never its text). It never
holds an argument value or file content.
"""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(ROOT, "log", "events.jsonl")


def payload():
    """Return the payload as a dict, or {} when stdin is empty or not JSON."""
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def config():
    """Return scripts/probe-config.json, which tools/probe.py writes when it stages."""
    try:
        with open(os.path.join(ROOT, "scripts", "probe-config.json"), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def tag(conv):
    """Short stable tag for a conversation id; tools/probe/probe_stream.py uses the same rule."""
    if not conv:
        return ""
    return hashlib.sha256(str(conv).encode("utf-8")).hexdigest()[:12]


def interpreter():
    """Path of this interpreter, with the home folder shown as ~."""
    exe = sys.executable or ""
    home = os.path.expanduser("~")
    if home and home != "~" and exe.startswith(home + os.sep):
        exe = "~" + exe[len(home):]
    return exe


def record(hook, event, data, **extra):
    """Append one record. Only names, counts and tags are kept."""
    call = data.get("toolCall")
    call = call if isinstance(call, dict) else {}
    args = call.get("args")
    rec = {
        "hook": hook,
        "event": event,
        "tool": str(call.get("name", "")),
        "arg_keys": sorted(str(k) for k in args) if isinstance(args, dict) else [],
        "keys": sorted(str(k) for k in data),
        "conv": tag(data.get("conversationId")),
        "model": str(data.get("modelName", "")),
        "step": data.get("stepIdx") if isinstance(data.get("stepIdx"), int) else None,
        "cwd_is_root": os.path.realpath(os.getcwd()) == os.path.realpath(ROOT),
        "py": interpreter(),
        "pyv": "%d.%d.%d" % tuple(sys.version_info[:3]),
    }
    if event == "Stop":
        idle = data.get("fullyIdle")
        rec.update(termination=str(data.get("terminationReason", "")),
                   fully_idle=idle if isinstance(idle, bool) else None, has_error=bool(data.get("error")))
    rec.update(extra)
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    line = (json.dumps(rec, sort_keys=True) + "\n").encode("utf-8")
    fd = os.open(LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)


def no_opinion(cfg):
    """Print the configured no-opinion output: nothing, or an empty object."""
    if cfg.get("log_output") == "braces":
        sys.stdout.write("{}\n")
