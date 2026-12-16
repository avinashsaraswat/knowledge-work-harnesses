"""Recon desk PreToolUse gate.

Purpose: the PreToolUse hook: the shared engine in _gate.py (codes G0-G9) with this desk's content
  rules from recon_rules.py (G3a, G4a-G4f) for close workpaper and run-report writes.
Reads: the payload on stdin; policy.json beside this script; in the opted-in workspace, the .desk/
  files, the close plan and the current text of a write's target.
Writes: .desk/state/workpaper-written, after the lead's first workpaper write that passes.
Network: none
Exit codes: 0 on structured envelopes or allowed calls; 2 on flat-CLI PreToolUse denial.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _gate  # noqa: E402

try:
    import recon_rules
    CHECK, ON_PASS = recon_rules.content_check, recon_rules.on_pass
except Exception:
    def CHECK(*args):
        raise RuntimeError("the recon-desk rules did not load")
    ON_PASS = None

if __name__ == "__main__":
    sys.exit(_gate.main(content_check=CHECK, on_pass=ON_PASS))
