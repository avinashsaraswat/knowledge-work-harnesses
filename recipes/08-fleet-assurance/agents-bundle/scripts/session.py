"""SessionStart hook for Recipe 08 (Scheduled Fleet Silent-Exit Assurance).

Purpose: record the lead conversation id and print the Fleet Assurance banner.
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
    "Scheduled Fleet Assurance active: trace scheduler-runs.jsonl to landed-outputs.json with "
    "log-tracer, write assurance-memo.md via full-file write_file, preserve ## Assurance sign-off, "
    "and vouch every silent zero-exit run with ipe-voucher."
)

if __name__ == "__main__":
    sys.exit(G.run_session(BANNER))
