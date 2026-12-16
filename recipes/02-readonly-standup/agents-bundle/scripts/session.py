"""SessionStart hook for Recipe 02 (Read-Only Morning Standup).

Purpose: record the lead conversation id and print the Read-Only Standup guardrail banner.
Reads: the SessionStart JSON payload on stdin and .agents/recipe-optin.json.
Writes: .agents/state/lead when absent; prints injectSteps JSON to stdout.
Network: none
Exit codes: 0 always.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate as G  # noqa: E402

BANNER = (
    "Read-Only Morning Standup active: invoke board-sweeper to read Action-Board.md, "
    "Projects/*.md and _Log.md, then output the standup in chat. Workspace writes are blocked."
)

if __name__ == "__main__":
    sys.exit(G.run_session(BANNER))
