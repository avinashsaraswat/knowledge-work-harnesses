"""Shared hook engine for the desks; each plugin carries a byte-identical copy as scripts/_gate.py.
Purpose: refuse the tool calls a desk's policy.json forbids (codes G0-G9), print the SessionStart
  banner, record the lead conversation, rotate lead across paused checkpoints, and adapt wire formats.
Reads: the payload on stdin; policy.json beside the calling script; in the opted-in workspace the
  opt-in file, .desk/baseline.json, .desk/state/ and a write's target, its size before its text.
Writes: .desk/state/lead (when absent or when .desk/state/paused is cleared on resume); callbacks write .desk/state/.
Network: none
Exit codes: 0 on structured JSON envelopes or allowed calls; 2 on stderr refusal for flat CLI PreToolUse.
"""
import json, os, re, sys  # noqa: E401

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import _wire as W
except ImportError:
    import wire as W

R_G3 = "Could not determine the target or the resulting file."
R_G3D = ("G3d", "This desk writes files under a size cap; the write was refused before it reached the disk.")
R_G8 = "Before the workbook is written only the lead reads it; after, only the lead reads the evidence."

def _read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()
def _script_dir():
    return os.path.dirname(os.path.abspath(sys.argv[0] if sys.argv and sys.argv[0] else __file__))
def load_policy():
    return json.loads(_read(os.path.join(_script_dir(), "policy.json")))
