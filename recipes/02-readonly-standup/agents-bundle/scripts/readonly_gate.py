"""PreToolUse gate for Recipe 02 (Read-Only Morning Standup).

Purpose: enforce a default-deny read-only boundary around the workspace during standup runs,
  allowing only read tools, coordination tools, board-sweeper, and own-artifact writes under 1 MB.
Reads: the PreToolUse JSON payload on stdin and .agents/recipe-optin.json.
Writes: nothing on disk; prints a deny JSON object on refusal or nothing when allowed.
Network: none
Exit codes: 0 always; internal errors fail closed with [G9].
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate as G  # noqa: E402

SUBAGENTS = ("board-sweeper",)


def decide(payload):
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
        return ("RO-AGENT", "Dispatch only the read-only '%s' subagent during standup." % SUBAGENTS[0])
    if name in G.WRITE_TOOLS and G.own_artifact(args, payload):
        return ("G3d", "Artifact write exceeds the 1 MB cap.") if G.over_cap(args) else None
    return (
        "RO-GATE",
        "Morning standup is read-only by construction. Tool '%s' is blocked; output the standup directly in chat." % name,
    )


def main():
    payload = G.read_payload()
    ws = G.find_ws(payload)
    if ws is None:
        return 0
    try:
        verdict = decide(payload)
    except Exception:
        verdict = ("G9", "Gate error.")
    if verdict:
        return G.deny(verdict[0], verdict[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
