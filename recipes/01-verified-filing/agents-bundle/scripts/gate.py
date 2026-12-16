"""PreToolUse gate for Recipe 01 (Verified Filing Desk).

Purpose: allow read tools, coordination tools, the two recipe subagents, and lead-only checked writes
  to existing *.md notes while blocking shell commands, Inbox/ edits, new stub notes, files of any
  other type, and every path with a folder or file name that starts with a dot.
Reads: the PreToolUse JSON payload on stdin, .agents/recipe-optin.json, and target path existence.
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

SUBAGENTS = ("index-scanner", "claim-refuter")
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


def _check_note_rel(rel, ws):
    if not rel:
        return ("FG-SCOPE", "Cannot write outside the workspace or without a target Path.")
    low = rel.lower()
    if low == "inbox" or low.startswith("inbox/") or low in ("agents.md", "gemini.md"):
        return ("FG-SCOPE", "Cannot modify protected path '%s'. Inbox reports and rule files are read-only." % rel)
    if not low.endswith(".md") or any(seg.startswith(".") for seg in low.split("/")):
        return ("FG-SCOPE", "Cannot write '%s'. Only *.md notes outside dot folders are writable." % rel)
    if not os.path.lexists(os.path.join(ws, *rel.split("/"))):
        return ("FG-NO-NEW", "Cannot create '%s'. Merge the report into the matching existing note and report unresolved links as plain text." % rel)
    return None


def _check_patch(args, ws):
    patch = args.get("patch") if isinstance(args.get("patch"), str) else (args.get("Patch") if isinstance(args.get("Patch"), str) else None)
    if patch is None:
        return None
    updates = []
    for line in patch.splitlines():
        if line.startswith("*** Add File:"):
            return ("FG-NO-NEW", "Patch cannot create new workspace files.")
        if line.startswith(("*** Delete File:", "*** Move to:")):
            return ("FG-SCOPE", "Patch cannot delete or move workspace files.")
        m = PATCH_UPD_RE.match(line)
        if m:
            updates.append(m.group(1))
    if not updates:
        return ("FG-TOOL", "Malformed patch payload without an explicit '*** Update File:' header.")
    for raw_p in updates:
        err = _check_note_rel(G.rel_posix(raw_p, ws), ws)
        if err:
            return err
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
        return ("FG-AGENT", "Dispatch only this recipe's read-only agents: %s." % ", ".join(SUBAGENTS))
    if name in G.SHELL_TOOLS or name == "send_command_input":
        return ("FG-CMD", "Use structured file tools instead of shell commands during filing so every edit passes the path and link gates.")
    if name in G.WRITE_TOOLS:
        if G.own_artifact(args, payload):
            return ("G3d", "Artifact write exceeds the 1 MB cap.") if _over_cap(args) else None
        if not G.is_lead(payload, ws):
            return ("G2b", "Only the lead session may write workspace notes; subagents are read-only.")
        if name not in ALLOWED_WRITES:
            return ("FG-TOOL", "Tool '%s' is not permitted on workspace notes." % name)
        target = G.target_arg(args)
        rel = G.rel_posix(target, ws)
        abs_target = os.path.join(ws, *rel.split("/")) if rel else None
        if _over_cap(args, abs_target):
            return ("G3d", "Write exceeds the 1 MB size cap.")
        patch_err = _check_patch(args, ws)
        if patch_err:
            return patch_err
        return _check_note_rel(rel, ws)
    return ("G7", "Tool '%s' is outside the Verified Filing Desk tool list." % name)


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
