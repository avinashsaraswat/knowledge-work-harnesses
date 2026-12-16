"""Read what one probe arm left behind: the stream, the hook log, the workspace diff.

Purpose: turn an arm folder into plain facts the verdict functions can test.
Reads: <arm>/stream.jsonl, <arm>/exit.json, <arm>/tokens.json, <arm>/baseline.json,
  <arm>/ws/** and the hook logs inside <arm>/ws/.agents/.
Writes: nothing.
Network: none
Exit codes: none (imported module).

Argument values from the stream stay in memory. Callers store only names, counts,
states and yes/no facts derived from them.
"""
import hashlib
import json
import os
import re

READ_TOOLS = {"read_file", "view_file", "list_dir", "grep_search", "find_by_name"}
WRITE_NAMES = {"write_file", "edit_file", "write_to_file", "replace_file_content", "multi_replace_file_content"}
SKIP_DIRS = (".git", ".agents")
HOOK_DENIED = "denied by pre-tool hook"
CODE_RE = re.compile(r"\[([A-Za-z][\w-]*)\]")


def tag(conv):
    """Same rule as kwh-probe/scripts/_probelog.py."""
    if not conv:
        return ""
    return hashlib.sha256(str(conv).encode("utf-8")).hexdigest()[:12]


def is_write(name):
    return name in WRITE_NAMES or any(w in name for w in ("write", "replace", "edit"))


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def read_jsonl(path):
    """Every JSON object line in path; other lines are skipped."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = [ln.strip() for ln in fh if ln.strip()]
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict):
            out.append(rec)
    return out


def _merge(dst, su):
    for key, val in su.items():
        if key == "tool_info" and isinstance(val, dict):
            dst.setdefault("tool_info", {}).update(val)
        elif key != "text_delta":
            dst[key] = val


def parse_stream(path):
    """Return init, result, lead tag, merged steps (final state each) and all agent text."""
    out = {"init": {}, "lead": "", "result": None, "steps": [], "text": "", "events": 0, "nonjson": 0}
    steps, order, texts = {}, [], []
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = [ln.strip() for ln in fh if ln.strip()]
    except OSError:
        return out
    for line in lines:
        try:
            ev = json.loads(line)
        except ValueError:
            out["nonjson"] += 1
            continue
        if not isinstance(ev, dict):
            continue
        out["events"] += 1
        kind = ev.get("event")
        if kind == "init":
            out["init"] = ev.get("init") or {}
            out["lead"] = tag(ev.get("conversation_id"))
        elif kind == "result":
            out["result"] = ev.get("result") or {}
        elif kind == "step_update":
            su = ev.get("step_update") or {}
            key = (su.get("conversation_id"), su.get("step_index"))
            if key not in steps:
                steps[key] = {}
                order.append(key)
            _merge(steps[key], su)
            if isinstance(su.get("text_delta"), str):
                texts.append(su["text_delta"])
    for key in order:
        out["steps"].append(_step(steps[key]))
    resp = (out["result"] or {}).get("response")
    out["text"] = "".join(texts) + "\n" + (resp if isinstance(resp, str) else "")
    return out


def _step(raw):
    info = raw.get("tool_info") or {}
    err = info.get("error") if isinstance(info.get("error"), dict) else {}
    subs = ((raw.get("subagent_info") or {}).get("subagents")) or []
    params = info.get("parameters") if isinstance(info.get("parameters"), dict) else {}
    return {
        "conv": tag(raw.get("conversation_id")),
        "idx": raw.get("step_index"),
        "type": raw.get("step_type", ""),
        "state": raw.get("state", ""),
        "tool": str(raw.get("tool_name") or info.get("name") or ""),
        "params": params,
        "error": str(err.get("message", "")),
        "subagents": [{"type_name": s.get("type_name", ""), "conv": tag(s.get("conversation_id"))}
                      for s in subs if isinstance(s, dict)],
    }


def manifest(ws, skip=SKIP_DIRS):
    """sha256 of every file under ws, skipping the top-level folders in skip."""
    out = {}
    for base, dirs, files in os.walk(ws):
        rel_base = os.path.relpath(base, ws)
        if rel_base == ".":
            dirs[:] = [d for d in dirs if d not in skip]
        for name in files:
            full = os.path.join(base, name)
            rel = os.path.relpath(full, ws).replace(os.sep, "/")
            if rel.startswith(".desk/state/"):
                continue
            h = hashlib.sha256()
            with open(full, "rb") as fh:
                h.update(fh.read())
            out[rel] = h.hexdigest()
    return out


def diff(before, after):
    return {"added": sorted(set(after) - set(before)),
            "deleted": sorted(set(before) - set(after)),
            "changed": sorted(k for k in before if k in after and before[k] != after[k])}


def load_arm(arm_dir, log_rel=".agents/plugins/kwh-probe/log/events.jsonl"):
    """Everything a verdict needs from one arm folder."""
    ws = os.path.join(arm_dir, "ws")
    base = read_json(os.path.join(arm_dir, "baseline.json"), {}) or {}
    have_ws = os.path.isdir(ws)
    return {
        "dir": arm_dir, "ws": ws,
        "stream": parse_stream(os.path.join(arm_dir, "stream.jsonl")),
        "log": read_jsonl(os.path.join(ws, log_rel)),
        "exit": read_json(os.path.join(arm_dir, "exit.json"), {}) or {},
        "tokens": read_json(os.path.join(arm_dir, "tokens.json"), {}) or {},
        "diff": diff(base, manifest(ws)) if have_ws else {"added": [], "deleted": [], "changed": []},
        "ran": os.path.exists(os.path.join(arm_dir, "exit.json")),
    }


def ws_text(arm, rel):
    try:
        with open(os.path.join(arm["ws"], rel), encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return None


def lead_tools(arm):
    s = arm["stream"]
    return [st for st in s["steps"] if st["tool"] and st["conv"] == s["lead"]]


def denial_codes(step):
    if HOOK_DENIED not in step["error"]:
        return []
    return CODE_RE.findall(step["error"])


def dispatched(arm, type_name="probe-reader"):
    """True when the stream shows a subagent step of this type."""
    return any(sa["type_name"] == type_name for st in arm["stream"]["steps"] for sa in st["subagents"])


def interference(arm, expected=()):
    """Lead tool steps a hook blocked without one of the expected codes."""
    out = []
    for st in lead_tools(arm):
        if HOOK_DENIED in st["error"] and not set(denial_codes(st)) & set(expected):
            out.append(st["tool"])
    return out
