"""SessionStart hook for Recipe 07 (Multi-Session IT Operations Readout).

Purpose: record or rotate the lead conversation id on paused checkpoints and print the ITOps banner.
Reads: the SessionStart JSON payload on stdin, .agents/recipe-optin.json, and .agents/state/paused.
Writes: .agents/state/lead and removes .agents/state/paused on resume; prints injectSteps JSON.
Network: none
Exit codes: 0 always.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate as G  # noqa: E402

BANNER = (
    "Multi-Session IT Operations Readout active: compute metrics at incident_id grain using "
    "resolved_hours, write pack/readout.md via full-file write_file, leave pack/rulings.md and "
    "## Sign-off to human reviewers, and verify input pins across sessions."
)

if __name__ == "__main__":
    sys.exit(G.run_session(BANNER))
