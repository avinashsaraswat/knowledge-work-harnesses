"""SessionStart hook for Recipe 05 (Financial Analysis Tie-Out).

Purpose: record the lead conversation id and print the Financial Analysis Tie-Out banner.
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
    "Financial Analysis Tie-Out active: scan filings/Q3-facts.json with filing-scanner, "
    "write valuation-note.md via full-file write_file, preserve ## Analyst sign-off, "
    "and cross-check period alignment and ratios with valuation-refuter."
)

if __name__ == "__main__":
    sys.exit(G.run_session(BANNER))