def _uri(p):
    return re.sub(rb"%([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), p[7:].encode("utf-8")).decode("utf-8", "replace") if p.startswith("file://") else p
def _plugin_ws():
    parent = os.path.dirname(os.path.dirname(_script_dir()))
    return os.path.dirname(os.path.dirname(parent)) if parent.endswith(os.sep + os.path.join(".agents", "plugins")) else None
def find_root(payload, opt_in):
    paths = payload.get("workspacePaths") if isinstance(payload, dict) else None
    roots = [_uri(p) for p in paths if isinstance(p, str) and p] if isinstance(paths, list) else []
    flat = isinstance(payload, dict) and bool(payload.get("_flat_cli") or payload.get("cwd"))
    for r in list(roots) if flat else ():
        cur = os.path.abspath(r)
        while cur != os.path.dirname(cur) and not os.path.exists(os.path.join(cur, ".git")):
            cur = os.path.dirname(cur)
            roots.append(cur)
    if (not roots or flat) and _plugin_ws():
        roots.append(_plugin_ws())
    return next((r for r in roots if os.path.isfile(os.path.join(r, opt_in))), None)
def is_lead(payload, state_dir):
    path = os.path.join(state_dir, "lead")
    lead = _read(path).strip() if os.path.exists(path) else None
    return lead is None or (bool(lead) and lead == payload.get("conversationId"))
def _list(policy, key, default=()):
    value = policy.get(key, list(default))
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError("policy key %s must be a list of strings" % key)
    return value
def _rx(template, optin, glob=True):
    out, globs = [], {"**": ".*", "*": "[^/]*", "?": "[^/]"} if glob else {}
    for part in re.split(r"(\{\w+\})", template):
        tail = "(?:/.*)?" if glob and part.endswith("/**") else ""
        if re.fullmatch(r"\{\w+\}", part):
            out.append(re.escape(str(optin[part[1:-1]])))
        else:
            for tok in re.findall(r"\*\*|\*|\?|[^*?]+", part[:-3] if tail else part):
                out.append(globs.get(tok) or re.escape(tok))
        out.append(tail)
    return re.compile("".join(out), re.S)
def _rel(path, root):
    rel = os.path.relpath(os.path.realpath(path), os.path.realpath(root)) if os.path.isabs(path) else ".."
    return None if rel == ".." or rel.startswith(".." + os.sep) else rel.replace(os.sep, "/")
def _target(args):
    if isinstance(args.get("Path"), str) and args["Path"]:
        return _uri(args["Path"])
    found = [v for v in set(_uri(v) for k, v in args.items() if k != "Content" and isinstance(v, str) and "\n" not in v) if v.startswith("/")]
    return found[0] if len(found) == 1 else None
def _own_artifact(args, payload, root=None):
    folder, target = payload.get("artifactDirectoryPath") if isinstance(payload, dict) else None, _target(args)
    if not (isinstance(folder, str) and os.path.isabs(_uri(folder)) and target and os.path.isabs(target)):
        return False
    folder, t = os.path.realpath(_uri(folder)), os.path.realpath(target)
    _inside = lambda p, d: p == d or p.startswith(d.rstrip(os.sep) + os.sep)  # noqa: E731
    cands = list((payload.get("workspacePaths") if isinstance(payload, dict) else None) or []) + [payload.get("cwd") if isinstance(payload, dict) else None, root, _plugin_ws()]
    roots = [os.path.realpath(_uri(r)) for r in cands if isinstance(r, str) and r]
    return folder != os.sep and t != folder and _inside(t, folder) and not any(_inside(t, r) or _inside(r, folder) for r in roots)
def _over_cap(texts, policy, kept=0):
    cap = policy.get("max_write_bytes", 1000000)
    return any(len(t) > cap or kept + len(t.encode("utf-8")) > cap for t in texts)
def _write(args, payload, policy, root, optin, state_dir, content_check, on_pass):
    if policy.get("lead_writes_only") is True and payload.get("conversationId") and not is_lead(payload, state_dir):
        return ("G2b", "Only the lead conversation writes workspace files; subagents report back.")
    target, content = _target(args), args.get("Content")
    rel = _rel(target, root) if target else None
    if rel is None or not isinstance(content, str):
        return ("G3", R_G3)
    entry = next((e for e in policy.get("writable", []) if ("path" in e and _rx(e["path"], optin, False).fullmatch(rel)) or ("glob" in e and _rx(e["glob"], optin).fullmatch(rel))), None)
    if entry is None or any(_rx(p, optin).fullmatch(rel) for p in _list(policy, "protected")):
        return ("G3a", policy.get("scope_reason", "This desk writes only the files its policy lists."))
    path = os.path.join(os.path.realpath(root), *rel.split("/"))
    exists = os.path.lexists(path)
    if not exists and entry.get("create") is not True:
        return ("G3b", policy.get("create_denied_reason", "This desk creates no files."))
    appending, replacing = (str(args.get(k)).lower() == "true" for k in ("Append", "Overwrite"))
    if (appending and replacing) or (exists and not (appending or replacing)):
        return ("G3", R_G3)
    kept = os.path.getsize(path) if appending and os.path.isfile(path) else 0
    if _over_cap([content], policy, kept):
        return R_G3D
    try:
        before = _read(path) if exists else None
    except (OSError, UnicodeDecodeError):
        return ("G3", R_G3)
    after = (before or "") + content if appending else content
    check = entry.get("check")
    if check is not None:
        bpath = os.path.join(root, ".desk", "baseline.json")
        res = content_check(check, rel, before, after, optin, json.loads(_read(bpath)) if os.path.isfile(bpath) else None, state_dir)
        if res is not None:
            return (str(res[0]), str(res[1]))
    if on_pass is not None:
        on_pass(check, rel, payload, state_dir)
    return None
def _phase(name, args, payload, policy, root, state_dir):
    if policy.get("phase_reads") is not True or not os.path.exists(os.path.join(state_dir, "lead")) or is_lead(payload, state_dir):
        return None
    written = os.path.exists(os.path.join(state_dir, policy.get("phase_marker", "workbook-written")))
    folder = (policy.get("phase_after", "evidence") if written else policy.get("phase_before", "workbook")).strip("/").lower()
    listing = name in _list(policy, "listing_tools", ("list_dir", "find_by_name"))
    for key, v in args.items():
        if isinstance(v, str) and v and "\n" not in v and re.search(r"(?i)path|dir|file", key):
            rel = (_rel(os.path.join(root, _uri(v)), root) or "..").lower()
            if rel == folder or rel.startswith(folder + "/") or (not listing and (rel == "." or folder.startswith(rel + "/"))):
                return ("G8", policy.get("phase_reason", R_G8))
    return None
def _decide(payload, policy, root, content_check, on_pass):
    name, args = payload["toolCall"]["name"], payload["toolCall"].get("args") or {}
    optin = json.loads(_read(os.path.join(root, policy["opt_in"])))
    if not isinstance(name, str) or not isinstance(args, dict) or not isinstance(optin, dict):
        raise ValueError("unreadable tool call or opt-in file")
    state_dir, writes = os.path.join(root, ".desk", "state"), _list(policy, "partial_write_tools")
    if name in _list(policy, "read_tools") or name in _list(policy, "coordination_tools"):
        return _phase(name, args, payload, policy, root, state_dir) if name in _list(policy, "read_tools") else None
    if (name == policy.get("full_write_tool", "write_file") or name in writes) and _own_artifact(args, payload, root):
        return R_G3D if _over_cap([v for v in args.values() if isinstance(v, str)], policy) else None
    if name == policy.get("subagent_tool", "invoke_subagent"):
        agents, many = _list(policy, "subagents"), args.get("Subagents")
        types = [s.get("TypeName") if isinstance(s, dict) else None for s in many] if isinstance(many, list) else [args.get("TypeName")]
        return None if (types and all(t in agents for t in types)) else ("G2a", "This desk dispatches only its own agents: %s." % ", ".join(agents))
    if name in writes:
        return ("G3c", "This desk accepts only full-file writes, which it checks.")
    if name == policy.get("full_write_tool", "write_file"):
        return _write(args, payload, policy, root, optin, state_dir, content_check, on_pass)
    if name in _list(policy, "command_tools", ("run_command",)):
        return ("G6", "This desk runs no commands; its checks run as hooks.")
    return ("G7", "Not on this desk's tool list: %s." % re.sub(r"[^\w.:/-]", "?", name)[:80])
def read_payload():
    try:
        return W.normalize(json.loads(sys.stdin.buffer.read()))
    except Exception:
        return None
def main(content_check=None, on_pass=None):
    payload = read_payload()
    try:
        policy = load_policy()
        root = find_root(payload, policy["opt_in"])
    except Exception:
        policy, root = None, find_root(payload, os.path.join(".desk", os.path.basename(os.path.dirname(_script_dir())) + ".json"))
    if root is None:
        return 0
    try:
        verdict = _decide(payload, policy, root, content_check, on_pass)
    except Exception:
        verdict = ("G9", "Gate error.")
    return W.emit_deny(verdict[0], verdict[1], bool(isinstance(payload, dict) and payload.get("_flat_cli"))) if verdict else 0
def session_main():
    try:
        payload, policy = read_payload(), load_policy()
        root = find_root(payload, policy["opt_in"])
    except Exception:
        return 0
    if root is None:
        return 0
    note, conv, sdir = "", payload.get("conversationId"), os.path.join(root, ".desk", "state")
    try:
        if isinstance(conv, str) and conv:
            os.makedirs(sdir, exist_ok=True)
            paused, lpath, sc = (os.path.join(sdir, n) for n in ("paused", "lead", "stop-count"))
            if os.path.isfile(paused):
                with open(lpath, "w", encoding="utf-8") as f:
                    f.write(conv + "\n")
                for p in (paused, sc):
                    if os.path.exists(p):
                        os.remove(p)
                note = " [Resumed from paused checkpoint]"
            else:
                with os.fdopen(os.open(lpath, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644), "w", encoding="utf-8") as f:
                    f.write(conv + "\n")
    except Exception:
        pass
    b = policy.get("banner")
    return W.emit_banner(b + note, bool(isinstance(payload, dict) and payload.get("_flat_cli"))) if isinstance(b, str) and b else 0
