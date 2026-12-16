"""PreToolUse gate for Recipe 04 (Adversarial Research Critic).

Purpose: protect sources.md and rule files so only the lead session revises memo.md rather than
  altering the source evidence, while allowing read tools, memo-critic, and own-artifact writes.
Reads: the PreToolUse JSON payload on stdin and .agents/recipe-optin.json.
Writes: nothing on disk; prints a deny JSON object on refusal or nothing when allowed.
Network: none
Exit codes: 0 always; internal errors fail closed with [G9].
"""
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate as G  # noqa: E402

SUBAGENTS = ("memo-critic",)
ALLOWED_WRITES = ("write_file", "edit_file", "write_to_file", "replace_file_content", "multi_replace_file_content")
PATCH_UPD_RE = re.compile(r"^\*\*\* Update File:\s*(.+?)\s*$")


def _over_cap(args, existing_path=None):
    if G.over_cap(args):
        return True
    total, stack = 0, [args]
    while stack:
        cur = stack.pop()
        if isinstance(cur, str):
            b = len(cur.encode("utf-8"))
            if b > G.MAX_BYTES:
                return True
            total += b
        elif isinstance(cur, dict):
            stack.extend(cur.values())
        elif isinstance(cur, (list, tuple)):
            stack.extend(cur)
    if total > G.MAX_BYTES:
        return True
    if existing_path and G.is_append(args) and os.path.isfile(existing_path):
        return os.path.getsize(existing_path) + total > G.MAX_BYTES
    return False


def _check_patch(args, ws):
    patch = args.get("patch") if isinstance(args.get("patch"), str) else (args.get("Patch") if isinstance(args.get("Patch"), str) else None)
    if patch is None:
        return None
    updates = []
    for line in patch.splitlines():
        if line.startswith(("*** Add File:", "*** Delete File:", "*** Move to:")):
            return ("CRIT-SCOPE", "Only 'memo.md' may be modified; adding, deleting, or moving files is blocked.")
        m = PATCH_UPD_RE.match(line)
        if m:
            updates.append(m.group(1))
    if not updates:
        return ("CRIT-TOOL", "Malformed patch payload without an explicit '*** Update File:' header.")
    for raw_p in updates:
        rel_p = G.rel_posix(raw_p, ws)
        if not rel_p or rel_p.lower() != "memo.md":
            return ("CRIT-SCOPE", "Only 'memo.md' may be modified; '%s' is read-only." % (rel_p or raw_p))
    return None


def decide(payload, ws):
    tool = payload.get("toolCall") if isinstance(payload, dict) else None
    if not isinstance(tool, dict):
        return ("G9", "Malformed toolCall payload.")
    name = tool.get("name") or ""
    args = tool.get("args") if isinstance(tool.get("args"), dict) else {}
    if name in G.READ_TOOLS or name in G.COORD_TOOLS:
        return None
    if name == "invoke_subagent":
        if G.check_subagent(args, SUBAGENTS):
            return None
        return ("CRIT-AGENT", "Dispatch only the read-only '%s' subagent." % SUBAGENTS[0])
    if name in G.SHELL_TOOLS or name == "send_command_input":
        return ("CRIT-CMD", "Shell commands are blocked during memo critique; use structured file tools on memo.md.")
    if name in G.WRITE_TOOLS:
        if G.own_artifact(args, payload):
            return ("G3d", "Artifact write exceeds the 1 MB cap.") if _over_cap(args) else None
        if not G.is_lead(payload, ws):
            return ("G2b", "Only the lead session may write memo.md; subagents are read-only.")
        if name not in ALLOWED_WRITES:
            return ("CRIT-TOOL", "Tool '%s' is not permitted on workspace notes." % name)
        target = G.target_arg(args)
        rel = G.rel_posix(target, ws)
        abs_target = os.path.join(ws, *rel.split("/")) if rel else None
        if _over_cap(args, abs_target):
            return ("G3d", "Write exceeds the 1 MB size cap.")
        patch_err = _check_patch(args, ws)
        if patch_err:
            return patch_err
        if not rel or rel.lower() != "memo.md":
            return ("CRIT-SCOPE", "Only 'memo.md' may be modified; '%s' (including sources.md and rule files) is read-only." % (rel or target))
        return None
    return ("G7", "Tool '%s' is outside the Adversarial Research Critic tool list." % name)


def main():
    payload = G.read_payload()
    ws = G.find_ws(payload)
    if ws is None:
        return 0
    try:
        verdict = decide(payload, ws)
    except Exception:
        verdict = ("G9", "Gate error.")
    if verdict:
        return G.deny(verdict[0], verdict[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
