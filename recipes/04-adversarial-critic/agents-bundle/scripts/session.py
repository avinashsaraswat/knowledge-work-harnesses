"""SessionStart hook for Recipe 04 (Adversarial Research Critic).

Purpose: record the lead conversation id and print the Adversarial Research Critic banner.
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
    "Adversarial Research Critic active: invoke memo-critic against sources.md, "
    "revise memo.md without touching sources.md, and include a non-empty ## Limits section."
)

if __name__ == "__main__":
    sys.exit(G.run_session(BANNER))
