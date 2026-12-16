"""Shared hook engine for the starter recipes; each recipe carries a byte-identical scripts/_gate.py.
Purpose: decode file:// URIs, normalize structured and flat CLI hook payloads, enforce lead-only
  workspace writes, rotate lead across paused multi-session checkpoints, and cap Stop refusals at 3.
Reads: the hook JSON payload on stdin, .agents/recipe-optin.json, .agents/baseline_manifest.json,
  and .agents/state/ inside the workspace. Never opens or walks the artifact folder.
Writes: .agents/state/lead and .agents/state/stop-count (clearing paused on resume) during SessionStart or Stop.
Network: none
Exit codes: 0 on structured JSON envelopes or allowed calls; 2 on stderr refusal for flat CLI PreToolUse.
"""
import hashlib, json, os, re, sys  # noqa: E401

sys.dont_write_bytecode = True
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
try:
    import _wire as W
except ImportError:
    import wire as W

OPT_IN = os.path.join(".agents", "recipe-optin.json")
MAX_BYTES = 1000000
STOP_CAP = 3
READ_TOOLS = ("view_file", "view_file_outline", "view_code_item", "read_file", "list_dir", "find_by_name", "grep_search")
COORD_TOOLS = ("task_boundary", "notify_user", "ask_question", "send_message", "wait", "wait_5_seconds", "manage_subagents", "command_status", "update_focus", "update_steps")
WRITE_TOOLS = ("write_file", "edit_file", "write_to_file", "replace_file_content", "multi_replace_file_content", "sed_file", "notebook_edit", "edit_notebook")
PARTIAL_WRITE_TOOLS = ("edit_file", "replace_file_content", "multi_replace_file_content", "sed_file", "notebook_edit", "edit_notebook")
SHELL_TOOLS = ("run_command", "execute_command", "bash")
FINAL_REASONS = ("", "NO_TOOL_CALL", "MODEL_STOP")
_LAST_FLAT = False
_LAST_WS = None

