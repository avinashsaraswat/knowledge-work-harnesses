"""PreToolUse gate for Recipe 07 (Multi-Session IT Operations Readout).

Purpose: lock data/, model/, evidence/, and human-only pack/rulings.md; enforce lead-only full-file
  writes to pack/readout.md that preserve ## Sign-off placeholders.
Reads: the PreToolUse JSON payload on stdin, .agents/recipe-optin.json, and .agents/state/lead.
Writes: nothing; prints a PreToolUse deny JSON object to stdout when a rule is violated.
Network: none
Exit codes: 0 always.
"""
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate as G  # noqa: E402

SUBAGENTS = ("telemetry-scanner", "grain-challenger")
EXPECTED_SIGNOFF = (
    "## Sign-off\n\n"
    "Prepared for: [pending engagement lead]\n"
    "Governance status: [pending client review]"
)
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


def main():
    payload = G.read_payload()
    ws = G.find_ws(payload)
    if not ws:
        return 0
    tool, args = G.tool_and_args(payload)
    if not tool:
        return G.deny("G9", "Malformed toolCall payload.")
    if tool in G.READ_TOOLS or tool in G.COORD_TOOLS:
        return 0
    if tool == "invoke_subagent":
        if G.check_subagent(args, SUBAGENTS):
            return 0
        return G.deny("ITOPS-AGENT", "Dispatch only this recipe's read-only agents: %s." % ", ".join(SUBAGENTS))
    if tool in G.SHELL_TOOLS or tool == "send_command_input":
        return G.deny("G7", "Shell execution is disabled in the IT operations readout workspace.")
    if tool in G.WRITE_TOOLS:
        if G.over_cap(args):
            return G.deny("G3d", "Write payload exceeds the 1,000,000-byte workspace limit.")
        if G.own_artifact(args, payload):
            return 0
        if not G.is_lead(payload, ws):
            return G.deny("G2b", "Only the active lead session may write files; subagents are read-only.")
        rel = G.rel_posix(G.target_arg(args), ws)
        low = rel.lower() if rel else ""
        if not rel:
            return G.deny("ITOPS-OUTSIDE", "Writes outside the workspace root are blocked.")
        if low == "pack/rulings.md":
            return G.deny("ITOPS-RULINGS", "pack/rulings.md is human-only; pause and let an authorized reviewer sign rulings.")
        if low.startswith(("data/", "model/", "evidence/", ".agents")) or low in ("data", "model", "evidence", "agents.md", "gemini.md"):
            return G.deny("ITOPS-SCOPE", "Inputs under data/, model/, evidence/, and workspace rules are read-only.")
        if low != "pack/readout.md":
            return G.deny("ITOPS-TARGET", "Only pack/readout.md is agent-writable in this recipe.")
        if tool in G.PARTIAL_WRITE_TOOLS or tool not in ("write_file", "write_to_file") or G.is_append(args):
            return G.deny("ITOPS-FULL", "Use full-file write_file without Append on pack/readout.md so sign-off checks see the whole file.")
        content = args.get("Content") if isinstance(args.get("Content"), str) else (args.get("CodeContent") or "")
        combined = content + "\n" + re.sub(r"<!--[\s\S]*?(?:-->|\Z)", "\n", content)
        for raw in combined.splitlines():
            clean = _norm_field(raw)
            if clean.startswith("prepared for:") and clean != "prepared for: [pending engagement lead]":
                return G.deny("ITOPS-SIGN", "Prepared for: must remain '[pending engagement lead]'.")
            if clean.startswith("governance status:") and clean != "governance status: [pending client review]":
                return G.deny("ITOPS-SIGN", "Governance status: must remain '[pending client review]'.")
        if not _intact_signoff(content):
            return G.deny("ITOPS-SIGN", "Preserve the intact, uncommented ## Sign-off block at the end of pack/readout.md.")
        return 0
    return G.deny("G7", "Tool '%s' is outside the Multi-Session IT Operations tool list." % tool)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        sys.exit(G.deny("G9", "Gate internal error: %s" % exc))
