"""SessionStart hook for Recipe 06 (Evidence-First Incident Postmortem).

Purpose: record the lead conversation id and print the Incident Postmortem guardrail banner.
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
    "Evidence-First Incident Postmortem active: correlate telemetry/events.jsonl and adr/*.md "
    "with log-correlator, write postmortem.md via full-file write_file, preserve ## Review sign-off, "
    "and challenge chronology and ADR links with postmortem-skeptic."
)

if __name__ == "__main__":
    sys.exit(G.run_session(BANNER))