def uri(p):
    if not isinstance(p, str):
        return ""
    return re.sub(rb"%([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), p[7:].encode("utf-8")).decode("utf-8", "replace") if p.startswith("file://") else p

def read_payload():
    global _LAST_FLAT
    try:
        p = W.normalize(json.loads(sys.stdin.buffer.read()))
        _LAST_FLAT = bool(isinstance(p, dict) and p.get("_flat_cli"))
        return p
    except Exception:
        _LAST_FLAT = False
        return None

def tool_and_args(payload):
    tc = (payload.get("toolCall") or {}) if isinstance(payload, dict) else {}
    name, args = tc.get("name") or "", tc.get("args")
    return name, (args if isinstance(args, dict) else {})

def script_ws():
    d = os.path.dirname(os.path.abspath(sys.argv[0] if sys.argv and sys.argv[0] else __file__))
    parent = os.path.dirname(d)
    return os.path.dirname(parent) if os.path.basename(parent) == ".agents" else None

def find_ws(payload):
    global _LAST_WS
    cands = []
    if isinstance(payload, dict):
        if isinstance(payload.get("cwd"), str) and payload["cwd"]:
            cands.append(uri(payload["cwd"]))
        for p in payload.get("workspacePaths") or []:
            if isinstance(p, str) and p:
                cands.append(uri(p))
    sw = script_ws()
    if sw:
        cands.append(sw)
    for c in cands:
        root = os.path.dirname(c) if os.path.basename(c) == ".agents" else c
        if root and os.path.isfile(os.path.join(root, OPT_IN)):
            _LAST_WS = os.path.realpath(root)
            return _LAST_WS
    _LAST_WS = None
    return None

def target_arg(args):
    for k in ("Path", "TargetFile"):
        if isinstance(args.get(k), str) and args[k]:
            return uri(args[k])
    vals = [uri(v) for k, v in args.items() if k not in ("Content", "CodeContent") and isinstance(v, str) and "\n" not in v]
    absv = [v for v in vals if v.startswith("/")]
    return absv[0] if len(absv) == 1 else ""

def own_artifact(args, payload, ws=None):
    folder = uri(payload.get("artifactDirectoryPath")) if isinstance(payload, dict) else ""
    t = target_arg(args)
    if not (folder and os.path.isabs(folder) and t and os.path.isabs(t)):
        return False
    rf, rt = os.path.realpath(folder), os.path.realpath(t)
    inside = lambda p, d: p == d or p.startswith(d.rstrip(os.sep) + os.sep)  # noqa: E731
    raw = list((payload.get("workspacePaths") if isinstance(payload, dict) else None) or [])
    raw.extend([payload.get("cwd") if isinstance(payload, dict) else None, ws, _LAST_WS, find_ws(payload), script_ws()])
    roots = [os.path.realpath(uri(r)) for r in raw if isinstance(r, str) and r]
    return rf != os.sep and rt != rf and inside(rt, rf) and not any(inside(rt, r) or inside(r, rf) for r in roots)

def over_cap(args):
    return any(isinstance(v, str) and len(v.encode("utf-8")) > MAX_BYTES for v in args.values())

def is_append(args):
    return str(args.get("Append", "")).lower() == "true"

def rel_posix(target, ws):
    if not target:
        return None
    joined = target if os.path.isabs(target) else os.path.join(ws, target)
    rel = os.path.relpath(os.path.realpath(joined), os.path.realpath(ws))
    return None if rel == ".." or rel.startswith(".." + os.sep) else rel.replace(os.sep, "/")

def check_subagent(args, allowed):
    many = args.get("Subagents")
    types = [s.get("TypeName") if isinstance(s, dict) else None for s in many] if isinstance(many, list) else [args.get("TypeName")]
    return bool(types) and all(t in allowed for t in types)

def deny(code, msg):
    return W.emit_deny(code, msg, _LAST_FLAT)

def emit_stop(ws, reason):
    record_stop_refusal(ws)
    return W.emit_stop(reason, _LAST_FLAT)

def run_session(banner):
    try:
        payload = read_payload()
        ws = find_ws(payload)
        if ws is None:
            return 0
        conv = payload.get("conversationId") if isinstance(payload, dict) else None
        sdir, note = os.path.join(ws, ".agents", "state"), ""
        if isinstance(conv, str) and conv:
            os.makedirs(sdir, exist_ok=True)
            paused = os.path.join(sdir, "paused")
            if os.path.isfile(paused):
                with open(os.path.join(sdir, "lead"), "w", encoding="utf-8") as f:
                    f.write(conv + "\n")
                os.remove(paused)
                sc = os.path.join(sdir, "stop-count")
                if os.path.exists(sc):
                    os.remove(sc)
                note = " [Resumed from paused checkpoint]"
            else:
                try:
                    fd = os.open(os.path.join(sdir, "lead"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
                    with os.fdopen(fd, "w", encoding="utf-8") as f:
                        f.write(conv + "\n")
                except OSError:
                    pass
        return W.emit_banner(banner + note, _LAST_FLAT)
    except Exception:
        return 0

def is_lead(payload, ws):
    lpath = os.path.join(ws, ".agents", "state", "lead")
    if not os.path.isfile(lpath):
        return True
    with open(lpath, encoding="utf-8") as f:
        lead = f.read().strip()
    conv = payload.get("conversationId") if isinstance(payload, dict) else None
    return bool(lead) and isinstance(conv, str) and bool(conv) and lead == conv

def workspace_changed(ws):
    mpath = os.path.join(ws, ".agents", "baseline_manifest.json")
    if not os.path.isfile(mpath):
        return True
    with open(mpath, encoding="utf-8") as f:
        base = json.load(f)
    cur = {}
    for root, dirs, files in os.walk(ws):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for fn in files:
            full = os.path.join(root, fn)
            with open(full, "rb") as fh:
                cur[os.path.relpath(full, ws).replace(os.sep, "/")] = hashlib.sha256(fh.read()).hexdigest()
    return cur != base

def stop_count(ws):
    try:
        with open(os.path.join(ws, ".agents", "state", "stop-count"), encoding="utf-8") as f:
            return int(f.read().strip() or "0")
    except (OSError, ValueError):
        return 0

def record_stop_refusal(ws):
    sdir = os.path.join(ws, ".agents", "state")
    os.makedirs(sdir, exist_ok=True)
    with open(os.path.join(sdir, "stop-count"), "w", encoding="utf-8") as f:
        f.write("%d\n" % (stop_count(ws) + 1))

def should_check_stop(payload, ws, require_change=True):
    forced = isinstance(payload, dict) and bool(payload.get("forceCheck")) and not payload.get("conversationId")
    if not isinstance(payload, dict) or not (is_lead(payload, ws) or forced):
        return False
    reason = str(payload.get("terminationReason") or "").upper()
    if payload.get("fullyIdle") is False or reason not in FINAL_REASONS or stop_count(ws) >= STOP_CAP:
        return False
    return True if (not require_change or payload.get("forceCheck")) else workspace_changed(ws)
