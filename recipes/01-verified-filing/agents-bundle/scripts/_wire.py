"""Runtime-neutral hook wire translator; copied byte-for-byte to scripts/_wire.py.

Purpose: translate between structured toolCall hook JSON envelopes and flat CLI hook JSON envelopes
  (tool_name / tool_input / cwd / session_id) so one set of Python gate and tie-out scripts runs
  unchanged across desktop, IDE, and terminal agent runtimes.
Reads: parsed JSON dictionaries passed in memory by _gate.py or tie-out scripts.
Writes: hook responses to stdout or stderr according to the caller's envelope protocol.
Network: none
Exit codes: 0 for structured JSON envelopes or allowed calls; 2 on stderr refusal for flat CLI PreToolUse.
"""
import json
import os
import sys

sys.dont_write_bytecode = True

FLAT_KEYS = ("tool_name", "tool_input", "hook_event_name", "stop_hook_active", "session_id")
PATH_KEYS = ("file_path", "path", "notebook_path", "Path", "TargetFile")


def is_flat(payload):
    return isinstance(payload, dict) and "toolCall" not in payload and any(k in payload for k in FLAT_KEYS)


def _abs_path(fp, cwd):
    if isinstance(fp, str) and fp and not fp.startswith("file://") and not os.path.isabs(fp) and isinstance(cwd, str) and os.path.isabs(cwd):
        return os.path.join(cwd, fp)
    return fp if isinstance(fp, str) else ""


def _texts(val, skip=()):
    if isinstance(val, str):
        return [val]
    if isinstance(val, dict):
        out = []
        for k, v in val.items():
            if k not in skip:
                out.extend(_texts(v))
        return out
    if isinstance(val, list):
        out = []
        for item in val:
            out.extend(_texts(item))
        return out
    return []


def _patch_target(raw_in, fp, cwd):
    patch = raw_in if isinstance(raw_in, str) else ((raw_in.get("patch") or raw_in.get("input") or raw_in.get("diff") or "") if isinstance(raw_in, dict) else "")
    if not isinstance(patch, str) or not patch.strip():
        return None
    targets, in_hunk = set(), False
    for line in patch.splitlines():
        if line.startswith("*** "):
            in_hunk = False
            if line in ("*** Begin Patch", "*** End Patch", "*** End of File"):
                continue
            if line.startswith("*** Update File:"):
                p = line[len("*** Update File:"):].strip()
                if not p:
                    return None
                targets.add(os.path.normpath(_abs_path(p, cwd)))
                continue
            return None
        if line.startswith("@@"):
            in_hunk = True
        elif line and (not in_hunk or line[0] not in " +-\\"):
            return None
    if len(targets) != 1:
        return None
    only = next(iter(targets))
    return only if (not fp or os.path.normpath(fp) == only) else None


def _map_tool(name, raw_in, cwd=""):
    ti = raw_in if isinstance(raw_in, dict) else {}
    raw_fp = next((ti[k] for k in PATH_KEYS if isinstance(ti.get(k), str) and ti[k]), "")
    fp = _abs_path(raw_fp, cwd)
    if not fp and name in ("Glob", "LS", "Grep", "list_dir", "grep_search") and isinstance(cwd, str) and os.path.isabs(cwd):
        fp = cwd
    blob = "\n".join(_texts(raw_in, PATH_KEYS))
    if name in ("Write", "write_file"):
        txt = ti.get("Content") if isinstance(ti.get("Content"), str) else (ti.get("content") if isinstance(ti.get("content"), str) else "")
        mode = {"Append": "true"} if str(ti.get("Append", ti.get("append", ""))).lower() == "true" else {"Overwrite": str(ti.get("Overwrite", "true"))}
        return {"name": "write_file", "args": dict({"Path": fp, "Content": txt}, **mode)}
    if name in ("Edit", "MultiEdit", "NotebookEdit", "edit_file"):
        return {"name": "edit_file", "args": {"Path": fp, "TargetFile": fp, "Content": blob}}
    if name == "apply_patch":
        pt = _patch_target(raw_in, fp, cwd)
        if pt is not None:
            return {"name": "edit_file", "args": {"Path": pt, "TargetFile": pt, "Content": blob}}
        return {"name": "apply_patch", "args": {"Path": fp, "TargetFile": fp, "Content": blob}}
    if name == "read_file":
        return {"name": "read_file", "args": {"Path": fp}}
    if name in ("Read", "View", "view_file"):
        return {"name": "view_file", "args": {"Path": fp}}
    if name in ("Glob", "LS"):
        return {"name": "list_dir", "args": {"DirectoryPath": fp}}
    if name == "Grep":
        return {"name": "grep_search", "args": {"SearchPath": fp}}
    if name in ("Bash", "exec_command", "shell", "local_shell"):
        return {"name": "run_command", "args": {"CommandLine": ti.get("command") or ti.get("cmd") or ""}}
    if name in ("Task", "Agent"):
        sub = ti.get("subagent_type") or ti.get("agent") or ti.get("name") or ""
        return {"name": "invoke_subagent", "args": {"TypeName": sub}}
    if name == "TodoWrite":
        return {"name": "update_steps", "args": {}}
    if name == "AskUserQuestion":
        return {"name": "ask_question", "args": {}}
    return {"name": name, "args": dict(ti)}


def normalize(payload):
    """Return a normalized shallow copy carrying _flat_cli=True when sent by a flat CLI hook runner."""
    if not is_flat(payload):
        return payload
    out = dict(payload)
    out["_flat_cli"] = True
    cwd = out.get("cwd") if isinstance(out.get("cwd"), str) else ""
    if not out.get("workspacePaths") and cwd:
        out["workspacePaths"] = [cwd]
    if not out.get("conversationId") and isinstance(out.get("session_id"), str) and out["session_id"]:
        out["conversationId"] = out["session_id"]
    if "tool_name" in out:
        out["toolCall"] = _map_tool(str(out.get("tool_name") or ""), out.get("tool_input"), cwd)
    return out


def emit_deny(code, msg, flat_cli=False):
    text = "[%s] %s" % (code, msg)
    if flat_cli:
        sys.stderr.write(text + "\n")
        return 2
    sys.stdout.write(json.dumps({"decision": "deny", "reason": text}) + "\n")
    return 0


def stop_json(reason, flat_cli=False):
    return json.dumps({"decision": "block" if flat_cli else "continue", "reason": reason})


def emit_stop(reason, flat_cli=False):
    sys.stdout.write(stop_json(reason, flat_cli) + "\n")
    return 0


def emit_banner(text, flat_cli=False):
    if flat_cli:
        sys.stdout.write(text + "\n")
        return 0
    sys.stdout.write(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": text}}]}) + "\n")
    return 0
