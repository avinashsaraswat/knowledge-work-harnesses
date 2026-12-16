"""SessionStart hook for Recipe 03 (Maker-Checker Claim Tie-Out).

Purpose: record the lead conversation id and print the Claim Tie-Out guardrail banner.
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
    "Maker-Checker Claim Tie-Out active: update brief.md via full-file write_file with [EV-##] "
    "citations, preserve ## Sign-off verbatim, and invoke claim-refuter before finishing."
)

if __name__ == "__main__":
    sys.exit(G.run_session(BANNER))
