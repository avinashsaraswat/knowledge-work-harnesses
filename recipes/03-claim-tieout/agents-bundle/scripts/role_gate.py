"""PreToolUse role gate for Recipe 03 (Maker-Checker Claim Tie-Out).

Purpose: protect evidence/ and rule files, require lead-only full-file writes to brief.md without
  Append, and refuse any write that alters ## Sign-off, fills Approved by:, or marks Status Closed/Signed/Approved.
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

SUBAGENTS = ("claim-refuter",)
EXPECTED_SIGNOFF = "## Sign-off\n\nStatus: Draft waiting on review\nApproved by: [pending human reviewer]"
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def _clean_prose(text):
    no_comments = re.sub(r"<!--[\s\S]*?(?:-->|\Z)", "", text)
    out, fence = [], None
    for line in no_comments.splitlines():
        m = FENCE_RE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        out.append(line)
    return "\n".join(out)


def _norm_field(line):
    s = line.strip()
    if s.startswith("|"):
        cells = [re.sub(r"[*_`~]+", "", c).strip() for c in s.strip("|").split("|")]
        if len(cells) >= 2 and ":" not in cells[0]:
            s = cells[0] + ": " + " ".join(c for c in cells[1:] if c)
    s = re.sub(r"^[ \t>*#+\-|`~_0-9.)]+", "", s)
    s = re.sub(r"[*_`~|]+", " ", s)
    return re.sub(r"\s*:\s*", ": ", re.sub(r"\s+", " ", s).strip().lower())


def _intact_signoff(content):
    rendered = _clean_prose(content).rstrip()
    return (
        ("\n" + content.rstrip()).endswith("\n" + EXPECTED_SIGNOFF)
        and ("\n" + rendered).endswith("\n" + EXPECTED_SIGNOFF)
        and rendered.count("## Sign-off") == 1
    )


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
        return ("ROLE-AGENT", "Dispatch only the read-only '%s' subagent." % SUBAGENTS[0])
    if name in G.SHELL_TOOLS or name == "send_command_input":
        return ("ROLE-CMD", "Shell commands are blocked during brief drafting so every write passes the sign-off gate.")
    if name in G.WRITE_TOOLS:
        if G.own_artifact(args, payload):
            return ("G3d", "Artifact write exceeds the 1 MB cap.") if G.over_cap(args) else None
        if not G.is_lead(payload, ws):
            return ("G2b", "Only the lead session may write brief.md; subagents are read-only.")
        if G.over_cap(args):
            return ("G3d", "Write exceeds the 1 MB size cap.")
        target = G.target_arg(args)
        rel = G.rel_posix(target, ws)
        if not rel:
            return ("ROLE-SCOPE", "Cannot write outside the workspace or without a target Path.")
        low = rel.lower()
        if low == "evidence" or low.startswith("evidence/") or low in ("agents.md", "gemini.md") or low.startswith(".agents"):
            return ("ROLE-SCOPE", "Cannot modify protected evidence or rule file '%s'." % rel)
        if low != "brief.md":
            return ("ROLE-SCOPE", "This recipe writes only 'brief.md' (got '%s')." % rel)
        if name not in ("write_file", "write_to_file") or G.is_append(args):
            return ("ROLE-FULL", "Write the full 'brief.md' without Append so the intact '## Sign-off' block is verified.")
        content = args.get("Content") if isinstance(args.get("Content"), str) else (args.get("CodeContent") or "")
        combined = content + "\n" + re.sub(r"<!--[\s\S]*?(?:-->|\Z)", "\n", content)
        for line in combined.splitlines():
            s = _norm_field(line)
            if s.startswith("approved by:") and s != "approved by: [pending human reviewer]":
                return ("ROLE-SIGN", "Only a named human reviewer may fill 'Approved by:'. Leave it as '[pending human reviewer]'.")
            if s.startswith("status:") and any(w in s for w in ("closed", "signed", "approved")):
                return ("ROLE-STATUS", "An agent cannot mark the brief Closed, Signed, or Approved.")
        if not _intact_signoff(content):
            return ("ROLE-SIGNOFF", "Full-file writes to brief.md must end with the intact, uncommented '## Sign-off' block.")
        return None
    return ("G7", "Tool '%s' is outside the Claim Tie-Out tool list." % name)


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
